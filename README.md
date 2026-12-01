# `lads-branding` — LA∂S Paper Figure Branding Kit

Consistent, publication-grade LA∂S marks for paper figures, defaulting to **`wordmark_color`** across Matplotlib, Python, CLI, and LaTeX workflows.

![LA∂S Paper Figure Branding Showcase](showcase.png)

## 1. Install

```bash
pip install "git+https://github.com/NuLads/lads-branding.git"
```

Or for local editable development:
```bash
git clone https://github.com/NuLads/lads-branding.git
pip install -e ./lads-branding
```

---

## 2. Matplotlib (New Figures)

`wordmark_color` is the default variant:

```python
from lads_branding import add_lads_stamp, add_lads_text

# Default wordmark_color in upper-left corner
add_lads_stamp(ax)

# With HEP status label or custom corner
add_lads_stamp(ax, status="Simulation", loc="upper left", height_px=24)

# Dark heatmaps / event displays
add_lads_stamp(ax, variant="wordmark_dark", loc="upper left")

# Pure-vector native text stamp (zero external files)
add_lads_text(ax, status="Preliminary", loc="upper left", fontsize=11)
```

---

## 3. Stamp Pre-Existing Figures (`.pdf`, `.png`, `.jpg`, `.svg`)

Vector PDFs and SVGs stay **100% vector**, and inner plot frames are auto-detected so stamps land cleanly inside plot corners rather than over tick labels.

```bash
# Stamp a single figure (writes plot_lads.pdf using wordmark_color)
lads-stamp plot.pdf

# Batch-stamp a directory of paper figures with automatic light/dark contrast
lads-stamp figures/*.pdf --out-dir figures_stamped --auto-contrast

# Stamp dense plots with a soft backing pill and status label
lads-stamp spectrum.pdf --backing --status "Simulation" --loc upper-right

# List all 14 variants
lads-stamp --list-variants
```

---

## 4. LaTeX (`lads_badge.tex`)

Copy `lads_badge.tex` into your paper project, add `lads_branding/assets/pdf/` (or `pdf/`) to `\graphicspath`, and use `\lads` in prose/captions or `\ladsstamp{lads_wordmark_color}` in figures.

---

## 5. Instructions for Another AI Agent

`AGENT_INSTRUCTIONS.md` is included both in the repository root and inside the installed Python package:

- **Raw GitHub URL**: <https://raw.githubusercontent.com/NuLads/lads-branding/main/AGENT_INSTRUCTIONS.md>
- **From CLI (once installed)**:
  ```bash
  lads-stamp --agent-instructions
  ```
- **From Python**:
  ```python
  import lads_branding
  print(lads_branding.agent_instructions())
  ```

Example prompt for another agent:
> Install `pip install "git+https://github.com/NuLads/lads-branding.git"`, run `lads-stamp --agent-instructions`, and follow those instructions to stamp all figures in `figures/` into `figures_stamped/`.
