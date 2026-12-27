"""Post-run qualification of two recovered TCP owner trees; never launches training."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import time
import traceback

from blas1_baseline import canonical, identity, require_identity, save_json
from tcp_peer import cgroup_resources, require_commit, tcp_run_id, verify_tcp_freeze

PAYLOAD_LENGTHS = {1: 768, 2: 768, 3: 80, 4: 32, 5: 48}
PAIR_FIELDS = ('direction', 'phase', 'step', 'state', 'payload_sha256',
               'bytes', 'expected_bytes', 'completed')


def read_json(path):
    return json.loads(path.read_text())


def verify_tree(root):
    manifest = read_json(root / 'MANIFEST.json')
    if manifest.get('excludes_self') is not True or not manifest.get('files'):
        raise ValueError('owner manifest must bind a nonempty output tree')
    for name, expected in manifest['files'].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or path == (root / 'MANIFEST.json').resolve():
            raise ValueError('owner manifest path escaped its root')
        require_identity(path, expected)
    actual = {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p != root / 'MANIFEST.json'}
    if actual != set(manifest['files']):
        raise ValueError('owner output tree differs from its final manifest')
    return {'manifest': identity(root / 'MANIFEST.json'), 'files': len(actual),
            'logical_file_bytes_including_manifest': sum(v['bytes'] for v in manifest['files'].values())
            + (root / 'MANIFEST.json').stat().st_size}


def verify_wire(events, peer, summary):
    schedule = [(step, phase) for step in range(200) for phase in (1, 2, 3, 4)]
    schedule += [(200, phase) for phase in (1, 2, 5)]
    directions = ('send', 'receive') if peer == 0 else ('receive', 'send')
    expected_order = [(direction, step, phase) for step, phase in schedule for direction in directions]
    if [(e['direction'], e['step'], e['phase']) for e in events] != expected_order:
        raise ValueError('wire phase/round/direction ordering mismatch')
    costs = {str(phase): {'sent_bytes': 0, 'received_bytes': 0, 'sent_frames': 0,
                          'received_frames': 0, 'summed_local_operation_seconds': 0.0} for phase in range(1, 6)}
    for event in events:
        size = 96 + PAYLOAD_LENGTHS[event['phase']]
        if event['completed'] is not True or event['bytes'] != size or event['expected_bytes'] != size:
            raise ValueError('incomplete or wrong-size application frame')
        for field in ('state', 'payload_sha256'):
            value = event[field]
            if not isinstance(value, str) or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
                raise ValueError('invalid frame identity')
        if any(not math.isfinite(event[k]) or event[k] < 0 for k in ('started_monotonic', 'wall_seconds')):
            raise ValueError('invalid owner-local timing')
        cost = costs[str(event['phase'])]
        direction = 'sent' if event['direction'] == 'send' else 'received'
        cost[direction + '_bytes'] += event['bytes']
        cost[direction + '_frames'] += 1
        cost['summed_local_operation_seconds'] += event['wall_seconds']
    sent = sum(v['sent_bytes'] for v in costs.values())
    received = sum(v['received_bytes'] for v in costs.values())
    frames = sum(v['sent_frames'] for v in costs.values())
    if (sent, received, frames) != (408272, 408272, 803):
        raise ValueError('per-owner exact byte/frame budget mismatch')
    if (summary['sent_bytes'], summary['received_bytes'], summary['frames_sent']) != (sent, received, frames):
        raise ValueError('owner summary differs from actual wire events')
    return costs


def qualify(args):
    require_commit(args.source_commit)
    roots = [args.peer0, args.peer1]
    for old in roots + [args.original_outputs]:
        if args.out.resolve() == old.resolve() or old.resolve() in args.out.resolve().parents:
            raise ValueError('qualification output must be outside all input evidence trees')
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    record = {'schema': 'pft-tcp-qualification-v1', 'status': 'started',
              'source_commit': args.source_commit, 'tcp_protocol_sha256': args.protocol_sha256}
    try:
        record['resources_before'] = cgroup_resources(200)
        from math_core import environment
        record['environment'] = environment(1)
        record['qualifier_resource_profile'] = {'cpu_quota_percent': 200, 'memory_max_bytes': 1073741824,
                                                 'affinity_logical_cpus': 2, 'blas_threads': 1}
        protocol = verify_tcp_freeze(args.protocol_sha256)
        run_id = tcp_run_id(args.protocol_sha256, protocol)
        record['tcp_run_id'] = run_id
        controller = read_json(args.controller_receipt)
        if (controller['schema'] != 'pft-tcp-controller-receipt-v1'
                or controller['tcp_run_id'] != run_id
                or controller['tcp_protocol_sha256'] != args.protocol_sha256
                or controller['source_commit'] != args.source_commit
                or controller['includes_dispatch_and_polling'] is not True
                or controller['node_exit_codes'] != {'0': 0, '1': 0}
                or any(type(v) is not int for v in controller['node_exit_codes'].values())):
            raise ValueError('external controller receipt does not establish both completed owners')
        elapsed = controller['controller_elapsed_seconds']
        transfer = controller['transfer_accounting']
        if (type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0
                or not isinstance(transfer, dict) or not isinstance(transfer.get('scope'), str)
                or not transfer['scope']):
            raise ValueError('controller elapsed/transfer accounting is missing')
        wire_bytes = transfer['ssh_wire_bytes']
        if wire_bytes is not None and (type(wire_bytes) is not int or wire_bytes < 0):
            raise ValueError('unknown SSH wire bytes must be null, not a fabricated count')
        record['controller'] = {'receipt': identity(args.controller_receipt),
                                'elapsed_seconds': elapsed, 'transfer_accounting': transfer,
                                'scope': controller.get('elapsed_scope', 'Dispatch and polling included; other boundaries are declared by the controller.')}
        recovered = [verify_tree(root) for root in roots]
        wrappers = [read_json(root / 'WRAPPER.json') for root in roots]
        summaries = [read_json(root / 'worker/SUMMARY.json') for root in roots]
        traces = [read_json(root / 'worker/TRACE.json') for root in roots]
        wires = [read_json(root / 'worker/WIRE.json') for root in roots]
        checks = {}
        for peer, (wrapper, summary, trace) in enumerate(zip(wrappers, summaries, traces)):
            checks[f'owner_{peer}_identity_exit'] = (
                wrapper['peer'] == peer and wrapper['source_commit'] == args.source_commit
                and wrapper['tcp_protocol_sha256'] == args.protocol_sha256 and wrapper['tcp_run_id'] == run_id
                and wrapper['status'] == 'completed' and wrapper['exit_code'] == 0
                and wrapper['training_invocations'] == wrapper['connection_attempts'] == 1
                and wrapper['pid'] == summary['environment']['pid']
                and wrapper['pid'] == wrapper['environment']['pid']
                and all(wrapper['environment'][k] == summary['environment'][k]
                        for k in ('host_sha256', 'boot_sha256', 'affinity'))
                and wrapper['connection']['tcp_nodelay'] == 1
                and not any(root.name == 'FAILURE.txt' for root in roots[peer].rglob('FAILURE.txt')))
            checks[f'owner_{peer}_fixed_budget'] = (
                [v['step'] for v in trace] == list(range(201)) and summary['updates'] == 200
                and summary['gradient_evaluations'] == 201
                and all(summary.get(k) is True for k in ('completed', 'loop_completed', 'artifacts_saved')))
            checks[f'owner_{peer}_resources'] = all(
                r['quota_us'] == r['period_us'] > 0 and r['cpu_quota_percent'] == 100
                and r['memory_max_bytes'] == 1073741824
                and list(map(int, r['cpu_max_raw'].split())) == [r['quota_us'], r['period_us']]
                and int(r['memory_max_raw']) == 1073741824
                for r in (wrapper['resources_before'], wrapper['resources_after']))
            checks[f'owner_{peer}_threads_affinity'] = all(
                len(e['affinity']) == len(set(e['affinity'])) == 2 and bool(e['blas'])
                and all(pool['threads'] == 1 for pool in e['blas'])
                for e in (wrapper['environment'], summary['environment']))
            expected = {'run_id': run_id, 'files': protocol['reference']['staged_files']}
            manifest_bytes = canonical(expected) + b'\n'
            checks[f'owner_{peer}_staged_identity'] = (
                wrapper['staging']['owned_file'] == f'block_{peer}.npz'
                and wrapper['staging']['owned_file_identity'] == protocol['reference']['staged_files'][f'block_{peer}.npz']
                and wrapper['staging']['manifest'] == {'bytes': len(manifest_bytes), 'sha256': hashlib.sha256(manifest_bytes).hexdigest()})
        checks['two_distinct_host_and_boot_identities'] = all(
            wrappers[0]['environment'][key] != wrappers[1]['environment'][key]
            for key in ('host_sha256', 'boot_sha256'))
        checks['expected_endpoints'] = (
            wrappers[0]['connection']['remote']['ip'] == wrappers[0]['expected_peer_ip']
            and wrappers[0]['connection']['remote'] == wrappers[1]['connection']['local']
            and wrappers[1]['connection']['remote'] == wrappers[1]['requested_connect']
            and wrappers[0]['connection']['local'] == wrappers[1]['connection']['remote'])
        ready = read_json(args.peer0 / 'READY.json')
        checks['ready_identity'] = (ready['tcp_run_id'] == run_id and ready['tcp_protocol_sha256'] == args.protocol_sha256
                                    and ready['endpoint'] == wrappers[0]['connection']['local']
                                    and ready['pid'] == wrappers[0]['pid'])
        record['protocol_checks'] = checks
        if not all(checks.values()):
            raise ValueError('owner execution/resource/identity qualification failed')
        phase_costs = [verify_wire(wires[i], i, summaries[i]) for i in (0, 1)]
        checks['wire_exact_budget'] = True
        for peer in (0, 1):
            fields = PAIR_FIELDS[1:]
            sends = [tuple(e[k] for k in fields) for e in wires[peer] if e['direction'] == 'send']
            receives = [tuple(e[k] for k in fields) for e in wires[1-peer] if e['direction'] == 'receive']
            checks[f'wire_{peer}_paired'] = sends == receives
        checks['state_and_normalizer_chains'] = all(
            traces[0][s]['normalizer_sha256'] == traces[1][s]['normalizer_sha256']
            and all(traces[i][s]['remote_input_state'] == traces[1-i][s]['input_state'] for i in (0, 1))
            and (s == 200 or all(traces[i][s]['output_state'] == traces[i][s+1]['input_state']
                                  and traces[i][s]['remote_output_state'] == traces[1-i][s]['output_state'] for i in (0, 1)))
            for s in range(201))
        if not all(checks.values()):
            raise ValueError('wire pairing or state chain qualification failed')
        import numpy as np
        from math_core import CHECKPOINTS, D, TRAIN, V, independent_final, load_inputs
        reference = protocol['reference']
        require_identity(args.original_outputs / 'MANIFEST.json', reference['output_manifest'])
        require_identity(args.original_outputs / 'RESULTS.json', reference['results'])
        original_manifest = read_json(args.original_outputs / 'MANIFEST.json')['files']
        original_results = read_json(args.original_outputs / 'RESULTS.json')
        differences, state_checks = {}, []
        for step in CHECKPOINTS:
            blocks = [np.load(root / f'worker/checkpoint_B{step}.npy', allow_pickle=False) for root in roots]
            for i, block in enumerate(blocks):
                if block.shape != (V // 2, D) or block.dtype.str != '<f8' or not np.isfinite(block).all():
                    raise ValueError('invalid owned checkpoint array')
                state_checks.append(hashlib.sha256(np.ascontiguousarray(block).tobytes()).hexdigest() == traces[i][step]['input_state'])
            candidate = np.concatenate(blocks)
            name = f'central/checkpoint_B{step}.npy'
            require_identity(args.original_outputs / name, original_manifest[name])
            prior = np.load(args.original_outputs / name, allow_pickle=False)
            if prior.shape != candidate.shape or prior.dtype != candidate.dtype or not np.isfinite(prior).all():
                raise ValueError('invalid original central checkpoint')
            differences[str(step)] = float(np.max(np.abs(candidate - prior)))
        declared_blocks = [np.load(root / 'worker/final_gradient.npy', allow_pickle=False) for root in roots]
        for i, block in enumerate(declared_blocks):
            if block.shape != (V // 2, D) or block.dtype.str != '<f8' or not np.isfinite(block).all():
                raise ValueError('invalid saved gradient')
            state_checks.append(hashlib.sha256(np.ascontiguousarray(block).tobytes()).hexdigest() == traces[i][-1]['gradient_sha256'])
            state_checks.append(summaries[i]['final_state'] == traces[i][-1]['input_state']
                                and summaries[i]['final_peer_state'] == traces[1-i][-1]['input_state'])
        checks['saved_checkpoint_and_gradient_identity'] = all(state_checks)
        commit_manifest = hashlib.sha256(bytes.fromhex(traces[0][-1]['input_state'])
                                         + bytes.fromhex(traces[1][-1]['input_state'])).hexdigest()
        checks['final_commit_manifest'] = all(s['commit_manifest'] == commit_manifest
                                               and s['last_verified_remote_commit_step'] == 199
                                               and s['phase'] == 'FINAL' for s in summaries)
        require_identity(args.inputs, reference['input'])
        teacher_path = args.original_outputs / 'staging/teacher.npz'
        require_identity(teacher_path, reference['staged_files']['teacher.npz'])
        data = load_inputs(args.inputs)
        with np.load(teacher_path, allow_pickle=False) as teacher:
            checks['teacher_arrays_exact'] = set(teacher.files) == {'q', 'lp0', 'mass'} and all(
                teacher[k].shape == v.shape and teacher[k].dtype == v.dtype and np.array_equal(teacher[k], v)
                for k, v in (('q', data['q'][TRAIN:]), ('lp0', data['lp0']), ('mass', data['mass'])))
        if not all(checks.values()):
            raise ValueError('saved numerical identity or teacher qualification failed')
        audit, gradient, normalizers = independent_final(data, candidate)
        declared = np.concatenate(declared_blocks)
        values = {'checkpoint_max_abs_differences': differences,
                  'full_logit_max_abs_difference': float(np.max(np.abs(data['phi'] @ (candidate-prior).T))),
                  'gradient_max_abs_difference': float(np.max(np.abs(gradient-declared))),
                  'gradient_l2_difference': float(np.linalg.norm(gradient-declared)),
                  'objective_abs_differences_from_peers': [abs(audit['objective']-t[-1]['objective']) for t in traces],
                  'objective_abs_difference_from_original': abs(audit['objective']-original_results['independent']['central']['objective'])}
        numeric = {'checkpoints': max(differences.values()) <= 1e-9,
                   'full_logits': values['full_logit_max_abs_difference'] <= 1e-8,
                   'terminal_residual': audit['gradient_l2'] <= 1e-6,
                   'independent_gradient': values['gradient_max_abs_difference'] <= 1e-10,
                   'independent_objective': max(values['objective_abs_differences_from_peers']) <= 1e-9,
                   'original_objective': values['objective_abs_difference_from_original'] <= 1e-9}
        record.update(numerical_values=values, numerical_checks=numeric, independent=audit,
                      protocol_completed=True, all_checks_passed=all(numeric.values()), recovered_trees=recovered,
                      wire={'application_sent_bytes': 816544, 'application_received_bytes': 816544,
                            'application_sent_frames': 1606, 'per_node_phase_costs': phase_costs,
                            'clock_scope': 'Owner-local durations only. No cross-host monotonic clocks are subtracted or merged.'})
        record['nodes'] = [{
            'peer': i, 'pid': wrappers[i]['pid'], 'host_sha256': wrappers[i]['environment']['host_sha256'],
            'raw_wrapper_identity': identity(roots[i] / 'WRAPPER.json'),
            'raw_owner_manifest_identity': recovered[i]['manifest'],
            'boot_sha256': wrappers[i]['environment']['boot_sha256'], 'affinity': wrappers[i]['environment']['affinity'],
            'blas_threads': [p['threads'] for p in summaries[i]['environment']['blas']],
            'cpu_quota_percent': 100, 'memory_max_bytes': 1073741824,
            'startup_wall_seconds': wrappers[i]['startup_wall_seconds'],
            'connection_wall_seconds': wrappers[i]['connection_wall_seconds'],
            'core_call_wall_seconds': wrappers[i]['core_call_wall_seconds'],
            'cost_before_final_receipt': wrappers[i]['cost_before_final_receipt'],
        } for i in (0, 1)]
        record['transport_scope'] = 'Staging and evidence recovery use existing trusted SSH and are separate from the 816544 training bytes; TCP/IP, retransmission and SSH/control overhead are not invented from application frames.'
        record['data_scope'] = 'Vocabulary parameter ownership; all 96 training/protection rows remain shared. Not private-example federated learning.'
        np.savez(args.out / 'FINAL_AUDIT_ARRAYS.npz', candidate=candidate, independent_gradient=gradient,
                 independent_log_normalizers=normalizers)
        record['status'] = 'completed' if record['all_checks_passed'] else 'completed_with_failed_numerical_gates'
    except Exception:
        record.update(status='failed', all_checks_passed=False, error=traceback.format_exc())
        (args.out / 'FAILURE.txt').write_text(record['error'])
    finally:
        try:
            record['resources_after'] = cgroup_resources(200)
        except (OSError, ValueError) as error:
            record.update(status='failed', all_checks_passed=False, resource_readback_error=str(error))
        usage = resource.getrusage(resource.RUSAGE_SELF)
        record['qualifier_cost_before_final_receipt'] = {
            'wall_seconds': time.perf_counter()-started, 'user_seconds': usage.ru_utime,
            'system_seconds': usage.ru_stime, 'peak_rss_kib': usage.ru_maxrss}
        save_json(args.out / 'RESULTS.json', record)
        public = {k: record[k] for k in ('schema', 'status', 'source_commit', 'tcp_protocol_sha256', 'tcp_run_id',
                  'protocol_checks', 'numerical_checks', 'numerical_values', 'independent', 'nodes',
                  'wire', 'data_scope', 'transport_scope', 'qualifier_cost_before_final_receipt',
                  'protocol_completed', 'qualifier_resource_profile', 'all_checks_passed') if k in record}
        public['raw_private_results_identity'] = identity(args.out / 'RESULTS.json')
        if 'controller' in record:
            public['controller_elapsed_seconds'] = record['controller']['elapsed_seconds']
            public['raw_controller_receipt_identity'] = record['controller']['receipt']
        public['publication_scope'] = 'Selected fields only; no endpoints, argv, source paths, cgroup paths or raw controller transfer prose.'
        save_json(args.out / 'PUBLIC_RESULTS.json', public)
        files = {str(p.relative_to(args.out)): identity(p) for p in sorted(args.out.rglob('*'))
                 if p.is_file() and p != args.out / 'MANIFEST.json'}
        save_json(args.out / 'MANIFEST.json', {'files': files, 'excludes_self': True})
    return 0 if record.get('all_checks_passed') else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('peer0', 'peer1', 'original-outputs', 'inputs', 'controller-receipt', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--source-commit', required=True)
    args = parser.parse_args()
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) < 2:
        raise ValueError('qualifier requires two allowed logical CPUs')
    os.sched_setaffinity(0, cpus[:2])
    os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    def interrupted(signum, frame):
        raise InterruptedError('qualifier interrupted or 300-second deadline expired')
    for name in (signal.SIGTERM, signal.SIGINT, signal.SIGALRM):
        signal.signal(name, interrupted)
    signal.setitimer(signal.ITIMER_REAL, 300)
    try:
        return qualify(args)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == '__main__':
    raise SystemExit(main())
