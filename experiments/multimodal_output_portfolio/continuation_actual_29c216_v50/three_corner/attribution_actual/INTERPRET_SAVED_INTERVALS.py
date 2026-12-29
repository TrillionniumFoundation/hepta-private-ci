"""Exact postprocessing of the completed attribution; no corner/core replay."""
from pathlib import Path
from fractions import Fraction
from decimal import Decimal, localcontext
import hashlib
import json

ROOT = Path(__file__).resolve().parent
RAW = (ROOT / 'actual_decoded/RESULT.json').read_bytes()
assert len(RAW) == 9297
assert hashlib.sha256(RAW).hexdigest() == 'e2bc9d40f0b09fbd1d5bfebc247e7098fa45e713d50aa664bc0dcdb0248cd3f9'
DATA = json.loads(RAW)

def fraction(v):
    return Fraction(int(v['numerator']), int(v['denominator']))

def pair(v):
    lo, hi = fraction(v['lo']), fraction(v['hi'])
    assert lo <= hi
    return lo, hi

def exact(v):
    return {'numerator': str(v.numerator), 'denominator': str(v.denominator)}

def scientific(v):
    with localcontext() as context:
        context.prec = 17
        return format(Decimal(v.numerator) / Decimal(v.denominator), '.12E')

def description(p):
    lo, hi = p
    return {'lo': exact(lo), 'hi': exact(hi),
            'display_midpoint': scientific((lo + hi) / 2),
            'display_width': scientific(hi - lo),
            'strict_sign': 'positive' if lo > 0 else 'negative' if hi < 0 else 'contains_zero'}

def minabs(p):
    return max(Fraction(0), p[0], -p[1])

def maxabs(p):
    return max(abs(p[0]), abs(p[1]))

rows = {}
for name in ('J_raw', 'H_T', 'H_I', 'H_A', 'H_V'):
    row = DATA['columns'][name]
    dot = fraction(row['saved_conditional_word_dot'])
    delta = fraction(row['actual_word_delta'])
    a = pair(row['hard_atom_change_at_trial_controls'])
    b = pair(row['fixed_hard_control_step_minus_saved_dot'])
    c = pair(row['difference_of_F64_to_word_real_definition_gaps'])
    lower, upper = sum(p[0] for p in (a, b, c)), sum(p[1] for p in (a, b, c))
    assert lower <= delta - dot <= upper
    fixed_hard = dot + b[0], dot + b[1]
    real_endpoint = fixed_hard[0] + a[0], fixed_hard[1] + a[1]
    others = maxabs(b) + maxabs(c)
    rows[name] = {
        'dot': exact(dot), 'dot_display': scientific(dot),
        'actual_word_delta': exact(delta), 'actual_word_delta_display': scientific(delta),
        'A': description(a), 'B': description(b), 'C': description(c),
        'A_minabs_strictly_exceeds_B_maxabs_plus_C_maxabs': minabs(a) > others,
        'dominance_margin_exact': exact(minabs(a) - others),
        'A_to_B_plus_C_minimum_ratio_display': scientific(minabs(a) / others) if others else None,
        'fixed_hard_control_step': description(fixed_hard),
        'declared_real_endpoint_step': description(real_endpoint),
        'positive_fixed_hard_to_negative_actual_reversal_proved': fixed_hard[0] > 0 and real_endpoint[1] < 0,
        'identity_enclosure_rechecked': True,
    }

answer = {
    'schema': 'ndu.root.attribution-interval-interpretation.v1',
    'input': {'bytes': len(RAW), 'sha256': hashlib.sha256(RAW).hexdigest()},
    'scope': 'exact rational comparisons of saved intervals; decimal strings are display only',
    'new_corner_or_interval_kernel_calls': 0,
    'new_model_native_codec_target_calls': 0,
    'original_normal_analysis_calls_unchanged': 1,
    'old_decisions_changed': False,
    'rows': rows,
}
path = ROOT / 'INTERPRETATION.json'
raw = (json.dumps(answer, sort_keys=True, ensure_ascii=True, separators=(',', ':')) + '\n').encode()
if path.exists():
    assert path.read_bytes() == raw
else:
    path.write_bytes(raw)
for name, row in rows.items():
    print(name, 'delta=' + row['actual_word_delta_display'], 'dot=' + row['dot_display'],
          'A=' + row['A']['display_midpoint'], 'B=' + row['B']['display_midpoint'],
          'C=' + row['C']['display_midpoint'],
          'A_dominance=' + str(row['A_minabs_strictly_exceeds_B_maxabs_plus_C_maxabs']),
          'ratio=' + str(row['A_to_B_plus_C_minimum_ratio_display']),
          'fixed_hard_sign=' + row['fixed_hard_control_step']['strict_sign'])
print('REPORT', len(raw), hashlib.sha256(raw).hexdigest())
