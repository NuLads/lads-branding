#!/usr/bin/env python3
"""Build the LA∂S paper-figure branding kit from ~/Downloads/lads_logo.png.

Extracts sub-pixel vector contours of the LA∂S wordmark glyphs, constructs a
clean miniature 3D LArTPC icon in matching perspective and palette, assembles
14 publication-ready SVG variants, and exports vector PDFs + 4x PNGs via
rsvg-convert.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

import contourpy
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

SOURCE_LOGO = Path(os.environ.get("LADS_SOURCE_LOGO", Path.home() / "Downloads" / "lads_logo.png"))
OUT_DIR = Path(__file__).resolve().parent
SVG_DIR = OUT_DIR / "svg"
PDF_DIR = OUT_DIR / "pdf"
PNG_DIR = OUT_DIR / "png"

NAVY = "#09275d"
FONT_STACK = "'Helvetica Neue', 'Arial', 'DejaVu Sans', sans-serif"

# Glyph bounding crops in lads_logo.png (740x700 RGBA)
GLYPH_SPECS = [
    # (name, x0, x1, y0, y1, smooth_curves)
    ("L", 14, 156, 490, 654, False),
    ("A", 194, 370, 490, 654, False),
    ("partial", 400, 546, 470, 661, True),
    ("S", 585, 738, 486, 659, True),
]


def _rdp(pts: np.ndarray, eps: float) -> np.ndarray:
    """Ramer-Douglas-Peucker simplification for an open polyline."""
    if len(pts) <= 2:
        return pts
    start, end = pts[0], pts[-1]
    vec = end - start
    norm = np.hypot(vec[0], vec[1])
    if norm < 1e-9:
        dists = np.hypot(pts[:, 0] - start[0], pts[:, 1] - start[1])
    else:
        cross = np.abs(vec[0] * (pts[:, 1] - start[1]) - vec[1] * (pts[:, 0] - start[0]))
        dists = cross / norm
    idx = int(np.argmax(dists))
    if dists[idx] > eps:
        left = _rdp(pts[: idx + 1], eps)
        right = _rdp(pts[idx:], eps)
        return np.vstack([left[:-1], right])
    return np.vstack([start, end])


def simplify_closed_contour(pts: np.ndarray, eps: float) -> np.ndarray:
    """Simplify a closed 2D contour (first==last or open loop) via two-pass RDP."""
    if np.allclose(pts[0], pts[-1]):
        pts = pts[:-1]
    if len(pts) < 4:
        return pts
    # Split at the two points farthest apart to avoid seam artifacts
    d0 = np.sum((pts - pts[0]) ** 2, axis=1)
    i_far = int(np.argmax(d0))
    half1 = _rdp(pts[: i_far + 1], eps)
    half2 = _rdp(np.vstack([pts[i_far:], pts[:1]]), eps)
    combined = np.vstack([half1[:-1], half2[:-1]])
    return combined


def contour_to_svg_subpath(pts: np.ndarray, smooth: bool) -> str:
    """Convert a closed polygon into an SVG subpath (crisp lines or Catmull-Rom Beziers)."""
    n = len(pts)
    if n < 3:
        return ""
    if not smooth:
        coords = [f"M {pts[0, 0]:.2f} {pts[0, 1]:.2f}"]
        for p in pts[1:]:
            coords.append(f"L {p[0]:.2f} {p[1]:.2f}")
        coords.append("Z")
        return " ".join(coords)

    # Smooth closed Catmull-Rom -> cubic Bezier with corner preservation
    cmds = [f"M {pts[0, 0]:.2f} {pts[0, 1]:.2f}"]
    cos_corner_thresh = np.cos(np.deg2rad(42.0))

    # Precompute corner flags where turning angle > 42 deg
    is_corner = np.zeros(n, dtype=bool)
    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]
        v1 = p_curr - p_prev
        v2 = p_next - p_curr
        l1 = np.hypot(v1[0], v1[1])
        l2 = np.hypot(v2[0], v2[1])
        if l1 > 1e-6 and l2 > 1e-6:
            cos_a = np.clip(np.dot(v1, v2) / (l1 * l2), -1.0, 1.0)
            if cos_a < cos_corner_thresh:
                is_corner[i] = True

    tension = 1.0 / 6.0
    for i in range(n):
        p0 = pts[(i - 1) % n]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n]
        if is_corner[i] and is_corner[(i + 1) % n]:
            cmds.append(f"L {p2[0]:.2f} {p2[1]:.2f}")
            continue
        t1 = np.zeros(2) if is_corner[i] else (p2 - p0) * tension
        t2 = np.zeros(2) if is_corner[(i + 1) % n] else (p3 - p1) * tension
        c1 = p1 + t1
        c2 = p2 - t2
        cmds.append(
            f"C {c1[0]:.2f} {c1[1]:.2f}, {c2[0]:.2f} {c2[1]:.2f}, {p2[0]:.2f} {p2[1]:.2f}"
        )
    cmds.append("Z")
    return " ".join(cmds)


def extract_glyphs() -> dict[str, dict]:
    """Extract normalized SVG path data for L, A, partial, S from lads_logo.png."""
    im = Image.open(SOURCE_LOGO).convert("RGBA")
    arr = np.array(im)
    alpha = arr[:, :, 3].astype(np.float32)

    raw_glyphs = {}
    for name, x0, x1, y0, y1, smooth in GLYPH_SPECS:
        crop = alpha[y0:y1, x0:x1]
        padded = np.pad(crop, 8, mode="constant", constant_values=0.0)
        smoothed = gaussian_filter(padded, sigma=0.75 if smooth else 0.45)
        gen = contourpy.contour_generator(z=smoothed, line_type=contourpy.LineType.Separate)
        lines = gen.lines(128.0)

        loops: List[np.ndarray] = []
        for line in lines:
            # Convert from padded (col, row) back to source image pixel coords
            pts = np.column_stack([line[:, 0] - 8.0 + x0, line[:, 1] - 8.0 + y0])
            eps = 0.50 if smooth else 0.75
            simp = simplify_closed_contour(pts, eps=eps)
            if len(simp) >= 3:
                loops.append(simp)

        all_pts = np.vstack(loops)
        min_x, min_y = all_pts.min(axis=0)
        max_x, max_y = all_pts.max(axis=0)
        raw_glyphs[name] = {
            "loops": loops,
            "smooth": smooth,
            "min_x": float(min_x),
            "max_x": float(max_x),
            "min_y": float(min_y),
            "max_y": float(max_y),
        }

    # Normalize against L/A cap height = 100 units, baseline at y = 112 (leaving headroom for partial)
    cap_top = raw_glyphs["L"]["min_y"]
    cap_bot = raw_glyphs["L"]["max_y"]
    scale = 100.0 / (cap_bot - cap_top)
    baseline_y = 112.0  # y where cap_bot maps

    # Arrange with balanced optical tracking (~22-25 units between glyphs)
    gaps = {"L": 0.0, "A": 22.0, "partial": 23.0, "S": 23.0}
    cursor_x = 0.0
    placed = {}

    for name in ["L", "A", "partial", "S"]:
        g = raw_glyphs[name]
        cursor_x += gaps[name]
        dx = -g["min_x"]
        norm_loops = []
        for loop in g["loops"]:
            nx = (loop[:, 0] + dx) * scale + cursor_x
            ny = baseline_y - (cap_bot - loop[:, 1]) * scale
            norm_loops.append(np.column_stack([nx, ny]))
        all_norm = np.vstack(norm_loops)
        w = float(all_norm[:, 0].max() - all_norm[:, 0].min())
        subpaths = [contour_to_svg_subpath(lp, smooth=g["smooth"]) for lp in norm_loops]
        placed[name] = {
            "d": " ".join(subpaths),
            "x_min": float(all_norm[:, 0].min()),
            "x_max": float(all_norm[:, 0].max()),
            "y_min": float(all_norm[:, 1].min()),
            "y_max": float(all_norm[:, 1].max()),
            "width": w,
        }
        cursor_x += w

    return placed


def render_wordmark_group(
    glyphs: dict[str, dict],
    mode: str = "color",
    show_bar: bool = True,
    uid: str = "wm",
) -> Tuple[str, str, float, float]:
    """Return (defs_svg, group_svg, width, height) for LA∂S wordmark."""
    total_w = max(g["x_max"] for g in glyphs.values())
    y_min = min(g["y_min"] for g in glyphs.values())
    y_max = max(g["y_max"] for g in glyphs.values())

    if mode == "color":
        letter_fill = NAVY
        partial_fill = f"url(#{uid}_partial_grad)"
        bar_fill = f"url(#{uid}_bar_grad)"
        defs = f"""
  <linearGradient id="{uid}_partial_grad" x1="0%" y1="15%" x2="100%" y2="75%">
    <stop offset="0%" stop-color="#353fae"/>
    <stop offset="45%" stop-color="#3365ba"/>
    <stop offset="72%" stop-color="#39919d"/>
    <stop offset="100%" stop-color="#5db172"/>
  </linearGradient>
  <linearGradient id="{uid}_bar_grad" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="#5c65bb"/>
    <stop offset="22%" stop-color="#4f67c1"/>
    <stop offset="44%" stop-color="#4d76bd"/>
    <stop offset="64%" stop-color="#4f9c8e"/>
    <stop offset="82%" stop-color="#a2c23a"/>
    <stop offset="100%" stop-color="#dcd61d"/>
  </linearGradient>"""
    elif mode == "dark":
        letter_fill = "#ffffff"
        partial_fill = f"url(#{uid}_partial_grad_dark)"
        bar_fill = f"url(#{uid}_bar_grad_dark)"
        defs = f"""
  <linearGradient id="{uid}_partial_grad_dark" x1="0%" y1="15%" x2="100%" y2="75%">
    <stop offset="0%" stop-color="#6fa8ff"/>
    <stop offset="45%" stop-color="#49c9d6"/>
    <stop offset="78%" stop-color="#5ce09e"/>
    <stop offset="100%" stop-color="#b8eb52"/>
  </linearGradient>
  <linearGradient id="{uid}_bar_grad_dark" x1="0%" y1="0%" x2="100%" y2="0%">
    <stop offset="0%" stop-color="#7c87ff"/>
    <stop offset="42%" stop-color="#4fa8e8"/>
    <stop offset="68%" stop-color="#54cf9e"/>
    <stop offset="86%" stop-color="#b5dc48"/>
    <stop offset="100%" stop-color="#f2ea3d"/>
  </linearGradient>"""
    elif mode == "mono":
        letter_fill = NAVY
        partial_fill = NAVY
        bar_fill = NAVY
        defs = ""
    elif mode == "black":
        letter_fill = "#000000"
        partial_fill = "#000000"
        bar_fill = "#000000"
        defs = ""
    else:
        raise ValueError(mode)

    paths = [
        f'<path d="{glyphs["L"]["d"]}" fill="{letter_fill}" fill-rule="evenodd"/>',
        f'<path d="{glyphs["A"]["d"]}" fill="{letter_fill}" fill-rule="evenodd"/>',
        f'<path d="{glyphs["partial"]["d"]}" fill="{partial_fill}" fill-rule="evenodd"/>',
        f'<path d="{glyphs["S"]["d"]}" fill="{letter_fill}" fill-rule="evenodd"/>',
    ]
    if show_bar:
        bar_y = 128.0
        paths.append(
            f'<rect x="0" y="{bar_y:.1f}" width="{total_w:.2f}" height="4.8" rx="2.4" fill="{bar_fill}"/>'
        )
        total_h = bar_y + 4.8 - y_min
    else:
        total_h = y_max - y_min

    # Shift y so top is at 0
    group = f'<g transform="translate(0, {-y_min:.2f})">\n    ' + "\n    ".join(paths) + "\n  </g>"
    return defs, group, total_w, total_h


def build_tpc_icon_group(mode: str = "color", uid: str = "tpc") -> Tuple[str, str]:
    """Return (defs_svg, group_svg) for the simplified miniature 3D LArTPC icon (112x90)."""
    # Palette per mode
    if mode == "color":
        outer_stroke = NAVY
        inner_stroke = "#7ca6d1"
        front_fill = f"url(#{uid}_box_fill)"
        side_fill = "#dceafa"
        side_fill_op = "0.55"
        front_op = "1"
        track_stroke = f"url(#{uid}_track_grad)"
        star_fill = "#ffffff"
        star_stroke = NAVY
        dot_fill = "#1e5db3"
        end_fill = "#57b36a"
        end_stroke = "#2a7c45"
        # 3x4 readout grid colors (col 0..2, row 0..3) - yellow/green Gaussian hit around col 1, row 1..2
        tile_colors = [
            ["#1a4f9c", "#2161ab", "#246cb0", "#1a4f9c"],
            ["#246cb0", "#55b17e", "#dfe022", "#3a8da8"],
            ["#1e59a4", "#3b92a4", "#98ca3c", "#266db0"],
        ]
        tile_op = "0.94"
        defs = f"""
  <linearGradient id="{uid}_box_fill" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="#eef6ff" stop-opacity="0.72"/>
    <stop offset="100%" stop-color="#cfe3f8" stop-opacity="0.48"/>
  </linearGradient>
  <linearGradient id="{uid}_track_grad" x1="20%" y1="85%" x2="85%" y2="20%">
    <stop offset="0%" stop-color="#18328c"/>
    <stop offset="48%" stop-color="#2268b6"/>
    <stop offset="80%" stop-color="#359b94"/>
    <stop offset="100%" stop-color="#57b36a"/>
  </linearGradient>"""
    elif mode == "dark":
        outer_stroke = "#ffffff"
        inner_stroke = "#7cb5ec"
        front_fill = "#17376b"
        side_fill = "#1e488a"
        side_fill_op = "0.45"
        front_op = "0.35"
        track_stroke = f"url(#{uid}_track_grad_dark)"
        star_fill = "#102852"
        star_stroke = "#ffffff"
        dot_fill = "#79c0ff"
        end_fill = "#72e37d"
        end_stroke = "#d9ffdc"
        tile_colors = [
            ["#205eb3", "#2b79c9", "#2f85cf", "#205eb3"],
            ["#2f85cf", "#5ec788", "#efe936", "#42a4bd"],
            ["#2568bc", "#45a9bc", "#aae044", "#2e80cb"],
        ]
        tile_op = "0.96"
        defs = f"""
  <linearGradient id="{uid}_track_grad_dark" x1="20%" y1="85%" x2="85%" y2="20%">
    <stop offset="0%" stop-color="#76a9ff"/>
    <stop offset="48%" stop-color="#48c4de"/>
    <stop offset="80%" stop-color="#58df97"/>
    <stop offset="100%" stop-color="#b5ed4c"/>
  </linearGradient>"""
    elif mode == "mono":
        outer_stroke = NAVY
        inner_stroke = NAVY
        front_fill = NAVY
        side_fill = NAVY
        side_fill_op = "0.08"
        front_op = "0.04"
        track_stroke = NAVY
        star_fill = "#ffffff"
        star_stroke = NAVY
        dot_fill = NAVY
        end_fill = NAVY
        end_stroke = NAVY
        tile_colors = [
            ["0.55", "0.70", "0.70", "0.55"],
            ["0.70", "0.38", "0.18", "0.55"],
            ["0.58", "0.50", "0.28", "0.68"],
        ]
        tile_op = None  # handled per tile as NAVY + opacity
        defs = ""
    else:
        raise ValueError(mode)

    # Perspective coordinates inside 112x90 box
    # Front-left pillar (26, 4) -> (26, 86)
    # Outer left edge   (4, 15) -> (4, 76.5)
    # Outer right edge  (108, 12) -> (108, 80)
    # Inner back-left   (22, 19) -> (22, 72)
    # Inner back-right  (88.5, 17.5) -> (88.5, 73.5)

    # Perspective bilinear interpolation on right readout face
    # Left border of readout plane at x=91.5, y=17.5..73.5
    # Right border of readout plane at x=104.5, y=14.0..77.2
    def readout_pt(u: float, v: float) -> Tuple[float, float]:
        x = 91.5 + u * (104.5 - 91.5)
        y_top = 17.6 + u * (14.2 - 17.6)
        y_bot = 73.4 + u * (77.0 - 73.4)
        y = y_top + v * (y_bot - y_top)
        return x, y

    tiles_svg = []
    n_cols, n_rows = 3, 4
    gap_u, gap_v = 0.06, 0.045
    for c in range(n_cols):
        u0 = c / n_cols + gap_u
        u1 = (c + 1) / n_cols - gap_u
        for r in range(n_rows):
            v0 = r / n_rows + gap_v
            v1 = (r + 1) / n_rows - gap_v
            p00 = readout_pt(u0, v0)
            p10 = readout_pt(u1, v0)
            p11 = readout_pt(u1, v1)
            p01 = readout_pt(u0, v1)
            pts_str = (
                f"{p00[0]:.1f},{p00[1]:.1f} {p10[0]:.1f},{p10[1]:.1f} "
                f"{p11[0]:.1f},{p11[1]:.1f} {p01[0]:.1f},{p01[1]:.1f}"
            )
            if mode == "mono":
                tiles_svg.append(
                    f'<polygon points="{pts_str}" fill="{NAVY}" fill-opacity="{tile_colors[c][r]}"/>'
                )
            else:
                tiles_svg.append(
                    f'<polygon points="{pts_str}" fill="{tile_colors[c][r]}" fill-opacity="{tile_op}"/>'
                )

    inner_op = ' stroke-opacity="0.35"' if mode == "mono" else ""

    # Starburst vertex at (33, 68.5), track curve to (82, 21)
    star_pts = []
    cx, cy = 33.0, 68.5
    for k in range(14):
        ang = -0.3 + k * np.pi / 7.0
        rad = 5.4 if k % 2 == 0 else 2.3
        star_pts.append(f"{cx + rad * np.cos(ang):.1f},{cy + rad * np.sin(ang):.1f}")
    star_poly = " ".join(star_pts)

    group = f"""<g>
    <!-- Translucent detector volume -->
    <polygon points="4,15 26,4 108,12 108,80 26,86 4,76.5" fill="{front_fill}" fill-opacity="{front_op}"/>
    <polygon points="4,15 26,4 26,86 4,76.5" fill="{side_fill}" fill-opacity="{side_fill_op}"/>

    <!-- Back inner wireframe -->
    <g stroke="{inner_stroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" fill="none"{inner_op}>
      <line x1="22" y1="19" x2="22" y2="72"/>
      <line x1="4" y1="15" x2="22" y2="19"/>
      <line x1="4" y1="76.5" x2="22" y2="72"/>
      <line x1="22" y1="19" x2="88.5" y2="17.5"/>
      <line x1="22" y1="72" x2="88.5" y2="73.5"/>
      <line x1="88.5" y1="17.5" x2="88.5" y2="73.5"/>
      <line x1="88.5" y1="17.5" x2="108" y2="12"/>
      <line x1="88.5" y1="73.5" x2="108" y2="80"/>
    </g>

    <!-- Simplified 3x4 pixel readout plane -->
    <g>
      {"".join(tiles_svg)}
    </g>

    <!-- Charged particle track + starburst + endpoint -->
    <path d="M 33.5 68 C 47 50, 64 35, 82 21" fill="none" stroke="{track_stroke}" stroke-width="3.6" stroke-linecap="round"/>
    <circle cx="44.5" cy="53.5" r="2.2" fill="{dot_fill}"/>
    <circle cx="58" cy="40.5" r="2.2" fill="{dot_fill}"/>
    <circle cx="71" cy="29.5" r="2.1" fill="{dot_fill}"/>
    <circle cx="82.5" cy="20.8" r="3.4" fill="{end_fill}" stroke="{end_stroke}" stroke-width="1.1"/>
    <polygon points="{star_poly}" fill="{star_fill}" stroke="{star_stroke}" stroke-width="1.6" stroke-linejoin="round"/>

    <!-- Bold outer prism edges + front-left pillar -->
    <g stroke="{outer_stroke}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" fill="none">
      <polygon points="4,15 26,4 108,12 108,80 26,86 4,76.5"/>
      <line x1="26" y1="4" x2="26" y2="86"/>
    </g>
  </g>"""
    return defs, group


def write_svg(filename: str, width: float, height: float, defs: str, body: str) -> Path:
    path = SVG_DIR / filename
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.2f} {height:.2f}" '
        f'width="{width:.2f}" height="{height:.2f}">\n'
        + (f"<defs>{defs}\n</defs>\n" if defs.strip() else "")
        + body
        + "\n</svg>\n"
    )
    path.write_text(svg, encoding="utf-8")
    return path


def build_all() -> List[Path]:
    glyphs = extract_glyphs()
    created: List[Path] = []

    # 1-5: Wordmarks
    for fname, mode, show_bar in [
        ("lads_wordmark_color.svg", "color", True),
        ("lads_wordmark_bare.svg", "color", False),
        ("lads_wordmark_mono.svg", "mono", False),
        ("lads_wordmark_black.svg", "black", False),
        ("lads_wordmark_dark.svg", "dark", True),
    ]:
        defs, grp, w, h = render_wordmark_group(glyphs, mode=mode, show_bar=show_bar, uid=fname[:-4])
        pad = 6.0
        created.append(
            write_svg(
                fname,
                w + 2 * pad,
                h + 2 * pad,
                defs,
                f'  <g transform="translate({pad:.1f}, {pad:.1f})">\n  {grp}\n  </g>',
            )
        )

    # 6-8: Standalone miniature TPC icons
    for fname, mode in [
        ("lads_icon_color.svg", "color"),
        ("lads_icon_mono.svg", "mono"),
        ("lads_icon_dark.svg", "dark"),
    ]:
        defs, grp = build_tpc_icon_group(mode=mode, uid=fname[:-4])
        created.append(write_svg(fname, 112.0, 90.0, defs, f"  {grp}"))

    # Helper to build horizontal lockups: [Icon] + LA∂S (+ optional status)
    def build_lockup(
        fname: str,
        mode: str,
        status: str | None = None,
        pill: bool = False,
    ) -> Path:
        wm_defs, wm_grp, wm_w, wm_h = render_wordmark_group(
            glyphs, mode=mode, show_bar=(mode in ("color", "dark")), uid=fname[:-4] + "_w"
        )
        ic_defs, ic_grp = build_tpc_icon_group(mode=mode, uid=fname[:-4] + "_i")

        # Scale wordmark so it aligns gracefully beside the 90px-tall icon
        wm_scale = 0.68
        wm_vis_w = wm_w * wm_scale
        wm_vis_h = wm_h * wm_scale

        icon_x = 12.0 if pill else 4.0
        icon_y = 10.0 if pill else 4.0
        gap = 20.0
        wm_x = icon_x + 112.0 + gap
        # Vertically center wordmark with icon (account slightly for underline bar)
        wm_y = icon_y + (90.0 - wm_vis_h) * 0.52

        right_edge = wm_x + wm_vis_w
        status_svg = ""
        if status:
            st_x = right_edge + 24.0
            # Baseline aligned with L/A bottom: in wm coords, baseline is at 112 - y_min
            y_min_wm = min(g["y_min"] for g in glyphs.values())
            baseline_in_wm = (112.0 - y_min_wm) * wm_scale
            st_y = wm_y + baseline_in_wm
            st_color = "#cfdcf0" if mode == "dark" else "#385075"
            status_svg = (
                f'  <text x="{st_x:.2f}" y="{st_y:.2f}" '
                f'font-family="{FONT_STACK}" font-size="68" font-style="italic" '
                f'font-weight="500" fill="{st_color}">{status}</text>'
            )
            # Approximate text width cleanly for viewBox
            approx_w = len(status) * 33.5 + 8.0
            right_edge = st_x + approx_w

        pad_r = 16.0 if pill else 6.0
        pad_b = 10.0 if pill else 4.0
        total_w = right_edge + pad_r
        total_h = icon_y + 90.0 + pad_b

        pill_bg = ""
        if pill:
            pill_bg = (
                f'  <rect x="1.5" y="1.5" width="{total_w - 3.0:.2f}" height="{total_h - 3.0:.2f}" '
                f'rx="16" fill="#ffffff" fill-opacity="0.90" '
                f'stroke="{NAVY}" stroke-opacity="0.22" stroke-width="2.0"/>\n'
            )

        body = (
            pill_bg
            + f'  <g transform="translate({icon_x:.1f}, {icon_y:.1f})">\n  {ic_grp}\n  </g>\n'
            + f'  <g transform="translate({wm_x:.2f}, {wm_y:.2f}) scale({wm_scale:.4f})">\n  {wm_grp}\n  </g>\n'
            + status_svg
        )
        return write_svg(fname, total_w, total_h, ic_defs + wm_defs, body)

    # 9-14: Lockups, Pill Badge, and HEP Status Badges
    created.append(build_lockup("lads_lockup_color.svg", "color"))
    created.append(build_lockup("lads_lockup_mono.svg", "mono"))
    created.append(build_lockup("lads_lockup_dark.svg", "dark"))
    created.append(build_lockup("lads_badge_pill.svg", "color", pill=True))
    created.append(build_lockup("lads_hep_simulation.svg", "color", status="Simulation"))
    created.append(build_lockup("lads_hep_preliminary.svg", "color", status="Preliminary"))

    # Export vector PDFs and 4x PNGs via rsvg-convert
    for svg_path in created:
        stem = svg_path.stem
        pdf_path = PDF_DIR / f"{stem}.pdf"
        png_path = PNG_DIR / f"{stem}.png"
        subprocess.run(
            ["rsvg-convert", "-f", "pdf", "-o", str(pdf_path), str(svg_path)],
            check=True,
        )
        subprocess.run(
            ["rsvg-convert", "-z", "4", "-f", "png", "-o", str(png_path), str(svg_path)],
            check=True,
        )

    # Sync generated assets into the installable package directory
    pkg_assets = OUT_DIR / "lads_branding" / "assets"
    for sub in ("svg", "pdf", "png"):
        shutil.copytree(OUT_DIR / sub, pkg_assets / sub, dirs_exist_ok=True)

    return created


if __name__ == "__main__":
    paths = build_all()
    print(f"Generated {len(paths)} SVGs + PDFs + PNGs in {OUT_DIR}")
    for p in paths:
        print(" ", p.name)
