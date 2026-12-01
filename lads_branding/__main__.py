"""Allow running ``python3 -m lads_branding`` without installing."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
