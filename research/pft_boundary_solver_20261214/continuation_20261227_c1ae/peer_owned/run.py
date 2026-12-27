"""One frozen comparison; the supervisor never updates peer parameters."""

import argparse
import json
import os
from pathlib import Path
import resource
import socket
import subprocess
import sys
import time
import traceback


def child_cost(start, before):
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {'whole_arm_wall_seconds': time.perf_counter() - start,
            'reaped_child_user_seconds': after.ru_utime - before.ru_utime,
            'reaped_child_system_seconds': after.ru_stime - before.ru_stime}


def stop_owned(worker):
    if worker.poll() is not None:
        return 'already_exited'
    worker.terminate()
    try:
        worker.wait(timeout=5)
        return 'sigterm_graceful_window'
    except subprocess.TimeoutExpired:
        worker.kill()
        worker.wait()
        return 'sigkill_after_five_seconds'


def run(args):
    import numpy as np
    from math_core import CHECKPOINTS, INPUT_SHA, INPUT_SIZE, STEPS
    from math_core import canonical, environment, file_sha, independent_final
    from math_core import load_inputs, make_blocks, save_json, sha

    root = Path(__file__).resolve().parent
    protocol_path = root / 'PROTOCOL.json'
    if file_sha(protocol_path) != args.protocol_sha256:
        raise ValueError('protocol identity mismatch')
    protocol = json.loads(protocol_path.read_text())
    for name, digest in protocol['source_sha256'].items():
        if file_sha(root / name) != digest:
            raise ValueError('frozen source changed: ' + name)
    if len(args.source_commit) != 40 or any(c not in '0123456789abcdef' for c in args.source_commit):
        raise ValueError('invalid source commit identity')
    args.out.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    record = {'status': 'started', 'source_commit': args.source_commit, 'protocol_sha256': args.protocol_sha256,
              'input_sha256': INPUT_SHA, 'input_bytes': INPUT_SIZE, 'environment': environment(2),
              'test_data_accesses': 0, 'backbone_forward': 0, 'backbone_backward': 0,
              'physical_training_hosts': 1, 'central_parameter_updates_during_peer_arm': 0}
    try:
        tick = time.perf_counter()
        data = load_inputs(args.inputs)
        blocks = make_blocks(data)
        stage = args.out / 'staging'
        stage.mkdir()
        for i, block in enumerate(blocks):
            np.savez(stage / f'block_{i}.npz', **block)
        np.savez(stage / 'teacher.npz', q=data['q'][64:], lp0=data['lp0'], mass=data['mass'])
        stage_identity = {p.name: {'bytes': p.stat().st_size, 'sha256': file_sha(p)} for p in sorted(stage.iterdir())}
        run_id = sha(canonical({'protocol': args.protocol_sha256, 'source': args.source_commit,
                               'input': INPUT_SHA, 'staging': stage_identity})).hex()
        record['run_id'] = run_id
        save_json(stage / 'MANIFEST.json', {'run_id': run_id, 'files': stage_identity})
        record['preparation'] = {'wall_seconds': time.perf_counter() - tick, 'staged_files': stage_identity,
                                 'teacher_mass_max_abs_error': float(np.max(np.abs(data['mass'] - 1))),
                                 'feature_norm_max': float(np.linalg.norm(data['phi'], axis=1).max())}
        del blocks
        common = [sys.executable, '-B', str(root / 'train.py'), '--stage', str(stage), '--run-id', run_id]
        env = dict(os.environ, OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
        tick, before = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
        with (args.out / 'central.stdout').open('wb') as out, (args.out / 'central.stderr').open('wb') as err:
            central = subprocess.Popen(common + ['--mode', 'central', '--out', str(args.out / 'central')],
                                       env=env, stdout=out, stderr=err)
            try:
                central.wait(timeout=300)
            finally:
                shutdown = stop_owned(central)
                record['central_arm'] = child_cost(tick, before)
                record['central_arm'].update(pid=central.pid, exit_code=central.returncode, shutdown=shutdown)
        if central.returncode:
            raise RuntimeError('central arm failed; no peer training dispatched')
        env.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
        channels = socket.socketpair()
        workers, files = [], []
        tick, before = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
        try:
            for i in (0, 1):
                output = (args.out / f'peer_{i}.stdout').open('wb')
                error = (args.out / f'peer_{i}.stderr').open('wb')
                files.extend((output, error))
                argv = common + ['--mode', 'peer', '--peer', str(i), '--fd', str(channels[i].fileno()),
                                 '--out', str(args.out / f'peer_{i}')]
                workers.append(subprocess.Popen(argv, pass_fds=(channels[i].fileno(),),
                                                env=env, stdout=output, stderr=error))
            for connection in channels:
                connection.close()
            deadline = tick + 300
            for worker in workers:
                worker.wait(timeout=max(0.001, deadline - time.perf_counter()))
        finally:
            for connection in channels:
                connection.close()
            shutdowns = [stop_owned(worker) for worker in workers]
            for output in files:
                output.close()
            record['peer_arm'] = child_cost(tick, before)
            record['peer_arm']['pids'] = [w.pid for w in workers]
            record['peer_arm']['exit_codes'] = [w.returncode for w in workers]
            record['peer_arm']['shutdowns'] = shutdowns
        if len(workers) != 2 or any(w.returncode for w in workers):
            raise RuntimeError('peer arm failed; partial states and costs retained')
        central_saved = np.load(args.out / 'central' / 'checkpoints.npz', allow_pickle=False)
        peer_saved = [np.load(args.out / f'peer_{i}' / 'checkpoints.npz', allow_pickle=False) for i in (0, 1)]
        differences = {}
        for step in CHECKPOINTS:
            reference = central_saved[f'B{step}']
            candidate = np.concatenate([a[f'B{step}'] for a in peer_saved])
            differences[str(step)] = float(np.max(np.abs(reference - candidate)))
        reference = central_saved['B200']
        candidate = np.concatenate([a['B200'] for a in peer_saved])
        checks = {'checkpoint_parameters': max(differences.values()) <= 1e-9}
        central_audit, cg, cz = independent_final(data, reference)
        peer_audit, pg, pz = independent_final(data, candidate)
        record['independent'] = {'central': central_audit, 'peer': peer_audit}
        record['checkpoint_max_abs_difference'] = differences
        logit_difference = float(np.max(np.abs(data['phi'] @ (reference - candidate).T)))
        checks['full_logit_difference'] = logit_difference <= 1e-8
        record['full_logit_max_abs_difference'] = logit_difference
        for name, audit, gradient in (('central', central_audit, cg), ('peer', peer_audit, pg)):
            if name == 'central':
                declared = np.load(args.out / 'central' / 'final_gradient.npy')
                trajectory = json.loads((args.out / 'central' / 'TRACE.json').read_text())
            else:
                declared = np.concatenate([np.load(args.out / f'peer_{i}' / 'final_gradient.npy') for i in (0, 1)])
                trajectory = json.loads((args.out / 'peer_0' / 'TRACE.json').read_text())
            checks[name + '_terminal_residual'] = audit['gradient_l2'] <= 1e-6
            audit['gradient_max_abs_difference_from_declared'] = float(np.max(np.abs(gradient - declared)))
            audit['objective_abs_difference_from_declared'] = abs(audit['objective'] - trajectory[-1]['objective'])
            checks[name + '_gradient_independent'] = audit['gradient_max_abs_difference_from_declared'] <= 1e-10
            checks[name + '_objective_independent'] = audit['objective_abs_difference_from_declared'] <= 1e-9
            checks[name + '_fixed_budget'] = [v['step'] for v in trajectory] == list(range(STEPS + 1))
        wire = [json.loads((args.out / f'peer_{i}' / 'WIRE.json').read_text()) for i in (0, 1)]
        summaries = [json.loads((args.out / f'peer_{i}' / 'SUMMARY.json').read_text()) for i in (0, 1)]
        central_summary = json.loads((args.out / 'central' / 'SUMMARY.json').read_text())
        for i in (0, 1):
            trajectory = json.loads((args.out / f'peer_{i}' / 'TRACE.json').read_text())
            checks[f'peer_{i}_fixed_budget'] = [v['step'] for v in trajectory] == list(range(STEPS + 1))
        checks['all_process_artifacts_complete'] = all(
            s.get('completed') and s.get('loop_completed') and s.get('artifacts_saved')
            and s.get('updates') == STEPS and s.get('gradient_evaluations') == STEPS + 1
            for s in [central_summary] + summaries)
        checks['no_failure_files'] = not any(args.out.glob('*/FAILURE.txt'))
        record['per_process_cost'] = {
            name: {k: s[k] for k in ('peak_rss_kib', 'process_user_seconds', 'process_system_seconds')}
            for name, s in zip(('central', 'peer_0', 'peer_1'), [central_summary] + summaries)}
        record['independent_cross_arm'] = {
            'objective_abs_difference': abs(central_audit['objective'] - peer_audit['objective']),
            'gradient_max_abs_difference': float(np.max(np.abs(cg - pg))),
            'gradient_l2_difference': float(np.linalg.norm(cg - pg))}
        sent = sum(item['sent_bytes'] for item in summaries)
        received = sum(item['received_bytes'] for item in summaries)
        count = sum(item['frames_sent'] for item in summaries)
        checks['wire_exact_budget'] = sent == received == 816544 and count == 1606
        for i in (0, 1):
            shared_fields = ('phase', 'step', 'state', 'payload_sha256', 'bytes', 'expected_bytes', 'completed')
            sends = [{k: e[k] for k in shared_fields} for e in wire[i] if e['direction'] == 'send']
            receives = [{k: e[k] for k in shared_fields} for e in wire[1 - i] if e['direction'] == 'receive']
            checks[f'wire_{i}_paired'] = sends == receives
        checks['all_frames_completed'] = all(e['completed'] for stream in wire for e in stream)
        checks['original_two_owners'] = len(set(w.pid for w in workers)) == 2 and all(s['completed'] for s in summaries)
        record.update(checks=checks, all_checks_passed=all(checks.values()),
                      wire={'sent_bytes': sent, 'received_bytes': received, 'frames_sent': count,
                            'summed_local_phase_seconds': {
                                str(phase): sum(e['wall_seconds'] for stream in wire for e in stream if e['phase'] == phase)
                                for phase in range(1, 6)},
                            'phase_timing_scope': 'Sum across send/receive operations and owners; overlapping times are not whole-arm wall time.',
                            'kind': 'local Unix-domain socket; not measured cross-host network traffic'},
                      status='completed' if all(checks.values()) else 'completed_with_failed_qualification_gates')
        record['peer_to_central_whole_arm_wall_ratio'] = record['peer_arm']['whole_arm_wall_seconds'] / record['central_arm']['whole_arm_wall_seconds']
        np.savez_compressed(args.out / 'FINAL_ARRAYS.npz', central=reference, peer=candidate,
                            central_independent_gradient=cg, peer_independent_gradient=pg,
                            central_log_normalizer=cz, peer_log_normalizer=pz)
    except Exception:
        record['status'] = 'failed'
        (args.out / 'FAILURE.txt').write_text(traceback.format_exc())
        raise
    finally:
        record['driver_wall_seconds_before_final_receipt'] = time.perf_counter() - started
        record['driver_own_cpu_seconds'] = time.process_time() - cpu
        record['driver_peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        record['scope'] = 'Fixed pretrained features; two local parameter-owning peers; no new held-out quality or whole-model recovery claim.'
        save_json(args.out / 'RESULTS.json', record)
        manifest = {str(p.relative_to(args.out)): {'bytes': p.stat().st_size, 'sha256': file_sha(p)}
                    for p in sorted(args.out.rglob('*')) if p.is_file() and p != args.out / 'MANIFEST.json'}
        save_json(args.out / 'MANIFEST.json', {'files': manifest, 'excludes_self': True,
                                              'total_file_bytes_excluding_manifest': sum(v['bytes'] for v in manifest.values())})
    if not record.get('all_checks_passed', False):
        raise SystemExit(2)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--source-commit', required=True)
    arguments = parser.parse_args()
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) < 2:
        raise SystemExit('two allowed CPUs are required')
    os.sched_setaffinity(0, cpus[:2])
    os.environ.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
    run(arguments)
