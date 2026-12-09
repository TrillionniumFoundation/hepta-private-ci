"""Read the private Kaggle CPU execution environment without neural evaluation."""
import hashlib
import importlib
import json
from pathlib import Path
import platform
import sys
import time

started = time.time()
result = {
    "schema": "hepta.ndu.f5db.kaggle-environment-probe.v1",
    "purpose": "qualify source-only private execution for a new numerical profile",
    "python": platform.python_version(),
    "platform": platform.platform(),
    "scientific_random_draws": 0,
    "neural_calls": 0,
    "optimizer_updates": 0,
    "modules": {},
}
for name in ("torch", "numpy", "scipy", "PIL"):
    try:
        module = importlib.import_module(name)
        result["modules"][name] = {"available": True, "version": str(module.__version__)}
    except Exception as error:
        result["modules"][name] = {"available": False, "error_type": type(error).__name__}
result["completed"] = True
result["elapsed_seconds"] = time.time() - started
path = Path.cwd() / "ENVIRONMENT_RESULT.json"
path.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
print(json.dumps({"artifact": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), **result}, sort_keys=True))
