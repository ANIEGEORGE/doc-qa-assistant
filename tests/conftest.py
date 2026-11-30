import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "sample_docs"), str(ROOT / "eval")]
os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://nobody:nothing@localhost:1/none"
)
