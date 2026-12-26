"""Small exact contracts for the unexecuted fresh E6/candidate holdout."""
from fractions import Fraction as F
import hashlib
import json
import math
import re

LABELS = ('e6', 'candidate')
LAWS = ('learned', 'independent')
COHORTS = ('iid', 'ood', 'pooled')
PAIRS = 1024
WORLDS = 2 * PAIRS
TAIL = F(1, 20)
MAX_BITS = 16384
MAX_ATOMS = 32768


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    need(type(raw) is bytes, 'EXACT_BYTES')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       allow_nan=False, ensure_ascii=False) + '\n').encode()


def bounded(value):
    need(type(value) is F and max(abs(value.numerator).bit_length(),
                                 value.denominator.bit_length()) <= MAX_BITS,
         'BOUNDED_EXACT_FRACTION')
    return value


def rational(text):
    need(type(text) is str and 0 < len(text) <= 10000
         and re.fullmatch(r'-?\d+(?:/[1-9]\d*)?', text) is not None,
         'FRACTION_STRING')
    value = bounded(F(text))
    need(str(value) == text, 'CANONICAL_REDUCED_FRACTION')
    return value


def exact_float(value):
    need(type(value) is float and math.isfinite(value), 'FINITE_PYTHON_FLOAT')
    return F(value)


def distribution_wire(value):
    need(set(value) == {'payoff', 'joint', 'mean', 'calls', 'fees', 'completion'},
         'COMPLETE_JOINT_AND_MARGINAL')
    return {'payoff': [[str(x), str(p)] for x, p in sorted(value['payoff'].items())],
            'joint': [[str(x), n, str(p)] for (x, n), p in sorted(value['joint'].items())],
            **{k: str(value[k]) for k in ('mean', 'calls', 'fees', 'completion')}}


def parsed_distribution(value, upper=F(3)):
    need(type(value) is dict and set(value) ==
         {'payoff', 'joint', 'mean', 'calls', 'fees', 'completion'}, 'DISTRIBUTION_FIELDS')
    need(type(upper) is F and -1 <= upper <= 3, 'LOSS_UPPER_BOUND')
    need(type(value['payoff']) is list and 0 < len(value['payoff']) <= MAX_ATOMS
         and type(value['joint']) is list and 0 < len(value['joint']) <= MAX_ATOMS,
         'BOUNDED_COMPLETE_DISTRIBUTION')
    payoff, joint = {}, {}
    for row in value['payoff']:
        need(type(row) is list and len(row) == 2, 'PAYOFF_ROW')
        x, p = map(rational, row)
        need(-upper <= x <= 1 and 0 < p <= 1 and x not in payoff, 'PAYOFF_SUPPORT')
        payoff[x] = p
    for row in value['joint']:
        need(type(row) is list and len(row) == 3 and type(row[1]) is int
             and 1 <= row[1] <= 7, 'JOINT_ROW_AND_CALLS')
        x, n, p = rational(row[0]), row[1], rational(row[2])
        need(-upper <= x <= 1 and 0 < p <= 1 and (x, n) not in joint, 'JOINT_SUPPORT')
        joint[x, n] = p
    need(sum(joint.values(), F()) == sum(payoff.values(), F()) == 1, 'UNIT_MASS')
    marginal = {}
    for (x, unused), p in joint.items():
        marginal[x] = bounded(marginal.get(x, F()) + p)
    need(marginal == payoff, 'EXACT_JOINT_PAYOFF_MARGINAL')
    mean, calls, fees, completion = (rational(value[k]) for k in
                                    ('mean', 'calls', 'fees', 'completion'))
    need(mean == sum((x * p for x, p in payoff.items()), F())
         and calls == sum((n * p for (x, n), p in joint.items()), F())
         and 0 <= fees <= upper - 1 and 0 <= completion <= 1,
         'EXACT_MEAN_CALLS_AND_AUXILIARY_RANGES')
    return {'payoff': payoff, 'joint': joint, 'mean': mean, 'calls': calls,
            'fees': fees, 'completion': completion}


def conditional_cvar(payoff):
    """Exact tiny/per-world utility only; never average this as pooled CVaR."""
    need(type(payoff) is dict and payoff and sum(payoff.values(), F()) == 1,
         'UNIT_PAYOFF_PMF')
    remaining, loss = TAIL, F()
    for x in sorted(payoff):
        mass = min(remaining, payoff[x])
        need(mass >= 0, 'NONNEGATIVE_TAIL_MASS')
        loss += -x * mass
        remaining -= mass
        if not remaining:
            break
    need(remaining == 0, 'COMPLETE_WORST_FIVE_PERCENT')
    return loss / TAIL
