import ast
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import uuid

import numpy as np
import scipy

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
paths = json.loads((HERE / "BUNDLE_FILES.json").read_text())
manifest = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths}
for path in paths:
    if path.endswith(".py"):
        ast.parse((ROOT / path).read_text(), filename=path)
spec = importlib.util.spec_from_file_location("phase_orbit_local_model", HERE / "model.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)
result = {
    "schema": "hepta.hcsn.phase-orbit-first-base.v1",
    "execution_id": str(uuid.uuid4()),
    "started_at_utc": datetime.now(timezone.utc).isoformat(),
    "provider": "local CPU",
    "scope": "First new four-state shooting solve under the published protocol; not full finite-difference qualification.",
    "source_sha256": manifest,
    "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
    "budget": {"maximum_integrations": 40, "maximum_seconds_checked_before_call": 120},
}
budget = model.IntegrationBudget(40, 120.)
orbit = model.PeriodicOrbit(budget)
try:
    solved = orbit.solve(orbit.base_eta)
    sampled = orbit.sample(orbit.base_eta, solved)
    result.update(status="completed", orbit=solved, samples=sampled)
except Exception as error:
    result.update(status="failed", error=type(error).__name__ + ": " + str(error), traceback=traceback.format_exc())
    if hasattr(error, "trace"):
        result["newton_failure_trace"] = error.trace
result.update(calls=budget.calls, integration_count=len(budget.calls), point_flow_calls=orbit.point_flow_calls,
              seconds=time.perf_counter() - budget.started)
result["source_bytes_unchanged"] = all(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h
                                       for p, h in manifest.items())

def encode(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)

(HERE / "FIRST_BASE_RESULTS.json").write_text(json.dumps(result, default=encode, indent=2, allow_nan=False) + "\n")
print(json.dumps({"status": result["status"], "integration_count": result["integration_count"],
                  "seconds": result["seconds"], "error": result.get("error"),
                  "period": result.get("orbit", {}).get("period"),
                  "residual": result.get("orbit", {}).get("residual_max_abs")}), flush=True)
