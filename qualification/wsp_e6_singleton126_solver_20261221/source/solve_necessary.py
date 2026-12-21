"""One outer-SOCP call, one returned real point, conditional fixed exact dual check."""
import gzip
import hashlib
import json
import math
import sys
import time
import traceback
from pathlib import Path
import durable


def main(protocol_path, output):
    durable.checks_enabled()
    protocol = json.loads(protocol_path.read_bytes())
    if not protocol['review_complete'] or protocol['maximum_solver_calls'] != 1 or protocol['maximum_candidates'] != 0:
        raise ValueError('reviewed one-solve zero-checkpoint protocol required')
    for item in protocol['dependency_pins'].values():
        durable.checked(item)
    sys.path.insert(0, protocol['vendor'])
    import numpy as np
    import scipy
    import scipy.sparse as sp
    import clarabel
    import threadpoolctl
    import load_shared_problem as common
    import selected_inputs
    import compile_outer
    import check_terminal_point
    import check_terminal_dual
    if (np.__version__, scipy.__version__, clarabel.__version__) != ('2.3.5', '1.17.0', '0.11.1'):
        raise ValueError('frozen numerical dependency versions')
    start_wall, start_cpu = time.monotonic(), time.process_time()
    counts, artifacts = {}, []
    journal = output/'WORK_EVENTS.jsonl'
    result = dict(scientific_key=protocol['scientific_key'], scientific_completed=False,
                  status='ADMISSION_STARTED', counts=counts, new_weight_candidates=0,
                  new_F32_conversions=0, new_head_calls=0, new_argmax_calls=0, new_Actor_calls=0,
                  new_value_DP_calls=0, new_advantage_rows=0, training_steps=0,
                  Fresh6_read=False, blind_data_read=False, actual_NDU_qualified=False,
                  required_allowed_filter_inherited=True,
                  optimizer_internal_points_not_counted_as_one=True)
    def event(kind, **fields):
        durable.event(journal, kind, counts=counts.copy(), **fields)
    def write(name, raw):
        event('ARTIFACT_WRITE_INTENT', name=name, **durable.pin(raw))
        durable.write_bytes(output/name, raw)
        item = dict(name=name, **durable.pin(raw))
        artifacts.append(item)
        event('ARTIFACT_WRITE_COMPLETED', name=name, **durable.pin(raw))
        return item
    def save(name, obj):
        raw = (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
        return write(name, gzip.compress(raw, mtime=0) if name.endswith('.gz') else raw)
    def budget(stage, index):
        result['last_stage'], result['last_index'] = stage, index
        if time.process_time()-start_cpu > protocol['resource']['cpu_seconds']-5:
            raise TimeoutError('worker CPU soft budget')
        if time.monotonic()-start_wall > protocol['resource']['wall_seconds']-5:
            raise TimeoutError('worker wall threshold')
    exit_code = 1
    try:
        counts['necessary_solve_analysis_started'] = 1
        event('SCIENTIFIC_WORKER_ENTERED', maximum_solver_calls=1, maximum_checkpoints=0)
        threadpoolctl.threadpool_limits(limits=1)
        pools = threadpoolctl.threadpool_info()
        if not all(x['num_threads'] == 1 for x in pools):
            raise ValueError('single-thread numerical libraries required')
        save('NUMERICAL_ENVIRONMENT.json', dict(python=sys.version, numpy=np.__version__,
             scipy=scipy.__version__, clarabel=clarabel.__version__, threadpools=pools))
        data = {name: durable.checked(pin) for name, pin in protocol['shared_inputs'].items()}
        upstream = json.loads(durable.checked(protocol['upstream_protocol']))
        event('ORIGINAL_SHARED_DECODE_INTENT', original_numeric_gates=46686)
        compiled = common.load_problem(np, {n: data[n] for n in protocol['common_input_names']},
                                       upstream, counts, budget)
        event('ORIGINAL_SHARED_DECODE_COMPLETED')
        selected = selected_inputs.load(data, protocol, counts, event)
        a, b, domain, compile_report = compile_outer.compile_problem(
            compiled, selected, counts, write, save, event, budget)
        settings = clarabel.DefaultSettings()
        for key, value in protocol['solver_settings'].items():
            setattr(settings, key, value)
        if str(settings) != protocol['solver_settings_repr']:
            raise ValueError('complete frozen solver settings changed')
        save('SOLVER_INTENT.json', dict(maximum_calls=1, settings_repr=str(settings),
             objective='zero quadratic and zero linear objective; pure feasibility',
             original_exact_domain_contains_no_added_rho_tau=True,
             exact_original_necessary_domain_contained_in_exact_outer_SOCP=True,
             numerical_infeasible_is_not_original_domain_proof=True))
        counts['solver_constructions_started'] = 1
        event('SOLVER_CONSTRUCTION_INTENT', maximum_iterations=200)
        solver = clarabel.DefaultSolver(sp.csc_matrix((147, 147)), np.zeros(147), a, b,
                 [clarabel.NonnegativeConeT(13836), clarabel.SecondOrderConeT(148)], settings)
        counts['solver_constructions_completed'] = 1
        counts['solver_calls_started'] = 1
        event('SOLVER_CALL_INTENT', maximum_calls=1, time_limit_seconds=120)
        solution = solver.solve()
        counts['solver_calls_completed'] = counts['solver_calls'] = 1
        counts['optimizer_internal_iterations'] = int(solution.iterations)
        event('SOLVER_CALL_COMPLETED', numerical_status=str(solution.status))
        summary = {name: float(getattr(solution, name)) for name in
                   ('obj_val', 'obj_val_dual', 'solve_time', 'r_prim', 'r_dual')}
        summary = {k: v if math.isfinite(v) else repr(v) for k, v in summary.items()}
        summary.update(status=str(solution.status), iterations=int(solution.iterations),
                       original_infeasibility_proved_by_status=False,
                       objective='identically_zero', numerical_tolerance_is_not_exact_gate_tolerance=True)
        vectors = dict(x=solution.x, z=solution.z, s=solution.s)
        for index, (role, values) in enumerate(vectors.items()):
            counts['terminal_vector_writes_started'] = index+1
            event('TERMINAL_VECTOR_WRITE_INTENT', role=role)
            write('SOLVER_TERMINAL_'+role+'.f64le', np.asarray(values, dtype='<f8').tobytes())
            counts['terminal_vector_writes_completed'] = index+1
        summary['returned_vector_lengths'] = {k: len(v) for k, v in vectors.items()}
        save('SOLVER_TERMINAL_STATUS.json', summary)
        result['solver'] = summary
        budget('before_unique_real_terminal_point', 0)
        point = check_terminal_point.check(compiled, selected, vectors['x'], counts, save, event, budget)
        result['real_terminal_point'] = point
        result['new_real_parameter_points_checked'] = int(point['checked'])
        if point['weak_pass']:
            result.update(status='EXACT_REAL_NECESSARY_SUBSYSTEM_FEASIBLE',
                          exact_original_necessary_real_domain_excluded=False,
                          exact_dual=dict(checked=False, excluded=False, reason='exact_weak_real_point_passed'))
        else:
            budget('before_conditional_exact_terminal_dual', 0)
            dual = check_terminal_dual.check(compiled, selected, domain, vectors['z'], counts,
                                             write, save, event, budget)
            result['exact_dual'] = dual
            result.update(status='EXACT_NECESSARY_DOMAIN_EXCLUDED' if dual['excluded']
                          else 'NUMERICAL_OR_EXACT_POSTCHECK_UNRESOLVED',
                          exact_original_necessary_real_domain_excluded=dual['excluded'])
        for pin in protocol['shared_inputs'].values():
            durable.checked(pin)
        for pin in protocol['dependency_pins'].values():
            durable.checked(pin)
        durable.checked(protocol['upstream_protocol'])
        for name, pin in protocol['source_pins'].items():
            durable.checked(dict(pin, path=str(Path(__file__).resolve().parent/name)))
        counts['necessary_solve_analysis_completed'] = 1
        result.update(scientific_completed=True, all_inputs_and_sources_postverified=True,
                      no_full_safe_action_or_quality_admission=True,
                      original_constraints_report=compile_report['constant_and_trust'])
        event('SCIENTIFIC_ANALYSIS_COMPLETED', status=result['status'])
        exit_code = 0
    except BaseException as exc:
        result.update(status='FAILED_CLOSED', error_type=type(exc).__name__, error=str(exc))
        write('EXCEPTION.txt', traceback.format_exc().encode())
    finally:
        result.setdefault('new_real_parameter_points_checked', counts.get('terminal_finite_point_checks_completed', 0))
        result.update(cpu_seconds=time.process_time()-start_cpu, wall_seconds=time.monotonic()-start_wall,
                      exit_code=exit_code, completed_artifacts=artifacts.copy())
        save('RESULT_PUBLIC.json', result)
        print(json.dumps(result, sort_keys=True), flush=True)
        if exit_code:
            raise SystemExit(exit_code)


if __name__ == '__main__':
    durable.checks_enabled()
    main(Path(sys.argv[1]), Path(sys.argv[2]))
