#!/usr/bin/env python3
"""Prepare or run the fixed ABBAABBA same-output timing series once."""
import argparse, hashlib, json, math, os, resource, sys, time, traceback, types
from pathlib import Path

HELPER_SHA = '05a1f0e88ed701ea322b05c5bd7ef6d71b62a56817baf671bd918869f1314478'
PINS_SHA = '24f736cc2d135ec89bb12a358abd4f10e52e2f3c508397a4799e43c824d777f5'
PROGRAMS = {'A': 'b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320',
            'B': 'c9ac84fd786e8ffeb9c8ff973a2f4c0f00642ffe6947dc6929a46e066496f1a8'}
ORIGINAL_RECORD_SHA = '137a8a4a1c848495cb61cd9e286a671a59ae45aa879e9cb38e06416f17e3f9de'
ORIGINAL_DELTA_SHA = '8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005'
CHILD_SHA = '6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'
ORDER = ('A', 'B', 'B', 'A', 'A', 'B', 'B', 'A')
sys.dont_write_bytecode = True

def sha(raw): return hashlib.sha256(raw).hexdigest()
def need(value, why):
    if not value: raise ValueError(why)

def write_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False); f.write('\n'); f.flush(); os.fsync(f.fileno())

def cpu_counts(raw): return {key: int(value) for key, value in (line.split() for line in raw.splitlines())}

def timed_update(call, cgroup):
    """No serialization, apply_patch, tensor inspection or load reads in this interval."""
    before = (cgroup / 'cpu.stat').read_text()
    r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic_ns()
    value = error = None
    try: value = call()
    except BaseException as exc: error = exc
    end = time.monotonic_ns()
    r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = (cgroup / 'cpu.stat').read_text()
    a, b = cpu_counts(before), cpu_counts(after)
    observation = {'run_update_wall_seconds': (end - start) / 1e9, 'cpu_stat_before': before, 'cpu_stat_after': after,
                   'cgroup_cpu_seconds': {key.replace('_usec', '_seconds'): (b[key] - a[key]) / 1e6
                                          for key in ('usage_usec', 'user_usec', 'system_usec')},
                   'rusage_children_user_seconds': r1.ru_utime - r0.ru_utime,
                   'rusage_children_system_seconds': r1.ru_stime - r0.ru_stime,
                   'rusage_is_not_assumed_to_cover_all_descendants': True}
    return value, error, observation

def paired_analysis(rows):
    need(len(rows) == 8 and all(row['passed'] for row in rows), 'All eight identity-qualified observations required')
    pairs = []
    for i in (0, 2, 4, 6):
        pair = rows[i:i + 2]
        a = next(row for row in pair if row['program'] == 'A')
        b = next(row for row in pair if row['program'] == 'B')
        item = {'positions': [i + 1, i + 2], 'A_position': a['position'], 'B_position': b['position']}
        for label, get in (
            ('driver_update_seconds', lambda r: r['driver_update_s']),
            ('run_update_wall_seconds', lambda r: r['timing']['run_update_wall_seconds']),
            ('run_update_cgroup_cpu_seconds', lambda r: r['timing']['cgroup_cpu_seconds']['usage_seconds'])):
            av, bv = get(a), get(b)
            need(all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in (av, bv)), 'Finite positive times')
            item[label] = {'A': av, 'B': bv, 'A_over_B': av / bv, 'A_minus_B': av - bv}
        pairs.append(item)
    keys = ('driver_update_seconds', 'run_update_wall_seconds', 'run_update_cgroup_cpu_seconds')
    return {'pairs': pairs, 'n_predeclared_adjacent_pairs': 4,
            'geometric_mean_A_over_B': {key: math.exp(sum(math.log(row[key]['A_over_B']) for row in pairs) / 4) for key in keys},
            'known_fixed_workload_only': True, 'general_speedup_claim': False, 'bp_comparison': False}

def execute(args, helper, pins, original, original_raw, delta_raw, result, guards):
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[name] = '4'
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    resources = helper.cgroup_snapshot()
    need(resources['cpu.max'] == '400000 100000' and resources['memory.max'] == '8589934592', 'Same actual 4 CPU / 8 GiB cgroup')
    need(os.getpriority(os.PRIO_PROCESS, 0) == 10, 'Actual nice 10')
    result['cgroup_before'] = resources
    cgroup = Path(resources['path'])
    need(not any(n == 'weightcode' or n.startswith('weightcode.') for n in sys.modules), 'No earlier WeightCode import')
    source = args.out / 'verified_source'
    copied = helper.verify_source(args.source_root, pins, source)
    sys.path.insert(0, str(source))
    import numpy as np
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256, save_params
    from weightcode.examples.replay import stage_student, session_limits, recorded_experience_sha256
    from weightcode.harness.seqskill import scan_experience
    from weightcode.harness.program import ProgramProblem, Update, load_deltas, stage_inputs, run_update, write_derived_patch
    from weightcode.patch import apply_patch
    from weightcode.sandbox.program import ProgramSandbox, PROGRAM_WALL_S
    need(np.__version__ == '2.3.5' and sys.version_info[:3] == (3, 12, 3) and PROGRAM_WALL_S == 300.0, 'Pinned Python / NumPy / program wall')
    sandbox = ProgramSandbox(python=Path(sys.executable), memory_bytes=8 * 2**30, threads=4, bwrap=args.bwrap)
    need(sandbox.as_dict() == original['sandbox'], 'Same original sandbox, driver and interpreter')
    result['sandbox'] = sandbox.as_dict()
    instance = load_instance(args.hf_root / 'weights/instances/ncc5c260f')
    session = args.hf_root / 'records/sessions/s9be29c2c302e4daa'
    limits = session_limits(session); parent_sha = params_sha256(instance.params)
    original_deltas = load_deltas(args.original_deltas, instance.params)
    payload = original['run']['result']
    old = Update(deltas=original_deltas, hypothesis=payload['hypothesis'], predicted_effect=payload['predicted_effect'],
                 record=original, deltas_path=args.original_deltas)
    original_patch_dir = args.out / 'original_delta_reconstruction'; original_patch_dir.mkdir()
    original_patch = write_derived_patch(old, instance.params, parent_sha, original_patch_dir)
    original_child = apply_patch(instance.params, original_patch, original_patch_dir, limits, parent_sha)
    need(original_child.child_sha256 == CHILD_SHA and original_child.n_changed == 257, 'Same original child reconstructed')
    save_params(args.out / 'REFERENCE_CHILD.npz', original_child.child)
    helper.write_new(args.out / 'ORIGINAL_UPDATE_RECORD.json', original_raw)
    helper.write_new(args.out / 'ORIGINAL_DELTAS.npz', delta_raw)
    started = time.monotonic()
    experience = scan_experience(instance)
    need(experience[1]['content_sha256'] == recorded_experience_sha256(session), 'Same experience')
    student, experience_file, experience_record = stage_student(instance, args.out / 'student', experience=experience)
    result['experience_and_staging_seconds_outside_timing'] = time.monotonic() - started
    result['host_experience_forward_recheck_performed_once'] = True
    write_json(args.out / 'EXPERIENCE_RECORD.json', experience_record)
    staged_programs = {'A': args.original_program, 'B': args.candidate_program}
    for position, label in enumerate(ORDER, 1):
        guards()
        need(helper.verify_source(source, pins) == copied, 'Execution source unchanged before run')
        need(params_sha256(instance.params) == parent_sha, 'Parent unchanged before run')
        actual = helper.cgroup_snapshot()
        need(actual['cpu.max'] == '400000 100000' and actual['memory.max'] == '8589934592', 'Resource limits unchanged')
        run_dir = args.out / ('run_%02d_%s' % (position, label)); run_dir.mkdir()
        program = staged_programs[label]
        inputs = stage_inputs(run_dir / 'prechecked_inputs', student, experience_file, program)
        staged = {'inputs_sha256': inputs, 'program_file': program.name, 'program_sha256': PROGRAMS[label]}
        need(helper.program_independent_inputs(staged) == helper.program_independent_inputs(original), 'Same original non-program inputs')
        row = {'position': position, 'program': label, 'program_sha256': PROGRAMS[label], 'passed': False,
               'load_before': os.getloadavg(), 'prechecked_inputs': inputs, 'attempts': 1, 'replacements': 0}
        write_json(run_dir / 'ATTEMPT.json', row)
        result['run_update_calls'] += 1
        update, error, observation = timed_update(lambda: run_update(student, experience_file, program,
            run_dir / 'program_run', sandbox, wall_s=300.0), cgroup)
        row['timing'] = observation; row['load_after'] = os.getloadavg()
        result['runs'].append(row)
        if error is not None:
            row['failure'] = {'type': type(error).__name__, 'message': str(error),
                              'traceback': ''.join(traceback.format_exception(type(error), error, error.__traceback__))}
            ended_record = error.run if isinstance(error, ProgramProblem) else None
            if ended_record is not None: write_json(run_dir / 'UPDATE_RECORD.json', ended_record)
            row['completed_failure_record_available'] = bool(ended_record and isinstance(ended_record.get('run'), dict)
                                                            and ended_record['run'].get('exit_code') is not None)
            write_json(run_dir / 'OBSERVATION.json', row)
            need(row['completed_failure_record_available'], 'Unverified run termination: halt without replacement')
            guards()
            need(params_sha256(instance.params) == parent_sha, 'Parent unchanged after failed run')
            need(helper.verify_source(source, pins) == copied, 'Execution source unchanged after failed run')
            continue
        try:
            write_json(run_dir / 'UPDATE_RECORD.json', update.record)
            need(update.record['inputs_sha256'] == inputs, 'Actual staged inputs match prechecked original bytes')
            need(update.record['sandbox'] == original['sandbox'] and update.record['wall_s'] == 300.0, 'Same actual run sandbox and deadline')
            patch_dir = run_dir / 'patch'; patch_dir.mkdir()
            patch = write_derived_patch(update, instance.params, parent_sha, patch_dir)
            child = apply_patch(instance.params, patch, patch_dir, limits, parent_sha)
            row['complete_child_bytes_equal'] = helper.arrays_bit_equal(child.child, original_child.child)
            row['child_summary'] = child.summary()
            row['child_canonical_sha256'] = params_sha256(child.child)
            row['delta_tensor_bytes_equal_original'] = helper.arrays_bit_equal(update.deltas, original_deltas)
            row['delta_npz_sha256'] = sha(helper.raw_read(update.deltas_path))
            row['driver_update_s'] = update.record['run']['result']['update_s']
            row['program_process_wall_s'] = update.record['run']['duration_s']
            write_json(run_dir / 'CHILD_PARAMETER_IDENTITY.json', {'canonical_sha256': row['child_canonical_sha256'],
                       'tensors': helper.tensors_identity(child.child), 'complete_child_bytes_equal': row['complete_child_bytes_equal']})
            need(row['complete_child_bytes_equal'] and row['child_canonical_sha256'] == CHILD_SHA and child.n_changed == 257,
                 'All output parameter bytes and exactly 257 changes required')
            need(params_sha256(instance.params) == parent_sha, 'Parent unchanged after run')
            guards(); need(helper.verify_source(source, pins) == copied, 'Execution source unchanged after run')
            row['passed'] = True
        except BaseException as exc:
            row['failure'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
            raise
        finally:
            write_json(run_dir / 'OBSERVATION.json', row)
        print(json.dumps({'position': position, 'program': label, 'passed': True, 'driver_update_s': row['driver_update_s'],
                          'timing': observation, 'child_sha256': row['child_canonical_sha256']}), flush=True)
    result['cgroup_after'] = helper.cgroup_snapshot()
    for name, module in tuple(sys.modules.items()):
        if (name == 'weightcode' or name.startswith('weightcode.')) and getattr(module, '__file__', None):
            need(Path(module.__file__).resolve().is_relative_to(source), 'Only freshly verified WeightCode source imported')
    result['complete'] = len(result['runs']) == 8 and all(row['passed'] for row in result['runs'])
    if result['complete']: result['paired_analysis'] = paired_analysis(result['runs'])

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('source-root', 'hf-root', 'helper', 'pins', 'original-program', 'candidate-program',
                 'original-update-record', 'original-deltas', 'out'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--bwrap', type=Path, default=Path('/usr/bin/bwrap'))
    p.add_argument('--expected-launcher-sha256')
    p.add_argument('--execute', action='store_true')
    args = p.parse_args(argv)
    for name, value in vars(args).items():
        if isinstance(value, Path): setattr(args, name, value.absolute())
    need(args.out.resolve() == args.out, 'Canonical new output')
    for root in (args.source_root, args.hf_root):
        need(not args.out.is_relative_to(root) and not root.is_relative_to(args.out), 'Isolated output outside input roots')
    args.out.mkdir(parents=True, exist_ok=False)
    result = {'schema': 'weightcode-fixed-interleaved-timing-v1', 'order': ORDER, 'execute_requested': args.execute,
              'preflight_complete': False, 'complete': False, 'run_update_calls': 0, 'test_readout_calls': 0,
              'llm_calls': 0, 'new_semantic_samples': 0, 'automatic_retry': False, 'runs': [], 'failure': None,
              'program_wall_s': 300.0, 'required_outer_timeout_s': 3600, 'post_guard_failures': []}
    guard = None; started = time.monotonic()
    try:
        need(args.helper.resolve(strict=True) == args.helper, 'Canonical nonsymlink helper')
        helper_raw = args.helper.read_bytes(); need(sha(helper_raw) == HELPER_SHA, 'Exact reviewed helper')
        # Execute the bytes actually hashed above; do not load a stale cached pyc.
        helper = types.ModuleType('fixed_timing_helper'); helper.__file__ = str(args.helper)
        exec(compile(helper_raw, str(args.helper), 'exec'), helper.__dict__)
        launcher_raw = helper.raw_read(Path(__file__).absolute())
        need(not args.execute or sha(launcher_raw) == args.expected_launcher_sha256, 'Externally pinned timing launcher')
        pins_raw = helper.raw_read(args.pins); need(sha(pins_raw) == PINS_SHA, 'Fixed source/input manifest')
        pins = helper.decode(pins_raw)
        source_rows = helper.verify_source(args.source_root, pins)
        proxy = argparse.Namespace(hf_root=args.hf_root, program=args.candidate_program,
            original_update_record=args.original_update_record, original_deltas=args.original_deltas,
            expected_original_update_record_sha256=ORIGINAL_RECORD_SHA)
        hf_rows = helper.verify_inputs(proxy, pins)
        original, original_raw, delta_raw = helper.original_record(proxy, required=True)
        need(sha(delta_raw) == ORIGINAL_DELTA_SHA, 'Same actual original raw delta')
        a_raw = helper.raw_read(args.original_program); b_raw = helper.raw_read(args.candidate_program)
        need(sha(a_raw) == PROGRAMS['A'] and sha(b_raw) == PROGRAMS['B'], 'Exact two frozen programs')
        def guard():
            need(helper.raw_read(Path(__file__).absolute()) == launcher_raw, 'Timing launcher unchanged')
            need(helper.raw_read(args.helper) == helper_raw and helper.raw_read(args.pins) == pins_raw, 'Helper and manifest unchanged')
            need(helper.verify_source(args.source_root, pins) == source_rows, 'Original source unchanged')
            need(helper.verify_inputs(proxy, pins) == hf_rows, 'HF and candidate unchanged')
            need(helper.raw_read(args.original_program) == a_raw and helper.raw_read(args.candidate_program) == b_raw, 'Programs unchanged')
            need(helper.raw_read(args.original_update_record) == original_raw and helper.raw_read(args.original_deltas) == delta_raw, 'Original evidence unchanged')
        result['source_identity'] = {'commit': pins['source_commit'], 'tree': pins['source_tree'], 'files': source_rows}
        result['hf_identity'] = hf_rows
        result['launcher_sha256'] = sha(launcher_raw); result['helper_sha256'] = HELPER_SHA; result['pins_sha256'] = PINS_SHA
        result['original_record_sha256'] = ORIGINAL_RECORD_SHA; result['original_delta_sha256'] = ORIGINAL_DELTA_SHA
        result['preflight_complete'] = True
        write_json(args.out / 'EXECUTION_PLAN.json', result)
        if args.execute: execute(args, helper, pins, original, original_raw, delta_raw, result, guard)
    except BaseException as exc:
        result['failure'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        result['complete'] = False
    finally:
        if guard is not None:
            try: guard()
            except BaseException as exc:
                result['complete'] = False; result['post_guard_failures'].append({'type': type(exc).__name__, 'message': str(exc)})
        result['unattempted_positions'] = list(range(result['run_update_calls'] + 1, 9))
        result['outer_launcher_wall_s'] = time.monotonic() - started
        write_json(args.out / 'RESULT.json', result)
        print(json.dumps({'execute_requested': args.execute, 'complete': result['complete'],
                          'preflight_complete': result['preflight_complete'], 'run_update_calls': result['run_update_calls'],
                          'failure': result['failure'], 'paired_analysis': result.get('paired_analysis')}), flush=True)
    return 0 if result['failure'] is None and not result['post_guard_failures'] and (result['complete'] or not args.execute) else 2

if __name__ == '__main__': raise SystemExit(main())
