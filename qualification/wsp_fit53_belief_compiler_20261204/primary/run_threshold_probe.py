"""Remote isolated runner; source and m words arrive as a SHA-bound JSON packet."""
import hashlib
import json
import os
import pathlib
import platform
import subprocess
import sys
import time

TASK = pathlib.Path('/home/qian-qi/work/wsp-fit53-b49-20261204-v1')

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    packet = json.load(sys.stdin)
    os.umask(0o077)
    TASK.mkdir(mode=0o700, exist_ok=False)
    for name in ['native_thresholds.rs', 'threshold_m_bits.txt']:
        data = packet[name]['text'].encode()
        assert sha(data) == packet[name]['sha256']
        (TASK / name).write_bytes(data)
    start = time.perf_counter()
    compiler = ['/home/qian-qi/.cargo/bin/rustc', '+1.95.0']
    version = subprocess.run(compiler + ['-vV'], check=True, capture_output=True, text=True)
    assert 'rustc 1.95.0 ' in version.stdout
    build_start = time.perf_counter()
    build = subprocess.run(compiler + ['--edition=2021', '-C', 'opt-level=3',
        str(TASK / 'native_thresholds.rs'), '-o', str(TASK / 'native-thresholds')],
        capture_output=True, timeout=90)
    build_elapsed = time.perf_counter() - build_start
    (TASK / 'build.stdout').write_bytes(build.stdout)
    (TASK / 'build.stderr').write_bytes(build.stderr)
    build.check_returncode()
    run_start = time.perf_counter()
    run = subprocess.run([str(TASK / 'native-thresholds')],
        input=(TASK / 'threshold_m_bits.txt').read_bytes(), capture_output=True, timeout=10)
    run_elapsed = time.perf_counter() - run_start
    (TASK / 'thresholds.jsonl').write_bytes(run.stdout)
    (TASK / 'thresholds.stderr').write_bytes(run.stderr)
    run.check_returncode()
    rows = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(rows) == len((TASK / 'threshold_m_bits.txt').read_text().splitlines())
    assert all(row['adjacent_predicates_verified'] for row in rows)
    result = {
        'schema': 'hepta.fit53-native-sigmoid-threshold-probe.v1',
        'plan_sha256': packet['plan_sha256'], 'compiler': version.stdout,
        'host': platform.platform(), 'libc': platform.libc_ver(),
        'source_sha256': sha((TASK / 'native_thresholds.rs').read_bytes()),
        'm_inputs_sha256': sha((TASK / 'threshold_m_bits.txt').read_bytes()),
        'binary_sha256': sha((TASK / 'native-thresholds').read_bytes()),
        'thresholds_sha256': sha(run.stdout),
        'thresholds_bytes': len(run.stdout), 'threshold_rows': len(rows),
        'build_seconds': build_elapsed, 'probe_seconds': run_elapsed,
        'total_seconds': time.perf_counter() - start,
        'source_model_loaded': False, 'model_evaluations': 0,
        'all_boundary_adjacencies_verified': True,
        'build_exit_code': build.returncode, 'probe_exit_code': run.returncode,
        'files': {name: {'bytes': len((TASK / name).read_bytes()),
                         'sha256': sha((TASK / name).read_bytes())}
                  for name in ['native_thresholds.rs', 'threshold_m_bits.txt',
                               'native-thresholds', 'thresholds.jsonl',
                               'build.stdout', 'build.stderr', 'thresholds.stderr']},
    }
    raw = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    (TASK / 'THRESHOLD_PROBE.json').write_bytes(raw)
    print(raw.decode(), end='')

if __name__ == '__main__':
    main()
