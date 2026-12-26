"""One predeclared scalar comparison, exclusively from saved PMF bytes."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import zipfile
import codec_pmf
import core

LAWS = ('learned_exact', 'archived_independent')
LABELS = ('safe', 'global', 'e6')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def readq(value):
    if 'exact' in value:
        value = value['exact']
    n, d = value['numerator_hex'], value['denominator_hex']
    core.need(type(n) is str and type(d) is str and len(n) <= 16385 and len(d) <= 16384,
              'RATIONAL_ENCODING_SIZE')
    q = F(int(n, 16), int(d, 16))
    core.need(format(q.numerator, 'x') == n and format(q.denominator, 'x') == d,
              'CANONICAL_RATIONAL')
    return q


def execute(directory, pins, result, phase):
    directory = Path(directory)
    raw = {}
    for name, expected in pins['files'].items():
        body = (directory/name).read_bytes()
        core.need(pin(body) == expected, 'INPUT_PIN')
        raw[name] = body
    bundle = json.loads(raw['BUNDLE_MANIFEST.json'])['files']
    prior = json.loads(raw['PRIOR_Q48_CANDIDATE.json'])
    certified = json.loads(raw['PRIOR_Q32_CANDIDATE.json'])
    old_result = json.loads(raw['PRIOR_Q32_RESULT.json'])
    lp = json.loads(raw['LP_RESULT.json'])
    audit = json.loads(raw['LP_SAVED_AUDIT.json'])
    duals = json.loads(raw['LP_DUAL_SCALARS.json'])
    core.need(lp['completed'] is True and audit['completed'] is True and old_result['completed'] is True,
              'SAVED_COMPLETENESS')
    core.need(pin(raw['LP_RESULT.json']) == audit['original_result'], 'LP_AUDIT_BINDING')
    core.need(duals['original_result_sha256'] == pin(raw['LP_RESULT.json'])['sha256'], 'DUAL_BINDING')
    core.need(prior['policy_hashes'] == certified['policy_hashes'], 'SAME_OLD_POLICY_FAMILY')
    for label in LABELS:
        name = label+'.policy'
        core.need(len(raw[name]) == 396 and pin(raw[name]) == bundle[name]
                  and pin(raw[name])['sha256'] == prior['policy_hashes'][label], 'COMPLETE_POLICY_IDENTITY')
    with zipfile.ZipFile(directory/'OLD_MIX_INPUT.private.zip') as z:
        names = {law+'_'+label+'.bin' for law in LAWS for label in LABELS}
        core.need(set(z.namelist()) == names, 'OLD_MIX_INPUT_MEMBERS')
        for law in LAWS:
            for label in LABELS:
                name = law+'_'+label+'.pmf.bin'
                core.need(pin(raw[name]) == bundle[name]
                          and raw[name] == z.read(law+'_'+label+'.bin'), 'BYTE_IDENTICAL_OLD_PMFS')
    for label in ('safe', 'e6'):
        name = 'learned_exact_'+label+'.pmf.bin'
        core.need(pin(raw[name]) == lp['input_pins'][name], 'SAME_LP_PRIMARY_INPUT')
    result['old_input_identity'] = {'six_PMFS_byte_identical': True,
        'three_396_byte_policy_tables_identical': True, 'policy_hashes': prior['policy_hashes'],
        'old_Q48_k': prior['integer_k'], 'old_Q32_certified_k': certified['integer_k']}
    phase('DECODE_SAVED_PMFS', {'saved_PMF_decodes': [0, 6]})
    data = {(law, label): codec_pmf.pmf(raw[law+'_'+label+'.pmf.bin'])
            for law in LAWS for label in LABELS}
    result['counts']['saved_PMF_decodes'] = 6
    phase('EXACT_ENDPOINT_SCALARS', {'endpoint_statistics': [0, 6]})
    stats = {key: core.statistics(*item) for key, item in data.items()}
    result['counts']['endpoint_statistics'] = 6
    primary_safe, primary_global, parent = (stats[LAWS[0], label] for label in LABELS)
    core.need(primary_safe['J'] == readq(lp['predeclared_safe_lower'])
              and primary_safe['J'] == readq(audit['fixed_primary_safe_lower']), 'SAME_FIXED_LOWER')
    core.need(all(parent[k] == readq(lp['budgets'][k]) for k in ('mean', 'risk', 'calls')),
              'SAME_PRIMARY_BUDGETS')
    upper = readq(lp['known_law_upper'])
    core.need(upper == readq(audit['known_law_upper']), 'SAME_UPPER')
    phase('ONE_PREDECLARED_CONTINUOUS_RATIO', {'ratios': [0, 1]})
    q = core.touching_ratio(primary_safe, primary_global, parent['risk'])
    result['counts']['new_continuous_ratios'] = 1
    secant = core.secant(primary_safe, primary_global)
    floor_k = (q*(1 << 48)).numerator//(q*(1 << 48)).denominator
    result['ratio'] = {'exact': q, 'Q48_floor_k': floor_k,
        'Q48_floor_equals_old': floor_k == prior['integer_k'],
        'continuous_minus_old_Q48': q-F(prior['integer_k'], 1 << 48),
        'continuous_minus_old_Q32': q-F(certified['integer_k'], 1 << 48),
        'new_weight_or_runtime_parameter_bytes': 0}
    phase('FIXED_RATIO_TWO_LAW_ALGEBRA', {'mixture_statistics': [0, 2]})
    reports = {}
    for law in LAWS:
        mixed = core.mixture(data[law, 'safe'], data[law, 'global'], q)
        m = core.statistics(*mixed)
        s, g, p = (stats[law, label] for label in LABELS)
        for key in ('mean', 'calls', 'hinge', 'net', 'F_eta1'):
            core.need(m[key] == (1-q)*s[key]+q*g[key], 'AFFINE_MIXTURE_IDENTITY')
        gate = core.gate(m, p)
        candidate_tail = core.tail_threshold(mixed[0], core.ETA)
        safe_tail = core.tail_threshold(data[law, 'safe'][0], core.ETA)
        parent_tail = core.tail_threshold(data[law, 'e6'][0], parent['risk'])
        parent_max = max(-r for r in data[law, 'e6'][0])
        if candidate_tail['valid']:
            core.need(m['risk'] == core.ETA+20*m['hinge'] and m['J'] == m['F_eta1'],
                      'CANDIDATE_TAIL_IDENTITY')
        reports[law] = {'parent': p, 'safe': s, 'global': g, 'candidate': m,
            'candidate_eta1': candidate_tail, 'safe_eta1': safe_tail,
            'parent_common_max_loss': parent_max == parent['risk'],
            'parent_at_primary_C': parent_tail, 'gate_vs_E6': gate,
            'delta_J_vs_safe': m['J']-s['J'],
            'risk_slack_vs_E6': p['risk']-m['risk']}
        result['counts']['mixture_statistics'] += 1
    result['laws'] = reports
    common_candidate = all(x['candidate_eta1']['valid'] for x in reports.values())
    common_parent = all(x['parent_common_max_loss'] and x['parent_at_primary_C']['valid']
                        for x in reports.values())
    endpoints_pass = all(all(x['gate_vs_E6'].values()) for x in reports.values())
    result['all_theta'] = {'theta_definition': 'theta*learned_exact+(1-theta)*archived_independent',
        'fixed_q_only': True, 'candidate_common_eta1': common_candidate,
        'parent_common_max_loss_C': common_parent, 'both_endpoint_four_gates': endpoints_pass,
        'all_theta_four_gates_proved': common_candidate and common_parent and endpoints_pass,
        'relative_safe_J_crossing': core.crossing(reports[LAWS[1]]['delta_J_vs_safe'],
                                                reports[LAWS[0]]['delta_J_vs_safe'])}
    phase('OLD_Q32_SAVED_IDENTITY_AND_CERTIFICATE_COMPARISON', {'old_metric_SHA_checks': [0, 8]})
    old_q = F(certified['integer_k'], 1 << 48)
    core.need(0 <= old_q <= q, 'OLD_Q32_NOT_INSIDE_CHECKED_INTERVAL')
    for law in LAWS:
        s, g = stats[law, 'safe'], stats[law, 'global']
        core.need(reports[law]['candidate_eta1']['valid'] and reports[law]['safe_eta1']['valid'],
                  'COMMON_TAIL_INTERVAL_REQUIRED_FOR_OLD_REFERENCE')
        vals = {key: (1-old_q)*s[key]+old_q*g[key] for key in ('mean', 'calls', 'hinge', 'net')}
        vals['CVaR'] = 1+20*vals['hinge']
        vals['J'] = vals['net']-vals['CVaR']/4
        for key in ('mean', 'calls', 'CVaR', 'J'):
            core.need(codec_pmf.record(vals[key])['sha256']
                      == old_result['metrics'][law]['selected'][key]['sha256'], 'OLD_Q32_METRIC_IDENTITY')
            result['counts']['old_metric_SHA_checks'] += 1
    certificates = audit['certificates']
    core.need(len(certificates) == 8 and len({x['ordinal'] for x in certificates}) == 8,
              'ORIGINAL_EIGHT_CERTIFICATES')
    eta1 = [x for x in certificates if F(x['eta']) == 1]
    others = [x for x in certificates if F(x['eta']) != 1]
    core.need(len(eta1) == 1 and len(others) == 7, 'ETA1_PRESENT')
    other_checks = [{'ordinal': x['ordinal'], 'eta': F(x['eta']),
                     'upper_le_safe': readq(x['chosen_upper']) <= primary_safe['J']}
                    for x in others]
    expected_counts = {'ETA_ABOVE_RISK_CAP': 84, 'PRUNED_BY_FIXED_SAFE_LOWER': 184,
                       'CERTIFIED_RESIDUAL_CORRECTED_UPPER': 8}
    core.need(audit['eta_status_counts'] == lp['eta_status_counts'] == expected_counts, 'FULL_MENU_IDENTITY')
    result['eta_reduction'] = {'reused_complete_menu': 276, 'reused_status_counts': expected_counts,
        'seven_other_certificates': other_checks,
        'all_improvement_over_safe_confined_to_eta1': all(x['upper_le_safe'] for x in other_checks)}
    selected = reports[LAWS[0]]['candidate']
    dual1 = [x for x in duals['records'] if F(x['eta']) == 1]
    core.need(len(dual1) == 1, 'OLD_ETA1_SCALAR_DUAL')
    u_saved = F(dual1[0]['budget_duals_mean_calls_hinge'][2])
    result['support_line'] = {**secant, 'saved_eta1_extra_hinge_dual': u_saved,
        'difference_from_saved_extra_dual': secant['extra_budget_dual']-u_saved,
        'value_if_other_policies_were_below_line': secant['common_old_policy_value']
            +secant['extra_budget_dual']*(parent['risk']-1)/20-F(1, 4),
        'all_policy_Bellman_upper_proved': False, 'new_Bellman_dispatch': False}
    core.need(result['support_line']['value_if_other_policies_were_below_line'] == selected['F_eta1'],
              'SECANT_BOUND_CANDIDATE_EQUALITY')
    result['comparison'] = {'certified_LP_upper': upper, 'old_safe_lower': primary_safe['J'],
        'continuous_old_family_value': selected['J'], 'remaining_gap': upper-selected['J'],
        'candidate_equals_LP_upper': upper == selected['J'],
        'candidate_four_primary_gates': all(reports[LAWS[0]]['gate_vs_E6'].values())}
    result['counts']['saved_certificate_scalar_comparisons'] = 8
    result['input_pins'] = pins['files']
    result['completed'] = True
    phase('COMPLETE')
