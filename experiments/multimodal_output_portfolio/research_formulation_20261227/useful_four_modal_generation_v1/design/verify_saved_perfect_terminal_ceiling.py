"""Bounded exact algebra on already returned scores; no model/C0/exp/log call."""
import ast
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULT = Path('/workspace/scratch/29c21622cfa1/root_missing_text_actual_v2/originals/RESULT.original.json')
RESULT_BYTES = 290444
RESULT_SHA = '001e5a0c7106a1a6c1b0863c3274b4ebf940a826ee1c3cc8a095462d1de76fd1'
DRIVER = Path('/workspace/scratch/29c21622cfa1/ndu_missing_text_hard_head_profile_v2/source/legacy/vendor/ndu_weighted_driver.py')

def ratio(x):
    if type(x) is not dict or set(x) != {'numerator', 'denominator'}:
        raise ValueError('Exact retained reduced Fraction')
    a, b = int(x['numerator']), int(x['denominator'])
    if b <= 0 or max(abs(a).bit_length(), b.bit_length()) > 4096:
        raise ValueError('Bounded positive denominator')
    value = F(a, b)
    if value.numerator != a or value.denominator != b:
        raise ValueError('Canonical retained fraction')
    return value

def out(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}

def identity(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

raw = RESULT.read_bytes()
if identity(raw) != {'bytes': RESULT_BYTES, 'sha256': RESULT_SHA}:
    raise ValueError('Complete retained RESULT identity')
d = json.loads(raw)
assert d['passed'] and d['source_manifest_sha256'] == '9a8a5a8c2d237d222bc414ee18f494d16e32af3012bc84a0d6a3b6bdb894e504'
assert d['published_commit'] == 'cac0feac43b44a59ddf8816d1a58485305353564'
driver_raw = DRIVER.read_bytes()
tree = ast.parse(driver_raw)
limits_nodes = [n for n in tree.body if isinstance(n, ast.Assign) and
    any(isinstance(t, ast.Name) and t.id == 'COEFFICIENT_LIMITS' for t in n.targets)]
assert len(limits_nodes) == 1
limits = ast.literal_eval(limits_nodes[0].value)
rho_min, cubic_min = F(1, 20), F(1, 50)
assert F.from_float(limits[0][0]) >= rho_min and F.from_float(limits[1][0]) >= cubic_min
assert limits[2][0] >= 0

def ceilings(ce, cr, entry_delta):
    assert 0 < ce < 1 and cr >= 0 and entry_delta > 0
    linear_raw = (1 - ce) / (1 + rho_min)
    linear_net = linear_raw - cr
    cubic_raw = F(15, 16)
    f_at_cubic_raw = (1 + rho_min) * cubic_raw + cubic_min * cubic_raw ** 3
    assert f_at_cubic_raw == F(8199, 8192)
    residual = f_at_cubic_raw - (1 - ce)
    assert residual > 0
    cubic_net = cubic_raw - cr
    return {'rho_min': out(rho_min), 'cubic_min': out(cubic_min),
        'emit_fee': out(ce), 'refine_fee': out(cr), 'entry_difference': out(entry_delta),
        'rho_only_raw_ceiling': out(linear_raw), 'rho_only_net_continuation_ceiling': out(linear_net),
        'rho_only_static_gross_threshold': out(linear_net + ce - entry_delta),
        'cubic_raw_strict_ceiling': out(cubic_raw), 'F_min_at_ceiling': out(f_at_cubic_raw),
        'perfect_terminal_rhs_upper': out(1 - ce), 'strict_endpoint_residual': out(residual),
        'cubic_net_strict_continuation_ceiling': out(cubic_net),
        'cubic_static_gross_threshold': out(cubic_net + ce - entry_delta)}, cubic_net

nominal, nominal_r = ceilings(F(9, 2000), F(18, 2000), F(1, 2000))
assert ratio(nominal['rho_only_net_continuation_ceiling']) == F(19721, 21000)
assert ratio(nominal['rho_only_static_gross_threshold']) == F(3961, 4200)
assert ratio(nominal['cubic_static_gross_threshold']) == F(373, 400)
assert F(5, 112) < F(189, 4000)

st = d['hard_scores']['shared_static']
strong = d['hard_scores']['strong_static']
assert len(st) == len(strong) == 1 and st[0]['key'] == strong[0]['key'] == []
assert st[0]['value'] == strong[0]['value'] and len(st[0]['value']) == 2
so, do = d['actual_objectives']['shared_static'], d['actual_objectives']['shared_dynamic']
assert so['owner_identity'] == do['owner_identity']
assert so['extra_root_fee'] == do['extra_root_fee']
assert so['emit_fee_f64'] == do['emit_fee_f64'] and so['refine_fee_f64'] == do['refine_fee_f64']
ce, cr = F.from_float(do['emit_fee_f64']), F.from_float(do['refine_fee_f64'])
rows = []
for i, saved in enumerate(st[0]['value']):
    qs = tuple(ratio(x) for x in saved['quality']['per_modality'])
    g = ratio(saved['gross_quality'])
    assert len(qs) == 4 and all(0 <= q <= 1 for q in qs) and qs[0] == 1
    assert g == sum(qs, F(0)) / 8 + min(qs) / 2
    assert g == ratio(saved['quality']['joint'])
    nominal_threshold = ratio(nominal['cubic_static_gross_threshold'])
    nominal_margin = g - nominal_threshold
    assert nominal_margin > F(1, 2000)
    delta = F.from_float(do['base_setup_copy_fee'][i]) - F.from_float(so['base_setup_copy_fee'][i])
    saved_ceiling, saved_r = ceilings(ce, cr, delta)
    saved_threshold = ratio(saved_ceiling['cubic_static_gross_threshold'])
    exact_margin = g - saved_threshold
    rounded_g = F.from_float(float(g))
    rounded_margin = rounded_g - saved_threshold
    assert exact_margin > delta > 0 and rounded_margin > delta
    # The following is the normalized-floor real-law Jensen bound, not an
    # outward evaluation of the recorded F64/log-word machine objective.
    stop_minus_perfect_refine = g - ce - saved_r
    floor_gap = delta + stop_minus_perfect_refine / 8
    assert stop_minus_perfect_refine > 0 and floor_gap > delta
    rows.append({'row': i, 'source_path': 'hard_scores.shared_static[0].value['+str(i)+']',
        'observation_identity': saved['observation_identity'], 'target_identity': saved['target_identity'],
        'emission_identity': saved['emission_identity'], 'static_per_modality': [out(q) for q in qs],
        'static_gross_exact': out(g), 'static_gross_F64_word': float(g).hex(),
        'nominal_gross_above_rho_only_threshold': out(g - ratio(nominal['rho_only_static_gross_threshold'])),
        'nominal_gross_above_cubic_threshold': out(nominal_margin),
        'nominal_uniform_dynamic_loss_lower_bound': out(F(1, 2000)),
        'saved_component_real_contract': saved_ceiling,
        'saved_exact_gross_above_cubic_threshold': out(exact_margin),
        'saved_F64_gross_word_above_cubic_threshold': out(rounded_margin),
        'saved_stop_minus_any_perfect_refine_lower_bound': out(stop_minus_perfect_refine),
        'saved_floor_real_law_dynamic_loss_lower_bound': out(floor_gap),
        'saved_component_real_uniform_dynamic_loss_lower_bound': out(delta),
        'scope': 'exact real comparison using saved fee components and exact gross (or its specified F64 word); normalized policy/innovation law; not global IEEE/log-mass enclosure'})

result = {'schema': 'ndu.perfect-terminal-ceiling.saved-proof.v1', 'passed': True,
    'input': {'path': str(RESULT), **identity(raw)}, 'driver_source': {'path': str(DRIVER), **identity(driver_raw)},
    'coefficient_lower_bound_source': 'COEFFICIENT_LIMITS and mandatory Coefficients.__post_init__ from frozen driver; this script does not execute that module',
    'nominal_contract': nominal, 'rows': rows,
    'saved_machine_observations_not_recomputed': {k: {n: d['actual_objectives'][k][n] for n in
        ('owner_identity', 'recursive_ndu', 'external_ce')} for k in ('base_static', 'shared_static', 'strong_static', 'shared_dynamic')},
    'proof_kind': 'exact Fraction inequalities and score algebra on prior immutable returns',
    'full_result_archive_verification_by_this_script': False,
    'new_candidate_imports_model_LP_native_C0_VJP_FD_codec_target_exp_log_calls': 0,
    'new_readonly_exact_algebra': True, 'source_mutations': 0,
    'old_static_comparator_must_be_recomputed_if_a_future_generator_changes_its_root_output': True,
    'no_dynamic_superiority_required_for_control_success': True}
output = ROOT / 'ACTUAL_PERFECT_TERMINAL_CEILING.json'
with output.open('xb') as f:
    f.write((json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)+'\n').encode())
print(json.dumps({'path': str(output), **identity(output.read_bytes()), 'passed': True,
    'nominal_cubic_threshold': '373/400', 'rows': [{'row': r['row'],
      'static_gross_display': float(ratio(r['static_gross_exact'])),
      'nominal_cubic_margin_display': float(ratio(r['nominal_gross_above_cubic_threshold'])),
      'saved_floor_gap_display': float(ratio(r['saved_floor_real_law_dynamic_loss_lower_bound']))} for r in rows]}, sort_keys=True))
