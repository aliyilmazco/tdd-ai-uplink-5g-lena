#!/usr/bin/env python3
"""Scenario figure: UE drop of one seed on the mean DL SNR map of the cell.

Inputs (written by scripts/run_rem.sh) in <rem_dir>:
  snr-map-base.csv, snr-map-far.csv : x_m, y_m, snr_db (mean over channel realizations)
  base_s01-ues.csv, far_s01-ues.csv : UE positions and classes

Usage: plot_scenario.py <rem_dir> <fig_dir>
"""
import csv
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "STIXGeneral", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 8,
    "axes.labelsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "axes.linewidth": 0.6,
})
COL_W = 3.45  # inches, IEEE column width
VMIN, VMAX = 0.0, 60.0


def load_rem(path):
    """Return x centers, y centers and the SNR grid (rows = y, columns = x)."""
    pts = np.loadtxt(path, delimiter=",", skiprows=1)
    xs, ys = np.unique(pts[:, 0]), np.unique(pts[:, 1])
    grid = np.full((len(ys), len(xs)), np.nan)
    ix = {v: i for i, v in enumerate(xs)}
    iy = {v: i for i, v in enumerate(ys)}
    for x, y, snr in pts:
        grid[iy[y], ix[x]] = snr
    assert not np.isnan(grid).any(), "incomplete map"
    return xs, ys, grid


def load_ues(path):
    rows = list(csv.DictReader(open(path)))
    return [(float(r["x_m"]), float(r["y_m"]), r["class"]) for r in rows]


def panel(ax, rem_path, ues_path, half, rings, title):
    xs, ys, grid = load_rem(rem_path)
    dx, dy = xs[1] - xs[0], ys[1] - ys[0]
    extent = (xs[0] - dx / 2, xs[-1] + dx / 2, ys[0] - dy / 2, ys[-1] + dy / 2)
    im = ax.imshow(grid, origin="lower", extent=extent, cmap="viridis", vmin=VMIN, vmax=VMAX,
                   interpolation="nearest", rasterized=True)
    t = np.linspace(0, 2 * np.pi, 361)
    for r in rings:
        ax.plot(r * np.cos(t), r * np.sin(t), color="white", linewidth=0.7, linestyle="--")
    ues = load_ues(ues_path)
    for cls, marker, label in (("phone", "o", "Smartphone"), ("ai", "^", "AI device")):
        pts = [(x, y) for x, y, c in ues if c == cls]
        ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=13, marker=marker, facecolor="white",
                   edgecolor="black", linewidth=0.6, label=label, zorder=3)
    ax.scatter([0], [0], s=42, marker="*", facecolor="black", edgecolor="white", linewidth=0.5,
               label="gNB", zorder=4)
    ax.set_xlim(-half, half)
    ax.set_ylim(-half, half)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=8, pad=3)
    ax.set_xlabel("x (m)")
    ax.tick_params(length=2, width=0.5)
    return im


def main():
    rem_dir, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(COL_W, 1.95))
    panel(axes[0], os.path.join(rem_dir, "snr-map-base.csv"), os.path.join(rem_dir, "base_s01-ues.csv"),
          90, (10, 80), "(a) Baseline cell")
    im = panel(axes[1], os.path.join(rem_dir, "snr-map-far.csv"), os.path.join(rem_dir, "far_s01-ues.csv"),
               260, (20, 250), "(b) Larger cell")
    axes[0].set_ylabel("y (m)")
    axes[0].set_xticks([-80, -40, 0, 40, 80])
    axes[0].set_yticks([-80, -40, 0, 40, 80])
    axes[1].set_xticks([-200, 0, 200])
    axes[1].set_yticks([-200, 0, 200])
    fig.subplots_adjust(left=0.115, right=0.855, bottom=0.31, top=0.91, wspace=0.34)
    cax = fig.add_axes([0.885, 0.31, 0.022, 0.60])
    cb = fig.colorbar(im, cax=cax, extend="both")
    cb.set_label("Mean DL SNR (dB)", labelpad=2)
    cb.ax.tick_params(length=2, width=0.5)
    cb.outline.set_linewidth(0.5)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, handletextpad=0.2,
               columnspacing=1.2, bbox_to_anchor=(0.5, -0.01))
    fig.savefig(os.path.join(out, "scenario.pdf"), dpi=600, metadata={"CreationDate": None})
    fig.savefig(os.path.join(out, "scenario.png"), dpi=300)


if __name__ == "__main__":
    main()
