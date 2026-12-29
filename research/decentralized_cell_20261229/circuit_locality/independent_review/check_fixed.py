"""Targeted recheck of the finite bound gates, without replaying the 120 grid."""
from pathlib import Path
import os
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "2"
import hashlib
import importlib.util
import json
import math
import sys
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
source = HERE / "fixed_inputs/locality.py"
assert hashlib.sha256(source.read_bytes()).hexdigest() == "df9a8db8266ed7c0e6e580a3633af637e43fe4c6418cf02e1e8656fe92a9d63b"
spec = importlib.util.spec_from_file_location("fixed_locality", source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)
normal = m.Network(np.array([.1, .1]), np.array([[0., .2], [0., 0.]]), np.array([.5, .5]))
huge = m.Network(normal.base, normal.coefficients, np.array([1e308, 1e308]))
independent = m.Network(normal.base, np.zeros((2, 2)), normal.recovery)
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
    ("coupling-infinite-eta", lambda: m.coupling_bound(normal, [0], 0, math.inf, 1.)),
    ("radius-infinite-time", lambda: m.radius_bound(normal, 0, 0, .7, math.inf)),
    ("reference-finite-input-overflow", lambda: m.exact_moments(huge, 0, .7, 4.)),
]
records = []
for name, operation in probes:
    try:
        operation()
    except (ValueError, FloatingPointError, OverflowError) as error:
        records.append(dict(name=name, passed=True, error_type=type(error).__name__, message=str(error)))
    else:
        raise AssertionError(name + " was accepted")

zero = m.coupling_bound(normal, [0], 0, .7, 0.)
assert zero["epsilon"] == zero["phase_bound"] == 0.
assert m.radius_bound(independent, 0, 0, .7, 1.) == 0.
records.append(dict(name="valid-zero-time-and-zero-dependency-retained", passed=True))
large = m.Network(normal.base, normal.coefficients, np.array([1e100, 1e100]))
finite = m.coupling_bound(large, [0], 0, .7, 1e-100)
assert 0 < finite["epsilon"] < 1 and np.isfinite(finite["d"]+finite["integrated_d"]).all()
records.append(dict(name="large-representable-case-retained", passed=True, bound=finite))
assert m.radius_bound(normal, 0, 0, .7, 4000.) == 1.
records.append(dict(name="large-radius-exponent-safely-saturates", passed=True))

inhibitory = m.Network(np.array([.5, .2]), np.array([[0., -.2], [0., 0.]]), np.array([.2, .8]))
assert m.neighborhood(inhibitory, 0, 1) == [0, 1] and m.neighborhood(inhibitory, 1, 1) == [1]
full = m.exact_moments(inhibitory, 0, .7, 4.)
local = m.exact_moments(m.restrict_zero_boundary(inhibitory, [0]), 0, .7, 4.)
bound = m.coupling_bound(inhibitory, [0], 0, .7, 4.)
radial = m.radius_bound(inhibitory, 0, 0, .7, 4.)
gap = abs(full["mean"]-local["mean"])
assert gap <= bound["epsilon"]+m.TOL and bound["epsilon"] <= radial+m.TOL
records.append(dict(name="directed-inhibitory-edge-and-bound", passed=True, full=full, local=local,
                    mean_error=gap, bound=bound, radius_bound=radial, tolerance=m.TOL))
print(json.dumps(dict(schema="hepta.locality.independent-fixed-review.v1", passed=len(records),
    checked=len(records), checks=records, original_120_grid_not_rerun=True, production_adoption=False), sort_keys=True))
