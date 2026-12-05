#!/usr/bin/env python3
"""Figures for the paper from <results_dir>/summary.csv (written by summarize.py).

Usage: plot.py <results_dir> <fig_dir>
"""
import csv
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "STIXGeneral", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 8,
    "axes.labelsize": 8,
    "legend.fontsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "axes.linewidth": 0.6,
    "lines.linewidth": 1.1,
    "lines.markersize": 3.5,
})

STYLE = {
    "DDDSU": dict(color="#1b4f9c", marker="o", linestyle="-"),
    "DSUUD": dict(color="#c0392b", marker="s", linestyle="--"),
    "DSUUU": dict(color="#2e7d32", marker="^", linestyle=":"),
}
COL_W = 3.45  # inches, IEEE column width


def load(path):
    rows = list(csv.DictReader(open(path)))
    data = {}
    for r in rows:
        p = r["pattern"]
        data.setdefault(p, []).append({k: (float(v) if k != "pattern" else v) for k, v in r.items()})
    for p in data:
        data[p].sort(key=lambda r: r["ai_share"])
    return data


def series(data, p, key):
    xs = [r["ai_share"] * 100 for r in data[p]]
    ys = [r[key] for r in data[p]]
    es = [r.get(key + "_ci", 0.0) for r in data[p]]
    es = [0.0 if e != e else e for e in es]  # NaN -> 0
    return xs, ys, es


def line_plot(ax, data, key, scale=1.0):
    for p in ("DDDSU", "DSUUD", "DSUUU"):
        if p not in data:
            continue
        xs, ys, es = series(data, p, key)
        ys = [y * scale for y in ys]
        es = [e * scale for e in es]
        hi_cap = 100.0 if key.startswith(("sat_", "idle_")) else float("inf")
        lo = [min(e, y) for y, e in zip(ys, es)]          # clip interval at 0
        hi = [min(e, hi_cap - y) for y, e in zip(ys, es)]  # clip interval at 100 %
        ax.errorbar(xs, ys, yerr=[lo, hi], capsize=1.5, elinewidth=0.6, label=p, **STYLE[p])
    ax.set_xlim(-3, 103)
    ax.set_xticks(range(0, 101, 20))
    ax.grid(True, linewidth=0.3, alpha=0.6)


def top_legend(fig, ax):
    """One legend row above the axes, so that it never hides data."""
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False,
               columnspacing=1.6, handlelength=2.4, borderaxespad=0.1)


def save(fig, out, name):
    fig.savefig(os.path.join(out, name), metadata={"CreationDate": None})
    plt.close(fig)


def main():
    res, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    data = load(os.path.join(res, "summary.csv"))

    # Fig: satisfied users (both directions)
    fig, ax = plt.subplots(figsize=(COL_W, 2.05))
    line_plot(ax, data, "sat_both", 100)
    ax.set_xlabel("AI device share (%)")
    ax.set_ylabel("Satisfied users (%)")
    ax.set_ylim(-3, 103)
    fig.tight_layout(pad=0.3, rect=(0, 0, 1, 0.91))
    top_legend(fig, ax)
    save(fig, out, "sat_both.pdf")

    # Fig: satisfaction per direction
    fig, axes = plt.subplots(1, 2, figsize=(COL_W, 1.95), sharey=True)
    for ax, key, title in ((axes[0], "sat_dl", "(a) Downlink"), (axes[1], "sat_ul", "(b) Uplink")):
        line_plot(ax, data, key, 100)
        ax.set_title(title, fontsize=8, pad=3)
        ax.set_xlabel("AI device share (%)")
        ax.set_ylim(-3, 103)
    axes[0].set_ylabel("Satisfied flows (%)")
    fig.tight_layout(pad=0.3, w_pad=0.6, rect=(0, 0, 1, 0.90))
    top_legend(fig, axes[0])
    save(fig, out, "sat_dir.pdf")

    # Fig: idle data resources per direction
    fig, axes = plt.subplots(1, 2, figsize=(COL_W, 1.95), sharey=True)
    for ax, key, title in ((axes[0], "idle_dl", "(a) Slots with downlink data"),
                           (axes[1], "idle_ul", "(b) Slots with uplink data")):
        line_plot(ax, data, key, 100)
        ax.set_title(title, fontsize=8, pad=3)
        ax.set_xlabel("AI device share (%)")
        ax.set_ylim(-3, 103)
    axes[0].set_ylabel("Idle data resources (%)")
    fig.tight_layout(pad=0.3, w_pad=0.6, rect=(0, 0, 1, 0.90))
    top_legend(fig, axes[0])
    save(fig, out, "idle.pdf")

    # Fig: carried traffic
    fig, ax = plt.subplots(figsize=(COL_W, 1.95))
    line_plot(ax, data, "carried_total")
    ax.set_xlabel("AI device share (%)")
    ax.set_ylabel("Carried cell traffic (Mbps)")
    fig.tight_layout(pad=0.3, rect=(0, 0, 1, 0.91))
    top_legend(fig, ax)
    save(fig, out, "carried.pdf")
    print("figures written to", out)


if __name__ == "__main__":
    main()
