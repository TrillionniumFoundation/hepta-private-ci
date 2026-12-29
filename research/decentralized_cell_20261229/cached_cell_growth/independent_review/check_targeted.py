"""Independent boundary and prior review; no benchmark rerun."""
from pathlib import Path
import importlib.util
import hashlib
import json
import sys
import warnings
import numpy as np
import sympy as sp

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE / "original_inputs"
source = ROOT / "growth.py"
assert hashlib.sha256(source.read_bytes()).hexdigest() == "05494a8d6cb54d97015a383b1be8eedb3331b8978e798d3e1bac1e21d35f8250"
spec = importlib.util.spec_from_file_location("independent_original_growth", source)
growth = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = growth
spec.loader.exec_module(growth)
with warnings.catch_warnings():
    warnings.simplefilter("ignore", RuntimeWarning)
    fit = growth.factor_and_fit(np.array([[1e-308]]), np.array([[1e308]]))
assert np.isfinite(fit.lower).all() and not np.isfinite(fit.weight).all()
try:
    growth.extend(fit, np.array([[0.]]), np.array([[1.]]), np.array([[0.]]))
except ValueError as error:
    reject = str(error)
else:
    raise AssertionError("invalid cached weight unexpectedly reused")

# Independent column and output permutation check with a nonzero old prior.
h = sp.Matrix([[1, 2], [0, -1], [2, 1]])
f = sp.Matrix([[2, 0], [-1, 1], [1, 1]])
y = sp.Matrix([[1, -2], [2, 1], [0, 3]])
r, q = sp.Matrix([[2, 1], [1, 3]]), sp.Matrix([[3, -1], [-1, 2]])
w0, lam = sp.Matrix([[sp.Rational(1, 3), 0], [-1, sp.Rational(2, 5)]]), sp.Rational(2, 3)
p = sp.Matrix([[0, 1], [1, 0]])


def direct(hh, ff, yy, rr, qq, prior):
    x = hh.row_join(ff)
    reg = sp.diag(rr, qq)
    anchor = prior.col_join(sp.zeros(2, 2))
    return (x.T*x+lam*reg).inv()*(x.T*yy+lam*reg*anchor)


weight = direct(h, f, y, r, q, w0)
permuted = direct(h*p, f*p, y*p, p.T*r*p, p.T*q*p, p.T*w0*p)
assert permuted == sp.diag(p.T, p.T)*weight*p

# Exact duplication correction is a zero-anchor statement; extending it to an
# anchored objective also requires splitting the prior between known copies.
hh, yy = sp.Matrix([1, 2]), sp.Matrix([1, 3])
single = (hh.T*hh+sp.eye(1)).inv()*(hh.T*yy+sp.Matrix([1]))
xx = hh.row_join(hh)
naive_prior = (xx.T*xx+2*sp.eye(2)).inv()*(xx.T*yy+2*sp.ones(2, 1))
split_prior = (xx.T*xx+2*sp.eye(2)).inv()*(xx.T*yy+sp.ones(2, 1))
assert single[0] == sp.Rational(4, 3)
assert sum(naive_prior) == sp.Rational(3, 2)
assert sum(split_prior) == single[0]

print(json.dumps(dict(
    schema="hepta.circuit-growth.independent-boundary-review.v1",
    original_factory_nonfinite_output_reproduced=True,
    old_lower=fit.lower.tolist(), old_weight="+Infinity",
    downstream_extend_rejection=reject,
    consistent_column_target_prior_permutation=True,
    anchored_copy_caveat=dict(original=str(single[0]), duplicated_unsplit_prior=str(sum(naive_prior)),
                             duplicated_split_prior=str(sum(split_prior))),
    reran_benchmarks=False, production_adoption=False), sort_keys=True))
