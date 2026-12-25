"""One fixed metadata stage; no execution without the exact root scope GO."""
import time
ORIGINAL_STARTED_NS = time.monotonic_ns()
from metadata_runtime import main
if __name__ == "__main__":
    raise SystemExit(main("pocket_capacity5", ORIGINAL_STARTED_NS))
