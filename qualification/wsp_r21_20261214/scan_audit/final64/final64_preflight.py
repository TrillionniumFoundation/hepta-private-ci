"""Bounded environment inspection before the single frozen SCAN final read."""
import json
from pathlib import Path
import sys
root = Path("/home/qian-qi/wsp-r21-scan-recovery-ef7f2d66edc9")
result = {"schema":"wsp.scan.final64.preflight.v1", "python":sys.version,
          "executable":sys.executable, "python_requirement":">=3.12",
          "numpy_requirement":">=2.3", "F_started":False,
          "recovery_root":str(root), "root_exists":root.is_dir()}
try:
    import numpy as np
    result["numpy"] = np.__version__
    numpy_ok = tuple(int(x) for x in np.__version__.split(".")[:2]) >= (2,3)
except Exception as error:
    numpy_ok = False
    result["numpy_error"] = type(error).__name__ + ": " + str(error)
result["compatible"] = sys.version_info >= (3,12) and numpy_ok
result["top_level_entries"] = sorted(p.name for p in root.iterdir())[:64] if root.is_dir() else []
result["existing_final_start_marker"] = (root/"final64"/"F_started.json").exists()
print(json.dumps(result,sort_keys=True))
raise SystemExit(0 if result["compatible"] else 3)
