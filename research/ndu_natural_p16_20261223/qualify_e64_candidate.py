"""Exercise E-only admission with synthetic OS observations, never execute E."""
import argparse
import ast
import copy
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import types


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


class ExecIntercept(Exception):
    pass


def invoke(launcher, binding, source, mutation=None):
    b = copy.deepcopy(binding)
    if mutation == 'P_stage':
        b['stage'] = 'P'
    if mutation == 'other_output':
        b['arguments']['output-dir'] += '_other'
    raw = encode(b)
    runtime_source = Path(b['arguments']['runtime-lock']).parent
    runtime_self = str(runtime_source.parent / 'e64_affinity_exec.py')
    namespace = {'__name__': 'e64_qualification', '__file__': runtime_self}
    exec(compile(launcher, runtime_self, 'exec'), namespace)
    observed_memory = b'12884901888' if mutation != 'wrong_memory' else b'4294967296'
    observed_cpu = b'100000 100000' if mutation != 'excess_cpu' else b'200000 100000'
    readmap = {runtime_self: launcher,
        str(runtime_source / 'SOURCE_MANIFEST.json'): (source / 'SOURCE_MANIFEST.json').read_bytes(),
        str(runtime_source / 'encode_epic64.py'): (source / 'encode_epic64.py').read_bytes(),
        '/proc/101/cgroup': b'0::/qualification-group\n',
        '/sys/fs/cgroup/qualification-group/memory.max': observed_memory,
        '/sys/fs/cgroup/qualification-group/cpu.max': observed_cpu}
    if mutation == 'changed_worker':
        readmap[str(runtime_source / 'encode_epic64.py')] += b'\n'
    if mutation == 'changed_closure':
        readmap[str(runtime_source / 'SOURCE_MANIFEST.json')] += b'\n'
    def checked_read(path, cap):
        value = readmap[str(path)]
        assert len(value) <= cap
        return value
    affinity, calls, log = [{2, 5}], [], io.BytesIO()
    def set_affinity(pid, cpus):
        assert pid == 0 and set(cpus) <= affinity[0]
        affinity[0] = set(cpus)
    def intercepted_exec(executable, argv, environment):
        calls.append({'executable': executable, 'argv': argv, 'environment': environment})
        raise ExecIntercept()
    executable = namespace['PYTHON']
    namespace.update(START=100.0, read=checked_read,
        time=types.SimpleNamespace(monotonic=lambda: 100.5 if mutation != 'expired' else 700.0),
        platform=types.SimpleNamespace(system=lambda: 'Linux',
            python_version=lambda: '3.12.3' if mutation != 'wrong_python' else '3.13.18'),
        os=types.SimpleNamespace(getpid=lambda: 101, environ={'QUALIFICATION_SENTINEL': 'preserve'},
            sched_getaffinity=lambda _: affinity[0], sched_setaffinity=set_affinity,
            execve=intercepted_exec),
        sys=types.SimpleNamespace(argv=[runtime_self, sha(launcher),
            sha(raw) if mutation != 'wrong_binding_digest' else '0' * 64], executable=executable,
            stdin=types.SimpleNamespace(buffer=io.BytesIO(raw)),
            stdout=types.SimpleNamespace(buffer=log)),
        resource=types.SimpleNamespace(RLIMIT_CPU=0, RLIMIT_AS=9, RLIMIT_FSIZE=1,
            getrlimit=lambda _: (-1, -1), RUSAGE_SELF=0,
            getrusage=lambda _: types.SimpleNamespace(ru_utime=0.1, ru_stime=0.2)))
    try:
        namespace['main']()
    except ExecIntercept:
        assert mutation is None
    except ValueError as error:
        assert mutation is not None and calls == []
        return {'name': mutation, 'rejected_before_exec': True, 'reason': str(error)}
    assert mutation is None and len(calls) == 1
    call = calls[0]
    assert call['executable'] == executable and affinity[0] == {2}
    argv = call['argv']
    assert argv[:5] == [executable, '-I', '-B', '-u', str(runtime_source / 'encode_epic64.py')]
    parsed = dict(zip(argv[5::2], argv[6::2]))
    assert {k[2:]: v for k, v in parsed.items() if k != '--remaining-seconds'} == b['arguments']
    assert 0 < float(parsed['--remaining-seconds']) <= 576
    assert call['environment']['QUALIFICATION_SENTINEL'] == 'preserve'
    assert all(call['environment'][k] == '1' for k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS',
        'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS',
        'BLIS_NUM_THREADS', 'RAYON_NUM_THREADS'))
    event = json.loads(log.getvalue())
    assert event['stage'] == 'E' and event['leaf_memory_max'] == '12884901888'
    return {'name': 'accepted_E_contract', 'intercepted_exec_calls': 1,
            'exact_worker_arguments_preserved': True, 'single_cpu_narrowing': True}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--p16-package', type=Path, required=True)
    ap.add_argument('--candidate', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    source = args.p16_package / 'source'
    candidate = args.candidate
    build = json.loads((candidate / 'BUILD_RECEIPT.json').read_text())
    for item in build['files']:
        body = (candidate / item['name']).read_bytes()
        assert len(body) == item['bytes'] and sha(body) == item['sha256']
    launcher = (candidate / 'e64_affinity_exec.py').read_bytes()
    binding_raw = (candidate / 'E64_BINDING.private.json').read_bytes()
    binding = json.loads(binding_raw)
    request = json.loads((candidate / 'E64_PROCESS.private.json').read_text())
    assert request['stdin'].encode() == binding_raw
    assert request['args'][-2:] == [sha(launcher), sha(binding_raw)]
    assert request['memory_max_bytes'] == binding['memory_max_bytes'] == 12884901888
    assert request['cpu_quota_percent'] == 100 and request['timeout_seconds'] == 600
    old = ast.parse((args.p16_package / 'p16_affinity_exec.py').read_text())
    new = ast.parse(launcher)
    for tree in (old, new):
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if node.targets[0].id in ('SELF', 'STAGES'):
                    node.value = ast.Constant(None)
    assert ast.dump(old, include_attributes=False) == ast.dump(new, include_attributes=False)
    checks = [invoke(launcher, binding, source)]
    for mutation in ('P_stage', 'other_output', 'wrong_memory', 'excess_cpu',
                     'changed_worker', 'changed_closure', 'wrong_python',
                     'wrong_binding_digest', 'expired'):
        checks.append(invoke(launcher, binding, source, mutation))
    module_names = ('epic_bank_support', 'neural_media_codecs', 'epic_media_windows')
    prior = {name: sys.modules.get(name) for name in module_names}
    try:
        with tempfile.TemporaryDirectory() as directory:
            copy_source = Path(directory) / 'source'
            shutil.copytree(source, copy_source)
            worker = copy_source / 'encode_epic64.py'
            namespace = {'__name__': 'e64_worker_qualification', '__file__': str(worker)}
            exec(compile(worker.read_bytes(), str(worker), 'exec'), namespace)
            result = namespace['bootstrap'](build['scientific_source_manifest_sha256'])
            assert len(result[2]) == 5 and set(result[3]) == set(module_names)
            assert all(result[2][name] == (source / name).read_bytes() for name in result[2])
            checks.append({'name': 'original_E_bootstrap_accepts_same_P_closure', 'passed': True})
            altered = copy_source / 'epic_bank_support.py'
            altered.write_bytes(altered.read_bytes() + b'\n')
            try:
                namespace['bootstrap'](build['scientific_source_manifest_sha256'])
            except ValueError as error:
                assert str(error) == 'source identity'
                checks.append({'name': 'original_E_bootstrap_rejects_modified_helper', 'passed': True})
            else:
                raise AssertionError('tampered helper accepted')
    finally:
        for name, value in prior.items():
            if value is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = value
    output = {'schema': 'hepta.ndu.e64-launcher-source-qualification.v1', 'passed': True,
        'qualifier_sha256': sha(Path(__file__).read_bytes()),
        'builder_sha256': build['builder_sha256'], 'launcher_sha256': sha(launcher),
        'source_manifest_sha256': build['scientific_source_manifest_sha256'],
        'worker_sha256': build['scientific_worker_sha256'],
        'binding_sha256': sha(binding_raw),
        'request_sha256': sha((candidate / 'E64_PROCESS.private.json').read_bytes()),
        'source_assignment_changes_only': ['SELF', 'STAGES'],
        'case_count': len(checks), 'cases': checks,
        'actual_OS_or_cgroup_admission_tested': False,
        'native_model_imports': 0, 'actual_encoder_forwards': 0,
        'media_or_targets_read': False, 'host_requests': 0,
        'actual_execve_calls': 0, 'scientific_execution': False,
        'scope': 'Synthetic OS admission paths and original E source bootstrap only; not native model or resource execution.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(encode(output))
    print(json.dumps({'passed': True, 'cases': len(checks),
                      'qualification_sha256': sha(encode(output))}, sort_keys=True))


if __name__ == '__main__':
    main()
