"""Single bounded local process; no implicit retry and no private-input pre-read."""
import argparse
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import wire_process_cleanup_v2 as cleanup
from wire_bindings import require, digest, scan, strict_json, FILE_CAP

MEMORY_LIMIT = 512 * 1024 * 1024
WALL_LIMIT = 180
CPU_LIMIT = 180


def restrictions():
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT, CPU_LIMIT + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP))
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)


def child_once(command, directory, result, label='WIRE'):
    result.update(child_attempted=True, child_started=False, child_terminal_received=False,
                  child_wait_completed_normally=False, terminal_unknown=False,
                  whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None)
    env = dict(os.environ)
    for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        env[key] = '1'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    try:
        with (directory / (label + '_STDOUT.private.log')).open('xb') as out, (
                directory / (label + '_STDERR.private.log')).open('xb') as err:
            process = subprocess.Popen(command, stdout=out, stderr=err, env=env,
                                       start_new_session=True, preexec_fn=restrictions)
            result.update(child_started=True, child_pid=process.pid)
            while True:
                waited = os.wait4(process.pid, os.WNOHANG)
                if cleanup.observe_terminal(process, result, waited, 'normal_wait_loop'):
                    result['child_wait_completed_normally'] = True
                    break
                if time.perf_counter() - started >= WALL_LIMIT:
                    result['wall_timeout'] = True
                    raise TimeoutError('owned child exceeded wall limit')
                time.sleep(0.02)
    except BaseException as error:
        result.update(child_error_type=type(error).__name__, child_error=str(error))
    finally:
        try:
            cleanup.cleanup_child(process, result)
        except BaseException as error:
            result.update(cleanup_internal_error_type=type(error).__name__,
                          cleanup_internal_error=str(error),
                          terminal_unknown=process is not None and not result.get('child_terminal_received'))
        finally:
            cleanup.finalize_cost(process, result, before,
                                  resource.getrusage(resource.RUSAGE_CHILDREN),
                                  time.perf_counter() - started)
    return result.get('child_exit_code')


def explicit_read(path):
    path = Path(path)
    require(path.is_absolute() and path.suffix.lower() != '.npz' and not path.is_symlink(),
            'unsafe operator metadata path')
    require(path.stat().st_size <= FILE_CAP, 'operator metadata byte cap')
    with path.open('rb') as handle:
        data = handle.read(FILE_CAP + 1)
    require(len(data) <= FILE_CAP, 'operator metadata byte cap')
    return data


def write_receipt(path, obj):
    data = json.dumps(obj, sort_keys=True, indent=2, allow_nan=False).encode() + b'\n'
    require(len(data) <= FILE_CAP, 'operator receipt byte cap')
    with path.open('xb') as handle:
        handle.write(data)
    return {'bytes': len(data), 'sha256': digest(data)}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(argv)
    os.umask(0o077)
    require(args.out.is_absolute(), 'absolute output root required')
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    result = {'schema': 'hepta.compact-wire.readonly-operator.v2', 'status': 'running',
              'freeze_expected': args.freeze_sha256,
              'child_attempted': False, 'child_started': False, 'child_terminal_received': False,
              'file_reads_attempted': 0, 'file_reads_completed': 0,
              'instrumented_binding_read_bytes': 0, 'operator_metadata_bytes_read': 0,
              'NPZ_reads': 0, 'candidate_constructions': 0, 'model_forwards': 0,
              'optimizer_calls': 0, 'physical_network_experiments': 0,
              'limits': {'address_space_bytes': MEMORY_LIMIT, 'CPU_soft_seconds': CPU_LIMIT,
                         'CPU_hard_seconds': CPU_LIMIT + 1, 'wall_seconds': WALL_LIMIT,
                         'single_CPU_affinity': True, 'nice_increment': 15,
                         'per_file_bytes': FILE_CAP, 'numerical_threads': 1}}
    records = None
    try:
        data = explicit_read(args.freeze)
        result['operator_metadata_bytes_read'] += len(data)
        require(digest(data) == args.freeze_sha256, 'source-freeze identity mismatch')
        frozen = strict_json(data)
        require(frozen['schema'] == 'hepta.compact-wire.readonly-freeze.v1' and
                frozen['qualification']['passed'] is True, 'qualified freeze required')
        records = {key: {k: row[k] for k in ('path', 'bytes', 'sha256')}
                   for key, row in frozen['files'].items()}
        runner = Path(__file__).with_name('run_wire_instance.py').resolve()
        required = {str(Path(__file__).resolve()), str(runner), str(Path(cleanup.__file__).resolve())}
        require(required <= {r['path'] for r in records.values()}, 'operator/runner not bound')
        before, _, errors = scan(records, result)
        result.update(source_before=before, source_errors_before=errors)
        require(not errors, 'operator source precheck failed')
        command = [sys.executable, str(runner), '--freeze', str(args.freeze),
                   '--freeze-sha256', args.freeze_sha256, '--out', str(args.out / 'audit')]
        child_once(command, args.out, result)
        require(result['child_terminal_received'] and result.get('child_exit_code') == 0 and
                result['child_wait_completed_normally'] and not result.get('child_error_type') and
                not result.get('cleanup_internal_error_type') and not result.get('wall_timeout'), 'child did not terminate normally and successfully')
        public_data = explicit_read(args.out / 'audit' / 'WIRE_PUBLIC_RESULTS.json')
        result['operator_metadata_bytes_read'] += len(public_data)
        public = strict_json(public_data)
        require(public['status'] == 'passed' and public['freeze_sha256'] == args.freeze_sha256 and
                public['freeze_unchanged'] is True and public['bound_bytes_unchanged'] is True,
                'child public provenance failed')
        expected = {'context_parse': 1, 'legacy_message_restore': 5, 'binary_encode': 5,
                    'binary_decode_rebuild': 5, 'initial_state_restore': 1, 'ledger_apply': 12}
        require(all(public['api_counts'][k] == {'attempted': n, 'completed': n}
                    for k, n in expected.items()), 'child execution counts changed')
        require(public['private_JSON_parse_attempts'] == public['private_JSON_parse_completions'] == 4 and
                public['experiment_attempts'] == public['experiment_completions'] == 1,
                'child document/experiment count changed')
        require(len(public['comparisons']) == 13 and public['all_exact_comparisons_passed'] is True,
                'child exact comparisons incomplete')
        result['public'] = {'bytes': len(public_data), 'sha256': digest(public_data)}
        result['status'] = 'passed'
    except BaseException as error:
        result.update(status='failed', error_type=type(error).__name__, error=str(error))
    finally:
        if records is not None:
            try:
                after, _, errors = scan(records, result)
                result.update(source_after=after, source_errors_after=errors)
                result['sources_unchanged'] = bool(not errors and
                    not result.get('source_errors_before', {'missing': True}) and
                    result.get('source_before') == after)
                if not result['sources_unchanged']:
                    result['status'] = 'failed'
            except BaseException as error:
                result.update(status='failed', final_source_error_type=type(error).__name__,
                              final_source_error=str(error))
        try:
            final = explicit_read(args.freeze)
            result['operator_metadata_bytes_read'] += len(final)
            result['freeze_unchanged'] = digest(final) == args.freeze_sha256
            if not result['freeze_unchanged']:
                result['status'] = 'failed'
        except BaseException as error:
            result.update(status='failed', freeze_unchanged=False,
                          final_freeze_error_type=type(error).__name__, final_freeze_error=str(error))
        if result['child_started'] and not result['child_terminal_received']:
            result['terminal_unknown'] = True
        result['operator_self_cpu_seconds'] = time.process_time() - cpu
        result['whole_operator_wall_seconds'] = time.perf_counter() - started
        result['operator_cost_scope'] = 'including pre/post source checks and child wait; excluding final receipt serialization'
    receipt = write_receipt(args.out / 'WIRE_OPERATOR_RECEIPT.json', result)
    print(json.dumps({'status': result['status'], 'receipt': receipt}))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
