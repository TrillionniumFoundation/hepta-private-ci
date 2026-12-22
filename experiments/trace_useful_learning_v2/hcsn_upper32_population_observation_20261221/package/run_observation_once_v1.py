#!/usr/bin/env python3
"""One explicit new build/native observation/readback, after protocol review.

No retry, network, training, new target, or modification of original inputs.
This file is prepared first. It is not executed as part of freezing the plan.
"""
import datetime
import hashlib
import json
import os
import pathlib
import platform
import resource
import shutil
import signal
import subprocess
import sys
import time

BASE = pathlib.Path(__file__).resolve().parent
EXEC = BASE / 'execution-v1'
COMPILER = pathlib.Path('/workspace/scratch/da8d4b2df479/.tools/rust-1.95.0/bin/rustc')
COMPILER_SHA = 'bff349e72704ff70bc08a234a3847338e797065bbedde5e556808bc87b7bf7c6'
MAX_OUTPUT_BYTES = 128 * 1024 * 1024


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jwrite(path, value):
    with path.open('x') as f:
        json.dump(value, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def verify(freeze):
    receipts = []
    for row in freeze['files'] + freeze['external_inputs']:
        p = pathlib.Path(row['path']) if row.get('absolute') else BASE / row['path']
        okay = not p.is_symlink() and p.is_file() and p.stat().st_size == row['bytes'] and sha(p) == row['sha256']
        receipts.append(dict(path=str(p), okay=okay))
    if not all(x['okay'] for x in receipts):
        raise ValueError('frozen source/input mismatch: ' + str([x for x in receipts if not x['okay']]))
    return receipts


def run_child(name, argv, wall_limit, cpu_limit, address_bytes):
    affinity = sorted(os.sched_getaffinity(0))
    selected_cpu = affinity[0]
    limits = [(resource.RLIMIT_AS, address_bytes), (resource.RLIMIT_CPU, cpu_limit),
              (resource.RLIMIT_FSIZE, 16 * 1024 * 1024), (resource.RLIMIT_NOFILE, 256)]
    applied = []
    for option, maximum in limits:
        old = resource.getrlimit(option)
        cap = maximum if old[1] == resource.RLIM_INFINITY else min(maximum, old[1])
        applied.append((option, cap, old))

    def setup():
        os.sched_setaffinity(0, {selected_cpu})
        for option, cap, _ in applied:
            resource.setrlimit(option, (cap, cap))

    env = dict(os.environ)
    env.update(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
    started = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    termination = None
    with (EXEC / (name + '.stdout.log')).open('xb') as out, (EXEC / (name + '.stderr.log')).open('xb') as err:
        process = subprocess.Popen(argv, cwd=BASE, env=env, stdout=out, stderr=err,
                                   start_new_session=True, preexec_fn=setup)
        try:
            code = process.wait(timeout=wall_limit)
        except subprocess.TimeoutExpired:
            termination = 'own_child_wall_limit_SIGTERM'
            os.killpg(process.pid, signal.SIGTERM)
            try:
                code = process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                termination = 'own_child_wall_limit_SIGTERM_then_SIGKILL'
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait(timeout=10)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = dict(name=name, argv=[str(x) for x in argv], cwd=str(BASE), pid=process.pid,
        started=True, exit_code=code, timed_out=termination is not None, termination=termination,
        wall_seconds=time.monotonic()-started, cpu_user_seconds=after.ru_utime-before.ru_utime,
        cpu_system_seconds=after.ru_stime-before.ru_stime,
        cpu_scope='RUSAGE_CHILDREN delta for reaped children; no imputation of unreported work',
        requested_wall_seconds=wall_limit, selected_cpu=selected_cpu,
        child_limits=[dict(option=option, applied_cap=cap, inherited=list(old)) for option, cap, old in applied],
        limit_scope='per-process inherited caps, not a cgroup total; native /proc snapshots record actual Linux limits')
    jwrite(EXEC / (name + '.receipt.json'), receipt)
    return receipt


def main():
    if sys.argv[1:] != ['--execute-reviewed-protocol']:
        print('Prepared only. Explicit invocation: python3 run_observation_once_v1.py --execute-reviewed-protocol')
        return 2
    if EXEC.exists():
        raise FileExistsError('create-only execution identity already exists; no automatic restart')
    freeze = json.loads((BASE / 'FREEZE.json').read_text())
    initial = verify(freeze)
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise RuntimeError('protocol pins local Linux x86_64; no silent platform substitution')
    if sha(COMPILER) != COMPILER_SHA:
        raise RuntimeError('original compiler executable changed')
    if shutil.disk_usage(BASE).free < 256 * 1024 * 1024:
        raise RuntimeError('less than 256 MiB free; no cleanup or overwrite authorized by this runner')
    EXEC.mkdir()
    (EXEC / 'build').mkdir()
    started = time.monotonic()
    start = dict(experiment_id='upper32-native-population-round0-d01ae8c518bc-v1',
        scientific_execution_started=False, time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        platform=platform.platform(), libc=platform.libc_ver(), python=sys.version,
        compiler=dict(path=str(COMPILER), bytes=COMPILER.stat().st_size, sha256=sha(COMPILER),
                      scope='executable pin plus version; not a complete toolchain hash'),
        affinity_before=sorted(os.sched_getaffinity(0)), free_disk_bytes=shutil.disk_usage(BASE).free,
        freeze_sha256=sha(BASE / 'FREEZE.json'), verification=initial,
        cloud_requests=0, model_training_updates=0, scientific_retries=0)
    jwrite(EXEC / 'START.json', start)
    stages, error = [], None
    try:
        stages.append(run_child('compiler-version', [str(COMPILER), '-vV'], 15, 15, 1024**3))
        if stages[-1]['exit_code'] != 0:
            raise RuntimeError('compiler version read failed')
        binary = EXEC / 'build/native-observer'
        stages.append(run_child('compile', [str(COMPILER), '--edition=2024', '-O', 'native_observer.rs', '-o', str(binary)], 180, 180, 1024**3))
        if stages[-1]['exit_code'] != 0:
            raise RuntimeError('compile failed; no native scientific replay started')
        jwrite(EXEC / 'BINARY.json', dict(path=str(binary), bytes=binary.stat().st_size, sha256=sha(binary)))
        jwrite(EXEC / 'NATIVE_INVOCATION_PLAN.json', dict(experiment_id=start['experiment_id'],
            time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            planned_baseline_forwards=32, planned_candidate_forwards=256, planned_forced_law_steps=2560,
            scientific_execution_started=False, scientific_retries=0, binary_sha256=sha(binary)))
        stages.append(run_child('native', [str(binary), str(BASE), str(EXEC / 'native')], 120, 120, 512 * 1024**2))
        if stages[-1]['exit_code'] != 0:
            raise RuntimeError('native observation failed; partial outputs retained, no replay')
        stages.append(run_child('audit', [sys.executable, 'audit_observations_v1.py'], 60, 60, 1024**3))
        if stages[-1]['exit_code'] != 0:
            raise RuntimeError('new observations failed fixed parity/readback; no tolerance change or retry')
        verify(freeze)
        raw_bytes = sum(p.stat().st_size for p in (EXEC / 'native').rglob('*') if p.is_file())
        if raw_bytes > MAX_OUTPUT_BYTES:
            raise RuntimeError('actual native output exceeds fixed 128 MiB cap')
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
    files = []
    for p in sorted(EXEC.rglob('*')):
        if p.is_file():
            files.append(dict(path=str(p.relative_to(EXEC)), bytes=p.stat().st_size, sha256=sha(p)))
    jwrite(EXEC / 'OUTPUT_MANIFEST.json', dict(files=files, excludes=['OUTPUT_MANIFEST.json', 'RESULT.json']))
    native_process_started = any(x['name'] == 'native' and x['started'] for x in stages)
    native_result_path = EXEC / 'native/NATIVE_RESULT.json'
    native_result = json.loads(native_result_path.read_text()) if native_result_path.is_file() else None
    scientific_started = (native_result['baseline_forward_attempts'] > 0) if native_result is not None else (None if native_process_started else False)
    result = dict(experiment_id=start['experiment_id'],
        status='observed_and_parity_passed' if error is None else 'failed', error=error,
        stages=stages, total_wall_seconds=time.monotonic()-started,
        actual_output_manifest_sha256=sha(EXEC / 'OUTPUT_MANIFEST.json'),
        native_process_started=native_process_started,
        scientific_execution_started=scientific_started,
        scientific_start_scope='Explicit native final attempt counters; unknown if native process exited before saving counters',
        scientific_retries=0, cloud_requests=0,
        scope='New bounded native round0 population observations; no training comparison, no new confirmation set, no strict floating-point proof')
    jwrite(EXEC / 'RESULT.json', result)
    print(json.dumps(dict(status=result['status'], error=error, total_wall_seconds=result['total_wall_seconds'])))
    return 0 if error is None else 1


if __name__ == '__main__':
    sys.exit(main())
