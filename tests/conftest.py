import sys
from pathlib import Path

# The node is flat (no package), matching how MOSS runs main.py from the node dir.
NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR) not in sys.path:
    sys.path.insert(0, str(NODE_DIR))
