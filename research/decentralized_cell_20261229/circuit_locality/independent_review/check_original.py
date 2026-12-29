"""Original finite-input failure and parameter-entry probes; no grid rerun."""
from pathlib import Path
import os
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "2"
import hashlib
import importlib.util
import json
import math
import sys
import warnings
import numpy as np
import sympy as sp

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
source = HERE / "original_inputs/locality.py"
assert hashlib.sha256(source.read_bytes()).hexdigest() == "a5a464d43f5ffb14cdbeefc27fe03068653aa1dae5287a5899be13189e19839b"
spec = importlib.util.spec_from_file_location("original_locality", source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)
normal = m.Network(np.array([.1, .1]), np.array([[0., .2], [0., 0.]]), np.array([.5, .5]))
huge = m.Network(normal.base, normal.coefficients, np.array([1e308, 1e308]))
independent = m.Network(normal.base, np.zeros((2, 2)), normal.recovery)


def encoded(value):
    if isinstance(value, dict):
        return {key: encoded(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encoded(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


probes = [
    ("finite-input-product-overflow", lambda: m.coupling_bound(huge, [0], 0, .7, 4.)),
    ("coupling-time-nan", lambda: m.coupling_bound(normal, [0], 0, .7, math.nan)),
    ("coupling-eta-nan", lambda: m.coupling_bound(normal, [0], 0, math.nan, 1.)),
    ("coupling-negative-eta", lambda: m.coupling_bound(normal, [0], 0, -1., 1.)),
    ("radius-time-nan", lambda: m.radius_bound(normal, 0, 0, .7, math.nan)),
    ("radius-eta-nan", lambda: m.radius_bound(normal, 0, 0, math.nan, 1.)),
    ("radius-nan", lambda: m.radius_bound(normal, 0, math.nan, .7, 1.)),
    ("radius-noninteger", lambda: m.radius_bound(normal, 0, .5, .7, 1.)),
    ("zero-dependency-fast-path-invalid-inputs", lambda: m.radius_bound(independent, 0, 0, math.nan, math.nan)),
]
records = []
for name, operation in probes:
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        try:
            value = operation()
            row = dict(name=name, accepted=True, value=encoded(value))
        except Exception as error:
            row = dict(name=name, accepted=False, error_type=type(error).__name__, message=str(error))
        row["warnings"] = [str(item.message) for item in seen]
        records.append(row)
assert records[0]["value"]["epsilon"] == records[0]["value"]["phase_bound"] == 0.
assert records[0]["value"]["d"] == ["nan"]
assert records[1]["value"]["epsilon"] == 0.

# Exact scalar comparison confirms the positive recovery contribution cancels
# algebraically into the nonnegative count-integral expression.
t, b, gamma, h = sp.symbols("t b gamma h", positive=True)
d = b * (1-sp.exp(-gamma*t))/gamma
integral = b*t/gamma-b*(1-sp.exp(-gamma*t))/gamma**2
assert sp.simplify(sp.diff(d, t)+gamma*d-b) == 0
assert sp.simplify(sp.diff(integral, t)-d) == 0
assert sp.simplify(d+(h+gamma)*integral-(b*t+h*integral)) == 0
full_initial = ((0, 0), (1, 1))
local_initial = ((0, 1), (1, 0))
assert all(sum(x != y for x, y in zip(a, c)) == 1 for a in full_initial for c in local_initial)
print(json.dumps(dict(schema="hepta.locality.independent-original-review.v1", probes=records,
    scalar_integral_identities=3, equal_coordinate_marginals_do_not_imply_equal_joint_law=True,
    production_adoption=False, original_120_grid_not_rerun=True), sort_keys=True))
