"""Execute the unchanged fixed-commit V1 midpoint-overflow example."""
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import types

import mpmath
import numpy as np
import scipy

COMMIT = "17bc5b840e93e931f7163784ef8764cffd7c4472"
SOURCE = "experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk.py"
EXPECTED = "a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec"
root = Path(__file__).resolve().parents[3]
data = subprocess.check_output(["git", "show", f"{COMMIT}:{SOURCE}"], cwd=root)
if hashlib.sha256(data).hexdigest() != EXPECTED:
    raise ValueError("frozen V1 identity mismatch")
module = types.ModuleType("_moment_risk_frozen_v1_reproduction")
sys.modules[module.__name__] = module
exec(compile(data, f"git:{COMMIT}:{SOURCE}", "exec"), module.__dict__)
result = module.from_moments(1.5e308, 0.0, module.Driver(), reward=0.0)
observed = not math.isfinite(result["value"]) and not math.isfinite(result["implicit_residual"])
print(json.dumps({
    "schema": "hepta.moment-risk-v2.v1-reproduction.v1",
    "source_commit": COMMIT, "source_path": SOURCE, "source_sha256": EXPECTED,
    "input": {"mean": 1.5e308, "variance": 0.0, "reward": 0.0, "driver": "V1 defaults"},
    "result": {k: v if math.isfinite(v) else str(v) for k, v in result.items()},
    "nonfinite_value_and_residual_reproduced": observed,
    "environment": {"python": platform.python_version(), "executable": sys.executable,
                    "numpy": np.__version__, "scipy": scipy.__version__,
                    "mpmath": mpmath.__version__, "platform": platform.platform(),
                    "device": "local CPU", "training_steps": 0},
}, indent=2, allow_nan=False))
raise SystemExit(0 if observed else 1)

