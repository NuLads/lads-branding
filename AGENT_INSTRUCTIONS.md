# Agent Instructions: Applying LA∂S Branding to Pre-Existing Paper Figures

You are asked to apply consistent **LA∂S** branding to a set of pre-existing paper figures (`.pdf`, `.png`, `.jpg`, or `.svg`). The default and preferred mark is **`wordmark_color`**.

---

## 1. Tooling Setup

Check whether `lads-stamp` is already installed on `PATH`:
```bash
which lads-stamp || python3 -m lads_branding --list-variants
```
If neither is available:
- Install directly from GitHub:
  ```bash
  pip install "git+https://github.com/NuLads/lads-branding.git"
  ```
- Or, if working inside/alongside a local checkout of `lads-branding`, run without installing via `PYTHONPATH`:
  ```bash
  PYTHONPATH=<path/to/lads-branding> python3 -m lads_branding ...
  ```

All PDFs and SVGs stamped via `lads-stamp` remain **100% vector**.

---

## 2. Decision Tree: Source Script vs. Post-Processing

1. **If the figure's plotting script is right next to it and fast to re-run** (and the user wants source scripts updated):
   - Add `from lads_branding import add_lads_stamp` and call `add_lads_stamp(ax, ...)` (which defaults to `wordmark_color`) on one axes (typically the top-left panel in multi-panel layouts), then re-run the script.
2. **If only compiled figure files exist (`.pdf`, `.png`, `.svg`) or re-running scripts is slow/unavailable**:
   - Stamp the existing figure files directly with `lads-stamp` (or `python3 -m lads_branding` / `lads_branding.stamp_file(...)`).
   - **Never overwrite original files (`--in-place`) unless the user explicitly asks to.** By default write to a separate output directory (`--out-dir`) or `<stem>_lads<ext>`.

---

## 3. Placement & Style Rules

1. **Default variant**: Use `wordmark_color` everywhere unless one of the exceptions below applies.
2. **Dark backgrounds / 2D heatmaps / event displays**:
   - Pass `--auto-contrast` so `wordmark_color` automatically switches to `wordmark_dark` when the target corner luminance is dark (`< 0.42`), **or** pass `--variant wordmark_dark` explicitly.
   - If the background is busy or spans light-to-dark colors, add `--backing` (draws a subtle translucent rounded backing box).
3. **Dense curves, gridlines, or hatched histograms behind the corner**:
   - Prefer relocating to a clear corner (`--loc upper-right`, `--loc lower-left`, `--loc lower-right`) first.
   - If no corner is empty, add `--backing` (optionally `--backing-alpha 0.90`).
4. **Strict black-and-white / monochrome print figures**:
   - Use `--variant wordmark_mono` (navy) or `--variant wordmark_black` (pure `#000000`).
5. **HEP status labels** (only if requested or matching paper convention, e.g. `Simulation`, `Preliminary`):
   - Pass `--status "Simulation"` or `--status "Preliminary"`.
6. **Consistent sizing**:
   - Default `--width-frac 0.13` and `--margin-frac 0.03` work well for standard single-column plots.
   - For **wide double-column / multi-panel** figures, reduce `--width-frac` to `0.08`–`0.10` so the stamp stays proportional.
   - For **narrow subfigures**, increase `--width-frac` slightly to `0.15`–`0.18`.
   - **Multi-panel figures**: Stamp **once** (top-left of the full figure or top-left panel), never on every subplot.

---

## 4. Mandatory Workflow & Visual Verification

Follow these steps for every batch of figures:

1. **Inventory the figures** in the target directory (`.pdf`, `.png`, `.svg`).
2. **Run a first pass** outputting to a staging directory and generating PNG previews for any PDFs:
   ```bash
   lads-stamp figures/*.pdf figures/*.png \
     --out-dir figures_stamped \
     --preview-dir /tmp/lads_previews \
     --auto-contrast
   ```
3. **Inspect every stamped figure visually** (view the stamped `.png` files or the `.png` previews in `/tmp/lads_previews` using your file/image viewer tool — never skip visual inspection of PDFs):
   - Verify the stamp does **not** overlap data points, error bars, axis labels, tick labels, legends, or colorbars.
   - Verify contrast (`wordmark_color` on light corners, `wordmark_dark` or `--backing` on dark/busy corners).
   - Verify nothing is clipped at the figure boundary (especially when using `--status` with `--loc upper-right` or `--loc lower-right`).
4. **Re-stamp any colliding figures individually** with adjusted `--loc`, `--width-frac`, `--margin-frac`, or `--backing`, and re-inspect the updated preview until every figure is clean.
5. **Report to the user**: list each stamped file, any per-figure overrides applied (e.g. moved to `upper-right` or switched to `wordmark_dark`), and keep the originals untouched unless told otherwise.
