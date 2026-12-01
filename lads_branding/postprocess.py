"""Post-process existing paper figures (.pdf, .png, .jpg, .svg) with LA∂S stamps."""

from __future__ import annotations

import os
import re
import tempfile
import uuid
from pathlib import Path
from typing import Optional, Tuple

import matplotlib
import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFont

from .stamp import DEFAULT_VARIANT, asset_path

_LOC_ALIASES = {
    "upper left": "upper-left",
    "upper-left": "upper-left",
    "top left": "upper-left",
    "top-left": "upper-left",
    "ul": "upper-left",
    "upper right": "upper-right",
    "upper-right": "upper-right",
    "top right": "upper-right",
    "top-right": "upper-right",
    "ur": "upper-right",
    "lower left": "lower-left",
    "lower-left": "lower-left",
    "bottom left": "lower-left",
    "bottom-left": "lower-left",
    "ll": "lower-left",
    "lower right": "lower-right",
    "lower-right": "lower-right",
    "bottom right": "lower-right",
    "bottom-right": "lower-right",
    "lr": "lower-right",
}

_DARK_SWAP = {
    "wordmark_color": "wordmark_dark",
    "lockup_color": "lockup_dark",
    "icon_color": "icon_dark",
}


def normalize_loc(loc: str) -> str:
    key = loc.strip().lower().replace("_", " ")
    if key not in _LOC_ALIASES:
        raise ValueError(
            f"Invalid loc {loc!r}. Use upper-left, upper-right, lower-left, or lower-right."
        )
    return _LOC_ALIASES[key]


def _compute_placement(
    canvas_w: float,
    canvas_h: float,
    stamp_w: float,
    stamp_h: float,
    loc: str,
    margin_frac: float,
    extra_right: float = 0.0,
) -> Tuple[float, float]:
    """Return top-left (x, y) for a block of width (stamp_w + extra_right) x stamp_h."""
    loc = normalize_loc(loc)
    mx = canvas_w * margin_frac
    my = canvas_h * margin_frac
    total_w = stamp_w + extra_right
    x = mx if "left" in loc else max(mx, canvas_w - mx - total_w)
    y = my if "upper" in loc else max(my, canvas_h - my - stamp_h)
    return x, y


def _region_luminance(rgb_arr: np.ndarray) -> float:
    """Mean perceptual luminance in [0, 1] for an HxWx3 uint8 array."""
    if rgb_arr.size == 0:
        return 1.0
    rgb = rgb_arr[..., :3].astype(np.float32) / 255.0
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    return float(lum.mean())


def _longest_true_run(mask: np.ndarray, max_gap: int = 3) -> Tuple[int, int] | None:
    """Return (start, end) inclusive of the longest True run, bridging tiny gaps."""
    idx = np.where(mask)[0]
    if len(idx) == 0:
        return None
    splits = np.where(np.diff(idx) > max_gap + 1)[0]
    groups = np.split(idx, splits + 1)
    best = max(groups, key=lambda g: int(g[-1] - g[0]))
    return int(best[0]), int(best[-1])


def _detect_plot_box(rgb: np.ndarray) -> Tuple[int, int, int, int]:
    """Detect the inner axes/plot bounding box (x0, y0, x1, y1) inside a figure.

    Handles 4-spine boxes, heatmaps with colorbars, and open top/right 2-spine
    axes. Falls back to the full canvas (0, 0, w, h) for unframed diagrams.
    """
    h, w, _ = rgb.shape
    g = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    nonwhite = g < 240

    row_cov = nonwhite.mean(axis=1)
    rows = np.where(row_cov > 0.42)[0]
    col_cov = nonwhite.mean(axis=0)
    cols = np.where(col_cov > 0.42)[0]

    if len(rows) == 0 or len(cols) == 0:
        return 0, 0, w, h

    # Use the bottom-most strong horizontal band (bottom spine or heatmap bottom)
    # to determine main horizontal plot span (excluding detached colorbars).
    y_bot_cand = int(rows[-1])
    x_run = _longest_true_run(nonwhite[y_bot_cand], max_gap=max(2, int(0.005 * w)))
    if x_run is None or (x_run[1] - x_run[0]) < 0.35 * w:
        x0, x1 = int(cols[0]), int(cols[-1])
    else:
        x0, x1 = x_run

    # Use the left-most strong vertical band inside [x0..x1] to find vertical span
    # (works even if top/right spines are hidden).
    x_left_cand = max(0, min(w - 1, x0))
    # Search +-2 px around x0 in case spine anti-aliasing shifted 1px
    x_lo = max(0, x_left_cand - 2)
    x_hi = min(w, x_left_cand + 3)
    vert_mask = nonwhite[:, x_lo:x_hi].any(axis=1)
    y_run = _longest_true_run(vert_mask, max_gap=max(2, int(0.005 * h)))
    if y_run is None or (y_run[1] - y_run[0]) < 0.35 * h:
        y0, y1 = int(rows[0]), int(rows[-1])
    else:
        y0, y1 = y_run

    if (x1 - x0) < 0.35 * w or (y1 - y0) < 0.35 * h:
        return 0, 0, w, h
    return x0, y0, x1 + 1, y1 + 1


def _find_italic_font(size_px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Italic.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        str(Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans-Oblique.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size=size_px)
            except Exception:
                continue
    return ImageFont.load_default()


def _stamp_pdf(
    in_path: Path,
    out_path: Path,
    variant: str,
    loc: str,
    width_frac: float,
    margin_frac: float,
    backing: bool,
    backing_alpha: float,
    status: Optional[str],
    auto_contrast: bool,
    inside_axes: bool,
    preview_png: Optional[Path],
) -> None:
    doc = pymupdf.open(in_path)
    try:
        for page_idx, page in enumerate(doc):
            pr = page.rect
            pw, ph = pr.width, pr.height

            # Probe aspect ratio from nominal variant PDF
            probe_doc = pymupdf.open(asset_path(variant, fmt="pdf"))
            s_rect = probe_doc[0].rect
            aspect = s_rect.height / s_rect.width
            probe_doc.close()

            # Detect inner plot box on a quick raster pass when requested or needed for auto_contrast
            bx0, by0, bw, bh = 0.0, 0.0, pw, ph
            pix = None
            arr = None
            if inside_axes or (auto_contrast and variant in _DARK_SWAP):
                pix = page.get_pixmap(dpi=120, alpha=False)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
                if inside_axes:
                    px0, py0, px1, py1 = _detect_plot_box(arr)
                    sx_inv = pw / pix.w
                    sy_inv = ph / pix.h
                    bx0, by0 = px0 * sx_inv, py0 * sy_inv
                    bw, bh = (px1 - px0) * sx_inv, (py1 - py0) * sy_inv

            stamp_w = pw * width_frac
            stamp_h = stamp_w * aspect

            # Optional status text metrics
            font_pt = max(6.5, stamp_h * 0.66)
            gap_pt = stamp_h * 0.28 if status else 0.0
            status_w = (
                pymupdf.get_text_length(status, fontname="heit", fontsize=font_pt)
                if status
                else 0.0
            )

            rel_x, rel_y = _compute_placement(
                bw, bh, stamp_w, stamp_h, loc, margin_frac, extra_right=gap_pt + status_w
            )
            x = pr.x0 + bx0 + rel_x
            y = pr.y0 + by0 + rel_y

            eff_variant = variant
            if auto_contrast and variant in _DARK_SWAP and arr is not None and pix is not None:
                sx = pix.w / pw
                sy = pix.h / ph
                cx0 = max(0, int((x - pr.x0) * sx))
                cy0 = max(0, int((y - pr.y0) * sy))
                cx1 = min(pix.w, max(cx0 + 1, int((x - pr.x0 + stamp_w + gap_pt + status_w) * sx)))
                cy1 = min(pix.h, max(cy0 + 1, int((y - pr.y0 + stamp_h) * sy)))
                if _region_luminance(arr[cy0:cy1, cx0:cx1]) < 0.42:
                    eff_variant = _DARK_SWAP[variant]

            stamp_pdf_path = asset_path(eff_variant, fmt="pdf")
            stamp_doc = pymupdf.open(stamp_pdf_path)
            try:
                target_rect = pymupdf.Rect(x, y, x + stamp_w, y + stamp_h)
                if backing:
                    pad_x = stamp_h * 0.30
                    pad_y = stamp_h * 0.24
                    bg_rect = pymupdf.Rect(
                        x - pad_x,
                        y - pad_y,
                        x + stamp_w + gap_pt + status_w + pad_x,
                        y + stamp_h + pad_y,
                    )
                    bg_fill = (0.06, 0.13, 0.26) if "dark" in eff_variant else (1.0, 1.0, 1.0)
                    page.draw_rect(
                        bg_rect,
                        color=None,
                        fill=bg_fill,
                        fill_opacity=backing_alpha,
                        width=0,
                        radius=0.18,
                        overlay=True,
                    )

                page.show_pdf_page(target_rect, stamp_doc, 0, overlay=True)

                if status:
                    st_col = (0.81, 0.86, 0.94) if "dark" in eff_variant else (0.22, 0.31, 0.46)
                    # Align baseline cleanly with bottom of L/A (~78% down from top of wordmark)
                    baseline_y = y + stamp_h * 0.78
                    page.insert_text(
                        pymupdf.Point(x + stamp_w + gap_pt, baseline_y),
                        status,
                        fontsize=font_pt,
                        fontname="heit",
                        color=st_col,
                        overlay=True,
                    )
            finally:
                stamp_doc.close()

            if preview_png is not None and page_idx == 0:
                preview_png.parent.mkdir(parents=True, exist_ok=True)
                page.get_pixmap(dpi=200, alpha=False).save(str(preview_png))

        out_path.parent.mkdir(parents=True, exist_ok=True)
        if out_path.resolve() == in_path.resolve():
            fd, tmp_name = tempfile.mkstemp(dir=out_path.parent, suffix=".pdf")
            os.close(fd)
            try:
                doc.save(tmp_name, garbage=3, deflate=True)
                os.replace(tmp_name, out_path)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise
        else:
            doc.save(str(out_path), garbage=3, deflate=True)
    finally:
        doc.close()


def _stamp_raster(
    in_path: Path,
    out_path: Path,
    variant: str,
    loc: str,
    width_frac: float,
    margin_frac: float,
    backing: bool,
    backing_alpha: float,
    status: Optional[str],
    auto_contrast: bool,
    inside_axes: bool,
    preview_png: Optional[Path],
) -> None:
    base = Image.open(in_path).convert("RGBA")
    cw, ch = base.size

    probe_img = Image.open(asset_path(variant, fmt="png"))
    aspect = probe_img.height / probe_img.width
    probe_img.close()

    stamp_w = max(16, int(round(cw * width_frac)))
    stamp_h = max(8, int(round(stamp_w * aspect)))

    bx0, by0, bw, bh = 0, 0, cw, ch
    if inside_axes:
        px0, py0, px1, py1 = _detect_plot_box(np.asarray(base.convert("RGB")))
        bx0, by0, bw, bh = px0, py0, px1 - px0, py1 - py0

    font = None
    gap_px = 0
    status_w = 0
    if status:
        font_px = max(10, int(round(stamp_h * 0.72)))
        font = _find_italic_font(font_px)
        gap_px = max(4, int(round(stamp_h * 0.28)))
        dummy_draw = ImageDraw.Draw(base)
        bbox = dummy_draw.textbbox((0, 0), status, font=font)
        status_w = bbox[2] - bbox[0]

    rel_x, rel_y = _compute_placement(bw, bh, stamp_w, stamp_h, loc, margin_frac, extra_right=gap_px + status_w)
    xi, yi = int(round(bx0 + rel_x)), int(round(by0 + rel_y))

    eff_variant = variant
    if auto_contrast and variant in _DARK_SWAP:
        patch = base.crop(
            (
                max(0, xi),
                max(0, yi),
                min(cw, xi + stamp_w + gap_px + status_w),
                min(ch, yi + stamp_h),
            )
        ).convert("RGB")
        if _region_luminance(np.asarray(patch)) < 0.42:
            eff_variant = _DARK_SWAP[variant]

    stamp_im = Image.open(asset_path(eff_variant, fmt="png")).convert("RGBA")
    stamp_im = stamp_im.resize((stamp_w, stamp_h), Image.Resampling.LANCZOS)

    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    if backing:
        pad_x = max(4, int(round(stamp_h * 0.30)))
        pad_y = max(3, int(round(stamp_h * 0.24)))
        a_byte = int(round(np.clip(backing_alpha, 0.0, 1.0) * 255))
        bg_rgba = (15, 33, 66, a_byte) if "dark" in eff_variant else (255, 255, 255, a_byte)
        draw.rounded_rectangle(
            [
                xi - pad_x,
                yi - pad_y,
                xi + stamp_w + gap_px + status_w + pad_x,
                yi + stamp_h + pad_y,
            ],
            radius=max(4, int(round(stamp_h * 0.22))),
            fill=bg_rgba,
        )

    overlay.paste(stamp_im, (xi, yi), stamp_im)

    if status and font is not None:
        st_col = (207, 220, 240, 255) if "dark" in eff_variant else (56, 80, 117, 255)
        draw.text((xi + stamp_w + gap_px, yi + int(round(stamp_h * 0.78))), status, font=font, fill=st_col, anchor="ls")

    composed = Image.alpha_composite(base, overlay)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ext = out_path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        composed.convert("RGB").save(out_path, quality=95)
    else:
        composed.save(out_path)

    if preview_png is not None and preview_png.resolve() != out_path.resolve():
        preview_png.parent.mkdir(parents=True, exist_ok=True)
        composed.save(preview_png)


def _parse_svg_length(val: str) -> float:
    m = re.match(r"^\s*([0-9]+(?:\.[0-9]+)?)", val)
    if not m:
        raise ValueError(f"Cannot parse SVG length {val!r}")
    return float(m.group(1))


def _stamp_svg(
    in_path: Path,
    out_path: Path,
    variant: str,
    loc: str,
    width_frac: float,
    margin_frac: float,
    backing: bool,
    backing_alpha: float,
    status: Optional[str],
    inside_axes: bool,
) -> None:
    src_text = in_path.read_text(encoding="utf-8")
    svg_open_m = re.search(r"<svg\b[^>]*>", src_text, flags=re.IGNORECASE | re.DOTALL)
    svg_close_idx = src_text.rfind("</svg>")
    if not svg_open_m or svg_close_idx == -1:
        raise ValueError(f"Invalid SVG file: {in_path}")

    svg_open = svg_open_m.group(0)
    vb_m = re.search(r'viewBox\s*=\s*["\']([^"\']+)["\']', svg_open)
    if vb_m:
        parts = [float(x) for x in re.split(r"[\s,]+", vb_m.group(1).strip()) if x]
        vb_x, vb_y, vb_w, vb_h = parts[0], parts[1], parts[2], parts[3]
    else:
        w_m = re.search(r'\bwidth\s*=\s*["\']([^"\']+)["\']', svg_open)
        h_m = re.search(r'\bheight\s*=\s*["\']([^"\']+)["\']', svg_open)
        if not w_m or not h_m:
            raise ValueError(f"SVG missing viewBox and width/height: {in_path}")
        vb_x, vb_y = 0.0, 0.0
        vb_w = _parse_svg_length(w_m.group(1))
        vb_h = _parse_svg_length(h_m.group(1))

    # Optional inner plot box detection for SVG via rsvg-convert if available
    bx0, by0, bw, bh = 0.0, 0.0, vb_w, vb_h
    if inside_axes:
        import shutil
        import subprocess
        if shutil.which("rsvg-convert"):
            with tempfile.NamedTemporaryFile(suffix=".png", delete=True) as tmp_png:
                try:
                    subprocess.run(
                        ["rsvg-convert", "-f", "png", "-w", "600", "-o", tmp_png.name, str(in_path)],
                        check=True,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    probe = Image.open(tmp_png.name).convert("RGB")
                    px0, py0, px1, py1 = _detect_plot_box(np.asarray(probe))
                    sx_inv = vb_w / probe.width
                    sy_inv = vb_h / probe.height
                    bx0, by0 = px0 * sx_inv, py0 * sy_inv
                    bw, bh = (px1 - px0) * sx_inv, (py1 - py0) * sy_inv
                except Exception:
                    pass

    stamp_svg = asset_path(variant, fmt="svg").read_text(encoding="utf-8")
    s_vb = re.search(r'viewBox\s*=\s*["\']0\s+0\s+([0-9.]+)\s+([0-9.]+)["\']', stamp_svg)
    if not s_vb:
        raise ValueError(f"Unexpected stamp SVG format for {variant}")
    sw, sh = float(s_vb.group(1)), float(s_vb.group(2))

    # Prefix IDs inside stamp SVG so embedded gradients never clash with host SVG
    uid = f"lads_{uuid.uuid4().hex[:8]}_"
    inner = re.sub(r"^<svg\b[^>]*>\s*", "", stamp_svg, flags=re.IGNORECASE | re.DOTALL)
    inner = re.sub(r"\s*</svg>\s*$", "", inner, flags=re.IGNORECASE)
    ids = set(re.findall(r'\bid="([^"]+)"', inner))
    for old_id in ids:
        inner = inner.replace(f'id="{old_id}"', f'id="{uid}{old_id}"')
        inner = inner.replace(f"url(#{old_id})", f"url(#{uid}{old_id})")

    defs_block = ""
    defs_m = re.search(r"<defs>(.*?)</defs>", inner, flags=re.DOTALL)
    if defs_m:
        defs_block = f"<defs>{defs_m.group(1)}</defs>\n"
        inner = inner[: defs_m.start()] + inner[defs_m.end() :]

    target_w = vb_w * width_frac
    scale = target_w / sw
    target_h = sh * scale

    font_u = target_h * 0.68
    gap_u = target_h * 0.28 if status else 0.0
    status_w = len(status) * font_u * 0.52 if status else 0.0

    rel_x, rel_y = _compute_placement(
        bw, bh, target_w, target_h, loc, margin_frac, extra_right=gap_u + status_w
    )
    x = vb_x + bx0 + rel_x
    y = vb_y + by0 + rel_y

    backing_el = ""
    if backing:
        px = target_h * 0.30
        py = target_h * 0.24
        bg_col = "#0f2142" if "dark" in variant else "#ffffff"
        backing_el = (
            f'  <rect x="{x - px:.2f}" y="{y - py:.2f}" '
            f'width="{target_w + gap_u + status_w + 2 * px:.2f}" '
            f'height="{target_h + 2 * py:.2f}" rx="{target_h * 0.22:.2f}" '
            f'fill="{bg_col}" fill-opacity="{backing_alpha:.2f}"/>\n'
        )

    status_el = ""
    if status:
        st_col = "#cfdcf0" if "dark" in variant else "#385075"
        status_el = (
            f'  <text x="{x + target_w + gap_u:.2f}" y="{y + target_h * 0.78:.2f}" '
            f'font-family="Helvetica Neue, Arial, DejaVu Sans, sans-serif" '
            f'font-size="{font_u:.2f}" font-style="italic" font-weight="500" '
            f'fill="{st_col}">{status}</text>\n'
        )

    injected = (
        f"\n<!-- LA∂S figure stamp ({variant}) -->\n"
        f"{defs_block}"
        f"<g>\n"
        f"{backing_el}"
        f'  <g transform="translate({x:.2f}, {y:.2f}) scale({scale:.6f})">\n'
        f"{inner.strip()}\n"
        f"  </g>\n"
        f"{status_el}"
        f"</g>\n"
    )
    out_svg = src_text[:svg_close_idx] + injected + src_text[svg_close_idx:]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out_svg, encoding="utf-8")


def stamp_file(
    input_path: str | Path,
    output_path: Optional[str | Path] = None,
    variant: str = DEFAULT_VARIANT,
    loc: str = "upper left",
    width_frac: float = 0.13,
    margin_frac: float = 0.03,
    backing: bool = False,
    backing_alpha: float = 0.85,
    status: Optional[str] = None,
    auto_contrast: bool = False,
    inside_axes: bool = True,
    preview_png: Optional[str | Path] = None,
) -> Path:
    """Overlay an LA∂S stamp onto an existing figure file (.pdf, .png, .jpg, .svg).

    By default writes ``<stem>_lads<ext>`` next to ``input_path`` unless
    ``output_path`` is provided. PDFs and SVGs stay 100% vector.
    """
    in_path = Path(input_path)
    if not in_path.exists():
        raise FileNotFoundError(f"Input figure not found: {in_path}")

    out_path = (
        Path(output_path)
        if output_path is not None
        else in_path.with_name(f"{in_path.stem}_lads{in_path.suffix}")
    )
    prev_path = Path(preview_png) if preview_png is not None else None
    ext = in_path.suffix.lower()

    if ext == ".pdf":
        _stamp_pdf(
            in_path,
            out_path,
            variant,
            loc,
            width_frac,
            margin_frac,
            backing,
            backing_alpha,
            status,
            auto_contrast,
            inside_axes,
            prev_path,
        )
    elif ext in (".png", ".jpg", ".jpeg", ".webp"):
        _stamp_raster(
            in_path,
            out_path,
            variant,
            loc,
            width_frac,
            margin_frac,
            backing,
            backing_alpha,
            status,
            auto_contrast,
            inside_axes,
            prev_path,
        )
    elif ext == ".svg":
        _stamp_svg(
            in_path,
            out_path,
            variant,
            loc,
            width_frac,
            margin_frac,
            backing,
            backing_alpha,
            status,
            inside_axes,
        )
    else:
        raise ValueError(f"Unsupported figure extension {ext!r}. Supported: .pdf, .png, .jpg, .svg")

    return out_path
