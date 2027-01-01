"""Synthetic exact arithmetic only; no empirical candidate selection."""
from fractions import Fraction as F
import json


def mm(a, b):
    return [[sum(x*y for x, y in zip(row, col)) for col in zip(*b)] for row in a]


def add(a, b):
    return [[x+y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def sub(a, b):
    return [[x-y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def norm2(a):
    return sum(x*x for row in a for x in row)


def choice(row):
    return max(range(len(row)), key=row.__getitem__)


old = [[F(2), F(0)], [F(0), F(2)]]
delta = [[-F(1, 6), F(1, 6)], [-F(1, 6), F(1, 6)]]
new = add(old, delta)
protected = [[F(1), F(0)], [F(0), F(1)]]
labels = [0, 1]
train = [[F(1), F(1)]]
residual = [[-F(1, 2), F(1, 2)]]
rho = F(1, 2)
before = mm(protected, old)
after = mm(protected, new)
old_margins = [row[y]-row[1-y] for row, y in zip(before, labels)]
new_margins = [row[y]-row[1-y] for row, y in zip(after, labels)]
r_squared = min((1-rho)**2*m**2/(2*norm2([h])) for h, m in zip(protected, old_margins))
zero_objective = norm2(residual)/2
edited_residual = sub(mm(train, delta), residual)
edited_objective = (norm2(edited_residual)+norm2(delta))/2
stationarity = add(mm(list(map(list, zip(*train))), edited_residual), delta)
unseen = [[F(6, 5), F(1)]]
checks = {
    "protected_features_full_rank": protected[0][0]*protected[1][1]-protected[0][1]*protected[1][0] == 1,
    "exact_logit_changes_nonzero": norm2(mm(protected, delta)) > 0,
    "positive_old_margins": old_margins == [F(2), F(2)],
    "inside_feasible_ball": norm2(delta) == F(1, 9) < r_squared == F(1, 2),
    "protected_margins": new_margins == [F(5, 3), F(7, 3)] and all(a >= rho*b for a, b in zip(new_margins, old_margins)),
    "protected_argmax_retained": [choice(row) for row in after] == labels,
    "objective_strictly_improves": edited_objective == F(1, 12) < zero_objective == F(1, 4),
    "stationarity_exact": norm2(stationarity) == 0,
    "target_choice_changes": choice(mm(train, old)[0]) == 0 and choice(mm(train, new)[0]) == 1,
    "unprotected_regression_possible": choice(mm(unseen, old)[0]) == 0 and choice(mm(unseen, new)[0]) == 1,
}
assert all(checks.values()), checks
print(json.dumps({
    "schema": "protected-margin-exact-controls-v1",
    "scope": "synthetic exact arithmetic only",
    "checks": checks,
    "objective_before": str(zero_objective),
    "objective_after": str(edited_objective),
    "protected_margins_after": list(map(str, new_margins)),
    "edit_norm_squared": str(norm2(delta)),
    "feasible_ball_radius_squared": str(r_squared),
    "unprotected_before": list(map(str, mm(unseen, old)[0])),
    "unprotected_after": list(map(str, mm(unseen, new)[0])),
}, indent=2))
