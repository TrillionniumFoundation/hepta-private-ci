"""Standard-library arithmetic review; no scientific run or model import.

Decimal exp/ln are a separate numerical cross-check, not a replacement for the
analytic outward-enclosure proof in NUMERICAL_REVIEW_ZH.md.
"""
import hashlib
import importlib.util
import json
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

AUDIT = Path(__file__).with_name('audit_s32.py')
spec = importlib.util.spec_from_file_location('arithmetic_under_review', AUDIT)
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)
checks = []

def check(name, ok):
    checks.append({'name': name, 'passed': bool(ok)})
    assert ok, name

def D(value):
    return Decimal(value.numerator) / Decimal(value.denominator)

def contains(bounds, value):
    return D(bounds[0]) <= value <= D(bounds[1])

with localcontext() as ctx:
    ctx.prec = 180
    for value in (F(-1), F(-1, 3), F(-1, 128), F(0), F(1, 128), F(1, 3), F(1)):
        lo, hi = api.exp_minus(value)
        check('exp independent Decimal ' + str(value),
              contains((F(lo, api.SCALE), F(hi, api.SCALE)), (-D(value)).exp()))
    for value in (F(1, 3), F(1, 2), F(1), F(3, 2), F(3)):
        lo, hi = api.logarithm(value)
        check('log independent Decimal ' + str(value),
              contains((F(lo, api.SCALE), F(hi, api.SCALE)), D(value).ln()))
    examples = [((1, F(-1)), (1, F(1))),
                ((1, F(0)), (3, F(1))),
                ((511, -F(1, 1 << 33)), (513, F(1, 1 << 33)))]
    for i, law in enumerate(examples):
        partition = sum(Decimal(n) * (-D(r)).exp() for n, r in law) / sum(n for n, _ in law)
        bounds = api.ce_enclosure(law)
        check('weighted CE independent Decimal ' + str(i), contains(bounds, -partition.ln()))
    mixed = api.ce_enclosure(((1, F(0)), (3, F(1))))
    check('mixture CE is strictly below mean of deterministic CEs', mixed[1] < F(3, 4))
    symmetric = api.ce_enclosure(((1, F(-1)), (1, F(1))))
    check('symmetric negative-risk CE between -1 and 0', -1 < symmetric[0] <= symmetric[1] < 0)

base = ((1, F(-1, 4)), (3, F(1, 4)))
shift = F(1, 8)
bounds = api.ce_enclosure(base)
shifted = api.ce_enclosure(tuple((n, r + shift) for n, r in base))
check('cash-translation identity enclosed', shifted[0] - bounds[1] <= shift <= shifted[1] - bounds[0])

# Exact closed-form counterexample to the OLD optional rounding-containment test.
reward, epsilon = F(1, 1 << 33), F(1, 1 << 33)
quantized_reward = F(round(reward * (1 << 32)), 1 << 32)
u = api.ce_enclosure(((1, reward),))
q = api.ce_enclosure(((1, quantized_reward),))
check('one-atom true CE equals reward', u[0] <= reward <= u[1])
check('ties-to-even Q32 error exactly half ulp', quantized_reward == 0 and reward == epsilon)
legacy_containment = u[0] >= q[0] - epsilon and u[1] <= q[1] + epsilon
check('old containment has a false alarm at a legitimate tie', not legacy_containment)
check('correct necessary interval consistency at tie', u[0] <= q[1] + epsilon and u[1] >= q[0] - epsilon)

result = {'schema': 'independent-arithmetic-review-examples-v1', 'model_execution': False,
          'frozen_model_imports': False,
          'audit_script_sha256_at_check': hashlib.sha256(AUDIT.read_bytes()).hexdigest(),
          'checks': checks, 'passed': all(c['passed'] for c in checks),
          'legacy_q32_example': {'reward': str(reward), 'quantized_reward': str(quantized_reward),
                                'upper_excess': str(u[1] - reward),
                                'legacy_containment': legacy_containment},
          'scope': 'Closed-form identities and 180-digit Decimal diagnostics; analytic proof separate.'}
destination = Path(__file__).with_suffix('.json')
destination.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))
