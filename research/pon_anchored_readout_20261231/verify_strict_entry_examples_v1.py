"""Exact finite examples for readout entry; no model or dataset execution."""
from fractions import Fraction as F
import json

C = [(F(1), F(0)), (F(-3), F(1)), (F(0), F(2))]
v_ls = (F(-1, 41), F(24, 41))
v = (F(1), F(4))
alpha = F(1, 64)
dot = lambda a, b: sum((x * y for x, y in zip(a, b)), F())
linear_ls = [dot(c, v_ls) for c in C]
normal_left = [sum((dot(c, v_ls) * c[i] for c in C), F()) for i in range(2)]
normal_right = [sum((c[i] for c in C), F()) for i in range(2)]
assert normal_left == normal_right == [F(-2), F(3)]
assert linear_ls == [F(-1, 41), F(27, 41), F(48, 41)]
assert 10 * 5 - (-3) ** 2 == 41
linear = [dot(c, v) for c in C]
assert linear == [F(1), F(1), F(8)]
w = tuple(alpha * x for x in v)
norm = dot(w, w)
q = [norm - 2 * dot(c, w) for c in C]
assert q == [F(-111, 4096), F(-111, 4096), F(-1007, 4096)]
objectives = {}
for ridge in (F.from_float(1e-4), F.from_float(.01), F(1)):
    objective = sum(q, F()) / 3 + ridge * norm
    assert objective < 0
    objectives[str(ridge)] = str(objective)
assert sum(q, F()) / 3 + norm == F(-589, 6144)
B = min(F(1), F(1, 17), F(5, 51))
assert B / 4 < alpha <= B / 2
assert all(value <= -F(3, 2) * alpha * b for value, b in zip(q, linear))
# Exact finite simplex obstruction for a separate two-group example.
obstruction_crosses = [(F(1), F(0)), (F(-1), F(0))]
simplex = [F(1, 2), F(1, 2)]
assert sum(simplex, F()) == 1
assert all(sum((simplex[g] * obstruction_crosses[g][i] for g in range(2)), F()) == 0
           for i in range(2))
print(json.dumps({
    "schema": "readout-strict-entry-exact-examples-v1",
    "status": "PASS",
    "scope": "Synthetic rational mathematical examples only",
    "least_squares_normal_equations_exact": True,
    "least_squares_linear_terms": [str(x) for x in linear_ls],
    "strict_direction_linear_terms": [str(x) for x in linear],
    "candidate": [str(x) for x in w],
    "candidate_constraints": [str(x) for x in q],
    "ridge_objectives": objectives,
    "shared_dyadic_margin_exact": True,
    "separate_positive_entry_obstruction_exact": True,
    "model_forward_calls": 0,
    "training_calls": 0,
    "calibration_calls": 0,
    "frozen_R10_protocol_modified": False,
}, indent=2))
