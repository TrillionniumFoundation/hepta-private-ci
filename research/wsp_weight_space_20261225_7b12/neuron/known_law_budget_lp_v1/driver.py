"""One finite all-knot upper-bound refinement; no policy or model execution."""
from fractions import Fraction as F
import math
import os
import signal
import sys
import time
from evidence import Evidence, rational
import input_adapter
import lp_core as core
import qualification


def budget_signal(signum, frame):
    raise TimeoutError('FROZEN_RESOURCE_SIGNAL_%d' % signum)


def value_record(value):
    try:
        display = float(value)
        if not math.isfinite(display): display = None
    except OverflowError:
        display = None
    return {'exact': rational(value), 'display_not_used_for_decisions': display}


def run(directory, inputs, protocol, references, identity):
    cpu, wall = time.process_time(), time.perf_counter()
    evidence = Evidence(directory, identity)
    result = evidence.summary
    names = ('qualification_comparisons_completed qualification_refusals_completed '
             'graph_coefficient_constructions_completed eta_coefficient_batches_completed '
             'solver_calls_returned solver_dispatch_intents dual_vectors_saved '
             'exact_dual_certificates_completed constraint_residuals_checked '
             'nonzero_flow_multiply_adds nonzero_budget_multiply_adds '
             'budget_constraints_scanned inequality_words_clipped_to_zero new_LP_primal_replays '
             'reported_simplex_iterations_sum returned_calls_without_iteration_count')
    counts = {key: 0 for key in names.split()}
    result['counts'] = counts
    result['solver_calls_interval'] = [0, 0]
    result['cost'] = {key: 0.0 for key in ('solver_CPU_seconds', 'solver_wall_seconds',
                                          'exact_dual_CPU_seconds', 'exact_dual_wall_seconds')}
    uppers, data = [], None

    def phase(name, active=None):
        result['phase'], result['active_work'] = name, active
        result['worker_window_CPU_seconds'] = time.process_time() - cpu
        result['worker_window_wall_seconds'] = time.perf_counter() - wall
        evidence.flush()

    def ensure_reserve():
        if time.process_time() - cpu >= protocol['stop_new_eta_after_worker_CPU_seconds']:
            raise TimeoutError('FROZEN_CPU_CLEANUP_RESERVE')

    try:
        phase('ENVIRONMENT', {'scientific_LP_calls': [0, 0]})
        core.need(sys.flags.optimize == 0 and sys.platform == 'linux', 'ENVIRONMENT_CONTRACT')
        affinity = sorted(os.sched_getaffinity(0))
        core.need(len(affinity) == 1, 'SINGLE_CPU_AFFINITY')
        result['environment'] = {'Python': sys.version, 'affinity': affinity,
                                 'byteorder': sys.byteorder, 'optimize': sys.flags.optimize}
        phase('SPARSE_ENCODING_QUALIFICATION', {'comparisons': [0, 12], 'refusals': [0, 4]})
        verified = qualification.run()
        counts['qualification_comparisons_completed'] = len(verified['exact_dense_sparse_comparisons'])
        counts['qualification_refusals_completed'] = len(verified['negative_input_refusals'])
        evidence.store('QUALIFICATION.json', verified, 65536)
        phase('PINNED_EXISTING_INPUT_DECODE', {'new_probability_propagation': [0, 0]})
        data = input_adapter.load(inputs, references)
        graph = core.construct(data['nodes'])
        core.need(len(graph['variables']) == 1453 and len(graph['nu']) == 396
                  and graph['declared_edges'] == 437 and graph['occupancy_mass_bound'] == 7,
                  'ACTUAL_FIXED_GRAPH_SIZE')
        core.need(tuple(eta for eta, _ in data['eta_rows']) == graph['loss_atoms'], 'SAME_ALL_276_LOSS_KNOTS')
        counts['graph_coefficient_constructions_completed'] = 1
        result['graph'] = {'states': 396, 'legal_action_variables': 1453, 'declared_edges': 437,
                           'nonzero_flow_entries': sum(map(len, graph['columns'])),
                           'occupancy_mass_bound': 7, 'tick_potential_checked_for_every_column': True}
        result['input_pins'] = data['input_pins']
        result['budgets'] = {name: value_record(data['parent'][name]) for name in ('mean', 'risk', 'calls')}
        result['fixed_lower_policy'] = {name: value_record(v) for name, v in data['safe'].items()}
        result['old_upper_source'] = data['old_upper_source']
        result['scope'] = 'Known primary-law finite-graph hard-budget upper; old common safe-policy lower. No new policy or unknown-law optimizer.'
        rows = []
        for ordinal, (eta, old_upper) in enumerate(data['eta_rows']):
            excluded = eta > data['parent']['risk']
            uppers.append(None if excluded else old_upper)
            rows.append({'ordinal': ordinal, 'eta': rational(eta), 'old_unconstrained_upper': rational(old_upper),
                         'status': 'ETA_ABOVE_RISK_CAP' if excluded else 'PENDING_WITH_OLD_VALID_UPPER',
                         'reason': 'G_eta >= eta > C' if excluded else 'Original exact-DAG F_eta upper retained',
                         'chosen_valid_upper': None if excluded else rational(old_upper),
                         'new_solver_call_interval': [0, 0]})
        phase('SAVE_COMPLETE_COARSE_MENU', {'old_eta_rows': [0, 276]})
        evidence.initialize_rows(rows)
        result['complete_eta_menu_initialized'] = 276
        result['all_276_have_infeasibility_or_valid_upper'] = True
        active_count = sum(eta <= data['parent']['risk'] and old > data['safe']['J']
                           for eta, old in data['eta_rows'])
        result['predeclared_unpruned_eta_count'] = active_count
        proposer = None
        if active_count:
            phase('NUMERIC_PROPOSER_ENVIRONMENT', {'imports': [0, 1], 'new_solver_calls': [0, 0]})
            from proposal import Proposer
            proposer = Proposer(graph)
            core.need(proposer.environment['options'] == protocol['LP_options'], 'FIXED_SOLVER_OPTIONS')
            result['numeric_environment'] = proposer.environment
        phase('COARSE_MENU_READY')
        for ordinal, (eta, old_upper) in enumerate(data['eta_rows']):
            ensure_reserve()
            row = dict(evidence.rows[ordinal])
            if eta > data['parent']['risk']:
                continue
            if old_upper <= data['safe']['J']:
                row.update(status='PRUNED_BY_FIXED_SAFE_LOWER',
                           reason='old U_eta <= predeclared feasible safe J; no new LP')
                evidence.commit_row(ordinal, row)
                continue
            phase('ENCODE_ETA', {'ordinal': ordinal, 'coefficient_batch': [0, 1], 'new_solver_calls': [0, 0]})
            problem = core.at_eta(graph, eta, data['parent'])
            counts['eta_coefficient_batches_completed'] += 1
            arrays = proposer.arrays(problem)
            row.update(status='SOLVER_INTENT', new_solver_call_interval=[0, 1])
            evidence.commit_row(ordinal, row)
            counts['solver_dispatch_intents'] += 1
            returned = counts['solver_calls_returned']
            result['solver_calls_interval'] = [returned, returned + 1]
            phase('LP_PROPOSAL', {'ordinal': ordinal, 'new_solver_calls': [0, 1],
                                  'simplex_iterations_exact': None, 'API_maxiter_option': 10000})
            started_cpu, started_wall = time.process_time(), time.perf_counter()
            try:
                numerical, words = proposer.suggest(arrays)
            finally:
                result['cost']['solver_CPU_seconds'] += time.process_time() - started_cpu
                result['cost']['solver_wall_seconds'] += time.perf_counter() - started_wall
            counts['solver_calls_returned'] += 1
            if numerical['simplex_iterations_reported'] is None:
                counts['returned_calls_without_iteration_count'] += 1
            else:
                counts['reported_simplex_iterations_sum'] += numerical['simplex_iterations_reported']
            result['solver_calls_interval'] = [counts['solver_calls_returned']] * 2
            row.update(solver=numerical, new_solver_call_interval=[1, 1])
            if words is None:
                row.update(status='NO_DUAL_WORDS_KEEP_OLD_UPPER', reason='Solver status alone is not a proof')
                evidence.commit_row(ordinal, row)
                phase('ETA_COARSE_BOUND_RETAINED')
                continue
            row['saved_raw_dual'] = evidence.append_dual(ordinal, *words)
            counts['dual_vectors_saved'] += 1
            row.update(status='DUAL_SAVED_AWAITING_EXACT_CHECK', exact_residuals_interval=[0, 1453])
            evidence.commit_row(ordinal, row)
            phase('EXACT_ORIGINAL_COEFFICIENT_DUAL', {'ordinal': ordinal,
                  'constraint_residuals_checked_in_progress': [0, 1453]})
            started_cpu, started_wall = time.process_time(), time.perf_counter()
            try:
                free = tuple(-F(v) for v in words[0])
                raw_nonnegative = tuple(-F(v) for v in words[1])
                nonnegative = tuple(max(v, F()) for v in raw_nonnegative)
                certificate = core.dual_upper_sparse(problem, free, nonnegative)
            except ValueError as error:
                row.update(status='EXACT_CHECK_REFUSED_KEEP_OLD_UPPER',
                           refusal=str(error), exact_partial_counts='unknown within active bound')
                evidence.commit_row(ordinal, row)
                phase('ETA_COARSE_BOUND_RETAINED')
                continue
            finally:
                result['cost']['exact_dual_CPU_seconds'] += time.process_time() - started_cpu
                result['cost']['exact_dual_wall_seconds'] += time.perf_counter() - started_wall
            counts['inequality_words_clipped_to_zero'] += sum(v < 0 for v in raw_nonnegative)
            chosen = min(old_upper, certificate['upper'])
            row.update(status='CERTIFIED_RESIDUAL_CORRECTED_UPPER',
                       new_corrected_upper=rational(certificate['upper']),
                       uncorrected_dual_upper=rational(certificate['uncorrected']),
                       max_positive_residual=rational(certificate['max_positive_residual']),
                       chosen_valid_upper=rational(chosen),
                       raw_dual_feasible=certificate['raw_dual_feasible'],
                       original_constraints_checked=certificate['constraint_residuals_checked'],
                       exact_residuals_interval=[1453, 1453])
            evidence.commit_row(ordinal, row)
            uppers[ordinal] = chosen
            counts['exact_dual_certificates_completed'] += 1
            for key in ('constraint_residuals_checked', 'nonzero_flow_multiply_adds',
                        'nonzero_budget_multiply_adds', 'budget_constraints_scanned'):
                counts[key] += certificate[key]
            phase('ETA_CERTIFICATE_COMMITTED')
        result['completed'] = True
        phase('ALL_276_HANDLED')
    except BaseException as error:
        result['completed'] = False
        result['failure'] = {'type': type(error).__name__, 'message': str(error)[:1024]}
    finally:
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        signal.alarm(0)
        if evidence.rows and data is not None:
            finite = [v for v in uppers if v is not None]
            if finite:
                upper, lower = max(finite), data['safe']['J']
                result['known_law_upper'] = value_record(upper)
                result['predeclared_safe_lower'] = value_record(lower)
                result['certified_gap'] = value_record(upper - lower)
                result['exact_gap_closed'] = upper == lower
                if upper < lower:
                    result['completed'] = False
                    result['bound_consistency_failure'] = True
            status_counts = {}
            for row in evidence.rows:
                status_counts[row['status']] = status_counts.get(row['status'], 0) + 1
            result['eta_status_counts'] = status_counts
            result['fully_handled_eta_rows'] = sum(v for k, v in status_counts.items()
                if k in ('ETA_ABOVE_RISK_CAP', 'PRUNED_BY_FIXED_SAFE_LOWER',
                         'NO_DUAL_WORDS_KEEP_OLD_UPPER', 'EXACT_CHECK_REFUSED_KEEP_OLD_UPPER',
                         'CERTIFIED_RESIDUAL_CORRECTED_UPPER'))
            if result['fully_handled_eta_rows'] != 276:
                result['completed'] = False
        result['worker_window_CPU_seconds'] = time.process_time() - cpu
        result['worker_window_wall_seconds'] = time.perf_counter() - wall
        result['further_solver_or_controller_dispatches'] = 0
        evidence.finish()
    return result
