"""Command-line interface for stamping existing paper figures with LA∂S."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .postprocess import stamp_file
from .stamp import AVAILABLE_VARIANTS, DEFAULT_VARIANT


def _read_agent_instructions() -> str:
    return (Path(__file__).resolve().parent / "AGENT_INSTRUCTIONS.md").read_text(
        encoding="utf-8"
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lads-stamp",
        description="Stamp pre-existing PDF, PNG, or SVG figures with the LA∂S mark "
        f"(defaults to {DEFAULT_VARIANT}).",
    )
    p.add_argument("inputs", nargs="*", help="Input figure files (.pdf, .png, .jpg, .svg)")
    p.add_argument("-o", "--output", help="Output file path (single input only)")
    p.add_argument("--out-dir", help="Directory to write stamped figures (keeps original filenames)")
    p.add_argument("--in-place", action="store_true", help="Overwrite input files in place")
    p.add_argument(
        "--variant",
        default=DEFAULT_VARIANT,
        choices=AVAILABLE_VARIANTS,
        help=f"Stamp variant (default: {DEFAULT_VARIANT})",
    )
    p.add_argument(
        "--loc",
        default="upper-left",
        help="Corner placement: upper-left, upper-right, lower-left, lower-right (default: upper-left)",
    )
    p.add_argument(
        "--width-frac",
        type=float,
        default=0.13,
        help="Stamp width as fraction of figure width (default: 0.13)",
    )
    p.add_argument(
        "--margin-frac",
        type=float,
        default=0.03,
        help="Corner inset margin as fraction of figure size (default: 0.03)",
    )
    p.add_argument(
        "--backing",
        action="store_true",
        help="Draw a soft translucent backing box behind the stamp for dense plots",
    )
    p.add_argument(
        "--backing-alpha",
        type=float,
        default=0.85,
        help="Backing box opacity in [0, 1] (default: 0.85)",
    )
    p.add_argument(
        "--auto-contrast",
        action="store_true",
        help="Automatically switch *_color to *_dark when target corner is dark",
    )
    p.add_argument(
        "--no-inside-axes",
        action="store_true",
        help="Place stamp relative to outer canvas edges instead of auto-detected plot frame",
    )
    p.add_argument(
        "--status",
        default=None,
        help="Optional italic status label after the stamp (e.g. Simulation, Preliminary)",
    )
    p.add_argument(
        "--preview-dir",
        help="Optional directory to also save 200-DPI PNG previews (useful for inspecting PDFs)",
    )
    p.add_argument(
        "--list-variants",
        action="store_true",
        help="List all available stamp variants and exit",
    )
    p.add_argument(
        "--agent-instructions",
        action="store_true",
        help="Print instructions for AI agents stamping existing figures and exit",
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.agent_instructions:
        print(_read_agent_instructions(), end="")
        return 0

    if args.list_variants:
        for v in AVAILABLE_VARIANTS:
            tag = " (default)" if v == DEFAULT_VARIANT else ""
            print(f"{v}{tag}")
        return 0

    if not args.inputs:
        parser.error("Provide at least one input figure path, --list-variants, or --agent-instructions.")

    if args.output and len(args.inputs) > 1:
        parser.error("--output can only be used with a single input file; use --out-dir instead.")

    if args.output and (args.out_dir or args.in_place):
        parser.error("Choose at most one of --output, --out-dir, or --in-place.")

    out_dir = Path(args.out_dir) if args.out_dir else None
    preview_dir = Path(args.preview_dir) if args.preview_dir else None

    for raw in args.inputs:
        in_path = Path(raw)
        if args.output:
            out_path = Path(args.output)
        elif args.in_place:
            out_path = in_path
        elif out_dir is not None:
            out_path = out_dir / in_path.name
        else:
            out_path = None  # defaults to <stem>_lads<ext>

        prev_path = (preview_dir / f"{in_path.stem}.png") if preview_dir else None

        res = stamp_file(
            in_path,
            output_path=out_path,
            variant=args.variant,
            loc=args.loc,
            width_frac=args.width_frac,
            margin_frac=args.margin_frac,
            backing=args.backing,
            backing_alpha=args.backing_alpha,
            status=args.status,
            auto_contrast=args.auto_contrast,
            inside_axes=not args.no_inside_axes,
            preview_png=prev_path,
        )
        print(f"Stamped {in_path} -> {res}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
