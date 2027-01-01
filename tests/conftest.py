import sys
from pathlib import Path

# Let tests import automation/collect.py as "collect".
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "automation"))
# And let them import build/build_site.py as "build_site".
sys.path.insert(0, str(PROJECT_ROOT / "build"))
