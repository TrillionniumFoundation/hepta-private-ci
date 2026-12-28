"""Saved-root interval algebra for the one observed J-priority endpoint.

No model, codec, transcendental, native or gradient routine is imported. Calling
this file is a NEW bounded arithmetic analysis, not an author-side metadata check.
The three corner evaluations and their independent source admission are required.
"""
from fractions import Fraction
import hashlib
import json

Q = 192
MAX_BYTES = 262144
MAX_BITS = 2048
KERNEL = 'f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773'
SOURCE = 'c5553365f1729a9258c71330e3a0d35027c75d36849156cb47e02e81aa89d076'
PROJECT_PIN = (19195, '8b689c5e92b2f0815432e1d53b4044382820de75747bc4db8b609390677c87cc')
TRIAL_PIN = (8548, 'ce9fe5f49eff5f92d87be2e555a31d187211069e633f6fc15c9dc7f004f60fc6')
NAMES = ('J_raw', 'H_T', 'H_I', 'H_A', 'H_V')
CORNERS = ('baseline', 'trial_control_baseline_hard', 'trial_actual')
EXPECTED = {'exp_intervals': 260, 'exp_points': 520, 'log_intervals': 96,
    'log_points': 192, 'ln2_series': 1, 'cubic_intervals': 8,
    'cubic_endpoint_steps': 3104, 'endpoint_rows': 2, 'endpoint_contexts': 6,
    'endpoint_C0': 8, 'ce_cells': 48, 'terminal_nodes': 18}


def _pairs(rows):
    out = {}
    for key, value in rows:
        if key in out:
            raise ValueError('Duplicate JSON key')
        out[key] = value
    return out


def _json(raw, expected=None):
    if type(raw) is not bytes or len(raw) > MAX_BYTES:
        raise ValueError('Bounded complete original JSON')
    if expected is not None and (len(raw), hashlib.sha256(raw).hexdigest()) != expected:
        raise ValueError('Exact already observed original; no substitute endpoint')
    def integer(word):
        if len(word) > 650:
            raise ValueError('Bounded JSON integer')
        return int(word)
    def reject(word):
        raise ValueError('Nonfinite JSON token: ' + word)
    # Decimal display fields are preserved as text. The actual scalar analysis
    # reads the independently saved binary64 words, never rounded display text.
    return json.loads(raw, object_pairs_hook=_pairs, parse_int=integer,
                      parse_float=lambda s: {'json_number_text': s}, parse_constant=reject)


def checked(x):
    if (type(x) is not Fraction
            or max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS):
        raise ValueError('Bounded exact dyadic arithmetic')
    if x.denominator & (x.denominator - 1):
        raise ValueError('Only binary-word/dyadic quantities in this analysis')
    return x


def saved(x):
    x = checked(x)
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}


def fraction(value):
    if type(value) is not dict or set(value) != {'numerator', 'denominator'}:
        raise ValueError('Exact saved rational shape')
    parts = []
    for name in ('numerator', 'denominator'):
        s = value[name]
        if type(s) is not str or not 1 <= len(s) <= 620:
            raise ValueError('Bounded original decimal integer')
        n = int(s)
        if str(n) != s:
            raise ValueError('Canonical original decimal integer')
        parts.append(n)
    n, d = parts
    if d <= 0:
        raise ValueError('Positive denominator')
    x = checked(Fraction(n, d))
    if saved(x) != value:
        raise ValueError('Reduced original rational')
    return x


def f64(word):
    if type(word) is not str or len(word) != 16:
        raise ValueError('One complete little-endian binary64 word')
    raw = bytes.fromhex(word)
    if raw.hex() != word:
        raise ValueError('Canonical lower-case hexadecimal word')
    bits = int.from_bytes(raw, 'little')
    sign, exponent, mantissa = (-1 if bits >> 63 else 1), (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError('Finite binary64 word only')
    if exponent:
        mantissa += 1 << 52
        power = exponent - 1023 - 52
    else:
        power = -1074
    return checked(Fraction(sign * mantissa * (1 << max(power, 0)), 1 << max(-power, 0)))


def interval(value):
    if type(value) is not dict or set(value) != {'dyadic192'}:
        raise ValueError('Original Q192 root interval')
    pair = value['dyadic192']
    if type(pair) is not list or len(pair) != 2:
        raise ValueError('Two signed endpoints')
    endpoints = []
    for s in pair:
        if type(s) is not str or not 1 <= len(s) <= 97:
            raise ValueError('384-bit signed endpoint text')
        n = int(s, 16)
        if format(n, 'x') != s or abs(n).bit_length() > 384:
            raise ValueError('Canonical bounded signed hexadecimal endpoint')
        endpoints.append(checked(Fraction(n, 1 << Q)))
    if endpoints[0] > endpoints[1]:
        raise ValueError('Ordered interval')
    return tuple(endpoints)


def sub(a, b):
    return checked(a[0] - b[1]), checked(a[1] - b[0])


def add(a, b):
    return checked(a[0] + b[0]), checked(a[1] + b[1])


def packed(a):
    return {'lo': saved(a[0]), 'hi': saved(a[1])}


def analyse(corner_originals, project_original, trial_original):
    """Five exact A/B/C enclosures; no causal dominance or adoption assertion."""
    if type(corner_originals) is not dict or tuple(corner_originals) != CORNERS:
        raise ValueError('Exactly the predeclared three ordered corners')
    project, trial = _json(project_original, PROJECT_PIN), _json(trial_original, TRIAL_PIN)
    if (project['source_manifest_sha256'] != SOURCE or trial['source_manifest_sha256'] != SOURCE
            or project['stage'] != 'project' or trial['stage'] != 'trial'
            or project['passed'] is not True or trial['passed'] is not True
            or project['proposal']['trial_W_words'] != trial['trial_W_words']):
        raise ValueError('Actual complete two stages and one shared-W candidate')
    corners = [_json(corner_originals[name]) for name in CORNERS]
    for name, item in zip(CORNERS, corners):
        if (item['schema'] != 'ndu.shared-W.saved-counterfactual.literal5.v1'
                or item['corner'] != name or item['kernel_manifest_sha256'] != KERNEL
                or item['evaluation_completed'] is not True or item['counts'] != EXPECTED
                or item['records_including_result'] != 138
                or item['actual_endpoint_or_model_adoption'] is not False):
            raise ValueError('Only a complete result of the fixed new mathematical corner')
    common = ('baseline_input_sha256', 'trial_input_sha256', 'all_original_source_bindings')
    if any(any(x[k] != corners[0][k] for k in common) for x in corners):
        raise ValueError('All corners use the identical two original literal inputs')
    original_slopes = project['proposal']['conditional_actual_delta_slopes']['exact_original_word_slopes']
    decision = trial['decision']
    if decision['columns'] != ['J', 'H_T', 'H_I', 'H_A', 'H_V'] or len(original_slopes) != 5:
        raise ValueError('Five saved original-word slopes and actual endpoint words')
    report = {}
    for index, name in enumerate(NAMES):
        v0, vh, v1 = (interval(x['values'][name]) for x in corners)
        old, new = f64(decision['before_words'][index]), f64(decision['after_words'][index])
        slope = fraction(original_slopes[index]['exact_fraction'])
        delta = checked(new - old)
        if delta != fraction(decision['exact_word_differences'][index]):
            raise ValueError('Original exact word-difference relation')
        actual = (delta, delta)
        A = sub(v1, vh)
        B = sub(sub(vh, v0), (slope, slope))
        C = sub(actual, sub(v1, v0))
        mismatch = checked(delta - slope)
        enclosure = add(add(A, B), C)
        if not enclosure[0] <= mismatch <= enclosure[1]:
            raise ArithmeticError('Exact telescoping identity must be enclosed')
        report[name] = {'actual_word_delta': saved(delta), 'saved_conditional_word_dot': saved(slope),
            'actual_minus_conditional_dot': saved(mismatch),
            'hard_atom_change_at_trial_controls': packed(A),
            'fixed_hard_control_step_minus_saved_dot': packed(B),
            'difference_of_F64_to_word_real_definition_gaps': packed(C),
            'sum_enclosure': packed(enclosure), 'telescoping_identity_enclosed': True,
            'curvature_only_interpretation_authorized': False}
    return {'schema': 'ndu.shared-W.three-corner-attribution.v1', 'columns': report,
        'corner_pins': {k: {'bytes': len(v), 'sha256': hashlib.sha256(v).hexdigest()}
                        for k, v in corner_originals.items()},
        'fixed_actual_sources': {'project': PROJECT_PIN, 'trial': TRIAL_PIN},
        'independent_literal_input_origin_admission': 'separate mandatory caller record',
        'new_model_native_codec_or_target_calls': 0,
        'new_exact_arithmetic_analysis': True, 'old_endpoint_decision_changed': False,
        'dominant_cause_identified_without_interval_separation': False,
        'real_generator_gradient_or_global_optimum_claimed': False}
