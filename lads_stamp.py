"""Backwards-compatible re-export shim for ``lads_branding``."""

from lads_branding import (
    AVAILABLE_VARIANTS,
    DEFAULT_VARIANT,
    add_lads_stamp,
    add_lads_text,
    asset_path,
    stamp_file,
)

__all__ = [
    "AVAILABLE_VARIANTS",
    "DEFAULT_VARIANT",
    "add_lads_stamp",
    "add_lads_text",
    "asset_path",
    "stamp_file",
]
