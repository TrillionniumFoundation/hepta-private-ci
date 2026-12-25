"""Released one-shot worker. NumPy/model/solver work occurs only inside main."""
from pathlib import Path
from collections import defaultdict
from types import SimpleNamespace
import datetime, json, os, resource, signal, sys, time, traceback
from bound_io import (need, load_protocol, load_json, bind_manifests, bind_runtime,
                      check_output, install_parent_death_guard, save)


def stage(budget, result, name, seconds):
    result['active_stage'] = name
    budget.begin(name, seconds)


def end(budget, protocol, status='completed'):
    budget.end(status)
    check_output(protocol['output_root'], protocol['resources']['output_bytes'])


def retained_qualification(catalog, pins):
    from validation_support import identity
    public = Path(catalog['old_public_root'])
    rn, dom = (load_json(pins[k]) for k in ('inherited_RN_qualification', 'inherited_domain_qualification'))
    need(rn['passed'] and rn['counts']['artificial_quantizer_calls'] == 18
         and rn['counts']['model_Q_word_conversions'] == 0, '18 retained RN artificial cases')
    need(dom['passed'] and dom['artificial_cases'] == 4 and dom['model_data_reads'] == 0
         and dom['optimizer_calls'] == 0, 'four retained domain artificial cases')
    for evidence in (rn, dom):
        for name, digest in evidence['source'].items():
            need(identity(public/name)['sha256'] == digest, 'qualified arithmetic source unchanged')
    return {'original_RN_cases_retained_not_rerun': 18, 'original_domain_cases_retained_not_rerun': 4,
            'new_original_RN_or_domain_qualification_calls': 0}


def scientific_flow(c, saved, p, output, budget, result, cost):
    from quantization_robust_lp import compile_lp, solve_once
    from freeze_lp_rounded_Q import freeze_lp_rounded_Q
    from fresh_constraints import compile_extension, exact_new_point
    from full_value_gate import evaluate_once
    from validation_support import norm_report
    from event_io import write_json
    np, jc, caps, private = c['np'], c['jc'], p['stage_wall_caps_seconds'], output/'private'
    stage(budget, result, 'old_and_new_fixed_witness_compilation', caps['compile'])
    need(cost['old_comparison_compilations'] == 0, 'one original compilation')
    cost['old_comparison_compilations'] += 1
    old = compile_lp(np, jc, c['problem'], c['theta0'], c['selected'], cost)
    result['old_compilation'] = old['info']
    write_json(private/'ORIGINAL_QUANTIZATION_BOUNDS.private.json',
               {'domain_rows': old['private_domain_rows'], 'old_comparison_E_exact': old['private_comparison_E_exact'],
                'old_rows': 19959, 'coordinates': 147, 'before_any_solver': True})
    combined, compiled, extension = compile_extension(np, old, saved['fresh'], saved['groups'], saved['selected'], private, cost)
    result['new_compilation'] = extension
    write_json(private/'COMPILE_REPORT.private.json', {'old': old['info'], 'new': extension})
    end(budget, p, 'rejected' if combined is None else 'completed')
    if combined is None:
        result['status'] = 'NEW_FIXED_CONSTANT_TIE_GATE_REJECTED_NO_LP'
        result['blocker'] = 'Frozen sufficient system fails; not global Q147 infeasibility.'
        return
    stage(budget, result, 'one_inherited_HiGHS_dual_simplex', caps['solver'])
    q, report = solve_once(np, combined, private, cost)
    result['LP'] = report
    cost['raw_LP_return_vectors'] = int((private/'LP_RETURN_VECTOR.private.npz').exists())
    end(budget, p, report['status'])
    if q is None:
        result['status'] = 'UNIQUE_FIXED_WITNESS_LP_RETURN_REJECTED_NO_CANDIDATE'
        result['blocker'] = 'Unique solver return rejected; no target switch, repair or infeasibility claim.'
        return
    stage(budget, result, 'one_RN_even_Q147_complete_candidate_freeze', caps['round'])
    candidate, theta, freeze = freeze_lp_rounded_Q(np, jc, c['base'], q, combined, private, cost)
    result['candidate_freeze'] = freeze
    result['norms'] = norm_report(jc, theta, c['problem'], c['base'], c['r3_result'])
    result['norms']['saved_Q_Linf_from_R3_exact'] = str(max(abs(jc.frac(a)-jc.frac(b)) for a, b in zip(theta[:147], c['theta0'][:147])))
    end(budget, p)
    stage(budget, result, 'one_original36364_exact_gate', caps['old_exact'])
    cost['independent_exact_checks'] += 1
    need(cost['independent_exact_checks'] == 1, 'one original exact check')
    exact = jc.exact_check(combined['augmented'], theta, multipliers=None)
    cost['exact_checks_completed'] += 1
    need((exact['comparison_count'], exact['trust_count'], exact['constraint_count']) == (19959, 16404, 36364), 'unchanged original exact extent')
    write_json(private/'ORIGINAL_EXACT_CHECK.private.json', exact)
    result['old_exact_gate'] = {k: v for k, v in exact.items() if k != 'negative_constraint_indices'}
    result['old_exact_gate']['negative_constraint_count'] = len(exact['negative_constraint_indices'])
    end(budget, p, 'passed' if exact['primal_pass'] else 'rejected')
    if not exact['primal_pass']:
        result['status'] = 'ONE_QUANTIZED_CANDIDATE_OLD_EXACT_REJECTED'
        return
    stage(budget, result, 'one_new_stored_point_exact_gate', caps['new_exact'])
    check = exact_new_point(theta, compiled, cost)
    write_json(private/'NEW_STORED_POINT_EXACT_CHECK.private.json.gz', check, True)
    result['new_exact_gate'] = {k: v for k, v in check.items() if k != 'details'}
    end(budget, p, 'passed' if check['passed'] else 'rejected')
    if not check['passed']:
        result['status'] = 'ONE_QUANTIZED_CANDIDATE_NEW_EXACT_REJECTED'
        return
    stage(budget, result, 'one_original_Actor_then_all49_value_and_hard576_gates', caps['Actor_DP'])
    replay = evaluate_once(np, c, saved, compiled, candidate, private, cost)
    write_json(private/'COMPLETE_ACTOR_VALUE_RESULT.private.json.gz', replay, True)
    result['validation'] = {k: v for k, v in replay.items() if k not in ('world_summaries', 'forward_reports')}
    result['accepted'] = replay['all_gates_pass']
    result['status'] = ('FIXED_TARGET_QUANTIZED_Q147_ALL_ORIGINAL_NEW_AND_HARD576_GATES_PASSED'
                        if result['accepted'] else 'ONE_CANDIDATE_ACTOR_OR_VALUE_OR_HARD576_GATE_REJECTED')
    if not result['accepted']:
        result['blocker'] = 'First candidate rejected; all failures retained without repair.'
    end(budget, p, 'accepted' if result['accepted'] else 'rejected')


def main():
    started, cpu = time.monotonic(), time.process_time()
    need(len(sys.argv) == 4, 'protocol path, SHA, exact owner PID')
    p, _ = load_protocol(sys.argv[1], sys.argv[2])
    install_parent_death_guard(int(sys.argv[3]))
    os.umask(0o077)
    r = p['resources']
    resource.setrlimit(resource.RLIMIT_CPU, (r['CPU_soft_seconds'], r['CPU_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_AS, (r['address_space_bytes'], r['address_space_bytes']))
    need(all(os.environ.get(k) == v for k, v in r['thread_env'].items()), 'fixed worker thread environment')
    need(0 in os.sched_getaffinity(0), 'CPU0 available')
    os.sched_setaffinity(0, {0})
    output = Path(p['output_root'])
    output.mkdir(mode=0o700, exist_ok=False)
    (output/'private').mkdir()
    save(output/'RUN_STARTED.json', {'event_key': p['event_key'], 'protocol_sha256': sys.argv[2],
         'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'pid': os.getpid(),
         'owner_pid': os.getppid(), 'automatic_retry': False})
    source_pins = load_json(p['source_manifest_pin'])['files']
    catalog = load_json(p['catalog_pin'])
    old_public, old_event = Path(catalog['old_public_root']), Path(catalog['old_event_root'])
    sys.path.insert(1, str(old_public))
    from event_io import Budget, BudgetExpired, write_json
    import run_linf_lp as inherited
    from load_saved_inputs import load_all
    cost = defaultdict(int)
    for k in ('HiGHS_LP_calls', 'new_parameter_candidates', 'Actor_calls', 'candidate_Actor_instances',
              'fresh_value_passes', 'fresh_value_updates', 'new_worlds', 'new_seeds', 'network_backward_calls',
              'training_steps', 'SLSQP_calls', 'Dykstra_calls', 'new_comparison_compilations',
              'old_comparison_compilations', 'baseline_DAG_passes', 'occupancy_DAG_passes',
              'new_model_parameter_candidates_after_failure', 'native_F32_forward_calls',
              'independent_exact_checks', 'exact_checks_completed', 'new_exact_calls'):
        cost[k] = 0
    result = {'schema': 'wsp.fresh5-q147-quantized-lp.result.v1', 'status': 'STARTED', 'accepted': False,
              'event_key': p['event_key'], 'protocol_sha256': sys.argv[2], 'cost': cost,
              'post_exposure_fixed_target_construction': True, 'fixed_target': [1, 86, 2],
              'no_target_witness_or_budget_switch': True, 'native_F32_execution_claimed': False,
              'global_Q147_infeasibility_claimed': False, 'continuous_law_safety_claimed': False,
              'production_applied': False, 'new_independent_worlds_claimed': False,
              'hard576_is_separate_acceptance_gate_not_guaranteed_by_construction': True}
    budget = Budget(r['wall_seconds'])
    def cpu_expired(_sig, _frame):
        raise BudgetExpired('Frozen479CPU soft/480hard limit')
    signal.signal(signal.SIGXCPU, cpu_expired)
    context = None
    try:
        stage(budget, result, 'input_source_runtime_preflight', p['stage_wall_caps_seconds']['preflight'])
        result['initial_binding'] = bind_manifests(p)
        need(str(Path(inherited.__file__).resolve()) == source_pins['upstream/run_linf_lp.py']['path'], 'inherited implementation origin')
        pins = load_json(p['input_manifest_pin'])['files']
        roots = {k: Path(v) for k, v in catalog['inherited_roots'].items()}
        old_protocol = load_json(pins['old_protocol'])
        args = SimpleNamespace(source_freeze_sha=pins['old_source_freeze']['sha256'], r3_root=roots['r3'], screen_root=roots['screen'])
        inherited_record = {}
        cost['inherited_context_prepare_calls'] += 1
        context = inherited.prepare_context(args, old_public, old_event, roots, old_protocol, inherited_record)
        result['inherited_preflight'] = inherited_record
        need(str(Path(context['jc'].__file__).resolve()) == source_pins['upstream/compiler.py']['path'], 'original compiler origin')
        result['runtime_before'] = bind_runtime(p, context['np'], context['scipy'])
        result['retained_artificial_qualifications'] = retained_qualification(catalog, pins)
        saved = load_all(context['np'], p, catalog, context, cost)
        end(budget, p)
        scientific_flow(context, saved, p, output, budget, result, cost)
        stage(budget, result, 'terminal_input_source_runtime_closure', p['stage_wall_caps_seconds']['closure'])
        result['terminal_binding'] = bind_manifests(p)
        result['terminal_inherited_solver_runtime'] = inherited.bind_solver_runtime(old_public, old_event)
        result['runtime_after'] = bind_runtime(p, context['np'], context['scipy'])
        result['terminal_identity_closure_passed'] = True
        end(budget, p)
    except BaseException as error:
        budget.close('failed_or_timed_out')
        result['accepted'] = False
        result['status'] = 'ONE_EVENT_EXCEPTION_OR_TIMEOUT_NO_ACCEPTANCE'
        result['error'] = {'type': type(error).__name__, 'message': str(error)}
        result['failed_stage'] = result.get('active_stage')
        write_json(output/'private/FAILURE.private.json', {'error': result['error'],
                   'active_stage': result.get('active_stage'), 'traceback': traceback.format_exc(), 'cost': cost})
    finally:
        budget.close()
        result['runtime'] = {'wall_seconds_before_final_receipts': time.monotonic()-started,
            'CPU_seconds_before_final_receipts': time.process_time()-cpu,
            'max_RSS_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            'stage_accounting': budget.rows, 'outer_owner_records_complete_reaped_child_CPU': True}
        result['input_output_integrity_scope'] = 'Success requires terminal full source/input/runtime identity closure; timeout may retain only a failed prefix.'
        need(result['accepted'] is False or result.get('terminal_identity_closure_passed') is True, 'acceptance requires terminal closure')
        result['output_before_final_receipts'] = check_output(output, r['output_bytes'])
        pin = save(output/'RESULT.json', result)
        save(output/'COMPLETE.json', {'status': 'COMPLETE', 'scientific_acceptance': result['accepted'], 'result': pin, 'automatic_retry': False})
        check_output(output, r['output_bytes'])
        print(json.dumps({'status': result['status'], 'accepted': result['accepted'], 'result': pin, 'cost': cost}, sort_keys=True), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
