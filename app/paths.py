"""Where things live, both in the packaged app and when run from source."""

import os
import sys
from pathlib import Path

WINDOWS = sys.platform == "win32"
FROZEN = getattr(sys, "frozen", False)
RESOURCES = Path(sys._MEIPASS) if FROZEN else Path(__file__).parent

if WINDOWS:
    DATA_DIR = Path(os.environ["LOCALAPPDATA"]) / "Vidfall"
else:
    DATA_DIR = Path.home() / "Library" / "Application Support" / "Vidfall"

OUTPUT_DIR = Path.home() / "Downloads" / "Vidfall"
TEMP_ROOT = DATA_DIR / "temp"
TEMP_DIR = TEMP_ROOT / str(os.getpid())
TOOLS_DIR = RESOURCES / "tools"
ENGINES_DIR = DATA_DIR / "engines"
BUNDLED_ENGINE = RESOURCES / "engine"
