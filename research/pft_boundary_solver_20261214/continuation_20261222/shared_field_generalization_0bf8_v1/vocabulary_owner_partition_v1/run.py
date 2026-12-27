"""One bounded, three-point vocabulary-partition functional trial on one host."""

import os
import time

ENTRY_WALL, ENTRY_CPU = time.perf_counter(), time.process_time()
for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '2'

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

import numpy as np

from field_core import (canonical, central_value_gradient, digest_bytes, digest_file,
                        load_fixture, runtime_info, save_json, source_contract, usage)
from wire import Channel


def receive_all(channels, op, probe, shape=None):
    deadline = time.perf_counter() + 30
    return [channel.receive(op, probe, shape=shape, deadline=deadline) for channel in channels]


def send_all(channels, op, probe, payload=None, details=None, category='control'):
    deadline = time.perf_counter() + 30
    for channel in channels:
        channel.send(op, probe, payload, details=details, category=category, deadline=deadline)


def stage_shards(fixture, protocol, output):
    shards = []
    for owner, (lo, hi) in enumerate(protocol['vocabulary_partitions']):
        arrays = {'base': np.ascontiguousarray(fixture['base'][:, lo:hi]),
                  'phi': fixture['phi'], 'weight': fixture['weight'], 'labels': fixture['labels'],
                  'parent_lp': np.ascontiguousarray(fixture['parent_lp'][:, lo:hi]),
                  'matrix': np.ascontiguousarray(fixture['matrix'][lo:hi])}
        path = output / ('shard_%d.npz' % owner)
        np.savez(path, **arrays)
        shards.append({'name': path.name, 'bounds': [lo, hi], 'sha256': digest_file(path),
                       'file_bytes': path.stat().st_size,
                       'array_bytes': sum(x.nbytes for x in arrays.values()),
                       'arrays': {key: {'shape': list(value.shape), 'dtype': value.dtype.str,
                                        'bytes': value.nbytes}
                                  for key, value in arrays.items()}})
    return shards


def partition_trial(fixture, protocol, args, output):
    begin_wall, begin_cpu, before_usage = time.perf_counter(), time.process_time(), usage()
    stage_wall, stage_cpu = time.perf_counter(), time.process_time()
    shards = stage_shards(fixture, protocol, output)
    model = {'protocol_sha256': args.protocol_sha256, 'frozen_commit': args.frozen_commit,
             'source_sha256': protocol['source_sha256'], 'inputs': protocol['inputs'],
             'coefficient_key': protocol['coefficient_key'], 'mu': protocol['mu'],
             'gamma': protocol['gamma'], 'probes': protocol['probes'], 'shards': shards,
             'base_matrix_array_sha256': digest_bytes(fixture['matrix'].tobytes()),
             'global_weight_array_sha256': digest_bytes(fixture['weight'].tobytes())}
    model['model_id'] = digest_bytes(canonical(model))
    model_path = output / 'MODEL.json'
    save_json(model_path, model)
    stage_cost = {'wall_seconds': time.perf_counter() - stage_wall,
                  'controller_cpu_seconds': time.process_time() - stage_cpu,
                  'staged_file_bytes': sum(x['file_bytes'] for x in shards),
                  'staged_numeric_array_bytes': sum(x['array_bytes'] for x in shards),
                  'model_file_bytes': model_path.stat().st_size}
    processes, streams, channels, ready, terminal, stops = [], [], [], [], [], []
    gradients, maxima, normalizers, components, probes = [], [], [], [], []
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    startup_wall, startup_cpu = time.perf_counter(), time.process_time()
    try:
        for owner, shard in enumerate(shards):
            stderr = (output / ('owner_%d.stderr' % owner)).open('wb')
            streams.append(stderr)
            process = subprocess.Popen([sys.executable, '-B', str(Path(__file__).with_name('owner.py')),
                                        '--model', str(model_path), '--shard', str(output / shard['name']),
                                        '--owner', str(owner)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=stderr, env=env, cwd=output)
            processes.append(process)
            channels.append(Channel(process.stdout.fileno(), process.stdin.fileno(), model['model_id'],
                                    owner, output / 'coordinator_wire.jsonl'))
        ready = [item[0] for item in receive_all(channels, 'ready', -1)]
        if len({item['runtime']['pid'] for item in ready}) != 2:
            raise ValueError('two distinct persistent owner processes required')
        for process, item, shard in zip(processes, ready, shards):
            if item['runtime']['pid'] != process.pid or item['shard_sha256'] != shard['sha256']:
                raise ValueError('ready identity mismatch')
        startup_cost = {'wall_seconds': time.perf_counter() - startup_wall,
                        'controller_cpu_seconds': time.process_time() - startup_cpu}
        for probe, alpha in enumerate(protocol['probes']):
            wall, cpu = time.perf_counter(), time.process_time()
            send_all(channels, 'start_probe', probe, details={'alpha': alpha})
            local_max = [item[1] for item in receive_all(channels, 'local_max', probe, (96,))]
            maximum = np.maximum(local_max[0], local_max[1])
            send_all(channels, 'global_max', probe, maximum, category='normalization')
            local_sum = [item[1] for item in receive_all(channels, 'local_sum', probe, (96,))]
            total = local_sum[0] + local_sum[1]
            send_all(channels, 'global_sum', probe, total, category='normalization')
            local_components = [item[0] for item in receive_all(channels, 'components', probe)]
            core_cost = {'wall_seconds': time.perf_counter() - wall,
                         'controller_cpu_seconds': time.process_time() - cpu}
            audit_wall, audit_cpu = time.perf_counter(), time.process_time()
            send_all(channels, 'audit_gradient', probe)
            gradient = np.concatenate([item[1] for item in receive_all(channels, 'gradient', probe, (25152, 9))])
            audit_cost = {'wall_seconds': time.perf_counter() - audit_wall,
                          'controller_cpu_seconds': time.process_time() - audit_cpu}
            gradients.append(gradient)
            maxima.append(maximum)
            normalizers.append(maximum + np.log(total))
            combined = {key: sum(x['components'][key] for x in local_components)
                        for key in local_components[0]['components']}
            components.append(combined)
            probes.append({'probe': probe, 'alpha': alpha, 'core_including_collectives': core_cost,
                           'full_gradient_audit': audit_cost, 'owner_responses': local_components})
        shutdown_wall, shutdown_cpu = time.perf_counter(), time.process_time()
        send_all(channels, 'stop', 3)
        terminal = [item[0] for item in receive_all(channels, 'bye', 3)]
        for process, started, ended in zip(processes, ready, terminal):
            code = process.wait(timeout=10)
            stops.append({'pid': process.pid, 'exit_code': code, 'forced': False})
            if code != 0 or ended['pid'] != started['runtime']['pid'] or ended['kernel_calls'] != 3:
                raise ValueError('original owner lifecycle mismatch')
        shutdown_cost = {'wall_seconds': time.perf_counter() - shutdown_wall,
                         'controller_cpu_seconds': time.process_time() - shutdown_cpu}
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
                stops.append({'pid': process.pid, 'exit_code': process.returncode, 'forced': True})
            elif not any(item['pid'] == process.pid for item in stops):
                stops.append({'pid': process.pid, 'exit_code': process.returncode,
                              'forced': False, 'observed_during_failure_cleanup': True})
            for handle in (process.stdin, process.stdout):
                if handle is not None:
                    handle.close()
        for stream in streams:
            stream.close()
        save_json(output / 'OWNER_LIFECYCLE.json', {'ready': ready, 'terminal': terminal, 'stops': stops,
                  'pipe_counters_including_any_partial_frame': [
                      {'owner': channel.owner, 'received_bytes': channel.read_bytes,
                       'sent_bytes': channel.written_bytes} for channel in channels]})
    after_usage = usage()
    cost = {'wall_seconds': time.perf_counter() - begin_wall,
            'controller_cpu_seconds': time.process_time() - begin_cpu,
            'reaped_owner_user_seconds': after_usage['reaped_children_user_seconds'] - before_usage['reaped_children_user_seconds'],
            'reaped_owner_system_seconds': after_usage['reaped_children_system_seconds'] - before_usage['reaped_children_system_seconds'],
            'input_distribution': stage_cost, 'spawn_to_both_ready': startup_cost,
            'stop_to_both_reaped': shutdown_cost, 'probes': probes}
    events = [event for channel in channels for event in channel.events]
    by_category = {}
    for event in events:
        category = event['metadata']['category']
        value = by_category.setdefault(category, {'frames': 0, 'wire_bytes': 0, 'numeric_payload_bytes': 0})
        value['frames'] += 1
        value['wire_bytes'] += event['wire_bytes']
        value['numeric_payload_bytes'] += event['payload_bytes']
    wire = {'counting_point': 'coordinator send plus receive; every pipe frame counted once',
            'total_wire_bytes': sum(x['wire_bytes'] for x in events), 'by_category': by_category,
            'normalization_numeric_bytes_per_probe': by_category['normalization']['numeric_payload_bytes'] // 3,
            'gradient_audit_numeric_bytes_per_probe': by_category['gradient_audit']['numeric_payload_bytes'] // 3}
    if by_category['normalization']['numeric_payload_bytes'] != 3 * 6144:
        raise ValueError('normalization numeric byte accounting mismatch')
    if by_category['gradient_audit']['numeric_payload_bytes'] != 3 * 3621888:
        raise ValueError('full-gradient audit byte accounting mismatch')
    if wire['total_wire_bytes'] != sum(channel.read_bytes + channel.written_bytes for channel in channels):
        raise ValueError('raw pipe counters differ from successful frame accounting')
    return gradients, maxima, normalizers, components, cost, wire, model


def main(args):
    output = Path(args.out).resolve()
    output.mkdir(parents=True, exist_ok=False)
    try:
        common_wall, common_cpu = time.perf_counter(), time.process_time()
        root = Path(__file__).resolve().parent
        protocol = source_contract(root, args.protocol_sha256)
        runtime_before = runtime_info(2)
        snapshot = output / 'source'
        snapshot.mkdir()
        for name in [*protocol['source_sha256'], 'PROTOCOL.json']:
            shutil.copyfile(root / name, snapshot / name)
        fixture = load_fixture(args.inputs, protocol)
        common_cost = {'wall_seconds': time.perf_counter() - common_wall,
                       'controller_cpu_seconds': time.process_time() - common_cpu,
                       'parent_target_mass_max_error': fixture['parent_mass_error'],
                       'original_input_file_bytes': sum(x['bytes'] for x in protocol['inputs'].values())}
        central_wall, central_cpu = time.perf_counter(), time.process_time()
        central_g, central_m, central_z, central_components, central_probes = [], [], [], [], []
        for probe, alpha in enumerate(protocol['probes']):
            wall, cpu = time.perf_counter(), time.process_time()
            gradient, maximum, log_z, components = central_value_gradient(fixture, alpha, protocol['mu'])
            central_probes.append({'probe': probe, 'alpha': alpha, 'wall_seconds': time.perf_counter() - wall,
                                   'cpu_seconds': time.process_time() - cpu})
            central_g.append(gradient)
            central_m.append(maximum)
            central_z.append(log_z)
            central_components.append(components)
        central_cost = {'wall_seconds': time.perf_counter() - central_wall,
                        'cpu_seconds': time.process_time() - central_cpu, 'probes': central_probes}
        distributed_g, distributed_m, distributed_z, distributed_components, partition_cost, wire, model = partition_trial(
            fixture, protocol, args, output)
        validation_wall, validation_cpu = time.perf_counter(), time.process_time()
        checks = []
        for probe in range(3):
            errors = {'gradient_max_abs': float(np.max(np.abs(central_g[probe] - distributed_g[probe]))),
                      'row_max_max_abs': float(np.max(np.abs(central_m[probe] - distributed_m[probe]))),
                      'log_normalizer_max_abs': float(np.max(np.abs(central_z[probe] - distributed_z[probe]))),
                      'components_abs': {key: abs(central_components[probe][key] - distributed_components[probe][key])
                                         for key in central_components[probe]}}
            tolerance = protocol['tolerances']
            accepted = (errors['gradient_max_abs'] <= tolerance['gradient_max_abs']
                        and errors['row_max_max_abs'] <= tolerance['row_normalizer_max_abs']
                        and errors['log_normalizer_max_abs'] <= tolerance['row_normalizer_max_abs']
                        and all(value <= tolerance['objective_components_abs']
                                for key, value in errors['components_abs'].items() if key != 'gradient_norm_squared')
                        and errors['components_abs']['gradient_norm_squared'] <= tolerance['norm_squared_abs']
                        + tolerance['norm_squared_relative'] * abs(central_components[probe]['gradient_norm_squared']))
            checks.append({'probe': probe, 'alpha': protocol['probes'][probe], 'coordinates_checked': 50304 * 9,
                           'all_coordinates_finite': bool(np.isfinite(central_g[probe]).all()
                                                          and np.isfinite(distributed_g[probe]).all()),
                           'errors': errors, 'accepted': bool(accepted)})
        validation_cost = {'wall_seconds': time.perf_counter() - validation_wall,
                           'controller_cpu_seconds': time.process_time() - validation_cpu}
        runtime_after = runtime_info(2)
        artifact_wall, artifact_cpu = time.perf_counter(), time.process_time()
        np.savez_compressed(output / 'ARRAYS.npz', central_gradients=np.stack(central_g),
                            partition_gradients=np.stack(distributed_g), central_row_max=np.stack(central_m),
                            partition_row_max=np.stack(distributed_m), central_log_z=np.stack(central_z),
                            partition_log_z=np.stack(distributed_z))
        arrays_identity = {'bytes': (output / 'ARRAYS.npz').stat().st_size,
                           'sha256': digest_file(output / 'ARRAYS.npz')}
        artifact_cost = {'wall_seconds': time.perf_counter() - artifact_wall,
                         'controller_cpu_seconds': time.process_time() - artifact_cpu}
        passed = all(x['accepted'] and x['all_coordinates_finite'] for x in checks)
        results = {'schema': 'vocabulary-owner-partition-v1', 'model_id': model['model_id'],
                   'frozen_commit': args.frozen_commit, 'all_checks_passed': passed,
                   'scientific_probes': 3, 'new_fit_calls': 0, 'new_model_calls': 0, 'test_data_accesses': 0,
                   'scope': 'single host; two persistent vocabulary processes; centralized collectives',
                   'central_components': central_components, 'partition_components': distributed_components,
                   'checks': checks, 'wire_accounting': wire, 'runtime_before': runtime_before,
                   'runtime_after': runtime_after, 'arrays': arrays_identity,
                   'costs': {'common_setup': common_cost, 'central_arm': central_cost,
                             'partition_arm': partition_cost, 'full_coordinate_validation': validation_cost,
                             'array_artifact_write_and_hash': artifact_cost,
                             'main_body_wall_before_final_report_seconds': time.perf_counter() - ENTRY_WALL,
                             'main_cpu_before_final_report_seconds': time.process_time() - ENTRY_CPU,
                             'whole_child_lifecycle_record': 'LAUNCH_RECEIPT.json'},
                   'limitations': protocol['limitations']}
        save_json(output / 'RESULTS.json', results)
        print(json.dumps({'all_checks_passed': passed, 'model_id': model['model_id'],
                          'gradient_max_abs': [x['errors']['gradient_max_abs'] for x in checks],
                          'output': str(output)}, sort_keys=True), flush=True)
        return 0 if passed else 2
    except Exception as exc:
        save_json(output / 'FAILURE.json', {'error': type(exc).__name__, 'message': str(exc),
                                          'traceback': traceback.format_exc(), 'no_scientific_retry': True,
                                          'complete_cost_comparison_available': False})
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--frozen-commit', required=True)
    raise SystemExit(main(parser.parse_args()))
