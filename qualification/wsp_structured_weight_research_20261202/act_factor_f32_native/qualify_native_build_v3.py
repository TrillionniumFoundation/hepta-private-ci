"""One owned offline Rust qualification; never executes an actual ACT capture."""
from pathlib import Path
import hashlib
import json
import math
import os
import resource
import signal
import subprocess
import sys
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def child_cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def main():
    owner_cpu_start = time.process_time()
    root = Path(sys.argv[1]).resolve(strict=True)
    plan_path = root / 'NATIVE_BUILD_PLAN_v3.json'
    plan_raw = plan_path.read_bytes()
    plan = json.loads(plan_raw)
    assert plan['schema'] == 'hepta.act.factor-f32.offline-build-plan.v3'
    assert sha(Path(__file__).read_bytes()) == plan['runner_sha256']
    out = root / plan['output_directory']
    out.mkdir(exist_ok=False)
    source = root / 'source'
    crate = source / 'crates/laya-act-reachability-native'
    manifest_raw = (crate / 'SOURCE_BINDING.json').read_bytes()
    assert sha(manifest_raw) == plan['named_source_binding_sha256']
    manifest = json.loads(manifest_raw)
    for rel, expected in manifest['own_files'].items():
        assert sha((crate / rel).read_bytes()) == expected, rel
    for rel, expected in manifest['reused_named_files'].items():
        assert sha((source / rel).read_bytes()) == expected, rel
    dependency = source / 'crates/weight-program-native'
    dep_raw = (dependency / 'SOURCE_BINDING.json').read_bytes()
    assert sha(dep_raw) == manifest['reused_native_manifest_sha256']
    for rel, expected in json.loads(dep_raw)['files'].items():
        raw = (dependency / rel).read_bytes()
        assert len(raw) == expected['bytes'] and sha(raw) == expected['sha256'], rel
    env = os.environ.copy()
    env.update(plan['environment'])
    start_cpu, start_wall = child_cpu(), time.monotonic()
    rows = []
    result = dict(schema='hepta.act.factor-f32.offline-build-result.v3',
                  status='RUNNING', plan_sha256=sha(plan_raw),
                  named_source_binding_sha256=sha(manifest_raw), commands=rows,
                  actual_head_capture_calls=0, actual_model_proof_calls=0,
                  neural_forward_calls=0, full_runtime_build_claimed=False,
                  toolchain=plan['toolchain'], dependency_pins_verified=True,
                  failed_attempts_preserved=True)
    write(out / 'RESULT.json', result)
    try:
        for index, command in enumerate(plan['commands']):
            cpu_left = plan['aggregate_child_cpu_seconds_limit'] - (child_cpu() - start_cpu)
            wall_left = plan['aggregate_wall_seconds_limit'] - (time.monotonic() - start_wall)
            assert cpu_left > 0 and wall_left > 0, 'qualification budget exhausted'
            def limits():
                resource.setrlimit(resource.RLIMIT_CPU, (max(1, math.ceil(cpu_left)), max(2, math.ceil(cpu_left) + 1)))
                resource.setrlimit(resource.RLIMIT_AS, (plan['child_address_space_bytes_limit'],) * 2)
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            stdout_path, stderr_path = out / f'{index:02d}.stdout', out / f'{index:02d}.stderr'
            before_cpu, before_wall = child_cpu(), time.monotonic()
            timed_out = False
            with stdout_path.open('xb') as stdout, stderr_path.open('xb') as stderr:
                process = subprocess.Popen(command, cwd=crate, env=env, stdin=subprocess.DEVNULL,
                                           stdout=stdout, stderr=stderr, start_new_session=True,
                                           preexec_fn=limits)
                try:
                    code = process.wait(timeout=wall_left)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    os.killpg(process.pid, signal.SIGKILL)
                    code = process.wait()
            row = dict(index=index, command=command, exit_code=code, timed_out=timed_out,
                       cpu_seconds=child_cpu() - before_cpu, wall_seconds=time.monotonic() - before_wall)
            for key, path in [('stdout', stdout_path), ('stderr', stderr_path)]:
                raw = path.read_bytes()
                row[key] = dict(path=path.name, bytes=len(raw), sha256=sha(raw))
            rows.append(row)
            write(out / 'RESULT.json', result)
            print(json.dumps(row), flush=True)
            assert code == 0 and not timed_out, 'failed gate; no automatic retry'
        binary = Path(env['CARGO_TARGET_DIR']) / 'release/hepta-laya-act-reachability-native'
        raw = binary.read_bytes()
        retained = root / 'act_factor_f32_native_v1'
        with retained.open('xb') as output:
            output.write(raw)
        retained.chmod(0o500)
        result['binary'] = dict(path=str(retained), bytes=len(raw), sha256=sha(raw))
        result['status'] = 'PASS_OFFLINE_BUILD_AND_SYNTHETIC_UNIT_GATES'
    except BaseException as error:
        result['status'] = 'FAILED_PRESERVED_NO_RETRY'
        result['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        result['aggregate_child_cpu_seconds'] = child_cpu() - start_cpu
        result['aggregate_wall_seconds'] = time.monotonic() - start_wall
        result['owner_cpu_seconds'] = time.process_time() - owner_cpu_start
        result['measurement_scope'] = 'All child commands and retained binary copy through final cost gate; final result serialization/log output excluded from wall and owner CPU.'
        result['result_excludes_prior_formatting_and_interrupted_attempt_costs'] = True
        within_budget = (result['aggregate_child_cpu_seconds'] <= plan['aggregate_child_cpu_seconds_limit']
                         and result['aggregate_wall_seconds'] <= plan['aggregate_wall_seconds_limit'])
        result['final_aggregate_cost_gate_passed'] = within_budget
        budget_rejection = result['status'] == 'PASS_OFFLINE_BUILD_AND_SYNTHETIC_UNIT_GATES' and not within_budget
        if budget_rejection:
            result['status'] = 'FAILED_FINAL_AGGREGATE_BUDGET_NO_RETRY'
            result['error'] = 'Final completed-command cost exceeds frozen aggregate limit'
        write(out / 'RESULT.json', result)
        print(json.dumps({k: v for k, v in result.items() if k != 'commands'}), flush=True)
        if budget_rejection:
            raise RuntimeError(result['error'])


if __name__ == '__main__':
    main()
