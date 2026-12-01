"""Matplotlib helpers for stamping LA∂S branding onto figures.

``wordmark_color`` is the package-wide default variant.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

import matplotlib.image as mpimg
import numpy as np
from matplotlib.axes import Axes
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.offsetbox import (
    AnchoredOffsetbox,
    DrawingArea,
    HPacker,
    OffsetImage,
    TextArea,
    VPacker,
)

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
PNG_DIR = ASSETS_DIR / "png"
PDF_DIR = ASSETS_DIR / "pdf"
SVG_DIR = ASSETS_DIR / "svg"

DEFAULT_VARIANT = "wordmark_color"

NAVY = "#09275d"
TEAL_PARTIAL_LIGHT = "#367ca8"
TEAL_PARTIAL_DARK = "#58d6a8"
STATUS_LIGHT = "#385075"
STATUS_DARK = "#cfdcf0"

_LIGHT_GRAD = LinearSegmentedColormap.from_list(
    "lads_bar_light",
    ["#5c65bb", "#4f67c1", "#4d76bd", "#4f9c8e", "#a2c23a", "#dcd61d"],
)
_DARK_GRAD = LinearSegmentedColormap.from_list(
    "lads_bar_dark",
    ["#7c87ff", "#4fa8e8", "#54cf9e", "#b5dc48", "#f2ea3d"],
)

AVAILABLE_VARIANTS = sorted(
    p.stem.removeprefix("lads_") for p in PNG_DIR.glob("lads_*.png")
)


def asset_path(
    variant: str = DEFAULT_VARIANT,
    fmt: Literal["png", "pdf", "svg"] = "png",
) -> Path:
    """Return the bundled asset path for a given variant and format."""
    stem = variant if variant.startswith("lads_") else f"lads_{variant}"
    fmt_dir = {"png": PNG_DIR, "pdf": PDF_DIR, "svg": SVG_DIR}[fmt]
    path = fmt_dir / f"{stem}.{fmt}"
    if not path.exists():
        raise FileNotFoundError(
            f"Unknown LA∂S stamp variant {variant!r} for format {fmt!r}. "
            f"Available: {AVAILABLE_VARIANTS}"
        )
    return path


def add_lads_stamp(
    ax: Axes,
    variant: str = DEFAULT_VARIANT,
    status: Optional[str] = None,
    loc: str = "upper left",
    height_px: float = 24.0,
    pad: float = 0.4,
    alpha: float = 1.0,
    frameon: bool = False,
    zorder: int = 20,
) -> AnchoredOffsetbox:
    """Stamp an LA∂S mark onto a Matplotlib Axes (defaults to ``wordmark_color``).

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Target axes.
    variant : str, default "wordmark_color"
        Asset variant (see ``AVAILABLE_VARIANTS``).
    status : str or None, default None
        Optional italic HEP status label appended to the right (e.g.
        ``"Simulation"``, ``"Preliminary"``, ``"Internal"``).
    loc : str, default "upper left"
        Standard Matplotlib ``AnchoredOffsetbox`` location string.
    height_px : float, default 24.0
        Visual stamp height in ~display pixels (converted to points so size
        stays consistent across PDF and high-DPI PNG exports).
    pad : float, default 0.4
        Padding passed to ``AnchoredOffsetbox``.
    alpha : float, default 1.0
        Opacity of the stamp.
    frameon : bool, default False
        Whether to draw a translucent rounded backing box behind the stamp.
    zorder : int, default 20
        Artist z-order.
    """
    png_path = asset_path(variant, fmt="png")
    img = mpimg.imread(png_path)
    target_pt = height_px * 0.72
    zoom = target_pt / float(img.shape[0])
    img_box = OffsetImage(img, zoom=zoom, alpha=alpha)

    if status:
        is_dark = "dark" in variant
        status_color = STATUS_DARK if is_dark else STATUS_LIGHT
        font_pt = max(7.0, target_pt * 0.68)
        txt_box = TextArea(
            status,
            textprops={
                "color": status_color,
                "fontsize": font_pt,
                "fontstyle": "italic",
                "fontweight": "medium",
                "fontfamily": "sans-serif",
                "alpha": alpha,
            },
        )
        child = HPacker(children=[img_box, txt_box], align="center", pad=0, sep=5)
    else:
        child = img_box

    ab = AnchoredOffsetbox(
        loc=loc,
        child=child,
        pad=pad,
        borderpad=0.45,
        frameon=frameon,
    )
    if frameon:
        ab.patch.set_alpha(0.86)
        ab.patch.set_edgecolor("#cfd8e6")
        ab.patch.set_boxstyle("round,pad=0.25,rounding_size=0.18")
    ab.set_zorder(zorder)
    ax.add_artist(ab)
    return ab


def add_lads_text(
    ax: Axes,
    status: Optional[str] = None,
    loc: str = "upper left",
    fontsize: float = 11.0,
    dark: bool = False,
    underline: bool = True,
    pad: float = 0.4,
    zorder: int = 20,
) -> AnchoredOffsetbox:
    """Place a 100% pure-vector native Matplotlib ``LA∂S`` text stamp."""
    main_color = "#ffffff" if dark else NAVY
    partial_color = TEAL_PARTIAL_DARK if dark else TEAL_PARTIAL_LIGHT
    status_color = STATUS_DARK if dark else STATUS_LIGHT

    la = TextArea(
        "LA",
        textprops={
            "color": main_color,
            "fontsize": fontsize,
            "fontweight": "bold",
            "fontfamily": "sans-serif",
        },
    )
    partial = TextArea(
        "∂",
        textprops={
            "color": partial_color,
            "fontsize": fontsize * 1.12,
            "fontweight": "semibold",
            "fontfamily": "sans-serif",
        },
    )
    s_txt = TextArea(
        "S",
        textprops={
            "color": main_color,
            "fontsize": fontsize,
            "fontweight": "bold",
            "fontfamily": "sans-serif",
        },
    )

    row_items = [la, partial, s_txt]
    if underline:
        rule_w = fontsize * 3.05
        da = DrawingArea(rule_w, 2.2, 0, 0)
        n_seg = 24
        xs = np.linspace(0.0, rule_w, n_seg + 1)
        pts = np.column_stack([xs, np.full_like(xs, 1.1)]).reshape(-1, 1, 2)
        segs = np.concatenate([pts[:-1], pts[1:]], axis=1)
        cmap = _DARK_GRAD if dark else _LIGHT_GRAD
        cols = cmap(np.linspace(0.0, 1.0, n_seg))
        lc = LineCollection(segs, colors=cols, linewidths=1.35, capstyle="round")
        da.add_artist(lc)
        wm_col = VPacker(
            children=[
                HPacker(children=row_items, align="baseline", pad=0, sep=0.4),
                da,
            ],
            align="left",
            pad=0,
            sep=1.2,
        )
    else:
        wm_col = HPacker(children=row_items, align="baseline", pad=0, sep=0.4)

    if status:
        st_txt = TextArea(
            status,
            textprops={
                "color": status_color,
                "fontsize": fontsize * 0.90,
                "fontstyle": "italic",
                "fontweight": "medium",
                "fontfamily": "sans-serif",
            },
        )
        child = HPacker(children=[wm_col, st_txt], align="top", pad=0, sep=4.5)
    else:
        child = wm_col

    ab = AnchoredOffsetbox(
        loc=loc,
        child=child,
        pad=pad,
        borderpad=0.45,
        frameon=False,
    )
    ab.set_zorder(zorder)
    ax.add_artist(ab)
    return ab
