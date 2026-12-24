"""Inspect saved toy tensors and exact small algebra; no model forward or fit."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import time
import numpy as np

ROOT = Path(__file__).resolve().parent
start_cpu, start_wall = time.process_time(), time.monotonic()
report = json.loads((ROOT / "execution/demo/report.json").read_text())
with np.load(ROOT / "execution/demo/original.npz", allow_pickle=False) as old, \
     np.load(ROOT / "execution/demo/updated.npz", allow_pickle=False) as new:
    tensor_audit = {}
    for key in old.files:
        a, b = old[key], new[key]
        assert a.shape == b.shape and a.dtype == b.dtype
        assert np.isfinite(a).all() and np.isfinite(b).all()
        tensor_audit[key] = dict(shape=list(a.shape), dtype=str(a.dtype),
            changed_coordinates=int(np.count_nonzero(a != b)),
            original_sha256=hashlib.sha256(a.tobytes()).hexdigest(),
            updated_sha256=hashlib.sha256(b.tobytes()).hexdigest(),
            original_all_zero=bool(np.all(a == 0)))
assert tensor_audit['w']['original_all_zero']
assert tensor_audit['w']['changed_coordinates'] == 128
assert tensor_audit['hidden_bias']['changed_coordinates'] == 0
assert tensor_audit['bias']['changed_coordinates'] == 0
trials = {x['recipe']: x for x in report['selection']['trials']}
paired = []
for lam in ['0.1', '1.0', '10.0']:
    for radius in ['0.25', '1.0']:
        a = trials['output_lambda' + lam + '_radius' + radius]
        b = trials['multilayer_lambda' + lam + '_radius' + radius]
        assert a['pair_loss'] == b['pair_loss'] and a['utility'] == b['utility']
        paired.append(dict(lambda_rel=lam, radius=radius,
            pair_loss_word_equal=True, utility_word_equal=True))

# Anisotropic positive definite quadratic, radius=1. These are exact rationals.
H = (F(1), F(4))
b = (F(3), F(16))
unconstrained = (F(3), F(4))
clipped = (F(3, 5), F(4, 5))
competitor = (F(7, 25), F(24, 25))
def norm2(x): return sum(t * t for t in x)
def objective(x):
    return sum(H[i] * x[i] ** 2 / 2 - b[i] * x[i] for i in range(2))
assert all(H[i] * unconstrained[i] == b[i] for i in range(2))
assert norm2(unconstrained) == 25
assert norm2(clipped) == norm2(competitor) == 1
assert objective(clipped) == F(-657, 50)
assert objective(competitor) == F(-17897, 1250)
assert objective(clipped) - objective(competitor) == F(736, 625)
penalty = F(5, 22)
G = (H[0] - penalty, H[1] - penalty)
assert min(G) > 0 and penalty == F(1, 10) * sum(G) / 2

out = dict(schema='weightloop-saved-result-and-exact-algebra-audit-v1',
    source_commit='cbd76b57e6ecfc0be0fda3c797146cb06e82f7be',
    model_forward_calls=0, parameter_fits=0, new_query_evaluations=0,
    saved_tensor_audit=tensor_audit, six_matching_scope_pairs=paired,
    hidden_directional_difference_exactly_zero_from_original_zero_output_weights=True,
    radial_clip_counterexample=dict(H_diagonal=list(map(str,H)),
        b=list(map(str,b)), unconstrained=list(map(str,unconstrained)),
        clipped=list(map(str,clipped)), feasible_competitor=list(map(str,competitor)),
        radius_squared='1', clipped_objective=str(objective(clipped)),
        competitor_objective=str(objective(competitor)),
        competitor_improvement=str(objective(clipped)-objective(competitor)),
        penalty_for_lambda_point_one=str(penalty),
        scope='generic helper quadratic, not an observed failure in the upstream demo'),
    CPU_seconds_before_output=time.process_time()-start_cpu,
    wall_seconds_before_output=time.monotonic()-start_wall)
path = ROOT / 'SAVED_RESULT_AND_ALGEBRA_AUDIT.json'
with path.open('x') as f:
    json.dump(out, f, indent=2, sort_keys=True)
    f.write('\n')
print(json.dumps(out, sort_keys=True))
