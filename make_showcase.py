#!/usr/bin/env python3
"""Generate showcase.png and showcase.pdf demonstrating all LA∂S figure assets."""

from __future__ import annotations

from pathlib import Path

import matplotlib.gridspec as gridspec
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.offsetbox import AnchoredOffsetbox, OffsetImage
from matplotlib.patches import FancyBboxPatch

from lads_stamp import add_lads_stamp, add_lads_text

OUT_DIR = Path(__file__).resolve().parent
PNG_DIR = OUT_DIR / "png"


def _draw_gallery_tile(ax, title: str, variant: str, dark: bool = False, target_h_pt: float = 20.0):
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    bg = "#0c1e3e" if dark else "#f7f9fc"
    edge = "#274475" if dark else "#d4deec"
    txt_col = "#c7d8f2" if dark else "#30476b"

    patch = FancyBboxPatch(
        (0.02, 0.04),
        0.96,
        0.92,
        boxstyle="round,pad=0.0,rounding_size=0.08",
        facecolor=bg,
        edgecolor=edge,
        linewidth=1.0,
    )
    ax.add_patch(patch)
    ax.text(0.06, 0.85, title, fontsize=8.0, fontweight="bold", color=txt_col, va="top")

    img = mpimg.imread(PNG_DIR / f"lads_{variant}.png")
    # Fit inside tile nicely while keeping consistent proportion
    max_w_pt = 120.0
    zoom = min(target_h_pt / img.shape[0], max_w_pt / img.shape[1])
    oi = OffsetImage(img, zoom=zoom)
    ab = AnchoredOffsetbox(
        loc="center",
        child=oi,
        bbox_to_anchor=(0.5, 0.40),
        bbox_transform=ax.transAxes,
        frameon=False,
    )
    ax.add_artist(ab)


def main():
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
            "axes.linewidth": 0.9,
        }
    )

    fig = plt.figure(figsize=(13.5, 13.8), facecolor="white")
    outer = gridspec.GridSpec(
        3, 1, height_ratios=[1.45, 0.42, 2.05], hspace=0.22, left=0.065, right=0.97, top=0.94, bottom=0.05
    )

    fig.suptitle(
        "LA∂S Paper Figure Branding Kit — Derived Assets & Real-Figure Stress Tests",
        fontsize=14,
        fontweight="bold",
        color="#09275d",
        y=0.975,
    )

    # 1. Contact sheet of all 14 variants (3 rows x 5 cols, last slot notes)
    gal_gs = gridspec.GridSpecFromSubplotSpec(3, 5, subplot_spec=outer[0], wspace=0.08, hspace=0.14)
    tiles = [
        ("lockup_color (Recommended)", "lockup_color", False, 24.0),
        ("lockup_mono", "lockup_mono", False, 24.0),
        ("lockup_dark", "lockup_dark", True, 24.0),
        ("badge_pill", "badge_pill", True, 25.0),
        ("hep_simulation", "hep_simulation", False, 21.0),
        ("hep_preliminary", "hep_preliminary", False, 21.0),
        ("icon_color", "icon_color", False, 26.0),
        ("icon_mono", "icon_mono", False, 26.0),
        ("icon_dark", "icon_dark", True, 26.0),
        ("wordmark_color", "wordmark_color", False, 22.0),
        ("wordmark_bare", "wordmark_bare", False, 21.0),
        ("wordmark_mono", "wordmark_mono", False, 21.0),
        ("wordmark_black", "wordmark_black", False, 21.0),
        ("wordmark_dark", "wordmark_dark", True, 22.0),
    ]
    for idx, (label, var, dark, h_pt) in enumerate(tiles):
        r, c = divmod(idx, 5)
        ax = fig.add_subplot(gal_gs[r, c])
        _draw_gallery_tile(ax, label, var, dark=dark, target_h_pt=h_pt)

    # 15th slot: quick legend
    ax_note = fig.add_subplot(gal_gs[2, 4])
    ax_note.axis("off")
    ax_note.text(
        0.05,
        0.52,
        "Formats exported for\nevery variant:\n• svg/ (editable vector)\n• pdf/ (LaTeX / Illustrator)\n• png/ (4× transparent RGBA)\n• lads_stamp.py (Matplotlib)\n• lads_badge.tex (LaTeX)",
        fontsize=8.2,
        color="#2e4466",
        va="center",
        linespacing=1.4,
    )

    # 2. Tiny-scale legibility strip (18 pt, 12 pt, 9 pt)
    ax_scale = fig.add_subplot(outer[1])
    ax_scale.set_xlim(0, 1)
    ax_scale.set_ylim(0, 1)
    ax_scale.axis("off")
    ax_scale.add_patch(
        FancyBboxPatch(
            (0.0, 0.04),
            1.0,
            0.90,
            boxstyle="round,pad=0.0,rounding_size=0.04",
            facecolor="#f9fbfe",
            edgecolor="#d4deec",
            linewidth=1.0,
        )
    )
    ax_scale.text(
        0.015,
        0.82,
        "Tiny-Scale Legibility Check (rendered at exact paper stamp heights: 18 pt, 12 pt, 9 pt)",
        fontsize=9.2,
        fontweight="bold",
        color="#09275d",
        va="top",
    )

    scale_items = [
        ("lockup_color", 18, 0.09),
        ("lockup_color", 12, 0.25),
        ("lockup_color", 9, 0.37),
        ("icon_color", 18, 0.49),
        ("icon_color", 12, 0.56),
        ("icon_color", 9, 0.62),
        ("wordmark_color", 18, 0.72),
        ("wordmark_color", 12, 0.84),
        ("wordmark_color", 9, 0.93),
    ]
    for var, pt, xpos in scale_items:
        img = mpimg.imread(PNG_DIR / f"lads_{var}.png")
        zoom = pt / img.shape[0]
        oi = OffsetImage(img, zoom=zoom)
        ab = AnchoredOffsetbox(
            loc="center",
            child=oi,
            bbox_to_anchor=(xpos, 0.42),
            bbox_transform=ax_scale.transAxes,
            frameon=False,
        )
        ax_scale.add_artist(ab)
        ax_scale.text(
            xpos, 0.12, f"{pt} pt", fontsize=7.5, color="#4c6080", ha="center", va="bottom"
        )

    # 3. Four realistic mock physics paper figures
    fig_gs = gridspec.GridSpecFromSubplotSpec(2, 2, subplot_spec=outer[2], wspace=0.22, hspace=0.30)
    rng = np.random.default_rng(42)

    # Mock Figure 1: 1D Energy Spectrum Histogram + lockup_color + status="Simulation"
    ax1 = fig.add_subplot(fig_gs[0, 0])
    bins = np.linspace(0, 5.0, 41)
    centers = 0.5 * (bins[:-1] + bins[1:])
    sig = 920 * np.exp(-0.5 * ((centers - 2.15) / 0.48) ** 2)
    bkg = 340 * np.exp(-centers / 1.8)
    data = rng.poisson(sig + bkg)
    ax1.bar(centers, sig + bkg, width=bins[1] - bins[0], color="#c9dff7", edgecolor="#2b6cb0", linewidth=0.9, label="MC Total")
    ax1.bar(centers, bkg, width=bins[1] - bins[0], color="#e6ecf5", edgecolor="#6e86a8", linewidth=0.7, label="Background")
    ax1.errorbar(centers, data, yerr=np.sqrt(np.maximum(data, 1)), fmt="o", ms=3.2, color="#09275d", lw=1.0, label="Pseudo-data")
    ax1.set_xlim(0, 5.0)
    ax1.set_ylim(0, 1550)
    ax1.set_xlabel(r"Reconstructed Neutrino Energy $E_\nu^{\mathrm{reco}}$ [GeV]", fontsize=9.5)
    ax1.set_ylabel("Events / 0.125 GeV", fontsize=9.5)
    ax1.legend(loc="upper right", frameon=False, fontsize=8.5)
    ax1.grid(alpha=0.25, linestyle="--")
    add_lads_stamp(ax1, variant="lockup_color", status="Simulation", loc="upper left", height_px=24)

    # Mock Figure 2: 2D LArTPC Event Display Heatmap + lockup_dark (and badge_pill option demo)
    ax2 = fig.add_subplot(fig_gs[0, 1])
    gx, gy = np.meshgrid(np.linspace(0, 120, 140), np.linspace(0, 80, 100))
    # Curved track + shower blob on viridis
    track_y = 14 + 0.55 * gx + 5.0 * np.sin(gx / 38.0)
    img2d = 28 * np.exp(-0.5 * ((gy - track_y) / 2.2) ** 2)
    img2d += 55 * np.exp(-(((gx - 95) / 9.0) ** 2 + ((gy - 66) / 6.5) ** 2))
    img2d += rng.gamma(1.4, 1.2, size=img2d.shape)
    im2 = ax2.imshow(img2d, origin="lower", aspect="auto", extent=[0, 120, 0, 80], cmap="viridis")
    cbar = fig.colorbar(im2, ax=ax2, pad=0.02)
    cbar.set_label("Charge [ADC]", fontsize=8.8)
    ax2.set_xlabel("Wire Channel", fontsize=9.5)
    ax2.set_ylabel("Drift Time [ticks]", fontsize=9.5)
    add_lads_stamp(ax2, variant="lockup_dark", status="Data", loc="upper left", height_px=24)

    # Mock Figure 3: Multi-curve efficiency plot + pure-vector add_lads_text
    ax3 = fig.add_subplot(fig_gs[1, 0])
    mom = np.linspace(0.15, 2.5, 120)
    eff_mu = 0.96 / (1.0 + np.exp(-(mom - 0.35) / 0.11))
    eff_pi = 0.89 / (1.0 + np.exp(-(mom - 0.48) / 0.14))
    eff_p = 0.93 / (1.0 + np.exp(-(mom - 0.58) / 0.12))
    ax3.plot(mom, eff_mu, color="#09275d", lw=2.0, label=r"$\mu^\pm$ selection")
    ax3.plot(mom, eff_pi, color="#2e8b8b", lw=2.0, linestyle="--", label=r"$\pi^\pm$ selection")
    ax3.plot(mom, eff_p, color="#9ab82c", lw=2.0, linestyle="-.", label=r"$p$ selection")
    ax3.fill_between(mom, np.clip(eff_mu - 0.025, 0, 1), np.clip(eff_mu + 0.025, 0, 1), color="#09275d", alpha=0.12)
    ax3.set_xlim(0.15, 2.5)
    ax3.set_ylim(0.0, 1.18)
    ax3.set_xlabel("True Momentum $p$ [GeV/$c$]", fontsize=9.5)
    ax3.set_ylabel("Reconstruction Efficiency", fontsize=9.5)
    ax3.legend(loc="lower right", frameon=False, fontsize=8.5)
    ax3.grid(alpha=0.25, linestyle="--")
    add_lads_text(ax3, status="Preliminary (Pure Vector)", loc="upper left", fontsize=11, underline=True)

    # Mock Figure 4: Print-safe grayscale/mono curve + lockup_mono
    ax4 = fig.add_subplot(fig_gs[1, 1])
    x4 = np.linspace(0.2, 4.0, 80)
    y4 = 1.0 - 0.82 * np.exp(-x4 / 1.1) + 0.05 * np.sin(3 * x4) * np.exp(-x4 / 2.0)
    y4_err = 0.03 + 0.02 * np.exp(-x4)
    ax4.plot(x4, y4, color="#09275d", lw=2.0, label="Nominal model")
    ax4.fill_between(x4, y4 - y4_err, y4 + y4_err, color="#09275d", alpha=0.16, label=r"$1\sigma$ syst.")
    ax4.axhline(1.0, color="#55688a", lw=1.0, linestyle=":")
    ax4.set_xlim(0.2, 4.0)
    ax4.set_ylim(0.2, 1.25)
    ax4.set_xlabel("Drift Distance $z$ [m]", fontsize=9.5)
    ax4.set_ylabel("Relative Light Yield", fontsize=9.5)
    ax4.legend(loc="lower right", frameon=False, fontsize=8.5)
    ax4.grid(alpha=0.25, linestyle="--")
    add_lads_stamp(ax4, variant="lockup_mono", status="Mono Print", loc="upper left", height_px=24)

    fig.savefig(OUT_DIR / "showcase.png", dpi=240)
    fig.savefig(OUT_DIR / "showcase.pdf")
    plt.close(fig)
    print("Wrote showcase.png and showcase.pdf")


if __name__ == "__main__":
    main()
