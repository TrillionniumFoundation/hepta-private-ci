"""One post-observation central BLAS=1 configuration diagnostic; no automatic retry."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
REFERENCE_COMMIT = '0cf32885d130afd83b7c44281ce7eda3e595da3f'
REFERENCE_PROTOCOL = 'ddcddde5dbbaa6ec99ef02f301b085fa09fc2c3311a0b0b81a32403c1d6e6384'
REFERENCE_RUN_ID = 'b5e230e8ffbf692f7df98bd1b8d87e7074fe4ac7bd21f7f388cc00c6cdc3de37'
ORIGINAL_SOURCES = {'checks.py', 'math_core.py', 'measure.py', 'run.py', 'train.py', 'wire.py'}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def identity(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return {'bytes': Path(path).stat().st_size, 'sha256': digest.hexdigest()}


def require_identity(path, expected):
    actual = identity(path)
    if actual != expected:
        raise ValueError('frozen file identity mismatch: ' + str(path))
    return actual


def save_json(path, value):
    temporary = Path(path).with_suffix(Path(path).suffix + '.tmp')
    temporary.write_bytes(canonical(value) + b'\n')
    temporary.replace(path)


def verify_source_freeze(expected_protocol_sha256):
    path = ROOT / 'BLAS1_PROTOCOL.json'
    if identity(path)['sha256'] != expected_protocol_sha256:
        raise ValueError('BLAS1 protocol identity mismatch')
    protocol = json.loads(path.read_text())
    if (protocol['reference']['source_commit'] != REFERENCE_COMMIT
            or protocol['reference']['run_id'] != REFERENCE_RUN_ID
            or identity(ROOT / 'PROTOCOL.json')['sha256'] != REFERENCE_PROTOCOL):
        raise ValueError('original source/protocol/run identity mismatch')
    original = json.loads((ROOT / 'PROTOCOL.json').read_text())
    if (set(original['source_sha256']) != ORIGINAL_SOURCES
            or set(protocol['source_sha256']) != ORIGINAL_SOURCES | {Path(__file__).name}):
        raise ValueError('unexpected frozen source set')
    for name in ORIGINAL_SOURCES:
        if protocol['source_sha256'][name] != original['source_sha256'][name]:
            raise ValueError('original source identity was redefined')
    for name, digest in protocol['source_sha256'].items():
        if identity(ROOT / name)['sha256'] != digest:
            raise ValueError('frozen source changed: ' + name)
    for name, expected in protocol['preserved_artifacts'].items():
        require_identity(ROOT / name, expected)
    return protocol


def reference_central_profile2_to_observed_blas1(reference_expected):
    """Adapt only the original central observation profile; keep its algorithm intact."""
    if type(reference_expected) is not int or reference_expected != 2:
        raise ValueError('BLAS1 adapter accepts only the central reference profile 2')
    from math_core import environment
    observed = environment(1)
    observed['configuration_adapter'] = {
        'name': 'reference_central_profile2_to_observed_blas1',
        'reference_expected_blas_threads': 2,
        'current_expected_blas_threads': 1,
        'actual_getter_validation': 'math_core.environment(1)',
    }
    return observed


def original_output_root(args):
    stage, central, output = args.stage.resolve(), args.reference_central.resolve(), args.out.resolve()
    if stage.name != 'staging' or central.name != 'central' or stage.parent != central.parent:
        raise ValueError('stage and reference-central must belong to the original output tree')
    if output == stage.parent or stage.parent in output.parents:
        raise ValueError('new diagnostic output must be outside the original output tree')
    return stage.parent


def worker_main(args):
    original_output_root(args)
    verify_source_freeze(args.protocol_sha256)
    import train
    train.environment = reference_central_profile2_to_observed_blas1
    sys.argv = [str(ROOT / 'train.py'), '--mode', 'central', '--stage', str(args.stage),
                '--out', str(args.out), '--run-id', REFERENCE_RUN_ID]
    train.main()


def diagnostic(args):
    original_root = original_output_root(args)
    args.out.mkdir(parents=True, exist_ok=False)
    started, before_self = time.perf_counter(), resource.getrusage(resource.RUSAGE_SELF)
    record = {
        'status': 'started',
        'kind': 'single_sequential_post_observation_configuration_diagnostic',
        'reference_source_commit': REFERENCE_COMMIT,
        'reference_run_id': REFERENCE_RUN_ID,
        'diagnostic_protocol_sha256': args.protocol_sha256,
        'scientific_worker_launches': 0,
        'new_held_out_accesses': 0,
        'new_backbone_forward': 0,
        'new_backbone_backward': 0,
    }
    try:
        protocol = verify_source_freeze(args.protocol_sha256)
        reference = protocol['reference']
        require_identity(original_root / 'MANIFEST.json', reference['output_manifest'])
        require_identity(original_root / 'RESULTS.json', reference['results'])
        require_identity(args.stage / 'MANIFEST.json', reference['stage_manifest'])
        require_identity(args.inputs, reference['input'])
        original_results = json.loads((original_root / 'RESULTS.json').read_text())
        staged = json.loads((args.stage / 'MANIFEST.json').read_text())
        if staged['run_id'] != REFERENCE_RUN_ID or staged['files'] != reference['staged_files']:
            raise ValueError('original staged inputs changed')
        recomputed = hashlib.sha256(canonical({
            'protocol': REFERENCE_PROTOCOL, 'source': REFERENCE_COMMIT,
            'input': reference['input']['sha256'], 'staging': staged['files'],
        })).hexdigest()
        if (recomputed != REFERENCE_RUN_ID or original_results['run_id'] != REFERENCE_RUN_ID
                or original_results['source_commit'] != REFERENCE_COMMIT
                or original_results['protocol_sha256'] != REFERENCE_PROTOCOL):
            raise ValueError('original run binding mismatch')
        for name, expected in staged['files'].items():
            require_identity(args.stage / name, expected)
        import numpy as np
        from math_core import D, R, STEPS, TRAIN, V, environment, independent_final, load_inputs
        from run import child_cost, stop_owned
        observed = environment(1)
        if (observed['host_sha256'] != original_results['environment']['host_sha256']
                or observed['affinity'] != original_results['environment']['affinity']):
            raise ValueError('diagnostic requires the original host and logical CPU affinity')
        record.update(environment=observed, source_sha256=protocol['source_sha256'],
                      original_input=reference['input'], original_staged_files=staged['files'],
                      external_cpu_quota_percent_required=200, physical_training_hosts=1,
                      prelaunch_wall_seconds=time.perf_counter() - started)
        record['diagnostic_id'] = hashlib.sha256(canonical({
            'protocol': args.protocol_sha256, 'reference_run': REFERENCE_RUN_ID,
            'script': protocol['source_sha256'][Path(__file__).name],
        })).hexdigest()
        argv = [sys.executable, '-B', str(Path(__file__).resolve()), '--worker',
                '--stage', str(args.stage), '--inputs', str(args.inputs),
                '--reference-central', str(args.reference_central), '--out', str(args.out / 'worker'),
                '--protocol-sha256', args.protocol_sha256]
        record['worker_argv'] = argv
        save_json(args.out / 'PRELAUNCH.json', record)
        worker = None
        tick, before_children = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
        try:
            with (args.out / 'worker.stdout').open('wb') as stdout, (args.out / 'worker.stderr').open('wb') as stderr:
                worker = subprocess.Popen(argv, env=dict(os.environ), stdout=stdout, stderr=stderr)
                record['scientific_worker_launches'] = 1
                worker.wait(timeout=max(0.001, tick + 300 - time.perf_counter()))
        finally:
            shutdown = stop_owned(worker) if worker is not None else 'not_spawned'
            record['scientific_worker_launches'] = int(worker is not None)
            record['worker_arm'] = child_cost(tick, before_children)
            record['worker_arm'].update(pid=worker.pid if worker is not None else None,
                                        exit_code=worker.returncode if worker is not None else None,
                                        shutdown=shutdown)
        if worker.returncode != 0:
            raise RuntimeError('BLAS1 worker failed; no retry dispatched')
        audit_started = time.perf_counter()
        output = args.out / 'worker'
        summary = json.loads((output / 'SUMMARY.json').read_text())
        trace = json.loads((output / 'TRACE.json').read_text())
        worker_environment = summary['environment']
        adapter = worker_environment.get('configuration_adapter', {})
        execution_checks = {
            'worker_exit_success': worker.returncode == 0,
            'worker_artifacts_complete': all(summary.get(k) is True for k in
                                             ('completed', 'loop_completed', 'artifacts_saved')),
            'fixed_round_budget': ([entry['step'] for entry in trace] == list(range(STEPS + 1))
                                   and summary.get('updates') == 200
                                   and summary.get('gradient_evaluations') == 201),
            'observed_worker_blas1': (bool(worker_environment['blas'])
                                     and all(pool['threads'] == 1 for pool in worker_environment['blas'])
                                     and adapter.get('reference_expected_blas_threads') == 2
                                     and adapter.get('current_expected_blas_threads') == 1),
            'same_host_and_affinity': (worker_environment['host_sha256'] == original_results['environment']['host_sha256']
                                       and worker_environment['affinity'] == original_results['environment']['affinity']),
            'no_worker_failure_file': not (output / 'FAILURE.txt').exists(),
        }
        record.update(execution_checks=execution_checks, observed_round_budget={
            'trace_rows': len(trace), 'updates': summary.get('updates'),
            'gradient_evaluations': summary.get('gradient_evaluations'),
        })
        if not all(execution_checks.values()):
            raise RuntimeError('worker execution qualification failed')
        reference_checkpoint = args.reference_central / 'checkpoint_B200.npy'
        require_identity(reference_checkpoint, reference['central_checkpoint_B200'])
        prior = np.load(reference_checkpoint, allow_pickle=False)
        candidate = np.load(output / 'checkpoint_B200.npy', allow_pickle=False)
        declared_gradient = np.load(output / 'final_gradient.npy', allow_pickle=False)
        for value in (prior, candidate, declared_gradient):
            if value.shape != (V, D) or value.dtype.str != '<f8' or not np.isfinite(value).all():
                raise ValueError('terminal array shape/dtype/finiteness mismatch')
        parameter_difference = candidate - prior
        data = load_inputs(args.inputs)
        teacher_checks, teacher_differences = {}, {}
        with np.load(args.stage / 'teacher.npz', allow_pickle=False) as teacher:
            if set(teacher.files) != {'q', 'lp0', 'mass'}:
                raise ValueError('unexpected original teacher schema')
            for name, expected in (('q', data['q'][TRAIN:]), ('lp0', data['lp0']), ('mass', data['mass'])):
                actual = teacher[name]
                compatible = actual.shape == expected.shape and actual.dtype == expected.dtype
                teacher_checks[name] = bool(compatible and np.array_equal(actual, expected))
                teacher_differences[name] = float(np.max(np.abs(actual - expected))) if compatible else None
        record['teacher_identity_audit'] = {
            'exact_array_checks': teacher_checks, 'max_abs_differences': teacher_differences,
            'original_teacher_sha256': staged['files']['teacher.npz']['sha256'],
            'reconstruction_scope': 'One post-worker load_inputs reconstruction; worker used the original staged T/C and mass.',
        }
        execution_checks['teacher_arrays_exact'] = all(teacher_checks.values())
        if not execution_checks['teacher_arrays_exact']:
            raise ValueError('reconstructed teacher differs from the frozen original arrays')
        audit, independent_gradient, normalizers = independent_final(data, candidate)
        values = {
            'parameter_max_abs_difference_from_original_central': float(np.max(np.abs(parameter_difference))),
            'parameter_l2_difference_from_original_central': float(np.linalg.norm(parameter_difference)),
            'gradient_max_abs_difference_from_declared': float(np.max(np.abs(independent_gradient - declared_gradient))),
            'gradient_l2_difference_from_declared': float(np.linalg.norm(independent_gradient - declared_gradient)),
            'objective_abs_difference_from_declared': abs(audit['objective'] - trace[-1]['objective']),
            'objective_abs_difference_from_original_independent': abs(audit['objective'] - original_results['independent']['central']['objective']),
        }
        numerical_checks = {
            'terminal_residual': audit['gradient_l2'] <= 1e-6,
            'parameters_match_original_central': values['parameter_max_abs_difference_from_original_central'] <= 1e-9,
            'independent_gradient': values['gradient_max_abs_difference_from_declared'] <= 1e-10,
            'independent_objective': values['objective_abs_difference_from_declared'] <= 1e-9,
            'objective_matches_original_independent': values['objective_abs_difference_from_original_independent'] <= 1e-9,
        }
        np.save(args.out / 'independent_gradient.npy', independent_gradient)
        np.save(args.out / 'independent_log_normalizers.npy', normalizers)
        record.update(independent=audit, numerical_values=values, numerical_checks=numerical_checks,
                      audit_rows=R, audit_complete_gradient_evaluations=1,
                      audit_wall_seconds=time.perf_counter() - audit_started)
        record['historical_wall_comparison'] = {
            'original_central_blas2_seconds': original_results['central_arm']['whole_arm_wall_seconds'],
            'original_two_peer_seconds': original_results['peer_arm']['whole_arm_wall_seconds'],
            'blas1_to_original_central_blas2_ratio': record['worker_arm']['whole_arm_wall_seconds'] / original_results['central_arm']['whole_arm_wall_seconds'],
            'blas1_to_original_two_peer_ratio': record['worker_arm']['whole_arm_wall_seconds'] / original_results['peer_arm']['whole_arm_wall_seconds'],
            'scope': 'One later sequential configuration observation on a nonexclusive host; not randomized repetition or an intrinsic decentralization effect.',
        }
        record['protocol_completed'] = all(execution_checks.values())
        record['all_checks_passed'] = record['protocol_completed'] and all(numerical_checks.values())
        record['status'] = 'completed' if record['all_checks_passed'] else 'completed_with_failed_numerical_gates'
    except Exception:
        record['status'] = 'failed'
        record['all_checks_passed'] = False
        record['error'] = traceback.format_exc()
        (args.out / 'FAILURE.txt').write_text(record['error'])
    finally:
        summary_path = args.out / 'worker' / 'SUMMARY.json'
        if summary_path.exists():
            try:
                record['worker_summary'] = json.loads(summary_path.read_text())
            except (OSError, ValueError) as error:
                record['worker_summary_read_error'] = str(error)
        after_self = resource.getrusage(resource.RUSAGE_SELF)
        record['driver_cost_before_final_receipt'] = {
            'wall_seconds': time.perf_counter() - started,
            'user_seconds': after_self.ru_utime - before_self.ru_utime,
            'system_seconds': after_self.ru_stime - before_self.ru_stime,
            'peak_rss_kib': after_self.ru_maxrss,
            'scope': 'Diagnostic setup, worker supervision and post-worker audit; excludes this final receipt and manifest serialization/hash.',
        }
        save_json(args.out / 'RESULTS.json', record)
        files = {str(path.relative_to(args.out)): identity(path) for path in sorted(args.out.rglob('*'))
                 if path.is_file() and path != args.out / 'MANIFEST.json'}
        save_json(args.out / 'MANIFEST.json', {'files': files, 'excludes_self': True,
                                              'total_file_bytes_excluding_manifest': sum(v['bytes'] for v in files.values())})
    return 0 if record.get('all_checks_passed') else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--reference-central', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) < 2:
        raise ValueError('two allowed logical CPUs are required')
    os.sched_setaffinity(0, cpus[:2])
    os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')

    def interrupted(signum, frame):
        raise InterruptedError('supervisor requested shutdown: ' + str(signum))

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    if args.worker:
        worker_main(args)
        return 0
    return diagnostic(args)


if __name__ == '__main__':
    raise SystemExit(main())
