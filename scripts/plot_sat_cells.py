#!/usr/bin/env python3
"""Satisfied-user ratio of the baseline cell and the larger cell side by side.

Usage: plot_sat_cells.py <baseline_dir> <larger_cell_dir> <out_pdf>
"""
import os
import sys

import matplotlib.pyplot as plt

from plot import COL_W, line_plot, load, save, top_legend


def main():
    base, far, out_pdf = sys.argv[1], sys.argv[2], sys.argv[3]
    fig, axes = plt.subplots(1, 2, figsize=(COL_W, 1.95), sharey=True)
    for ax, res, title in ((axes[0], base, "(a) Baseline cell"), (axes[1], far, "(b) Larger cell")):
        line_plot(ax, load(os.path.join(res, "summary.csv")), "sat_both", 100)
        ax.set_title(title, fontsize=8, pad=3)
        ax.set_xlabel("AI device share (%)")
        ax.set_ylim(-3, 103)
    axes[0].set_ylabel("Satisfied users (%)")
    fig.tight_layout(pad=0.3, w_pad=0.6, rect=(0, 0, 1, 0.90))
    top_legend(fig, axes[0])
    save(fig, os.path.dirname(out_pdf) or ".", os.path.basename(out_pdf))
    print("figure written to", out_pdf)


if __name__ == "__main__":
    main()
