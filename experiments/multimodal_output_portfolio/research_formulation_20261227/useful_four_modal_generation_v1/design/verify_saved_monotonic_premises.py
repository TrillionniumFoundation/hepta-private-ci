"""Read-only exact algebra on prior returns; no model or transcendental call."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NEW = Path('/workspace/scratch/29c21622cfa1/root_missing_text_actual_v2/originals/RESULT.original.json')
OLD = Path('/workspace/scratch/29c21622cfa1/repo_audit_actor72_g_readonly_v1/full_readback_originals/SAVED_PAYOFF_WORDS.json')
PINS = {
    'new': (290444, '001e5a0c7106a1a6c1b0863c3274b4ebf940a826ee1c3cc8a095462d1de76fd1'),
    'old': (22651, '5b4bdbf75125c53177e116f3e1a9ce8be07bd42d63b43354ced9ad970a77506b'),
}


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, name):
    raw = path.read_bytes()
    size, sha = PINS[name]
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError('Complete immutable saved input: ' + name)
    return json.loads(raw), {'path': str(path), **identity(raw)}


def fraction(x):
    if type(x) is not dict or set(x) != {'numerator', 'denominator'}:
        raise TypeError('Canonical saved Fraction')
    a, b = int(x['numerator']), int(x['denominator'])
    if b <= 0 or max(abs(a).bit_length(), b.bit_length()) > 4096:
        raise ValueError('Bounded reduced Fraction')
    value = F(a, b)
    if value.numerator != a or value.denominator != b:
        raise ValueError('Canonical Fraction words')
    return value


def out(x):
    return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}


def path(value):
    if type(value) is not list or len(value) > 2:
        raise TypeError('Complete path of at most two refinements')
    result = []
    for pair in value:
        if type(pair) is not list or len(pair) != 2 or pair[0] not in (1, 2) or pair[1] not in (-1, 1):
            raise ValueError('Physical action/sign path')
        result.append(tuple(pair))
    return tuple(result)


new, new_pin = read(NEW, 'new')
old, old_pin = read(OLD, 'old')
assert new['passed'] is True
assert new['published_commit'] == 'cac0feac43b44a59ddf8816d1a58485305353564'
assert new['source_manifest_sha256'] == '9a8a5a8c2d237d222bc414ee18f494d16e32af3012bc84a0d6a3b6bdb894e504'
assert new['original_G_status'] == old['original_G_status'] == 'FAILED'
assert old['original_G_exit_code'] == 1 and len(old['rows']) == 2
edges = tuple((a, s) for a in (1, 2) for s in (-1, 1))
paths = {(), *((e,) for e in edges), *((e, f) for e in edges for f in edges)}
new_scores = {path(row['key']): row['value'] for row in new['hard_scores']['shared_dynamic']}
assert set(new_scores) == paths and len(new_scores) == 21
compared = [row for row in new['comparison']['records'] if row['mode'] == 'shared_dynamic']
assert len(compared) == 1
assert compared[0]['exact_pointwise_quality_comparison_reference'] == 'base_dynamic'
gains = {path(row['key']): row['value'] for row in compared[0]['exact_quality_changes']}
assert set(gains) == paths
rows = []
for i, old_row in enumerate(old['rows']):
    prior = {path(row['path']): fraction(row['external_net_reward']) for row in old_row['terminals']}
    assert set(prior) == paths
    for p in sorted(paths, key=lambda p: (len(p), p)):
        score = new_scores[p][i]
        fees = score['fees']
        assert fees['mode'] == 'dynamic' and fees['depth'] == len(p)
        assert fees['abstract_path_units'] == 16 + 18 * len(p)
        copy = F(fees['visible_sample_count'], 1 << 24)
        fee = F(16 + 18 * len(p), 2000) + F(1, 1024) + copy
        assert fraction(fees['copy_fee']) == copy
        assert fraction(fees['setup_fee']) == F(1, 1024)
        assert fraction(fees['operation_fee']) == F(16 + 18 * len(p), 2000)
        assert fraction(fees['external_total_fee']) == fee
        # The old payoff table stores gross minus this same frozen terminal
        # tariff. The unchanged fee/target contract is inherited from its
        # admitted original producer and the new text-only source, not inferred
        # by this reader from output values or targets.
        old_g = prior[p] + fee
        qs = tuple(fraction(x) for x in score['quality']['per_modality'])
        new_g = fraction(score['gross_quality'])
        assert len(qs) == 4 and all(0 <= q <= 1 for q in qs) and qs[0] == 1
        assert new_g == sum(qs, F(0)) / 8 + min(qs) / 2
        assert new_g == fraction(score['quality']['joint'])
        assert fraction(score['external_net_reward']) == new_g - fee
        assert 0 <= old_g < new_g <= 1
        assert gains[p][i]['row'] == i
        delta = new_g - old_g
        assert delta == fraction(gains[p][i]['exact_joint_gain'])
        rounded_delta = F.from_float(float(new_g)) - F.from_float(float(old_g))
        assert rounded_delta > 0
        rows.append({'row': i, 'context_id': old_row['context_id'], 'path': [list(e) for e in p],
            'old_gross_recovered_from_original_net_and_unchanged_fee': out(old_g),
            'new_exact_gross': out(new_g), 'exact_gross_gain': out(delta),
            'rounded_gross_word_gain': out(rounded_delta), 'exact_terminal_fee': out(fee),
            'original_target_identity': score['target_identity'],
            'original_observation_identity': score['observation_identity'],
            'new_emission_identity': score['emission_identity']})

base = new['actual_objectives']['base_dynamic']
shared = new['actual_objectives']['shared_dynamic']
fee_fields = ('base_setup_copy_fee', 'extra_root_fee', 'emit_fee_f64', 'refine_fee_f64', 'row_fixed_fee')
for key in fee_fields:
    assert base[key] == shared[key]
assert base['whole_box_diagnostics'] == shared['whole_box_diagnostics']
diagnostics = []
lo, hi, width = F(-7, 20), F(1), F(27, 20)
assert len(base['whole_box_diagnostics']) == 10
for block in base['whole_box_diagnostics']:
    assert len(block['value']) == 2
    for i, item in enumerate(block['value']):
        assert tuple(map(fraction, item['common_box_exact'])) == (lo, hi)
        pm = fraction(item['normalized_min_mass'])
        dx = fraction(item['delta_x'])
        mass = fraction(item['raw_mass'])
        left = fraction(item['left'])
        right = fraction(item['right'])
        margin = fraction(item['strictly_positive_margin'])
        A = right / (2 * width)
        assert 0 < pm <= F(1, 2) and dx != 0 and mass > 0
        assert F(1, 10) <= A <= F(1, 4)
        assert left == pm * dx * dx and margin == left - right > 0
        assert item['whole_box_child_monotonic_sufficient'] is True
        diagnostics.append({'node_action': block['key'], 'row': i, 'normalized_min_mass': out(pm),
            'delta_x': out(dx), 'raw_mass': out(mass), 'A_saved_word_recovered': out(A),
            'exact_positive_derivative_gate_margin': out(margin)})
assert len(rows) == 42 and len(diagnostics) == 20
ce = F.from_float(shared['emit_fee_f64'])
cr = F.from_float(shared['refine_fee_f64'])
rho = F(1, 20)
refine_lo = lo / (1 + rho) - cr
refine_hi = hi / (1 + rho) - cr
emit_lo, emit_hi = -ce, 1 - ce
assert lo < min(refine_lo, emit_lo) <= max(refine_hi, emit_hi) < hi

result = {'schema': 'ndu.missing-text.strict-gain.saved-premises.v1', 'passed': True,
    'inputs': {'new_success_RESULT': new_pin, 'original_G_readonly_payoffs': old_pin},
    'exact_gross_rows_checked': 42, 'strict_gross_rows': len(rows),
    'distinct_whole_box_gates_checked': 20, 'equal_diagnostic_records_across_old_new': 40,
    'unchanged_fee_fields': list(fee_fields), 'rows': rows, 'whole_box_gates': diagnostics,
    'normalized_real_law_invariant_interval': {'box': [out(lo), out(hi)],
        'emit_bounds': [out(emit_lo), out(emit_hi)],
        'refine_bounds_from_monotonicity_and_rho_min': [out(refine_lo), out(refine_hi)],
        'strict_lower_slack': out(min(refine_lo, emit_lo) - lo),
        'strict_upper_slack': out(hi - max(refine_hi, emit_hi))},
    'minimum_exact_gross_gain': out(min(fraction(row['exact_gross_gain']) for row in rows)),
    'proof_contract': {
        'fixed_physical_states_law_driver_actor_and_target_law': 'Inherited text-only source/provenance contract; no fresh target or state replay here',
        'strict_real_recursive_gain': 'Proved for the common normalized real-law model; for raw saved finite log weights additionally requires all real old/new children in the certified common box',
        'actual_saved_logword_real_mass_enclosures_generated_here': False,
        'saved_F64_children_are_not_real_recursive_root_enclosures': True,
        'quantitative_real_gain_2pow24_claimed': False,
        'global_IEEE_generation_enclosure_claimed': False,
        'prior_G_FAILED_unchanged': True},
    'execution_scope': {'readonly_exact_Fraction_arithmetic': True, 'candidate_imports': 0,
        'new_C0_native_model_LP_VJP_FD_codec_targets_exp_log_tanh_calls': 0,
        'new_source_or_old_result_mutations': 0}}
output = ROOT / 'ACTUAL_MONOTONIC_GAIN_PREMISES.json'
with output.open('xb') as handle:
    handle.write((json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode())
print(json.dumps({'path': str(output), **identity(output.read_bytes()), 'passed': True,
    'strict_gross_rows': len(rows), 'distinct_whole_box_gates': len(diagnostics),
    'minimum_exact_gross_gain': result['minimum_exact_gross_gain']}, sort_keys=True))
