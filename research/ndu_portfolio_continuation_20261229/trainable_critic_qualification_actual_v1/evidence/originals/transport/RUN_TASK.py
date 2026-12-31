"""Portable entry invoked once by the frozen public capsule."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve(strict=True).parent
sys.path.insert(0, str(HERE))
from transport_driver import main

if __name__ == '__main__':
    raise SystemExit(main())
