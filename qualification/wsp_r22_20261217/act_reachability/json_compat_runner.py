"""JSON-only compatibility for the already frozen numerical inspection."""
from pathlib import Path
import hashlib
import json
import runpy
import sys
import numpy as np

EXPECTED = "d7ba03b75883bd6cabbc3f7d0939df5dd27eb1fadd0bfbd1a2c3df11a06e2744"
script = Path(sys.argv[1]).resolve()
if hashlib.sha256(script.read_bytes()).hexdigest() != EXPECTED:
    raise RuntimeError("FROZEN_ANALYSIS_SOURCE_CHANGED")
sys.argv = [str(script), *sys.argv[2:]]
original_default = json.JSONEncoder.default
seen = {"numpy_integer": 0, "numpy_bool": 0}

def scalar_default(self, value):
    if isinstance(value, np.bool_):
        seen["numpy_bool"] += 1
        return bool(value)
    if isinstance(value, np.integer):
        seen["numpy_integer"] += 1
        return int(value)
    return original_default(self, value)

json.JSONEncoder.default = scalar_default
try:
    runpy.run_path(str(script), run_name="__main__")
finally:
    json.JSONEncoder.default = original_default
    print(json.dumps({"event": "JSON_scalar_compatibility", "converted": seen,
                      "frozen_source_sha256": EXPECTED,
                      "mathematics_or_parameters_modified": False}, sort_keys=True))
