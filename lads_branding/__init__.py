"""LA∂S paper figure branding package (defaults to ``wordmark_color``)."""

from pathlib import Path

from .postprocess import stamp_file
from .stamp import (
    AVAILABLE_VARIANTS,
    DEFAULT_VARIANT,
    add_lads_stamp,
    add_lads_text,
    asset_path,
)


def agent_instructions() -> str:
    """Return the bundled instructions for AI agents stamping paper figures."""
    return (Path(__file__).resolve().parent / "AGENT_INSTRUCTIONS.md").read_text(
        encoding="utf-8"
    )


__all__ = [
    "AVAILABLE_VARIANTS",
    "DEFAULT_VARIANT",
    "add_lads_stamp",
    "add_lads_text",
    "agent_instructions",
    "asset_path",
    "stamp_file",
]
__version__ = "0.1.0"
