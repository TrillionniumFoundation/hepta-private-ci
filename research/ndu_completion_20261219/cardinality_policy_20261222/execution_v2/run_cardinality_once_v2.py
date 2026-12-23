"""Single owned CPU qualification with published-byte inputs and actual child wait."""
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


ROOT = Path('/home/qian-qi/.cache/hepta-ndu-cardinality-282018167c22-v2')
PUBLICATION = 'a22f772fd89e29d03d4e64f2ea8d9c12fe3dc23f'
PYTHON = Path('/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/bin/python')


def identity(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('ordinary fixed file required: '+str(path))
    digest, size = hashlib.sha256(), 0
    with path.open('rb') as stream:
        while chunk := stream.read(1048576):
            digest.update(chunk)
            size += len(chunk)
    return dict(bytes=size, sha256=digest.hexdigest())


def save(path, value):
    with path.open('x') as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n')


def environment():
    result = dict(python_version=sys.version, executable=dict(path=str(PYTHON.resolve()), **identity(PYTHON.resolve())),
                  packages={}, candidate_imports=0)
    for name in ('torch', 'numpy'):
        path = Path(importlib.util.find_spec(name).origin)
        result['packages'][name] = dict(version=importlib.metadata.version(name),
                                        init=dict(path=str(path), **identity(path)))
    torch_root = Path(importlib.util.find_spec('torch').origin).parent
    numpy_root = Path(importlib.util.find_spec('numpy').origin).parent
    native = [torch_root / 'lib' / name for name in
              ('libtorch_cpu.so', 'libtorch.so', 'libc10.so', 'libtorch_global_deps.so')]
    extension = sorted(torch_root.glob('_C*.so'))
    numpy_core = sorted((numpy_root / '_core').glob('_multiarray_umath*.so'))
    if len(extension) != 1 or len(numpy_core) != 1:
        raise ValueError('exact Torch and NumPy native entry objects required')
    native += extension + numpy_core
    result['native_objects'] = {str(path): identity(path) for path in native}
    return result


def main():
    package = json.loads(sys.stdin.read(1048577))
    if package['publication'] != PUBLICATION or Path(sys.executable).resolve() != PYTHON.resolve():
        raise ValueError('wrong publication or interpreter')
    ROOT.mkdir(parents=True, exist_ok=False)
    source = ROOT / 'source'
    source.mkdir()
    save(ROOT / 'PACKAGE.json', package)
    freeze = json.loads(package['files']['SOURCE_FREEZE.json'])
    if set(package['files']) != set(freeze['sources']) | {'SOURCE_FREEZE.json'}:
        raise ValueError('nonclosed payload')
    for name, content in package['files'].items():
        if Path(name).name != name:
            raise ValueError('nonlocal source name')
        with (source / name).open('x') as stream:
            stream.write(content)
    before = {p.name: identity(p) for p in source.iterdir()}
    if any(before[name] != value for name, value in freeze['sources'].items()):
        raise ValueError('published source bytes differ')
    env_before = environment()
    if env_before != package['environment']:
        raise ValueError('fixed interpreter or package entry identity differs')
    command = [str(PYTHON), '-I', '-B', str(source / 'check_cardinality.py'),
               '--output', str(ROOT / 'science'), '--publication', PUBLICATION]
    overrides = dict(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    child_env = dict(os.environ, **overrides)
    save(ROOT / 'ADMISSION.json', dict(publication=PUBLICATION, command=command, source=before,
         environment=env_before, process_local_environment_overrides=overrides,
         child_timeout_seconds=150, termination_grace_seconds=5, attempts=1, execution_revision='runtime-repair-v2',
         retained_prior_job='1a2a07610d4-d253-e064',
         science_sources_unchanged_from='a22f772fd89e29d03d4e64f2ea8d9c12fe3dc23f',
         environment_scope='Interpreter, package entries and versions, four required Torch libraries, Torch native entry and NumPy native entry; not all OS/native transitive dependencies'))
    start, timed_out = time.perf_counter_ns(), False
    with (ROOT / 'STDOUT.log').open('xb') as stdout, (ROOT / 'STDERR.log').open('xb') as stderr:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                   cwd=ROOT, env=child_env, start_new_session=True)
        try:
            code = process.wait(timeout=150)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait(timeout=5)
    elapsed = time.perf_counter_ns()-start
    observed_children, final_echild = [], False
    while True:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            final_echild = True
            break
        observed_children.append({'pid': pid, 'status': status})
        if pid == 0:
            break
    after = {p.name: identity(p) for p in source.iterdir()}
    env_after = environment()
    result_file = ROOT / 'science/RESULT.json'
    science = json.loads(result_file.read_text()) if result_file.is_file() else None
    passed = (code == 0 and not timed_out and before == after and env_before == env_after
              and final_echild and not observed_children
              and science is not None and science['passed'])
    result = dict(passed=passed, actual_child_returncode=code, timed_out=timed_out, child_elapsed_ns=elapsed,
                  source_unchanged=before == after, environment_entry_identities_unchanged=env_before == env_after,
                  final_echild=final_echild, observed_children=observed_children,
                  execution_revision='runtime-repair-v2',
                  publication=PUBLICATION, actual_outer_exit_requires_H_terminal=True, science=science,
                  stdout=identity(ROOT / 'STDOUT.log'), stderr=identity(ROOT / 'STDERR.log'))
    save(ROOT / 'EXECUTION.json', result)
    save(ROOT / 'ARTIFACTS.json', {str(p.relative_to(ROOT)): identity(p)
                                  for p in sorted(ROOT.rglob('*')) if p.is_file()})
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
