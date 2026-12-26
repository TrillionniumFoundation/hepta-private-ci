"""One fixed data-only H: original 12 checks, full UJI conversion and collision evidence."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-pen-uji2-domain-282018167c22-v1")
SOURCE = ROOT / "data_source_v1"
OUTPUT = ROOT / "data_run_v1"
AUTH = ROOT / "AUTH_data_v1.json"
START = time.monotonic()
LIMITS = dict(H_seconds=300, work_seconds=240, final_seconds=280,
              memory_bytes=1073741824, cpu_percent=100)
BYTE_PIN = dict(bytes=9535, sha256="f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
CAPS = {"QUALIFICATION.json":65536, "INFERENCE.json":65536, "LABELS.json":8192,
        "DATA_RECEIPT.json":1048576, "PEN_INVENTORY.json":4194304,
        "COLLISIONS.json":16777216, "RUNTIME.json":2097152,
        "RESULT.json":2097152, "MANIFEST.json":65536}
BOOT = dict(reads=0, returned_bytes=0)
