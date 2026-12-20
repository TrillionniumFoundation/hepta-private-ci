"""Source-only frozen entry; root must independently review before one submission."""
from pathlib import Path
import hashlib
import os
import runpy
import sys

root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve()
pins = {
    "worker.py": (25686, "5dd016ac6c1044eb4ac6c7d7e81d98c43a4a836b5f2e03397f426d198c06e6b1"),
    "PROTOCOL_FROZEN.json": (6600, "9ffc922232bb12eed9e3192cf2fe0e7ae7134f7781fff6dfda4d9efcff3e2a2e"),
}
for name, (size, digest) in pins.items():
    path = root/name
    if not path.is_file() or path.is_symlink():
        raise RuntimeError("regular pinned private input required")
    raw = path.read_bytes()
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise RuntimeError("private entry source/protocol mismatch")
sys.dont_write_bytecode = True
sys.argv = [str(root/"worker.py"), pins["PROTOCOL_FROZEN.json"][1]]
runpy.run_path(str(root/"worker.py"), run_name="__main__")

