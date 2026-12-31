"""Unique local entry; the separate ROOT authorization is mandatory."""
import time
STARTED = time.monotonic()
from pathlib import Path
import sys

if __name__ == '__main__':
    here = Path(__file__).resolve(strict=True).parent
    if any(here.rglob('*.pyc')):
        raise RuntimeError('TRANSPORT_BYTECODE_NOT_ALLOWED')
    sys.path.insert(0, str(here))
    from local_driver import main
    raise SystemExit(main(STARTED))
