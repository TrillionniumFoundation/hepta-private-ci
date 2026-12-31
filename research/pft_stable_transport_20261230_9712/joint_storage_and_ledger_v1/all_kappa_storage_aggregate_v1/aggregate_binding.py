"""Semantic binding of immutable public audits; no arrays or core invocation."""
from fractions import Fraction as F
import math
import re

ARTIFACTS = {'analytic', 'analytic_manifest', 'candidate_manifest', 'coefficients',
             'global_public', 'global_witness', 'input', 'input_manifest', 'strict_public', 'strict_witness'}
NORMS = {'a0', 'a1', 'v', 'w', 'parent_body', 'parent_head'}
ACTUAL_UNIFORM_SHA = '9921cd4933d1c6078b28798e2eb15994d4d54f5f84fd6657098ecc00e55ff75f'
ACTUAL_KAPPA_SHA = '4232482833d6dce91fc0ba373821d9e0798f4a561cdec231e4bcaf0bcb3fe20d'
ACTUAL_GAIN_SHA = 'b52c0b825526eb32be953212bdc7dc62976281c6007b583aaa7c9761b1e486de'
CORE_SHA = 'a5359a2785967aeef6ec09ca9105af91db4a2df5d762ddf4b1f08bd8139581b8'
STORAGE_THEORY_SHA = '7ac94c91a063dfe60fe22f3d752d5515ad8c90d2e39813395d2fb5c5686d7198'
MAX_BITS = 16384


class BindingError(ValueError):
    pass


def need(ok, message, work):
    work['semantic_checks_attempted'] += 1
    if not ok:
        raise BindingError(message)
    work['semantic_checks_completed'] += 1


def exact(record, work):
    work['exact_records_attempted'] += 1
    if type(record) is not dict or not {'numerator_hex', 'denominator_hex'} <= set(record):
        raise BindingError('exact rational record required')
    ns, ds = record['numerator_hex'], record['denominator_hex']
    if any(type(x) is not str or len(x) > 4100 or not re.fullmatch(r'-?0x[0-9a-f]+', x) for x in (ns, ds)):
        raise BindingError('bounded lowercase hexadecimal rational required')
    n, d = int(ns, 16), int(ds, 16)
    if d <= 0 or hex(n) != ns or hex(d) != ds:
        raise BindingError('noncanonical rational syntax')
    if max(abs(n).bit_length(), d.bit_length()) > MAX_BITS or math.gcd(n, d) != 1:
        raise BindingError('noncanonical or oversized rational')
    q = F(n, d)
    work['exact_records_completed'] += 1
    return q


def sha(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def ledger(document, work):
    entries = document['file_audit']['file_read_ledger']
    need(type(entries) is list and len(entries) <= 300, 'bounded source ledger required', work)
    out = {}
    for entry in entries:
        alias = entry['alias']
        need(type(alias) is str and len(alias) < 200 and alias not in out, 'source ledger alias duplicated/invalid', work)
        need(all(entry[k] is True for k in ['attempted', 'completed', 'identity_qualified']), 'source ledger incomplete', work)
        need(sha(entry['sha256']) and type(entry['python_read_bytes']) is int and entry['python_read_bytes'] >= 0,
             'source ledger identity invalid', work)
        out[alias] = (entry['python_read_bytes'], entry['sha256'])
    for alias in list(out):
        if alias.startswith('post:'):
            need(alias[5:] in out and out[alias[5:]] == out[alias], 'source pre/post identity mismatch', work)
    return out


def common_input_binding(uniform, kappa, protocol, work):
    need(uniform['schema'] == 'hepta.uniform-storage.public-result.v1' and uniform['status'] == 'bounded_frozen_storage_family', 'uniform result not successful', work)
    need(kappa['schema'] == 'hepta.kappa-domination.public-result.v1' and kappa['status'] == 'domination_violated', 'domination failure evidence missing', work)
    u, k = uniform['file_audit'], kappa['file_audit']
    for doc, audit in [(uniform, u), (kappa, k)]:
        need(doc['audit_calls_attempted'] == doc['audit_calls_completed'] == 1 and audit['status'] == 'completed', 'upstream completed audit count missing', work)
        need(doc['source_request_bindings_unchanged'] is True and audit['completed'] is True and audit['used_arrays_unchanged'] is True,
             'upstream source/data binding incomplete', work)
        need(audit['post_binding_attempted'] is True and audit['post_binding_completed'] is True,
             'upstream post binding incomplete', work)
        need(audit['finite_pipeline_candidate_evidence_bound'] is True, 'finite candidate provenance missing', work)
        need(audit['candidate_constructions'] == 0 and audit['model_forwards'] == 0 and audit['optimizer_calls'] == 0,
             'unexpected upstream activity', work)
        need(set(audit['artifact_sha256']) == ARTIFACTS and all(sha(x) for x in audit['artifact_sha256'].values()), 'ten-artifact roster invalid', work)
    expected = protocol['expected']
    need(sha(u['parent_id']) and u['parent_id'] == k['parent_id'] == expected['parent_id'], 'parent identity mismatch', work)
    need(u['artifact_sha256'] == k['artifact_sha256'] == expected['artifact_sha256'], 'ten-artifact identity mismatch', work)
    need(u['original_base_selected_norms_not_effective_head'] is True, 'parent/effective head distinction missing', work)
    need(k['exact_cross_gram_and_head_square_recomputed'] is True and k['physical_head_mapping_inherited_from_bound_construction_and_strict'] is True,
         'domination geometry provenance incomplete', work)
    need(k['old_ideal_lower_transferred_to_all_feasible_kappa'] is False and k['all_kappa_ideal_lower'] is None,
         'failed domination was incorrectly promoted', work)
    output, dom = u['output'], k['output']
    need(output['dimensions'] == expected['dimensions'], 'geometry dimensions mismatch', work)
    need(set(output['squared_norms']) == NORMS and set(expected['squared_norms']) == NORMS, 'six-norm roster mismatch', work)
    norms = {name: exact(output['squared_norms'][name], work) for name in sorted(NORMS)}
    frozen_norms = {name: exact(expected['squared_norms'][name], work) for name in sorted(NORMS)}
    need(norms == frozen_norms and all(q >= 0 for q in norms.values()) and norms['v'] > 0 and norms['w'] > 0, 'six exact norm identities mismatch', work)
    U, uc, Lh = (exact(output[key], work) for key in ['candidate_energy', 'candidate_u', 'ideal_global_lower'])
    need(U == exact(expected['candidate_energy'], work) and uc == exact(expected['candidate_u'], work), 'candidate U/u mismatch', work)
    need(U >= 0 and 0 < uc <= 1 and Lh >= 0, 'candidate/lower domain invalid', work)
    need(Lh == exact(k['old_selector_ideal_lower'], work), 'old selector lower identity mismatch', work)
    need(u['ideal_lower_inherited_from_bound_solver'] is True and u['stored_candidate_energy_inherited_from_bound_strict_witness'] is True,
         'old ideal/candidate energy provenance missing', work)
    need(exact(dom['c'], work) == norms['w'], 'head-square c identity mismatch', work)
    domain = dom['scope']
    need(exact(domain['left'], work) == 0 and exact(domain['right'], work) == 1 and domain['has_positive_u'] is True and domain['full_positive_domain_covered'] is True,
         'domination evidence does not cover full positive u domain', work)
    need(dom['gvv_zero_energy_independent'] is False and dom['all_energy_lines_dominated'] is False and dom['minimal_selector_is_joint_optimal_on_domain'] is False,
         'domination status contradicted', work)
    counts = dom['work']
    V, total = counts['violating_columns'], counts['input_columns']
    need(type(V) is int and type(total) is int and 0 < V <= total and V == expected['violating_columns'] and total == expected['total_columns'],
         'violating-column identity mismatch', work)
    need(total == output['dimensions']['selected'] == k['private_column_count'] == k['private_energy_line_count'], 'column roster mismatch', work)
    need(counts['dominated_columns'] + V == total and counts['columns_completed'] == counts['energy_lines_completed'] == counts['hulls_completed'] == total,
         'domination coverage incomplete', work)
    need(counts['critical_points_attempted'] == counts['critical_points_completed'] and counts['positive_witnesses_attempted'] == counts['positive_witnesses_completed'] == V,
         'domination critical/witness work incomplete', work)
    slack = exact(dom['global_minimum_slack'], work)
    need(slack < 0, 'violated domination requires negative exact slack', work)
    ul, kl = ledger(uniform, work), ledger(kappa, work)
    common = set(ul) & set(kl)
    need(len(common) == expected['shared_ledger_bindings'] and all(ul[a] == kl[a] for a in common), 'shared source ledger mismatch', work)
    for alias in ['original:freeze', 'global:freeze', 'strict:freeze']:
        need(alias in common and 'post:' + alias in common, 'shared source freeze missing', work)
    for alias in ARTIFACTS - {'input'}:
        need(alias in common and ul[alias][1] == u['artifact_sha256'][alias], 'artifact ledger does not bind declared identity', work)
    need('input' in ul and ul['input'][1] == u['artifact_sha256']['input'], 'uniform input archive identity absent', work)
    return {'u_audit': u, 'k_audit': k, 'norms': norms, 'U': U, 'uc': uc, 'Lh': Lh,
            'g': norms['v'], 'slack': slack, 'V': V, 'total': total, 'common_count': len(common)}


def gain_op(operation, x, y, work):
    work['gain_arithmetic_attempted'] += 1
    value = x * y if operation == 'mul' else x - y
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    work['gain_max_fraction_bits_observed'] = max(work.get('gain_max_fraction_bits_observed', 0), bits)
    if bits > MAX_BITS:
        raise BindingError('gain rational operation bit cap exceeded')
    work['gain_arithmetic_completed'] += 1
    return value


def validate(uniform, kappa, gain, protocol, work):
    common = common_input_binding(uniform, kappa, protocol, work)
    u, k = common['u_audit'], common['k_audit']
    need(gain['schema'] == 'hepta.all-kappa-ideal.aggregate-gain-bound.v1' and gain['status'] == 'completed',
         'gain correction result incomplete', work)
    need(gain['source_and_input_identities_unchanged'] is True and gain['source_before'] == gain['source_after'],
         'gain correction source identity changed', work)
    need(set(gain['inputs']) == {'uniform', 'kappa'}, 'gain input roster mismatch', work)
    for role in ['uniform', 'kappa']:
        need(gain['inputs'][role]['bytes'] == protocol['inputs'][role]['bytes'] and
             gain['inputs'][role]['sha256'] == protocol['inputs'][role]['sha256'], 'gain input identity mismatch: ' + role, work)
    need(gain['parent_id'] == u['parent_id'] and gain['artifact_sha256'] == u['artifact_sha256'],
         'gain parent/artifact identity mismatch', work)
    need(gain['inherited_provenance_bindings'] == u['inherited_provenance_bindings'] == k['inherited_provenance_bindings'] == protocol['expected']['inherited_provenance_bindings'],
         'gain inherited provenance coverage mismatch', work)
    need(gain['dimensions'] == protocol['expected']['dimensions'] and set(gain['squared_norms']) == NORMS,
         'gain dimension/six-norm roster mismatch', work)
    need({name: exact(gain['squared_norms'][name], work) for name in sorted(NORMS)} == common['norms'],
         'gain exact norm identity mismatch', work)
    need(exact(gain['candidate_energy'], work) == common['U'] and exact(gain['candidate_u'], work) == common['uc'],
         'gain candidate U/u mismatch', work)
    scope = gain['scope']
    need(exact(scope['left'], work) == 0 and exact(scope['right'], work) == 1 and
         scope['has_positive_u'] is True and scope['full_positive_domain_covered'] is True,
         'gain full positive domain absent', work)
    need(gain['ideal_lower_scope'] == 'all_feasible_kappa' and
         gain['formula'] == 'L_all = max(0, L_h - g * V * max(0,-s)^2)', 'gain formula/scope declaration mismatch', work)
    for key in ['original_domination_passed', 'original_unmodified_lower_transfer_valid',
                'whole_model_optimality_claimed', 'all_F32_parameter_optimality_claimed']:
        need(gain[key] is False, 'gain invalid promotion flag: ' + key, work)
    for key in ['additive_corrected_full_positive_domain_lower_valid', 'requires_sealed_same_geometry_audits_and_gain_theorem',
                'finite_pipeline_candidate_evidence_inherited']:
        need(gain[key] is True, 'gain required proof condition absent: ' + key, work)
    need(all(type(gain[key]) is int and gain[key] == 0 for key in ['new_candidates', 'NPZ_reads', 'model_forwards', 'optimizer_calls', 'packet_decodes']),
         'gain unexpected scientific activity', work)
    need(type(gain['V']) is int and gain['V'] == common['V'] and gain['total_columns'] == common['total'] and
         gain['dominated_columns'] + gain['V'] == common['total'], 'gain column-count identity mismatch', work)
    need(exact(gain['g'], work) == common['g'] and exact(gain['s'], work) == common['slack'] and
         exact(gain['L_h'], work) == common['Lh'], 'gain g/slack/old-lower identity mismatch', work)
    mapping = {'calculation': 'gain_source', 'theory': 'gain_theory', 'independent_review': 'gain_review'}
    need(set(gain['source_before']) == set(mapping), 'gain proof/source roster mismatch', work)
    for role, alias in mapping.items():
        record, spec = gain['source_before'][role], protocol['sources'][alias]
        need(record['bytes'] == spec['bytes'] and record['sha256'] == spec['sha256'], 'gain proof/source identity mismatch: ' + role, work)
    need(gain['work']['rational_operations_attempted'] == gain['work']['rational_operations_completed'] == 5,
         'gain original rational evaluation incomplete', work)
    deficit = gain_op('sub', F(0), common['slack'], work)
    weighted_count = gain_op('mul', common['g'], F(common['V']), work)
    deficit_sq = gain_op('mul', deficit, deficit, work)
    correction = gain_op('mul', weighted_count, deficit_sq, work)
    lower = max(F(0), gain_op('sub', common['Lh'], correction, work))
    need(deficit == exact(gain['maximum_deficit'], work) and correction == exact(gain['gain_upper'], work) and
         lower == exact(gain['L_all'], work), 'exact gain formula inconsistent with declared lower', work)
    params = {'d': protocol['expected']['dimensions']['feature'], 'm': protocol['expected']['dimensions']['selected'],
              'norms': common['norms'], 'U': common['U'], 'uc': common['uc'], 'L_all': lower}
    report = {'same_parent_id': u['parent_id'], 'ten_artifact_sha256': u['artifact_sha256'],
              'shared_source_ledger_identities_verified': common['common_count'],
              'six_exact_norms_verified': common['norms'], 'candidate_energy_verified': common['U'],
              'candidate_u_verified': common['uc'], 'ideal_scope': 'all real 0<u<=1 and all kappa>=h(u)',
              'scope_derived_from_exact_domain_and_gain_theorem_not_label_only': True,
              'gain_inputs_verified': {role: {'bytes': protocol['inputs'][role]['bytes'], 'sha256': protocol['inputs'][role]['sha256']} for role in ['uniform', 'kappa']},
              'proof_sources_verified': gain['source_before'], 'violating_columns': common['V'],
              'total_columns': common['total'], 'g': common['g'], 's': common['slack'], 'L_h': common['Lh'],
              'maximum_deficit': deficit, 'gain_upper_recomputed': correction, 'L_all_recomputed': lower,
              'original_domination_passed': False, 'original_unmodified_lower_transfer_valid': False,
              'candidate_in_same_finite_pipeline_evidence_inherited': True,
              'source_theorem_proof_acceptance_is_inherited_not_reproved_by_JSON_validation': True}
    return params, report
