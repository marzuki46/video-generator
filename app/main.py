from __future__ import annotations

import sys
from pathlib import Path

# Allow running as `python app/main.py` from project root
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.ui import run_app


def main() -> None:
    run_app()


if __name__ == "__main__":
    main()
