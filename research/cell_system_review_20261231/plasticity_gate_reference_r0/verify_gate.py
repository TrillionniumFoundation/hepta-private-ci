"""One deterministic exact qualification of finite gate counterexamples."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

from mistake_gate_exact import encode, gate_law, label_rows, moments, risk, updated_risk

started = time.monotonic()
out = Path(sys.argv[1])
if out.exists():
    raise FileExistsError('original result must remain intact')
checks = []


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    checks.append(dict(name=name, passed=True))


p, q = F(1, 4), F(2, 5)
full = gate_law(p, q, F(1), F(1))
error_only = gate_law(p, q, F(0), F(1))
weighted = gate_law(p, q, F(1, 4), F(1), importance=True)
full_m, error_m, weighted_m = map(moments, (full, error_only, weighted))
check('current-error-only gate reverses the expected Brier gradient',
      full_m['mean'] == F(3, 10) and error_m['mean'] == F(-3, 10))
at_optimum = moments(gate_law(p, p, F(0), F(1)))
check('calibrated optimum is not stationary for the current-error-only gate',
      at_optimum['mean'] == F(-3, 8) and 2 * (p - p) == 0)
check('fresh-label expected one-step risks retain bias and variance',
      risk(p, q) == F(21, 100)
      and updated_risk(p, q, F(1, 10), full) == F(1047, 5000)
      and updated_risk(p, q, F(1, 10), error_only) == F(1113, 5000))
check('positive-propensity correction preserves mean and changes update count',
      weighted_m['mean'] == full_m['mean']
      and weighted_m['expected_selected_updates'] == F(7, 16)
      and weighted_m['second'] == F(57, 25)
      and weighted_m['variance'] == F(219, 100))
check('unbiased sparse gradient can worsen loss at the same learning rate',
      updated_risk(p, q, F(1, 10), weighted) == F(1119, 5000) > risk(p, q))
check('separately chosen finite step controls this example variance',
      updated_risk(p, q, F(1, 50), weighted) == F(26139, 125000) < risk(p, q)
      and 2 * (q - p) * weighted_m['mean'] / weighted_m['second'] == F(3, 76))

grid = []
for p0 in (F(1, 5), F(1, 4), F(1, 2), F(3, 4), F(4, 5)):
    for q0 in (F(1, 10), F(1, 4), F(2, 5), F(3, 5), F(3, 4), F(9, 10)):
        for inclusion in (F(1, 8), F(1, 4), F(1, 2), F(1)):
            rows = gate_law(p0, q0, inclusion, F(1), importance=True)
            m = moments(rows)
            direct_mean = 2 * (q0 - p0)
            direct_second = (1 - p0) * (2 * q0) ** 2 + p0 * (2 * (q0 - 1)) ** 2
            expected_extra = sum(mass * (1 / (F(1) if error else inclusion) - 1) * g * g
                                 for mass, label, g, error in label_rows(p0, q0))
            assert m['mean'] == direct_mean
            assert m['variance'] == direct_second - direct_mean * direct_mean + expected_extra
            rate = F(1, 100)
            analytic_risk = risk(p0, q0) - rate * direct_mean ** 2 + rate * rate * m['second']
            assert updated_risk(p0, q0, rate, rows) == analytic_risk
            grid.append(dict(p=p0, q=q0, correct_inclusion=inclusion, moments=m,
                             post_update_risk=analytic_risk))
check('all 120 exact conditional laws satisfy mean variance and fresh-risk identities', len(grid) == 120)
try:
    gate_law(p, q, F(0), F(1), importance=True)
except ValueError:
    zero_rejected = True
else:
    zero_rejected = False
check('zero propensity cannot recover a discarded nonzero gradient', zero_rejected)

# A fixed gradient of one, selected with probability one quarter. Its selected
# inverse-propensity value is four. A magnitude cap of two changes its mean.
clip_mean = F(1, 4) * min(F(4), F(2))
check('clipping after inverse-propensity weighting changes its expectation', clip_mean == F(1, 2))

shared_values = []
for theta in (F(-1), F(-1, 2), F(0), F(1, 2), F(1)):
    value = ((theta - 1) ** 2 + (theta + 1) ** 2) / 2
    assert value == theta * theta + 1
    shared_values.append(dict(theta=theta, risk=value))
check('context-specific heads require an explicit cost advantage',
      min(row['risk'] for row in shared_values) == 1
      and F(0) + F(1, 4) < F(1)
      and F(0) + F(5, 4) > F(1))

record = dict(schema='hepta.plasticity-gate.exact-reference.r0', status='passed',
              checks=checks, summary_check_count=len(checks), exact_grid_cases=len(grid),
              example=dict(p=p, q=q, baseline_risk=risk(p, q), full=full_m,
                           current_error_only=error_m, importance_weighted=weighted_m,
                           original_laws=dict(full=full, error_only=error_only, weighted=weighted),
                           high_rate=F(1, 10), low_rate=F(1, 50)),
              grid=grid, clipped_mean=clip_mean, shared_context_values=shared_values,
              source_sha256={name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                             for name in ('mistake_gate_exact.py', 'verify_gate.py')},
              wall_seconds_before_result=time.monotonic() - started,
              random_draws=0, model_forward_calls=0, scientific_samples=0, HIA_native_calls=0,
              owner_adoptions=0, external_paper_reproduced=False,
              scope='Finite mathematical counterexamples and conditional inclusion identities only; no deployment or continual-learning benchmark.')
out.write_text(json.dumps(encode(record), sort_keys=True, indent=2) + '\n')
print(json.dumps(dict(status=record['status'], checks=len(checks), exact_grid_cases=len(grid), random_draws=0)))
