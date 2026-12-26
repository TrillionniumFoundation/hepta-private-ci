"""Independent one-point acceptance only: no compiler, optimizer, RN or new candidate."""
from pathlib import Path
from collections import defaultdict
import datetime, json, os, resource, signal, sys, time, traceback
ORIGINAL = Path('/workspace/scratch/4e1fca64878e/fresh5_q147_quantized_lp_preparation_20261220_r1/source')
sys.path.insert(0, str(ORIGINAL))
from bound_io import (need, load_protocol, load_json, read_pin, bind_manifests, bind_runtime,
                      check_output, install_parent_death_guard, save)


def bind_extra(p):
    manifest = load_json(p['validation_inputs_pin'])
    for pin in manifest['files'].values():
        read_pin(pin)
    qualification = load_json(p['adapter_qualification_pin'])
    need(qualification['status'] == 'PASSED' and qualification['scientific_calls'] == 0,
         'retained artificial adapter regression')
    source = load_json(p['source_manifest_pin'])['files']
    for name, digest in qualification['sources'].items():
        need(source[name]['sha256'] == digest, 'qualified validation source identity')
    return manifest['files']


def main():
    start, cpu = time.monotonic(), time.process_time()
    need(len(sys.argv) == 4, 'protocol, SHA, owner PID')
    p, _ = load_protocol(sys.argv[1], sys.argv[2])
    need(p['schema'] == 'wsp.fresh5-q147-fixed-point-validation.protocol.v1', 'separate validation event')
    install_parent_death_guard(int(sys.argv[3]))
    os.umask(0o077)
    cap = p['resources']
    resource.setrlimit(resource.RLIMIT_CPU, (cap['CPU_soft_seconds'], cap['CPU_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_AS, (cap['address_space_bytes'], cap['address_space_bytes']))
    need(all(os.environ.get(k) == v for k, v in cap['thread_env'].items()), 'unchanged thread environment')
    need(0 in os.sched_getaffinity(0), 'CPU0 available')
    os.sched_setaffinity(0, {0})
    output = Path(p['output_root']); output.mkdir(mode=0o700, exist_ok=False)
    private = output/'private'; private.mkdir()
    save(output/'RUN_STARTED.json', {'event_key': p['event_key'], 'protocol_sha256': sys.argv[2],
         'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'pid': os.getpid(),
         'owner_pid': os.getppid(), 'no_solver_or_new_candidate': True})
    catalog = load_json(p['catalog_pin'])
    old_public, old_event = Path(catalog['old_public_root']), Path(catalog['old_event_root'])
    sys.path.insert(2, str(old_public))
    from event_io import Budget, BudgetExpired, write_json
    from validation_support import numeric_profile
    import run_linf_lp as inherited
    from load_saved_inputs import load_all, fixed_non_Q
    from recover_saved_witnesses import restore_for_frozen_worlds
    from validation_full_gate import evaluate_once
    cost = defaultdict(int)
    for name in ('HiGHS_LP_calls', 'new_parameter_candidates', 'new_comparison_compilations',
                 'old_comparison_compilations', 'model_Q_word_roundings', 'model_Q_word_exact_lifts',
                 'new_exact_checker_calls', 'Actor_calls', 'candidate_Actor_instances',
                 'fresh_value_passes', 'fresh_value_updates', 'baseline_DAG_passes',
                 'new_worlds', 'new_seeds', 'network_backward_calls', 'training_steps',
                 'occupancy_DAG_passes', 'continuous_law_DAG_passes'):
        cost[name] = 0
    result = {'schema': 'wsp.fresh5-q147-fixed-point-validation.result.v1', 'event_key': p['event_key'],
              'protocol_sha256': sys.argv[2], 'status': 'STARTED', 'accepted': False, 'cost': cost,
              'prior_attempt_accepted_false_remains_unchanged': True,
              'new_construction_or_changed_acceptance_thresholds': False,
              'native_F32_forward_claimed': False, 'fresh_generalization_claimed': False}
    budget = Budget(cap['wall_seconds'])
    def begin(name, seconds):
        result['active_stage'] = name; budget.begin(name, seconds)
    def cpu_expired(_s, _f):
        raise BudgetExpired('Independent validation CPU soft/hard cap')
    signal.signal(signal.SIGXCPU, cpu_expired)
    try:
        begin('fixed_input_and_reused_exact_certificate_binding', p['stage_wall_caps_seconds']['preflight'])
        result['initial_binding'] = bind_manifests(p)
        extra = bind_extra(p)
        old_result = load_json(extra['failed_attempt_result'])
        old_owner = load_json(extra['failed_attempt_owner'])
        freeze = load_json(extra['candidate_freeze'])
        old_exact = load_json(extra['old_exact_receipt'])
        new_exact = load_json(extra['new_exact_receipt'])
        need(old_result['accepted'] is False and old_owner['scientific_acceptance'] is False
             and old_result['cost']['Actor_calls'] == old_result['cost']['fresh_value_passes'] == 0,
             'previous failed boundary retained')
        point = extra['candidate']
        need(point['sha256'] == p['fixed_candidate_sha256'] == '939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff'
             and {k: point[k] for k in ('bytes', 'sha256')} == freeze['model'] == old_result['candidate_freeze']['model'],
             'exact same complete previously frozen candidate')
        need(old_exact['primal_pass'] and old_exact['constraint_count'] == 36364
             and old_exact['negative_constraint_indices'] == []
             and new_exact['passed'] and new_exact['comparisons'] == 10322
             and new_exact['failed_row_indices'] == [], 'both original completed exact receipts pass')
        need(old_result['old_exact_gate']['primal_pass'] and old_result['new_exact_gate']['passed'],
             'failed event itself binds both passed checks before Actor boundary')
        cost['reused_exact_certificates'] = 2
        result['reused_proof_pins'] = {k: extra[k] for k in ('candidate', 'candidate_freeze', 'old_exact_receipt', 'new_exact_receipt', 'failed_attempt_result')}
        result['prior_owner_cost'] = old_owner
        import numpy as np
        import scipy
        import scipy.optimize
        result['runtime_before'] = bind_runtime(p, np, scipy)
        result['solver_file_identity_without_solver_call'] = inherited.bind_solver_runtime(old_public, old_event)
        pins = load_json(p['input_manifest_pin'])['files']
        base = load_json(pins['modelR3'])
        candidate = load_json(point)
        fixed_non_Q(candidate, base)
        need(freeze['all_non_Q_literal_fields_identical_R3'] and freeze['all_49_Belief_words_identical_R3'],
             'same parameter family and stored certificate')
        old_coeff = load_json(extra['old_saved_coefficients'])
        centers = old_coeff['centers']
        need(len(centers) == 8202, 'original saved center metadata, not a new numeric compilation')
        selected = load_json(extra['old_selected_target'])
        context = {'base': base, 'problem': {'centers': centers}, 'selected': selected}
        saved = load_all(np, p, catalog, context, cost)
        witnesses, rows = load_json(extra['saved_witnesses']), load_json(extra['saved_comparisons'])
        for name, key in (('saved_witnesses', 'witnesses'), ('saved_comparisons', 'comparisons')):
            need({k: extra[name][k] for k in ('bytes', 'sha256')} == old_result['new_compilation'][key],
                 'same saved pre-LP metadata identity')
        compiled = restore_for_frozen_worlds(saved, witnesses, rows, cost)
        write_json(private/'RESTORED_GATE_METADATA_RECEIPT.json',
                   {'witnesses': extra['saved_witnesses'], 'rows': extra['saved_comparisons'],
                    'counts': dict(cost), 'new_witness_choices': 0, 'new_numeric_comparisons_compiled': 0})
        budget.end(); check_output(output, cap['output_bytes'])
        begin('same_point_original_Actor_and_all49_hard_value_gates', p['stage_wall_caps_seconds']['Actor_DP'])
        replay = evaluate_once(np, context, saved, compiled, candidate, private, cost)
        write_json(private/'COMPLETE_ACTOR_VALUE_RESULT.private.json.gz', replay, True)
        result['validation'] = {k: v for k, v in replay.items() if k not in ('world_summaries', 'forward_reports')}
        result['accepted'] = replay['all_gates_pass']
        result['status'] = 'SAME_POINT_ALL49_HARD_GATES_PASSED' if result['accepted'] else 'SAME_POINT_ACTOR_OR_VALUE_GATE_REJECTED'
        budget.end(); check_output(output, cap['output_bytes'])
        begin('terminal_immutable_input_source_runtime_binding', p['stage_wall_caps_seconds']['closure'])
        result['terminal_binding'] = bind_manifests(p)
        bind_extra(p)
        result['runtime_after'] = bind_runtime(p, np, scipy)
        result['terminal_identity_closure_passed'] = True
        budget.end()
    except BaseException as error:
        budget.close('failed_or_timed_out'); result['accepted'] = False
        result['status'] = 'SAME_POINT_VALIDATION_ERROR_OR_TIMEOUT_NO_ACCEPTANCE'
        result['error'] = {'type': type(error).__name__, 'message': str(error)}
        write_json(private/'FAILURE.private.json', {'error': result['error'], 'stage': result.get('active_stage'),
                   'traceback': traceback.format_exc(), 'cost': cost})
    finally:
        budget.close()
        need(not result['accepted'] or result.get('terminal_identity_closure_passed'), 'acceptance needs closure')
        result['runtime'] = {'wall_seconds_before_receipts': time.monotonic()-start,
            'CPU_seconds_before_receipts': time.process_time()-cpu,
            'max_RSS_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024, 'stages': budget.rows}
        result['scope'] = 'Independent acceptance of the same939b point on the same exposed49 worlds and two fixed endpoint laws; prior failed attempt remains false. No new LP/RN/candidate, continuous-law or current-Trader claim.'
        check_output(output, cap['output_bytes'])
        pin = save(output/'RESULT.json', result)
        save(output/'COMPLETE.json', {'status': 'COMPLETE', 'scientific_acceptance': result['accepted'], 'result': pin, 'automatic_retry': False})
        check_output(output, cap['output_bytes'])
        print(json.dumps({'status': result['status'], 'accepted': result['accepted'], 'result': pin, 'cost': cost}, sort_keys=True), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
