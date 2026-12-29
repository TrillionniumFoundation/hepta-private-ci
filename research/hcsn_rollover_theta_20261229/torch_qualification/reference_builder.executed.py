"""Freeze independent SciPy coefficient references for a Torch-only replay."""
import ast
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform

import numpy as np
import scipy
from scipy.linalg import expm
from scipy.optimize import brentq


HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
COMMIT = "1466940fc26191200410096cf40a2a9f9c02e963"
SOURCE_PATHS = [
    "tools/hcsn/direct_stem_20261227/upstream/model.py",
    "tools/hcsn/direct_stem_20261227/upstream/config.py",
    "tools/hcsn/direct_stem_20261227/test_long_duration.py",
]
manifest = json.loads((RESEARCH / "CPU_CI_20261229.sources.json").read_text())
assert manifest["commit"] == COMMIT
tree = ast.parse((RESEARCH / "colab_qualification_job_v2.py").read_text())
source_values = ast.literal_eval(next(
    node.value for node in tree.body
    if isinstance(node, ast.Assign)
    and any(isinstance(target, ast.Name) and target.id == "SOURCES"
            for target in node.targets)
))
sources = {path: source_values[path] for path in SOURCE_PATHS}
source_sha = {path: hashlib.sha256(content.encode()).hexdigest()
              for path, content in sources.items()}
assert all(source_sha[path] == manifest["source_sha256"][path]
           for path in SOURCE_PATHS)

# Independently evaluate the declared pinned channel law using scalar math;
# do not import Torch, the production affine integrator, or the original test.
d1 = Fraction(5, 9)
d2 = (1 + 4 * d1) / 9
s = Fraction(2, 3)
r = (3 * d2 - s * d1) / (3 - s)
j = 2 * (d2 - r)
k = 1 + 2 * (1 - d2)
w = 3 * j / 5
u = (j + 6 * w) / 5
b = (k / 2 + u - w) / 3
a = k / 4 - b - u
CALL_A, CALL_U, CALL_W = float(a / b), float(u / b), float(w / b)
CHANNEL_BIAS, BOUNDARY_RATE = .825, .75


def scalar_channels(drive):
    x = CHANNEL_BIAS - drive
    y = max(x, 0.0)
    z = math.exp(-y)
    zz = z * z
    gap = -math.expm1(-y)
    call = gap ** 2 * (CALL_A * (2 + z) + CALL_U * (3 + 2 * z + zz))
    call += CALL_W * (y * zz * zz - gap)
    put = (1 + 3 * y) * math.exp(-3 * y)
    hit = ((.625 + .5 * y) * zz if x >= 0
           else 1 - .375 * math.exp(2 * min(x, 0.0)))
    return tuple(min(1.0, max(0.0, value)) for value in (call, put, hit))


rows = []
for duration in (.05, 1., 100., 1000., 10000.):
    for drive in (-4., 0., 4.):
        call, put, hit = scalar_channels(drive)
        generator = np.array([
            [-BOUNDARY_RATE, BOUNDARY_RATE * .25 * hit,
             BOUNDARY_RATE * (3 * call + 9 * put) / 16],
            [0.0, -(.5 + hit), .5],
            [0.0, 0.0, 0.0],
        ], dtype=np.float64)
        flow = expm(generator * duration)
        coefficients = flow[(0, 0, 0, 1, 1), (0, 1, 2, 1, 2)]
        assert np.isfinite(coefficients).all()
        rows.append({"duration": duration, "drive": drive,
                     "channels_f64": [call, put, hit],
                     "generator_f64": generator.tolist(),
                     "coefficients_f64": coefficients.tolist()})

crossing = brentq(lambda drive: scalar_channels(drive)[2] - .25, -4., .8)
assert abs(scalar_channels(crossing)[2] - .25) < 1e-12
reference = {
    "schema": "hepta.hcsn.adapted-torch.scipy-reference.v1",
    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    "source_commit": COMMIT,
    "source_sha256": source_sha,
    "reference_builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "environment": {"python": platform.python_version(),
                    "numpy": np.__version__, "scipy": scipy.__version__},
    "method": "Independent scalar channel law, explicit 3x3 affine generator, scipy.linalg.expm in F64; production affine_coefficients is not used.",
    "coefficient_order": ["db", "g", "rb", "da", "ra"],
    "reference_count": len(rows),
    "rows": rows,
    "equal_rate_drive": crossing,
    "equal_rate_hit_residual": scalar_channels(crossing)[2] - .25,
    "derivative_cases": [
        {"drive": drive, "lo": lo, "hi": hi}
        for drive, lo, hi in [(-4., .05, 1.), (-4., 800., 1200.),
                             (0., .05, 1.), (4., .05, 1.),
                             (crossing, .05, 1.),
                             (crossing - 1e-3, .05, 1.),
                             (crossing + 1e-3, .05, 1.)]
    ],
    "f32_reference_policy": "Round each frozen F64 coefficient once via torch.tensor(..., dtype=torch.float32); compare in F32 using rtol=atol=2e-6. Also promote the actual F32 value to F64 and compare to the original unrounded F64 golden value with the same tolerances. Report reference-cast error separately.",
    "f64_tolerance": {"rtol": 2e-11, "atol": 2e-11},
    "f32_tolerance": {"rtol": 2e-6, "atol": 2e-6},
    "jacobian_hessian_tolerance": {"rtol": 2e-5, "atol": 8e-8},
    "gradcheck_tolerance": {"eps": 2e-5, "atol": 2e-8, "rtol": 2e-5},
    "scope": "Frozen coefficient references for an adapted Torch-only CPU qualification. Not unchanged execution of the original SciPy-dependent unittest file.",
}
with (HERE / "REFERENCE.json").open("x") as handle:
    json.dump(reference, handle, indent=2, allow_nan=False)
    handle.write("\n")
with (HERE / "SOURCES.json").open("x") as handle:
    json.dump(sources, handle, indent=2)
    handle.write("\n")
print(json.dumps({"reference_count": len(rows), "crossing": crossing,
                  "reference_sha256": hashlib.sha256((HERE / "REFERENCE.json").read_bytes()).hexdigest(),
                  "source_sha256": source_sha}, indent=2))
