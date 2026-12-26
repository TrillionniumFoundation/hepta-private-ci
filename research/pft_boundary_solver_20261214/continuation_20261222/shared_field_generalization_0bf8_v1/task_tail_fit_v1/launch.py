"""Stdlib outer lifecycle measurement; no automatic scientific retries."""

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

ENTRY_WALL, ENTRY_CPU = time.perf_counter(), time.process_time()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n')


def main(args):
    output = Path(args.out).resolve()
    if output.exists():
        raise FileExistsError('trial output already exists; no rerun permitted')
    output.parent.mkdir(parents=True, exist_ok=True)
    guard = output.with_name(output.name + '.launch_guard.json')
    with guard.open('x') as handle:
        json.dump({'pid': os.getpid(), 'created_unix_ns': time.time_ns(), 'output': str(output)}, handle)
    root = Path(__file__).resolve().parent
    if sha(root / 'PROTOCOL.json') != args.protocol_sha256:
        raise ValueError('frozen protocol mismatch before child launch')
    protocol = json.loads((root / 'PROTOCOL.json').read_text())
    for name, expected in protocol['source_sha256'].items():
        if sha(root / name) != expected:
            raise ValueError('frozen source mismatch before child launch: ' + name)
    if len(args.frozen_commit) != 40 or any(c not in '0123456789abcdef' for c in args.frozen_commit):
        raise ValueError('exact frozen commit required')
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start_ns, start_wall = time.time_ns(), time.perf_counter()
    env = dict(os.environ, OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
    child = subprocess.Popen([sys.executable, '-B', str(root / 'run_fit.py'), '--inputs', args.inputs,
                              '--out', str(output), '--protocol-sha256', args.protocol_sha256,
                              '--frozen-commit', args.frozen_commit], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, env=env, start_new_session=True)
    timed_out = False
    try:
        stdout, stderr = child.communicate(timeout=560)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(child.pid, signal.SIGTERM)
        try:
            stdout, stderr = child.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            stdout, stderr = child.communicate(timeout=10)
    end_wall, end_ns = time.perf_counter(), time.time_ns()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'MAIN.stdout').write_bytes(stdout)
    (output / 'MAIN.stderr').write_bytes(stderr)
    receipt = {'schema': 'task-tail-fit-stage-a-launch-v1', 'frozen_commit': args.frozen_commit,
               'protocol_sha256': args.protocol_sha256, 'child_pid': child.pid,
               'child_exit_code': child.returncode, 'timed_out': timed_out,
               'scientific_launches': 1, 'automatic_retry': False,
               'child_lifecycle_wall_seconds': end_wall - start_wall,
               'utc_window_unix_ns': [start_ns, end_ns],
               'child_and_reaped_descendants_user_seconds': after.ru_utime - before.ru_utime,
               'child_and_reaped_descendants_system_seconds': after.ru_stime - before.ru_stime,
               'children_maxrss_kib_nonadditive': after.ru_maxrss,
               'wrapper_cpu_before_final_receipt_seconds': time.process_time() - ENTRY_CPU,
               'wrapper_wall_before_final_receipt_seconds': time.perf_counter() - ENTRY_WALL,
               'stdout_bytes': len(stdout), 'stderr_bytes': len(stderr),
               'measurement_scope': 'child interpreter launch through reaping, including two fixed fits, all independent checks, checkpoints, artifacts and final child report',
               'external_costs': 'H dispatch/staging and wrapper interpreter startup are separate tool receipts; wrapper final receipt/manifest writes occur after child boundary',
               'clock': 'CLOCK_MONOTONIC on one host boot; UTC window is not a duration source'}
    save(output / 'LAUNCH_RECEIPT.json', receipt)
    files = {str(path.relative_to(output)): {'bytes': path.stat().st_size, 'sha256': sha(path)}
             for path in sorted(output.rglob('*')) if path.is_file() and path.name != 'FINAL_MANIFEST.json'}
    save(output / 'FINAL_MANIFEST.json', {'files': files, 'frozen_commit': args.frozen_commit})
    print(json.dumps({'output': str(output), 'child_exit_code': child.returncode, 'timed_out': timed_out,
                      'child_lifecycle_wall_seconds': receipt['child_lifecycle_wall_seconds'],
                      'final_manifest_sha256': sha(output / 'FINAL_MANIFEST.json')}, sort_keys=True), flush=True)
    return 0 if child.returncode == 0 and not timed_out else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--frozen-commit', required=True)
    raise SystemExit(main(parser.parse_args()))
