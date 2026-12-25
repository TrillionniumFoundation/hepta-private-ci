"""True Bellman proposal at one saved price and at most one secant verification."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'reused'))
import graph_core as graph
import risk_core as risk
import input_loader
import qualification_initial as qualification
from evidence_io import Evidence, CutWriter, pin, public_values


def interrupt(signum, frame):
    raise TimeoutError('FROZEN_RESOURCE_SIGNAL_%d' % signum)


def run(out, identity):
    started_cpu, started_wall = time.process_time(), time.monotonic()
    evidence = Evidence(out, identity)
    result = evidence.summary
    counts = defaultdict(int)
    result['counts'] = counts
    result['policy_PMF_completed_exact'] = 0
    result['policy_PMF_call_interval'] = [0, 0]
    result['pricing_DP_completed_exact'] = 0
    result['pricing_DP_call_interval'] = [0, 0]
    result['initial_pricing_DP_completed_exact'] = 0
    result['initial_pricing_DP_call_interval'] = [0, 0]
    result['verification_pricing_DP_completed_exact'] = 0
    result['verification_pricing_DP_call_interval'] = [0, 0]
    result['conditional_plan'] = {'proposals': 1, 'new_policy_PMF_maximum': 2,
                                 'new_exact_pricing_DP_maximum': 2, 'new_LP': 0}

    def phase(name, active=None):
        result['phase'], result['active_work'] = name, active
        result['worker_CPU_window'] = time.process_time()-started_cpu
        result['worker_wall_window'] = time.monotonic()-started_wall
        evidence.flush()

    def reserve():
        if time.process_time()-started_cpu >= 27:
            raise TimeoutError('CLEANUP_RESERVE')

    try:
        graph.need(sys.flags.optimize == 0 and sys.platform == 'linux'
                   and len(os.sched_getaffinity(0)) == 1, 'EXACT_SINGLE_CPU_ENVIRONMENT')
        result['environment'] = {'Python': sys.version, 'affinity': sorted(os.sched_getaffinity(0)),
                                 'dependencies': 'Python standard library only', 'optimize': sys.flags.optimize}
        phase('ANALYTIC_QUALIFICATION', {'synthetic_groups': [0, 7], 'refusals': [0, 4],
                                        'actual_Hepta_operations': [0, 0]})
        qresult = qualification.run()
        graph.need(len(qresult['analytic_groups']) == 7 and len(qresult['refusals']) == 4,
                   'QUALIFICATION_COMPLETE')
        evidence.store('QUALIFICATION.json', qresult)
        counts['analytic_groups_completed'], counts['synthetic_refusals_completed'] = 7, 4
        phase('SOURCE_AND_SAVED_INPUTS', {'old_artifact_decodes_unknown': True, 'new_DP': [0, 0]})
        pins = json.loads((ROOT/'INPUT_PINS.json').read_bytes())
        raw = input_loader.read_all(ROOT/'inputs', pins)
        data = input_loader.load_primary(ROOT/'inputs', pins, raw, counts)
        result['graph'] = graph.validate(data['nodes'], actual=True)
        joint_support = {(reward, n['tick']+1) for n in data['nodes'] for reward in (-n['fee'], 1-n['fee'], -1-n['fee'])}
        graph.need(len(joint_support) <= 1188, 'JOINT_SUPPORT_STRUCTURAL_BOUND')
        result['joint_support_bound'] = {'actual_union_size': len(joint_support), 'universal_node_bound': 1188,
            'basis': 'Root tick0, every continuation raises tick by one, inclusive N equals terminal tick+1.'}
        result['old_upper'] = public_values(data['old_upper'])
        result['other_275_upper_at_most_safe'] = data['other_275_upper_at_most_safe']
        result['reused_upper_scope'] = data['upper_authority']
        result['saved_extra_budget_multipliers'] = public_values(data['u'])
        result['proposal_total_hinge_price'] = public_values(data['penalty0'])
        evidence.decisions(old_upper=data['old_upper'], safe_J=data['safe']['J'],
                           parent_risk=data['parent']['risk'], parent_mean=data['parent']['mean'],
                           parent_calls=data['parent']['calls'], proposal_price=data['penalty0'])
        evidence.store('INPUT_BINDING.json', {'input_pins': pins['files'],
            'old_LP_record': data['selected_dual_record'], 'primary_closure_recomputed': False,
            'secondary_conditional_words_reloaded_after_policy_freeze': True})
        reserve()
        result['initial_pricing_DP_completed_exact'] = None
        result['initial_pricing_DP_call_interval'] = [0, 1]
        result['pricing_DP_completed_exact'] = None
        result['pricing_DP_call_interval'] = [0, 1]
        phase('INITIAL_EXACT_BELLMAN_AT_SAVED_PRICE', {'new_pricing_DP': [0, 1],
            'node_completions': [0, 396], 'action_evaluations': [0, 1453]})
        initial_values, initial_greedy = graph.price(data['nodes'], data['penalty0'], counts)
        result['initial_pricing_DP_completed_exact'] = 1
        result['initial_pricing_DP_call_interval'] = [1, 1]
        result['pricing_DP_completed_exact'] = counts['pricing_DP_completed']
        result['pricing_DP_call_interval'] = [1, 1]
        evidence.store('INITIAL.policy', initial_greedy, raw=True)
        evidence.value_parts(initial_values, prefix='INITIAL_VALUES')
        phase('INITIAL_VALUES_DURABLE', {'local_action_checks': [0, 1453], 'new_DP': [0, 0]})
        graph.certify(data['nodes'], initial_values, initial_greedy, data['penalty0'], counts)
        evidence.decisions(initial_price=data['penalty0'], initial_Bellman_root=initial_values[0])
        result['initial_pricing_certificate'] = public_values({
            'price': data['penalty0'], 'Bellman_root': initial_values[0],
            'all_local_action_checks': 1453, 'full_nodes': 396,
            'unrestricted_policy_pin': pin(initial_greedy)})
        reserve()
        phase('ONE_TRUE_VALUE_ROOT_CONTINUATION_PROPOSAL', {'new_candidates': [0, 1],
            'root_action_evaluations': [0, 6], 'new_DP': [0, 0]})
        root_rows = graph.scores(data['nodes'][0], initial_values, data['penalty0'], counts, 'root_selection')
        root_action = graph.first_max(root_rows, data['nodes'][0]['edges'])
        candidate = bytes([root_action])+initial_greedy[1:]
        counts['proposals_completed'] += 1
        policy_pin = evidence.store('PROPOSAL.policy', candidate, raw=True)
        result['proposal'] = public_values({'root_action': root_action,
            'root_unrestricted_argmax': graph.first_max(root_rows), 'root_rows': root_rows,
            'policy_sha256': hashlib.sha256(candidate).hexdigest(), 'pin': policy_pin,
            'unrestricted_initial_policy_is_certificate_not_an_additional_candidate': True})
        result['proposal']['frozen_before_secondary_and_any_new_PMF'] = True
        phase('CANDIDATE_DURABLE')
        old = input_loader.old_law_pmfs(raw, data, counts)
        alias = next((label for label in ('safe', 'global', 'e6') if candidate == raw[label+'.policy']), None)
        result['same_complete_old_policy'] = alias
        joint, secondary_nodes = [], None
        for law in range(2):
            reserve()
            if alias is not None:
                value = old[law, alias]
                counts['old_PMF_identity_reuses'] += 1
            else:
                if law == 1:
                    phase('LOAD_ARCHIVED_SECONDARY_CONDITIONAL_WORDS', {'nodes': [0, 396],
                        'edges': [0, 437], 'new_policy_PMF': [0, 0]})
                    secondary_nodes, correction = input_loader.secondary(ROOT/'inputs', data, counts)
                    graph.validate(secondary_nodes, actual=True)
                    result['secondary_row_mass_normalization_correction'] = public_values(correction)
                completed = counts['policy_PMF_completed']
                result['policy_PMF_completed_exact'] = None
                result['policy_PMF_call_interval'] = [completed, completed+1]
                phase('NEW_FIXED_POLICY_PMF', {'law': law, 'new_PMF_calls': [0, 1],
                    'node_completions': [0, 396], 'probability_products': [0, 844284]})
                value = graph.policy_pmf(data['nodes'] if law == 0 else secondary_nodes,
                                         candidate, counts)
                result['policy_PMF_completed_exact'] = counts['policy_PMF_completed']
                result['policy_PMF_call_interval'] = [counts['policy_PMF_completed']]*2
            graph.need(len(value) <= 1188 and set(value) <= joint_support, 'POLICY_TERMINAL_SUPPORT_BOUND')
            layout = evidence.pmf_parts(law, value)
            joint.append(value)
            result.setdefault('candidate_PMFs', []).append(dict(law=law, **layout))
            phase('POLICY_PMF_DURABLE')
        endpoint_candidates = [risk.histogram(p) for p in joint]
        safe_endpoints = [risk.histogram(old[law, 'safe']) for law in range(2)]
        parent_endpoints = [risk.histogram(old[law, 'e6']) for law in range(2)]
        cs = [risk.statistics(*x) for x in endpoint_candidates]
        ss = [risk.statistics(*x) for x in safe_endpoints]
        ps = [risk.statistics(*x) for x in parent_endpoints]
        result['candidate_endpoint_metrics'] = public_values(cs)
        result['safe_endpoint_metrics'] = public_values(ss)
        result['parent_endpoint_metrics'] = public_values(ps)
        phase('UNIQUE_SUPPORT_RATIO', {'new_support_ratios': [0, 1], 'new_pricing_DP': [0, 0]})
        dh = graph.checked(cs[0]['hinge']-ss[0]['hinge'])
        if ss[0]['hinge'] != 0 or dh <= 0:
            result['method_status'] = 'NO_POSITIVE_HINGE_SUPPORT_DIFFERENCE'
        else:
            q = graph.checked((ps[0]['risk']-1)/(20*dh))
            penalty = graph.checked((cs[0]['net']-ss[0]['net'])/dh)
            counts['support_ratios_completed'] += 1
            evidence.decisions(q_continuous=q, support_price=penalty, hinge_difference=dh)
            result['ratio_and_support'] = public_values({'q_continuous': q,
                'total_hinge_price': penalty, 'extra_budget_price': penalty-5,
                'hinge_difference': dh})
            if not (0 <= q <= 1 and penalty >= 5):
                result['method_status'] = 'UNIQUE_RATIO_OR_PRICE_OUTSIDE_PREDECLARED_DOMAIN'
            else:
                variants = [('CONT', q), ('Q48', F((q*(1 << 48)).numerator//(q*(1 << 48)).denominator, 1 << 48))]
                evidence.decisions(q_Q48=variants[1][1])
                reports = {}
                for kind, probability in variants:
                    reserve()
                    endpoints = [risk.mix(safe_endpoints[law], endpoint_candidates[law], probability)
                                 for law in range(2)]
                    stats = [risk.statistics(*x) for x in endpoints]
                    writer = CutWriter(evidence, kind)
                    phase('ALL_PRIOR_CERTIFICATE', {'variant': kind, 'cut_points': [0, 552],
                                                   'metric_sets': [0, 1656], 'new_DP': [0, 0]})
                    prior = risk.all_prior(endpoints, parent_endpoints, safe_endpoints, writer.add, counts)
                    prior['evidence'] = writer.finish()
                    exact = {kind+'_slack_'+str(i): v for i, v in enumerate(prior['minimum_budget_and_J_slacks'])}
                    exact.update({kind+'_worst_J': prior['worst_J'], kind+'_worst_theta': prior['worst_theta'],
                                  kind+'_safe_J_delta_min': prior['relative_safe_J_range'][0],
                                  kind+'_safe_J_delta_max': prior['relative_safe_J_range'][1]})
                    evidence.decisions(**exact)
                    reports[kind] = {'probability': probability, 'endpoint_metrics': stats,
                        'endpoint_gates': [risk.gate(stats[i], ps[i]) for i in range(2)],
                        'endpoint_Q32_interval_diagnostics': [risk.interval_gate(stats[i], ps[i]) for i in range(2)],
                        'all_prior': prior}
                    result.setdefault('mixtures', {})[kind] = public_values(reports[kind])
                    phase('ALL_PRIOR_CERTIFICATE_DURABLE')
                primary = reports['CONT']['endpoint_metrics'][0]
                feasible = primary['mean'] >= ps[0]['mean'] and primary['calls'] <= ps[0]['calls']
                feasible = feasible and primary['risk'] <= ps[0]['risk']
                result['primary_mixture_feasible_before_pricing'] = feasible
                if not feasible:
                    result['method_status'] = 'UNIQUE_MIXTURE_VIOLATES_A_PRIMARY_HARD_BUDGET'
                else:
                    reserve()
                    if penalty == data['penalty0']:
                        values, greedy = initial_values, initial_greedy
                        counts['exact_pricing_identity_reuses'] += 1
                        result['verification_price_reused_initial_certificate'] = True
                    else:
                        result['verification_pricing_DP_completed_exact'] = None
                        result['verification_pricing_DP_call_interval'] = [0, 1]
                        result['pricing_DP_completed_exact'] = None
                        result['pricing_DP_call_interval'] = [1, 2]
                        phase('ONE_SECANT_BELLMAN_VERIFICATION', {'new_pricing_DP': [0, 1],
                            'node_completions': [0, 396], 'action_evaluations': [0, 1453]})
                        values, greedy = graph.price(data['nodes'], penalty, counts)
                        result['verification_pricing_DP_completed_exact'] = 1
                        result['verification_pricing_DP_call_interval'] = [1, 1]
                        result['pricing_DP_completed_exact'] = counts['pricing_DP_completed']
                        result['pricing_DP_call_interval'] = [2, 2]
                    evidence.store('PRICE.policy', greedy, raw=True)
                    evidence.value_parts(values)
                    phase('PRICING_VALUES_DURABLE', {'new_local_certificate_action_checks': [0, 1453],
                                                     'new_pricing_DP': [0, 0]})
                    if penalty != data['penalty0']:
                        graph.certify(data['nodes'], values, greedy, penalty, counts)
                    else:
                        counts['exact_local_certificate_identity_reuses'] += 1
                    common = graph.checked(ss[0]['net']-penalty*ss[0]['hinge'])
                    graph.need(common == cs[0]['net']-penalty*cs[0]['hinge'], 'SUPPORT_LINE_IDENTITY')
                    eta_upper = graph.checked(values[0]+(penalty-5)*(ps[0]['risk']-1)/20-F(1, 4))
                    all_eta_upper = max(ss[0]['J'], min(data['old_upper'], eta_upper))
                    graph.need(all_eta_upper >= primary['J'], 'PRIMARY_BOUND_CONSISTENCY')
                    worst = reports['CONT']['all_prior']['worst_J']
                    risk_lower_valid = reports['CONT']['all_prior']['all_theta_four_gates']
                    evidence.decisions(Bellman_root=values[0], support_common_value=common,
                        eta1_upper=eta_upper, all_eta_upper=all_eta_upper, primary_J=primary['J'],
                        primary_gap=all_eta_upper-primary['J'], robust_gap=all_eta_upper-worst)
                    result['pricing_certificate'] = public_values({'Bellman_root': values[0],
                        'support_common_value': common, 'support_line_exactly_optimal': values[0] == common,
                        'eta1_upper': eta_upper, 'all_eta_upper': all_eta_upper,
                        'primary_actual_J': primary['J'], 'primary_gap': all_eta_upper-primary['J'],
                        'primary_exact_optimality_closed': all_eta_upper == primary['J'],
                        'all_theta_worst_J': worst, 'robust_gap': all_eta_upper-worst,
                        'robust_exact_optimality_closed': risk_lower_valid and all_eta_upper == worst,
                        'quantifier': 'Original finite history/fee graph, declared two laws, three hard budgets and research J. No population or deployment claim.'})
                    result['method_status'] = 'FIXED_TWO_STAGE_PRICE_COMPLETE'
        result['completed'] = True
        phase('COMPLETE')
    except BaseException as error:
        result['completed'] = False
        result['failure'] = {'type': type(error).__name__, 'message': str(error)[:1000]}
    finally:
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        signal.alarm(0)
        result['worker_CPU_window'] = time.process_time()-started_cpu
        result['worker_wall_window'] = time.monotonic()-started_wall
        result['further_attempts_or_prices'] = 0
        evidence.finish()
    return result


if __name__ == '__main__':
    graph.need(len(sys.argv) == 3, 'DRIVER_ARGUMENTS')
    signal.signal(signal.SIGXCPU, interrupt)
    signal.signal(signal.SIGALRM, interrupt)
    signal.alarm(40)
    answer = run(Path(sys.argv[1]), sys.argv[2])
    raise SystemExit(0 if answer['completed'] else 1)
