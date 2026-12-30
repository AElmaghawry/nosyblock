"""Entry point for PyInstaller, and for start-at-login from a source checkout."""
import os
import sys

if not getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

from nosyblock.windows.app import main  # noqa: E402

sys.exit(main())
