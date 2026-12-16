// SPDX-License-Identifier: GPL-2.0-only
//
// tdd-ai-uplink.cc
//
// Single 5G NR TDD cell (ns-3.48 + 5G-LENA v5.1). A fixed number of users is split
// into smartphones (DL-heavy CBR) and AI devices (UL-heavy CBR). The TDD pattern and
// the AI device share are the experiment variables.
//
// Outputs (in --outDir, prefixed by --tag):
//   <tag>-flows.csv : one row per UDP flow (direction, class, offered, delivered, delay)
//   <tag>-slots.csv : used / available data RE per slot type inside the measurement window
//                     (UL slots without any allocation are not reported by 5G-LENA and are
//                     therefore missing here; scripts/summarize.py restores them)
//   <tag>-meta.csv  : run parameters
//
// Auxiliary modes (off by default; they do not change a normal run):
//   --positionsOnly=1 : write <tag>-ues.csv (UE index, class, x, y, distance) and exit
//   --rem=1           : write <tag>-ues.csv, compute a DL radio environment map with the
//                       5G-LENA REM helper (coverage-area mode) and exit. The helper writes
//                       nr-rem-<tag>.out (x, y, z, SNR, SINR, RX power, SIR) into the
//                       current working directory. --remYMin/--remYMax/--remResY restrict
//                       the map to a strip (see scripts/run_rem.sh for the reason).
//   --tbTrace=1       : also write <tag>-tb.csv, one row per received transport block inside
//                       the measurement window (direction, UE, symbols, RBs, MCS, SINR, CRC)
//
// Options added for the checks after peer review (REVIEW_CHECKS.md; defaults keep the runs
// of the paper unchanged):
//   --traffic=onoff   : every flow is an on-off source with exponential on and off times
//                       (--onMs, --offMs, mean 50 ms each) and the same mean rate as CBR
//   --beamforming=cellscan : 5G-LENA cell-scan beamforming instead of ideal direct-path
//   --sSlotDlSyms=k   : DL symbols (control included) of the S slot; the symbols between
//                       them and the UL control symbol stay empty (guard period and UL part
//                       of a real special slot). Needs sim/patches/5g-lena-special-slot.patch.

#include "ns3/antenna-module.h"
#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/flow-monitor-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/network-module.h"
#include "ns3/nr-module.h"

#include <array>
#include <cmath>
#include <fstream>
#include <map>
#include <sstream>

using namespace ns3;

NS_LOG_COMPONENT_DEFINE("TddAiUplink");

namespace
{
// Slot accounting. Index 0 = slot carries DL data (DL or S), 1 = slot carries UL data (UL).
struct SlotAcc
{
    std::array<uint64_t, 2> usedRe{0, 0};
    std::array<uint64_t, 2> availRe{0, 0};
    std::array<uint64_t, 2> slots{0, 0};
};

SlotAcc g_acc;
std::vector<std::string> g_pattern;
Time g_measStart;
Time g_measStop;

// Connected to the SlotDataStats trace of the gNB PHY. 5G-LENA fires it from the start of a
// slot that holds at least one allocation: DL and S slots always carry DL control, a UL slot
// in which nobody is scheduled is skipped.
void
SlotDataTrace(const SfnSf& sfn,
              uint32_t /*activeUe*/,
              uint32_t usedReg,
              uint32_t /*usedSym*/,
              uint32_t availRb,
              uint32_t availSym,
              uint16_t /*bwpId*/,
              uint16_t /*cellId*/)
{
    Time now = Simulator::Now();
    if (now < g_measStart || now >= g_measStop)
    {
        return;
    }
    const std::string& type = g_pattern[sfn.Normalize() % g_pattern.size()];
    int idx = (type == "UL") ? 1 : 0; // DL and S slots carry DL data; F is not used here
    g_acc.usedRe[idx] += usedReg;
    g_acc.availRe[idx] += static_cast<uint64_t>(availRb) * availSym;
    g_acc.slots[idx] += 1;
}

// Optional per-transport-block reception trace (--tbTrace=1).
std::ofstream g_tb;

void
TbTrace(const char* dir, int32_t ue, const RxPacketTraceParams& p)
{
    Time now = Simulator::Now();
    if (now < g_measStart || now >= g_measStop)
    {
        return;
    }
    g_tb << now.GetSeconds() << "," << dir << "," << ue << "," << p.m_rnti << "," << p.m_frameNum
         << "," << +p.m_subframeNum << "," << p.m_slotNum << "," << +p.m_symStart << ","
         << +p.m_numSym << "," << p.m_rbAssignedNum << "," << +p.m_mcs << "," << p.m_tbSize << ","
         << +p.m_rv << "," << 10.0 * std::log10(p.m_sinr) << "," << (p.m_corrupt ? 1 : 0) << "\n";
}

void
DlTbTrace(int32_t ue, RxPacketTraceParams p)
{
    TbTrace("DL", ue, p);
}

void
UlTbTrace(RxPacketTraceParams p)
{
    TbTrace("UL", -1, p); // the gNB knows the RNTI only; map it to a UE through the DL rows
}

std::vector<std::string>
SplitPattern(const std::string& p)
{
    std::vector<std::string> out;
    std::stringstream ss(p);
    std::string tok;
    while (std::getline(ss, tok, '|'))
    {
        if (!tok.empty())
        {
            out.push_back(tok);
        }
    }
    return out;
}
} // namespace

int
main(int argc, char* argv[])
{
    // ---- Parameters ----
    std::string pattern = "DL|DL|DL|S|UL|";
    std::string patternName = "DDDSU";
    uint32_t numUes = 20;
    double aiShare = 0.0; // 0..1
    double centralFrequency = 3.5e9;
    double bandwidth = 40e6;
    uint16_t numerology = 1;
    double gnbTxPower = 30.0; // dBm, whole carrier
    double ueTxPower = 23.0;  // dBm
    double minDist = 10.0;
    double maxDist = 80.0;
    double phoneDlMbps = 5.0; // smartphone DL:UL = 10:1
    double phoneUlMbps = 0.5;
    double aiDlMbps = 0.5; // AI device DL:UL = 1:8
    double aiUlMbps = 4.0;
    uint32_t pktSize = 1200; // bytes, UDP payload
    double appStart = 0.4;   // s
    double appDuration = 3.0; // s
    double warmup = 0.2;      // s excluded from slot accounting after appStart
    uint32_t rlcBuffer = 1024 * 1024; // bytes per RLC UM entity
    // TDMA PF. With ideal direct-path beamforming every UE has its own beamforming vector but
    // all UEs carry the same beam identifier, so the 5G-LENA OFDMA schedulers multiplex them in
    // frequency inside the same symbols, while the gNB PHY applies one beamforming vector per
    // time instant. Most UEs are then served through a beam formed for another UE; the pilot
    // lost DL capacity this way (README, "Scheduler note").
    std::string scheduler = "ns3::NrMacSchedulerTdmaPF";
    // Empty keeps the 5G-LENA default, ns3::NrLteMiErrorModel (LTE turbo-code curves, up to
    // 64-QAM). ns3::NrEesmIrT2 is the NR model with LDPC and MCS table 2 (up to 256-QAM).
    std::string errorModel;
    std::string outDir = ".";
    std::string tag = "run";
    uint32_t rngRun = 1;
    bool positionsOnly = false; // write the UE drop and exit
    bool rem = false;           // compute a DL radio environment map and exit
    double remHalfWidth = 260.0; // m, the map covers [-remHalfWidth, remHalfWidth]^2
    uint32_t remRes = 52;        // intervals per axis
    uint32_t remIters = 100;     // independent channel realizations averaged per point
    double remYMin = std::nan(""); // m, optional strip of the map: rows remYMin..remYMax
    double remYMax = std::nan("");
    uint32_t remResY = 0;          // intervals along y inside the strip
    bool tbTrace = false;          // write <tag>-tb.csv (per transport block)
    // Checks added after peer review (December 2026). The defaults keep the original runs.
    // traffic=onoff: every flow is an on-off source with exponential on and off times of mean
    // onMs and offMs; during an on period it sends at mean / duty, so its mean rate is the
    // configured rate. traffic=cbr is the constant-bit-rate traffic of the main results.
    std::string traffic = "cbr";
    double onMs = 50.0;
    double offMs = 50.0;
    // direct: ideal direct-path beamforming (main results). cellscan: ideal cell-scan
    // beamforming over a beam codebook, where UEs served by the same codebook beam share a
    // beam identifier.
    std::string beamforming = "direct";
    // DL symbols (control included) of an S slot. 0 keeps the 5G-LENA S slot (13 DL symbols
    // and 1 UL control symbol). 10 models a 10:2:2 special slot, 6 a 6:4:4 one; the symbols
    // between DL and UL control carry no data (needs the scheduler patch in sim/patches).
    uint32_t sSlotDlSyms = 0;

    CommandLine cmd(__FILE__);
    cmd.AddValue("pattern", "TDD pattern string, e.g. DL|DL|DL|S|UL|", pattern);
    cmd.AddValue("patternName", "Short pattern name for the output", patternName);
    cmd.AddValue("numUes", "Number of UEs", numUes);
    cmd.AddValue("aiShare", "Share of AI devices (0..1)", aiShare);
    cmd.AddValue("bandwidth", "Carrier bandwidth (Hz)", bandwidth);
    cmd.AddValue("numerology", "Numerology", numerology);
    cmd.AddValue("gnbTxPower", "gNB TX power (dBm)", gnbTxPower);
    cmd.AddValue("ueTxPower", "UE TX power (dBm)", ueTxPower);
    cmd.AddValue("minDist", "Min UE distance (m)", minDist);
    cmd.AddValue("maxDist", "Max UE distance (m)", maxDist);
    cmd.AddValue("phoneDlMbps", "Smartphone DL rate (Mbps)", phoneDlMbps);
    cmd.AddValue("phoneUlMbps", "Smartphone UL rate (Mbps)", phoneUlMbps);
    cmd.AddValue("aiDlMbps", "AI device DL rate (Mbps)", aiDlMbps);
    cmd.AddValue("aiUlMbps", "AI device UL rate (Mbps)", aiUlMbps);
    cmd.AddValue("pktSize", "UDP payload size (bytes)", pktSize);
    cmd.AddValue("appDuration", "Application duration (s)", appDuration);
    cmd.AddValue("rlcBuffer", "RLC UM buffer (bytes)", rlcBuffer);
    cmd.AddValue("scheduler", "MAC scheduler TypeId", scheduler);
    cmd.AddValue("errorModel", "Error model TypeId for DL and UL; empty = 5G-LENA default", errorModel);
    cmd.AddValue("outDir", "Output directory", outDir);
    cmd.AddValue("tag", "Output file prefix", tag);
    cmd.AddValue("rngRun", "RNG run number", rngRun);
    cmd.AddValue("positionsOnly", "Write <tag>-ues.csv and exit", positionsOnly);
    cmd.AddValue("rem", "Compute a DL radio environment map and exit", rem);
    cmd.AddValue("remHalfWidth", "REM half width (m)", remHalfWidth);
    cmd.AddValue("remRes", "REM intervals per axis", remRes);
    cmd.AddValue("remIters", "REM channel realizations averaged per point", remIters);
    cmd.AddValue("remYMin", "REM strip: lowest row (m); default -remHalfWidth", remYMin);
    cmd.AddValue("remYMax", "REM strip: highest row (m); default remHalfWidth", remYMax);
    cmd.AddValue("remResY", "REM strip: intervals along y; default remRes", remResY);
    cmd.AddValue("tbTrace", "Write <tag>-tb.csv with one row per received transport block", tbTrace);
    cmd.AddValue("traffic", "cbr or onoff", traffic);
    cmd.AddValue("onMs", "On-off traffic: mean on time (ms)", onMs);
    cmd.AddValue("offMs", "On-off traffic: mean off time (ms)", offMs);
    cmd.AddValue("beamforming", "direct (ideal direct path) or cellscan (ideal cell scan)", beamforming);
    cmd.AddValue("sSlotDlSyms", "DL symbols of an S slot (control included); 0 = 5G-LENA default", sSlotDlSyms);
    cmd.Parse(argc, argv);
    NS_ABORT_MSG_UNLESS(traffic == "cbr" || traffic == "onoff", "traffic must be cbr or onoff");
    NS_ABORT_MSG_UNLESS(beamforming == "direct" || beamforming == "cellscan",
                        "beamforming must be direct or cellscan");

    RngSeedManager::SetSeed(1);
    RngSeedManager::SetRun(rngRun);

    g_pattern = SplitPattern(pattern);
    NS_ABORT_MSG_IF(g_pattern.empty(), "Empty pattern");

    Config::SetDefault("ns3::NrRlcUm::MaxTxBufferSize", UintegerValue(rlcBuffer));

    Time simStop = Seconds(appStart + appDuration);
    g_measStart = Seconds(appStart + warmup);
    g_measStop = simStop;

    // ---- Nodes and positions ----
    NodeContainer gnbNodes;
    gnbNodes.Create(1);
    NodeContainer ueNodes;
    ueNodes.Create(numUes);

    MobilityHelper mobility;
    mobility.SetMobilityModel("ns3::ConstantPositionMobilityModel");
    Ptr<ListPositionAllocator> gnbPos = CreateObject<ListPositionAllocator>();
    gnbPos->Add(Vector(0.0, 0.0, 10.0));
    mobility.SetPositionAllocator(gnbPos);
    mobility.Install(gnbNodes);

    // UE positions: uniform in area of the annulus [minDist, maxDist]. Depend only on rngRun.
    Ptr<UniformRandomVariable> u = CreateObject<UniformRandomVariable>();
    u->SetStream(900000);
    Ptr<ListPositionAllocator> uePos = CreateObject<ListPositionAllocator>();
    std::vector<double> ueDist(numUes);
    for (uint32_t i = 0; i < numUes; ++i)
    {
        double r = std::sqrt(u->GetValue(minDist * minDist, maxDist * maxDist));
        double a = u->GetValue(0.0, 2.0 * M_PI);
        uePos->Add(Vector(r * std::cos(a), r * std::sin(a), 1.5));
        ueDist[i] = r;
    }
    mobility.SetPositionAllocator(uePos);
    mobility.Install(ueNodes);

    // The first k UEs are AI devices. Positions are i.i.d., so the AI set is a random subset
    // and it is nested across AI shares for the same rngRun.
    uint32_t numAi = static_cast<uint32_t>(std::lround(aiShare * numUes));
    auto isAi = [numAi](uint32_t i) { return i < numAi; };

    if (positionsOnly || rem)
    {
        std::ofstream ues(outDir + "/" + tag + "-ues.csv");
        ues << "seed,ue,class,x_m,y_m,dist_m\n";
        for (uint32_t i = 0; i < numUes; ++i)
        {
            Vector p = ueNodes.Get(i)->GetObject<MobilityModel>()->GetPosition();
            ues << rngRun << "," << i << "," << (isAi(i) ? "ai" : "phone") << "," << p.x << ","
                << p.y << "," << ueDist[i] << "\n";
        }
        ues.close();
        if (positionsOnly)
        {
            return 0;
        }
    }

    // ---- NR setup ----
    Ptr<NrPointToPointEpcHelper> epcHelper = CreateObject<NrPointToPointEpcHelper>();
    Ptr<IdealBeamformingHelper> bfHelper = CreateObject<IdealBeamformingHelper>();
    Ptr<NrHelper> nrHelper = CreateObject<NrHelper>();
    nrHelper->SetBeamformingHelper(bfHelper);
    nrHelper->SetEpcHelper(epcHelper);

    CcBwpCreator ccBwpCreator;
    CcBwpCreator::SimpleOperationBandConf bandConf(centralFrequency, bandwidth, 1);
    OperationBandInfo band = ccBwpCreator.CreateOperationBandContiguousCc(bandConf);

    Ptr<NrChannelHelper> channelHelper = CreateObject<NrChannelHelper>();
    channelHelper->ConfigureFactories("UMi", "Default", "ThreeGpp");
    channelHelper->SetChannelConditionModelAttribute("UpdatePeriod", TimeValue(MilliSeconds(0)));
    channelHelper->SetPathlossAttribute("ShadowingEnabled", BooleanValue(true));
    channelHelper->AssignChannelsToBands({band});
    BandwidthPartInfoPtrVector allBwps = CcBwpCreator::GetAllBwps({band});

    bfHelper->SetAttribute("BeamformingMethod",
                           TypeIdValue(beamforming == "cellscan"
                                           ? CellScanBeamforming::GetTypeId()
                                           : DirectPathBeamforming::GetTypeId()));
    epcHelper->SetAttribute("S1uLinkDelay", TimeValue(MilliSeconds(0)));

    nrHelper->SetUeAntennaAttribute("NumRows", UintegerValue(1));
    nrHelper->SetUeAntennaAttribute("NumColumns", UintegerValue(2));
    nrHelper->SetUeAntennaAttribute("AntennaElement",
                                    PointerValue(CreateObject<IsotropicAntennaModel>()));
    nrHelper->SetGnbAntennaAttribute("NumRows", UintegerValue(4));
    nrHelper->SetGnbAntennaAttribute("NumColumns", UintegerValue(8));
    nrHelper->SetGnbAntennaAttribute("AntennaElement",
                                     PointerValue(CreateObject<IsotropicAntennaModel>()));

    nrHelper->SetSchedulerTypeId(TypeId::LookupByName(scheduler));
    if (sSlotDlSyms > 0)
    {
        nrHelper->SetSchedulerAttribute("SpecialSlotDlSymbols", UintegerValue(sSlotDlSyms));
    }
    if (!errorModel.empty())
    {
        nrHelper->SetUlErrorModel(errorModel);
        nrHelper->SetDlErrorModel(errorModel);
    }
    nrHelper->SetGnbPhyAttribute("Pattern", StringValue(pattern));
    nrHelper->SetGnbPhyAttribute("Numerology", UintegerValue(numerology));
    nrHelper->SetGnbPhyAttribute("TxPower", DoubleValue(gnbTxPower));
    nrHelper->SetUePhyAttribute("TxPower", DoubleValue(ueTxPower));

    NetDeviceContainer gnbDevs = nrHelper->InstallGnbDevice(gnbNodes, allBwps);
    NetDeviceContainer ueDevs = nrHelper->InstallUeDevice(ueNodes, allBwps);
    nrHelper->AssignStreams({.gnbDevs = gnbDevs, .ueDevs = ueDevs});

    // Make sure the per-BWP PHY really uses the requested values.
    Ptr<NrGnbPhy> gnbPhy = NrHelper::GetGnbPhy(gnbDevs.Get(0), 0);
    gnbPhy->SetAttribute("Numerology", UintegerValue(numerology));
    gnbPhy->SetAttribute("Pattern", StringValue(pattern));
    gnbPhy->SetAttribute("TxPower", DoubleValue(gnbTxPower));
    gnbPhy->TraceConnectWithoutContext("SlotDataStats", MakeCallback(&SlotDataTrace));
    if (tbTrace)
    {
        g_tb.open(outDir + "/" + tag + "-tb.csv");
        g_tb << "time_s,dir,ue,rnti,frame,subframe,slot,sym_start,num_sym,rbs,mcs,tb_bytes,rv,"
                "sinr_db,corrupt\n";
        gnbPhy->GetSpectrumPhy()->TraceConnectWithoutContext("RxPacketTraceGnb",
                                                             MakeCallback(&UlTbTrace));
        for (uint32_t i = 0; i < numUes; ++i)
        {
            NrHelper::GetUePhy(ueDevs.Get(i), 0)->GetSpectrumPhy()->TraceConnectWithoutContext(
                "RxPacketTraceUe",
                MakeBoundCallback(&DlTbTrace, static_cast<int32_t>(i)));
        }
    }

    auto [remoteHost, remoteHostAddr] = epcHelper->SetupRemoteHost("100Gb/s", 2500, Seconds(0.0));

    InternetStackHelper internet;
    internet.Install(ueNodes);
    Ipv4InterfaceContainer ueIfaces = epcHelper->AssignUeIpv4Address(ueDevs);
    nrHelper->AttachToClosestGnb(ueDevs, gnbDevs);

    // ---- Optional radio environment map (DL, coverage-area mode) ----
    // For every map point the helper places a receiver with the UE configuration (antenna,
    // noise figure) at 1.5 m, points the gNB beam and the receiver beam at each other
    // (direct path, as in the simulation) and averages the SNR in dB over remIters
    // independent channel realizations. It stops the simulator when the map is written.
    Ptr<NrRadioEnvironmentMapHelper> remHelper;
    if (rem)
    {
        remHelper = CreateObject<NrRadioEnvironmentMapHelper>();
        remHelper->SetMinX(-remHalfWidth);
        remHelper->SetMaxX(remHalfWidth);
        remHelper->SetResX(remRes);
        remHelper->SetMinY(std::isnan(remYMin) ? -remHalfWidth : remYMin);
        remHelper->SetMaxY(std::isnan(remYMax) ? remHalfWidth : remYMax);
        remHelper->SetResY(remResY > 0 ? remResY : remRes);
        remHelper->SetZ(1.5);
        remHelper->SetSimTag(tag);
        remHelper->SetNumOfItToAverage(remIters);
        remHelper->SetRemMode(NrRadioEnvironmentMapHelper::COVERAGE_AREA);
        gnbPhy->GetSpectrumPhy()->GetBeamManager()->ChangeBeamformingVector(ueDevs.Get(0));
        remHelper->CreateRem(gnbDevs, ueDevs.Get(0), 0);
    }

    // ---- Traffic: CBR (or on-off) UDP in both directions for every UE ----
    const uint16_t dlPort = 1000;
    const uint16_t ulPort = 2000;
    ApplicationContainer servers;
    ApplicationContainer clients;
    const bool onoff = (traffic == "onoff");

    if (onoff)
    {
        // On-off packets carry no sequence header, so a plain packet sink receives them.
        PacketSinkHelper ulSink("ns3::UdpSocketFactory",
                                InetSocketAddress(Ipv4Address::GetAny(), ulPort));
        servers.Add(ulSink.Install(remoteHost));
        PacketSinkHelper dlSink("ns3::UdpSocketFactory",
                                InetSocketAddress(Ipv4Address::GetAny(), dlPort));
        servers.Add(dlSink.Install(ueNodes));
    }
    else
    {
        UdpServerHelper ulSink(ulPort);
        servers.Add(ulSink.Install(remoteHost));
        UdpServerHelper dlSink(dlPort);
        servers.Add(dlSink.Install(ueNodes));
    }

    Ptr<UniformRandomVariable> jitter = CreateObject<UniformRandomVariable>();
    jitter->SetStream(900001);

    const double duty = onMs / (onMs + offMs);
    std::ostringstream onRv;
    onRv << "ns3::ExponentialRandomVariable[Mean=" << onMs / 1000.0 << "]";
    std::ostringstream offRv;
    offRv << "ns3::ExponentialRandomVariable[Mean=" << offMs / 1000.0 << "]";
    // One on-off source per flow; streams 1000000 + 10 * UE (+5 for UL) keep each source's
    // on and off times fixed for a given rngRun, whatever the AI share or pattern.
    auto makeOnOff = [&](Address dest, double mbps, Ptr<Node> node, int64_t stream) {
        OnOffHelper h("ns3::UdpSocketFactory", dest);
        h.SetAttribute("OnTime", StringValue(onRv.str()));
        h.SetAttribute("OffTime", StringValue(offRv.str()));
        h.SetAttribute("DataRate", DataRateValue(DataRate(mbps / duty * 1e6)));
        h.SetAttribute("PacketSize", UintegerValue(pktSize));
        ApplicationContainer app = h.Install(node);
        app.Get(0)->AssignStreams(stream);
        return app;
    };

    std::map<uint32_t, uint32_t> ipToUe; // Ipv4 address (as uint) -> UE index
    for (uint32_t i = 0; i < numUes; ++i)
    {
        Ipv4Address ueAddr = ueIfaces.GetAddress(i);
        ipToUe[ueAddr.Get()] = i;
        double dlMbps = isAi(i) ? aiDlMbps : phoneDlMbps;
        double ulMbps = isAi(i) ? aiUlMbps : phoneUlMbps;

        if (onoff)
        {
            ApplicationContainer a = makeOnOff(InetSocketAddress(ueAddr, dlPort),
                                               dlMbps,
                                               remoteHost,
                                               1000000 + 10 * i);
            a.Start(Seconds(appStart + jitter->GetValue(0.0, 0.01)));
            a.Stop(simStop);
            clients.Add(a);
            ApplicationContainer b = makeOnOff(InetSocketAddress(remoteHostAddr, ulPort),
                                               ulMbps,
                                               ueNodes.Get(i),
                                               1000000 + 10 * i + 5);
            b.Start(Seconds(appStart + jitter->GetValue(0.0, 0.01)));
            b.Stop(simStop);
            clients.Add(b);
            continue;
        }

        UdpClientHelper dl(ueAddr, dlPort);
        dl.SetAttribute("MaxPackets", UintegerValue(0xFFFFFFFF));
        dl.SetAttribute("PacketSize", UintegerValue(pktSize));
        dl.SetAttribute("Interval", TimeValue(Seconds(pktSize * 8.0 / (dlMbps * 1e6))));
        ApplicationContainer a = dl.Install(remoteHost);
        a.Start(Seconds(appStart + jitter->GetValue(0.0, 0.01)));
        a.Stop(simStop);
        clients.Add(a);

        UdpClientHelper ul(remoteHostAddr, ulPort);
        ul.SetAttribute("MaxPackets", UintegerValue(0xFFFFFFFF));
        ul.SetAttribute("PacketSize", UintegerValue(pktSize));
        ul.SetAttribute("Interval", TimeValue(Seconds(pktSize * 8.0 / (ulMbps * 1e6))));
        ApplicationContainer b = ul.Install(ueNodes.Get(i));
        b.Start(Seconds(appStart + jitter->GetValue(0.0, 0.01)));
        b.Stop(simStop);
        clients.Add(b);
    }
    servers.Start(Seconds(appStart - 0.1));
    servers.Stop(simStop);

    FlowMonitorHelper flowmonHelper;
    NodeContainer endpoints;
    endpoints.Add(remoteHost);
    endpoints.Add(ueNodes);
    Ptr<FlowMonitor> monitor = flowmonHelper.Install(endpoints);

    Simulator::Stop(simStop);
    Simulator::Run();

    if (rem)
    {
        Simulator::Destroy();
        return 0;
    }

    // ---- Output ----
    monitor->CheckForLostPackets();
    Ptr<Ipv4FlowClassifier> classifier =
        DynamicCast<Ipv4FlowClassifier>(flowmonHelper.GetClassifier());
    const auto& stats = monitor->GetFlowStats();

    std::string base = outDir + "/" + tag;
    std::ofstream flows(base + "-flows.csv");
    flows << "pattern,ai_share,seed,ue,class,dir,dist_m,offered_mbps,tx_bytes,rx_bytes,"
             "delivered_ratio,thr_mbps,mean_delay_ms\n";
    double window = appDuration;
    for (const auto& [flowId, st] : stats)
    {
        Ipv4FlowClassifier::FiveTuple t = classifier->FindFlow(flowId);
        std::string dir;
        uint32_t ue;
        if (t.destinationPort == dlPort && ipToUe.count(t.destinationAddress.Get()))
        {
            dir = "DL";
            ue = ipToUe[t.destinationAddress.Get()];
        }
        else if (t.destinationPort == ulPort && ipToUe.count(t.sourceAddress.Get()))
        {
            dir = "UL";
            ue = ipToUe[t.sourceAddress.Get()];
        }
        else
        {
            continue; // not one of the scenario's CBR flows
        }
        std::string cls = isAi(ue) ? "ai" : "phone";
        double offered = (dir == "DL") ? (isAi(ue) ? aiDlMbps : phoneDlMbps)
                                       : (isAi(ue) ? aiUlMbps : phoneUlMbps);
        double ratio = st.txBytes > 0 ? static_cast<double>(st.rxBytes) / st.txBytes : 0.0;
        double thr = st.rxBytes * 8.0 / window / 1e6;
        double delay = st.rxPackets > 0 ? st.delaySum.GetSeconds() / st.rxPackets * 1000.0 : -1.0;
        flows << patternName << "," << aiShare << "," << rngRun << "," << ue << "," << cls << ","
              << dir << "," << ueDist[ue] << "," << offered << "," << st.txBytes << ","
              << st.rxBytes << "," << ratio << "," << thr << "," << delay << "\n";
    }
    flows.close();

    std::ofstream slots(base + "-slots.csv");
    slots << "pattern,ai_share,seed,dir,slots,used_re,avail_re\n";
    for (int d = 0; d < 2; ++d)
    {
        slots << patternName << "," << aiShare << "," << rngRun << "," << (d == 0 ? "DL" : "UL")
              << "," << g_acc.slots[d] << "," << g_acc.usedRe[d] << "," << g_acc.availRe[d]
              << "\n";
    }
    slots.close();
    if (tbTrace)
    {
        g_tb.close();
    }

    std::ofstream meta(base + "-meta.csv");
    meta << "key,value\n"
         << "pattern," << pattern << "\n"
         << "pattern_name," << patternName << "\n"
         << "num_ues," << numUes << "\n"
         << "num_ai," << numAi << "\n"
         << "bandwidth_hz," << bandwidth << "\n"
         << "numerology," << numerology << "\n"
         << "gnb_tx_dbm," << gnbTxPower << "\n"
         << "ue_tx_dbm," << ueTxPower << "\n"
         << "scheduler," << scheduler << "\n"
         << "app_duration_s," << appDuration << "\n"
         << "rng_run," << rngRun << "\n"
         << "traffic," << traffic << "\n"
         << "beamforming," << beamforming << "\n"
         << "s_slot_dl_syms," << sSlotDlSyms << "\n";
    if (onoff)
    {
        meta << "on_ms," << onMs << "\n"
             << "off_ms," << offMs << "\n";
    }
    if (!errorModel.empty())
    {
        meta << "error_model," << errorModel << "\n";
    }
    meta.close();

    Simulator::Destroy();
    return 0;
}
