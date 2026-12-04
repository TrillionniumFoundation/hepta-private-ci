"""Exact counterexample to unconditional skill retention, not a model benchmark.

Uses only Python's standard library. Does not import or execute SkillVec code.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import resource
import struct
import sys
import time


def matrix(rows):
    return [[F(x) for x in row] for row in rows]


def transpose(a):
    return [list(row) for row in zip(*a)]


def mul(a, b):
    assert len(a[0]) == len(b)
    return [[sum((x * y for x, y in zip(row, col)), F(0))
             for col in transpose(b)] for row in a]


def add(a, b):
    assert len(a) == len(b) and len(a[0]) == len(b[0])
    return [[x + y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def sse(a, b):
    return sum(((x - y) ** 2 for ar, br in zip(a, b)
                for x, y in zip(ar, br)), F(0))


def plain(a):
    if isinstance(a, F):
        return str(a)
    if isinstance(a, list):
        return [plain(x) for x in a]
    return a


def f32(x):
    return struct.unpack('!f', struct.pack('!f', x))[0]


started = time.perf_counter()
cpu_started = time.process_time()
checks = []


def check(name, condition):
    assert condition, name
    checks.append(name)


# The common-input subspace is e1; the two tasks have disjoint inputs e2/e3.
p = matrix([[1], [0], [0]])
r = matrix([[0, 0, 0], [0, 1, 0], [0, 0, 1]])
q1, q2 = matrix([[1], [0]]), matrix([[0], [1]])
c1 = matrix([[0, 1, 3], [0, 0, 0]])
c2 = matrix([[0, 0, 0], [0, 3, 1]])
x1, x2 = matrix([[0], [1], [0]]), matrix([[0], [0], [1]])
y1, y2 = q1, q2
zero = matrix([[0], [0]])

for name, q, c in [('skill1', q1, c1), ('skill2', q2, c2)]:
    check(name + '_orthonormal_output', mul(transpose(q), q) == [[F(1)]])
    check(name + '_annihilates_common_input', mul(c, p) == zero)
    check(name + '_is_its_own_projected_mean', mul(mul(q, transpose(q)), mul(c, r)) == c)

check('outputs_are_mutually_orthogonal', mul(transpose(q1), q2) == [[F(0)]])
check('skill1_fits_own_action', mul(c1, x1) == y1)
check('skill2_fits_own_action', mul(c2, x2) == y2)
combined = add(c1, c2)
check('combined_still_protects_common_input', mul(combined, p) == zero)
pred1, pred2 = mul(combined, x1), mul(combined, x2)
check('combined_reverses_task1_argmax', pred1[1][0] > pred1[0][0])
check('combined_reverses_task2_argmax', pred2[0][0] > pred2[1][0])
baseline_loss = sse(zero, y1) + sse(zero, y2)
combined_loss = sse(pred1, y1) + sse(pred2, y2)
check('baseline_total_sse_two', baseline_loss == 2)
check('combined_total_sse_eighteen', combined_loss == 18)
check('combined_worse_than_base', combined_loss > baseline_loss)

# This is a supplied mathematical routing rule, not a learned production router.
gated1, gated2 = mul(c1, x1), mul(c2, x2)
check('explicit_input_conditional_selection_fits_both', sse(gated1, y1) + sse(gated2, y2) == 0)
minor_det = combined[0][1] * combined[1][2] - combined[0][2] * combined[1][1]
check('sum_has_rank_two_nonzero_minor', minor_det == -8)

# Embedding these integer coordinates as Q24 is exact within the stated Cell
# magnitude bound, including after the proposed addition; no native Cell is run.
q24 = 1 << 24
check('integer_weights_within_q24_eight_bound', all(abs(x) <= 8 for row in combined for x in row))
check('integer_scores_within_q24_eight_bound', all(abs(x) <= 8 for a in (pred1, pred2) for row in a for x in row))
check('q24_outputs_exact', [[int(v * q24) for v in row] for row in pred1] == [[q24], [3 * q24]])

# Real-arithmetic order independence alone does not imply float32 identity.
left = f32(f32(f32(1 << 24) + f32(1)) + f32(-(1 << 24)))
right = f32(f32(f32(1 << 24) + f32(-(1 << 24))) + f32(1))
check('float32_left_zero', left == 0.0)
check('float32_right_one', right == 1.0)

result = {
    'schema': 'hepta.projected-skill-composition.exact-counterexample.v1',
    'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'checks': checks,
    'check_count': len(checks),
    'common_input': plain(p), 'skill1': plain(c1), 'skill2': plain(c2),
    'combined': plain(combined), 'prediction1': plain(pred1), 'prediction2': plain(pred2),
    'baseline_total_sse': str(baseline_loss), 'combined_total_sse': str(combined_loss),
    'sum_rank_two_minor': str(minor_det),
    'float32_association_results': [left, right],
    'wall_seconds': time.perf_counter() - started,
    'cpu_seconds': time.process_time() - cpu_started,
    'process_peak_rss_kib_linux': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    'python_version': sys.version,
    'third_party_source_executed': False, 'model_training_or_inference': False,
    'gpu_used': False,
    'not_claimed': ['Paper result replication', 'Native Cell or HIA execution',
                    'Measured LLM efficacy', 'A production learned router',
                    'That all projected skill combinations fail'],
}
path = Path(__file__).with_name('SKILL_COMPOSITION_EXACT_RESULTS.json')
with path.open('x') as stream:
    json.dump(result, stream, indent=2, sort_keys=True)
    stream.write('\n')
print(json.dumps({k: result[k] for k in ('check_count', 'wall_seconds', 'cpu_seconds',
                                      'process_peak_rss_kib_linux')}))
