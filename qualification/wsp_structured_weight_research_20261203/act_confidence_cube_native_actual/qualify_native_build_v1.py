"""One offline cube-crate qualification; no actual model request or cloud capture."""
from pathlib import Path
import hashlib
import json
import math
import os
import re
import resource
import signal
import subprocess
import sys
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def cpu(kind):
    usage = resource.getrusage(kind)
    return usage.ru_utime + usage.ru_stime


def main():
    wall_start = time.monotonic()
    child_start = cpu(resource.RUSAGE_CHILDREN)
    root = Path(sys.argv[1]).resolve(strict=True)
    plan_raw = (root / 'NATIVE_BUILD_PLAN_v1.json').read_bytes()
    plan = json.loads(plan_raw)
    assert plan['schema'] == 'hepta.act.confidence-cube.offline-build-plan.v1'
    assert sha(Path(__file__).read_bytes()) == plan['runner_sha256']
    out = root / plan['output_directory']
    out.mkdir(exist_ok=False)
    rows = []
    result = dict(schema='hepta.act.confidence-cube.offline-build-result.v1',
                  status='RUNNING', plan_sha256=sha(plan_raw), commands=rows,
                  actual_head_capture_calls=0, actual_model_proof_calls=0,
                  neural_forward_calls=0, full_runtime_build_claimed=False,
                  failed_attempts_preserved=True, expected_unit_tests=27)
    write(out / 'RESULT.json', result)
    try:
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
        result.update(named_source_binding_sha256=sha(manifest_raw),
                      source_parent_commit=manifest['source_parent_commit'],
                      dependency_pins_verified=True, toolchain=plan['toolchain'])
        env = os.environ.copy()
        env.update(plan['environment'])
        for index, command in enumerate(plan['commands']):
            cpu_left = plan['aggregate_child_cpu_seconds_limit'] - (cpu(resource.RUSAGE_CHILDREN) - child_start)
            wall_left = plan['aggregate_wall_seconds_limit'] - (time.monotonic() - wall_start)
            assert cpu_left > 0 and wall_left > 0, 'qualification budget exhausted'
            def limits():
                resource.setrlimit(resource.RLIMIT_CPU, (max(1, math.ceil(cpu_left)), max(2, math.ceil(cpu_left) + 1)))
                resource.setrlimit(resource.RLIMIT_AS, (plan['child_address_space_bytes_limit'],) * 2)
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            stdout_path = out / f'{index:02d}.stdout'
            stderr_path = out / f'{index:02d}.stderr'
            before_cpu, before_wall = cpu(resource.RUSAGE_CHILDREN), time.monotonic()
            timed_out = False
            with stdout_path.open('xb') as stdout, stderr_path.open('xb') as stderr:
                process = subprocess.Popen(command, cwd=crate, env=env, stdin=subprocess.DEVNULL,
                                           stdout=stdout, stderr=stderr, start_new_session=True,
                                           preexec_fn=limits)
                try:
                    code = process.wait(timeout=wall_left)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    code = process.wait()
            row = dict(index=index, command=command, exit_code=code, timed_out=timed_out,
                       cpu_seconds=cpu(resource.RUSAGE_CHILDREN) - before_cpu,
                       wall_seconds=time.monotonic() - before_wall)
            for key, path in [('stdout', stdout_path), ('stderr', stderr_path)]:
                raw = path.read_bytes()
                row[key] = dict(path=path.name, bytes=len(raw), sha256=sha(raw))
            rows.append(row)
            write(out / 'RESULT.json', result)
            print(json.dumps(row), flush=True)
            assert code == 0 and not timed_out, 'failed gate; no automatic retry'
            if command[2] == 'test':
                report = stdout_path.read_text()
                summaries = re.findall(r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;', report)
                assert summaries == [('27', '0', '0', '0', '0')], summaries
                row['exact_27_test_summary_verified'] = True
        binary = Path(env['CARGO_TARGET_DIR']) / 'release/hepta-laya-act-reachability-native'
        raw = binary.read_bytes()
        retained = root / 'act_confidence_cube_native_v1'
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
        result['aggregate_child_cpu_seconds'] = cpu(resource.RUSAGE_CHILDREN) - child_start
        result['aggregate_wall_seconds'] = time.monotonic() - wall_start
        result['owner_cpu_seconds'] = cpu(resource.RUSAGE_SELF)
        result['measurement_scope'] = 'Wall begins at main entry, includes source checks, all complete commands and binary copy. Full owner CPU includes startup/imports. Final result serialization/output excluded; child totals are waited complete processes, including compiler descendants.'
        result['per_process_rlimit_is_not_a_tree_cpu_meter'] = True
        result['prior_formatting_and_other_profile_costs_excluded_and_retained_separately'] = True
        within = (result['aggregate_child_cpu_seconds'] <= plan['aggregate_child_cpu_seconds_limit']
                  and result['aggregate_wall_seconds'] <= plan['aggregate_wall_seconds_limit'])
        result['final_aggregate_cost_gate_passed'] = within
        rejection = result['status'] == 'PASS_OFFLINE_BUILD_AND_SYNTHETIC_UNIT_GATES' and not within
        if rejection:
            result['status'] = 'FAILED_FINAL_AGGREGATE_BUDGET_NO_RETRY'
            result['error'] = 'Final completed-command cost exceeds frozen aggregate limit'
        write(out / 'RESULT.json', result)
        print(json.dumps({k: v for k, v in result.items() if k != 'commands'}), flush=True)
        if rejection:
            raise RuntimeError(result['error'])


if __name__ == '__main__':
    main()
