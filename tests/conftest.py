import sys
from pathlib import Path

# Let tests import automation/collect.py as "collect".
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "automation"))
