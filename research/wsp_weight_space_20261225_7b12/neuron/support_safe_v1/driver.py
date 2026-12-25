"""One frozen support-safe solve on a previously verified real probability DAG."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import evidence as ev
import evidence_decode
import input_contract
import io_tools as io
import scalar_oracle as oracle
import solver
import support_evidence


def interrupt(signum, frame):
    raise TimeoutError('frozen support-safe resource limit')


def actions(record):
    body = bytes.fromhex(record['hex'])
    assert io.pin(body) == {key: record[key] for key in ('bytes', 'sha256')}
    assert len(body) == 396
    return tuple(body)


def gate(value, parent):
    answer = dict(mean_not_lower=value['mean'] >= parent['mean'],
                  CVaR_not_higher=value['CVaR'] <= parent['CVaR'],
                  calls_not_higher=value['calls'] <= parent['calls'],
                  J_strictly_higher=value['J'] > parent['J'])
    answer['all_four'] = all(answer.values())
    answer['deltas'] = {key: ev.record(value[key] - parent[key]) for key in parent}
    return answer


def main(protocol, folder):
    cpu, wall = time.process_time(), time.monotonic()
    counts = defaultdict(int)
    result = dict(schema='hepta-support-safe-real-result-v1', completed=False,
        protocol=io.pin(io.encoded(protocol)), new_Actor_calls=0, new_model_matvecs=0,
        new_probability_closure_builds=0, new_worlds=0, new_holdout_reads=0,
        new_weight_gradients=0, original_E6_parameter_updates=0,
        exact_optimization='maximum mean, then minimum inclusive calls, within a sufficient terminal-support domain',
        original_CVaR_constrained_NDU_optimum_claim=False, whole177_quality_evaluated=False,
        population_quality_claim=False, physical_compute_price='unknown',
        primary_optimization_started=False, primary_optimization_completed=False,
        candidate_frozen_before_secondary_probability_use=False)
    for name in protocol['scientific_artifacts']:
        ev.atomic(name, b'' if name.endswith('.bin') else dict(completed=False, not_started=True),
                  binary=name.endswith('.bin'))
    ev.atomic('SUMMARY.json', result)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (500, 520))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2,) * 2)
    signal.signal(signal.SIGXCPU, interrupt)
    signal.signal(signal.SIGALRM, interrupt)
    signal.alarm(540)
    sys.set_int_max_str_digits(100000)

    def phase(name, bounds):
        result.update(phase=name, counts=dict(counts), unfinished_phase_bounds=bounds)
        ev.atomic('SUMMARY.json', result)

    def read_old_pmf(law, label):
        name = 'PMF_' + law + '_' + label + '.private.bin'
        pmf = evidence_decode.pmf(io.read(folder / name, protocol['inherited_PMFS'][name]))
        counts['inherited_PMFs_decoded'] += 1
        return pmf

    try:
        assert not sys.flags.optimize, 'assertions are part of the frozen internal contract'
        result['environment'] = dict(python=sys.version, affinity=sorted(os.sched_getaffinity(0)),
                                     dependencies='Python standard library only; no installation')
        cap = F(protocol['terminal_loss_cap'])
        phase('decode_pinned_primary_closure', dict(nodes_loaded=[0, 396], edges_loaded=[0, 437]))
        nodes = input_contract.primary(folder, protocol, counts)
        solver.validate(nodes, cap)
        atoms = solver.atom_support(nodes, cap)
        assert len(atoms) == protocol['safe_terminal_atom_bound'] == 108
        counts['terminal_atom_support_checks'] += 396
        family = io.load(folder / 'POLICIES.private.json', protocol['old_policy_family'])
        assert family['completed'] is True and family['all_eta_complete_before_selection'] is True
        parent = actions(family['inherited_policies']['e6'])
        assert hashlib.sha256(bytes(parent)).hexdigest() == protocol['parent_policy_sha256']
        primary_old = read_old_pmf('learned_exact', 'e6')
        parent_metric = oracle.metrics(primary_old)
        assert parent_metric['CVaR'] == cap == max(-reward for reward, _ in primary_old)
        assert all(calls == 7 for _, calls in primary_old)
        phase('complete_safe_parent', dict(structural_reachability_traversals=[0, 1], nodes_visited=[0, 396]))
        extension, extension_checks = solver.feasible_extension(nodes, parent, cap, counts)
        assert extension_checks == dict(reachable_nodes=7, changed_off_path_actions=244, reachable_action_changes=0)
        assert hashlib.sha256(bytes(extension)).hexdigest() == protocol['parent_safe_extension_sha256']
        result['parent_extension'] = extension_checks
        result['primary_optimization_started'] = None
        phase('support_safe_lex_optimization', dict(optimization_DPs=[0, 1], completed_nodes=[0, 396],
            admissible_action_values=[0, 2376], probability_value_products=[0, 874]))
        started = time.process_time()
        solution = solver.solve(nodes, cap, counts)
        result['optimization_CPU_seconds'] = time.process_time() - started
        result['primary_optimization_started'] = True
        result['primary_optimization_completed'] = True
        assert solution['values'][0][0] >= parent_metric['mean']
        assert solution['values'][0][1] <= 7
        candidate = solution['policy']
        phase('persist_complete_candidate_and_value_certificate', dict(value_parts=[0, 8], candidate_files=[0, 1]))
        result['values_layout'] = support_evidence.values(solution['values'])
        candidate_file = dict(schema='hepta-support-safe-candidate-v1', completed=True,
            protocol=result['protocol'], primary_closure=protocol['closure_layout'],
            primary_scalar_parts=protocol['closure_parts'], original_program=protocol['original_program'],
            terminal_loss_cap=str(cap), strict_rule='lexicographic mean, minus inclusive calls, then first action index',
            complete_policy_words=396, parent=ev.policy(parent),
            policies=dict(parent_safe_extension=ev.policy(extension), support_safe=ev.policy(candidate)),
            values_layout=result['values_layout'], fitted_on_law='learned_exact',
            secondary_conditional_probabilities_used=False)
        result['frozen_candidate'] = ev.atomic('CANDIDATE.private.json', candidate_file)
        result['candidate_frozen_before_secondary_probability_use'] = True
        result['root_lex_values'] = {str(action): dict(mean=ev.record(pair[0]), calls=ev.record(pair[1]))
                                    for action, pair in solution['root_actions'].items()}
        result['complete_policy_action_changes'] = dict(
            versus_E6=sum(a != b for a, b in zip(candidate, parent)),
            versus_global_eta=sum(a != b for a, b in zip(candidate, actions(family['selected_policy']))))
        policies = dict(parent_safe_extension=extension, support_safe=candidate)
        result['metrics'], result['adoption_gates'] = {}, {}
        for law_name in ('learned_exact', 'archived_independent'):
            if law_name == 'learned_exact':
                law_nodes = nodes
            else:
                assert result['candidate_frozen_before_secondary_probability_use'] is True
                assert io.pin(io.read(Path(result['frozen_candidate']['file']))) == {
                    key: result['frozen_candidate'][key] for key in ('bytes', 'sha256')}
                phase('load_frozen_secondary_probability_rows', dict(nodes_loaded=[0, 396], edges_loaded=[0, 437]))
                law_nodes, correction = input_contract.archived_secondary(folder, protocol, nodes, counts)
                solver.validate(law_nodes, cap)
                result['secondary_exact_row_normalization_maximum_correction'] = ev.record(correction)
            old_pmfs = {label: (primary_old if law_name == 'learned_exact' and label == 'e6'
                               else read_old_pmf(law_name, label)) for label in ('e6', 'global', 'stop')}
            exact = {label: oracle.metrics(pmf) for label, pmf in old_pmfs.items()}
            assert exact['e6']['CVaR'] == cap == max(-r for r, _ in old_pmfs['e6'])
            assert all(n == 7 for _, n in old_pmfs['e6'])
            assert exact['stop'] == dict(mean=F(0), calls=F(1), CVaR=F(0), J=F(-1, 100))
            summaries = {label: dict(inherited_PMF=True,
                metrics={key: ev.record(value) for key, value in metric.items()},
                original_file='PMF_' + law_name + '_' + label + '.private.bin')
                for label, metric in exact.items()}
            result['metrics'][law_name] = summaries
            for label, policy in policies.items():
                result['active_PMF'] = dict(law=law_name, label=label)
                phase('complete_new_policy_PMF', dict(root_PMF_calls=[0, 1], nodes=[0, 396], probability_products=[0, 2000000]))
                counts['new_root_PMF_dispatch_intents'] += 1
                started = time.process_time()
                pmf = oracle.policy_pmf(law_nodes, policy, counts)
                elapsed = time.process_time() - started
                assert set(pmf) <= atoms and len(pmf) <= 108
                assert max(-reward for reward, _ in pmf) <= cap
                metric = oracle.metrics(pmf)
                assert metric['CVaR'] <= cap and metric['calls'] <= 7
                if label == 'parent_safe_extension':
                    assert pmf == old_pmfs['e6']
                    counts['safe_extension_original_root_PMF_equalities'] += 1
                if law_name == 'learned_exact' and label == 'support_safe':
                    assert (metric['mean'], metric['calls']) == solution['values'][0]
                    assert metric['mean'] >= exact['e6']['mean']
                    guaranteed_gain = metric['mean'] - exact['e6']['mean'] + (cap - metric['CVaR']) / 4 + (7 - metric['calls']) / 100
                    assert metric['J'] - exact['e6']['J'] == guaranteed_gain >= 0
                    result['learned_four_term_nonnegative_J_identity'] = ev.record(guaranteed_gain)
                    counts['lex_root_PMF_exact_equalities'] += 1
                artifact = support_evidence.pmf('PMF_' + law_name + '_' + label, pmf)
                summaries[label] = dict(inherited_PMF=False,
                    metrics={key: ev.record(value) for key, value in metric.items()},
                    maximum_loss=ev.record(max(-reward for reward, _ in pmf)),
                    policy_sha256=ev.policy(policy)['sha256'], PMF=artifact, PMF_CPU_seconds=elapsed)
                exact[label] = metric
                counts['new_root_PMF_calls_completed'] += 1
                result.update(counts=dict(counts), phase='new_PMF_completed')
                result.pop('unfinished_phase_bounds', None)
                ev.atomic('SUMMARY.json', result)
            result['adoption_gates'][law_name] = {label: gate(metric, exact['e6']) for label, metric in exact.items() if label != 'e6'}
        assert counts['lex_complete_optimization_DPs'] == 1
        assert counts['new_root_PMF_calls_completed'] == 4
        assert counts['safe_extension_original_root_PMF_equalities'] == 2
        assert counts['lex_root_PMF_exact_equalities'] == 1
        result.update(completed=True, phase='completed', complete_candidate_action_words=396,
                      original_CVaR_constrained_NDU_optimum_claim=False)
        result.pop('unfinished_phase_bounds', None)
        result.pop('active_PMF', None)
    except BaseException as error:
        result['primary_optimization_started'] = bool(counts.get('lex_optimization_calls_entered', 0))
        result.update(completed=False, error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        result.update(counts=dict(counts), CPU_seconds_before_final_results=time.process_time() - cpu,
                      wall_seconds_before_final_results=time.monotonic() - wall,
                      max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        try:
            ev.atomic('RESULT.json', result)
        except BaseException as error:
            result.update(completed=False, phase='final_result_persistence_failed',
                          final_result_write_error_type=type(error).__name__)
        ev.atomic('SUMMARY.json', result)
        print(json.dumps(dict(completed=result['completed'], counts=dict(counts),
                              CPU_seconds=result['CPU_seconds_before_final_results'])), flush=True)
    return 0 if result['completed'] else 1
