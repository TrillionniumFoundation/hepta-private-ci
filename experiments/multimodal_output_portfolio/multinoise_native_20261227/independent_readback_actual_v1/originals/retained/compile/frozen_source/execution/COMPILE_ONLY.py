"""Published create-only Rust build. Never executes either produced binary."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback
import zipfile

ROOT = Path('/home/qian-qi/work/ndu-multinoise-native-reference-29c21622-20261226-v1')
RUSTC = Path('/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustc')
SYSROOT = RUSTC.parent.parent
PYTHON_PIN = {'bytes': 7477160, 'sha256': '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'}
RUSTC_PIN = {'bytes': 646032, 'sha256': 'ba4b837efb6612dfa8d941c5a72b8a50d1d03a0f36216743b173949aa8d9eb75'}

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

def parse(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                raise ValueError('Duplicate JSON key')
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))

def path_ok(path):
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Absolute nonsymlink owned/input path')

def token(s):
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns

def record(path, cap=64 << 20):
    path_ok(path)
    digest = hashlib.sha256()
    count = 0
    with path.open('rb') as f:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= cap:
            raise ValueError('Bounded single-link file')
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            count += len(chunk)
            digest.update(chunk)
        after = os.fstat(f.fileno())
    if token(before) != token(after) or count != before.st_size:
        raise ValueError('File changed during full read')
    return {'bytes': count, 'sha256': digest.hexdigest()}

def read(path, cap=1 << 20):
    identity = record(path, cap)
    raw = path.read_bytes()
    if len(raw) != identity['bytes'] or hashlib.sha256(raw).hexdigest() != identity['sha256']:
        raise ValueError('Second source read differs')
    return raw

def write(path, raw):
    path_ok(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        view = memoryview(raw)
        while view:
            n = f.write(view)
            if not n:
                raise OSError('Nonprogressing original write')
            view = view[n:]
        f.flush()
        os.fsync(f.fileno())
    expected = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if record(path, len(raw)) != expected:
        raise OSError('Complete original readback mismatch')
    return expected

def save(path, value):
    return write(path, canonical(value))

def safe_relative(name):
    if type(name) is not str or name.startswith('/') or any(x in ('', '.', '..') for x in name.split('/')):
        raise ValueError('Canonical member name')
    return name

def manifest(folder, name, sha):
    raw = read(folder / name)
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError('Manifest identity')
    value = parse(raw)
    rows = value['files']
    if not 1 <= len(rows) <= 64 or len({r['name'] for r in rows}) != len(rows):
        raise ValueError('Bounded unique manifest')
    for row in rows:
        if set(row) != {'name', 'bytes', 'sha256'} or record(folder / safe_relative(row['name']), 1 << 20) != {k: row[k] for k in ('bytes', 'sha256')}:
            raise ValueError('Full source original differs')
    return rows + [{'name': name, 'bytes': len(raw), 'sha256': sha}]

def selected_environment():
    python = record(Path('/usr/bin/python3.14'), 16 << 20)
    rustc = record(RUSTC, 16 << 20)
    if python != PYTHON_PIN or rustc != RUSTC_PIN:
        raise ValueError('Previously observed actual tool identities differ')
    linker_name = shutil.which('cc', path='/usr/bin:/bin')
    if linker_name is None:
        raise ValueError('Existing system C linker required; no installation')
    linker = Path(linker_name).resolve(strict=True)
    library_root = SYSROOT / 'lib/rustlib/x86_64-unknown-linux-gnu/lib'
    path_ok(library_root)
    libraries = sorted(p for p in library_root.iterdir() if p.is_file())
    drivers = sorted((SYSROOT / 'lib').glob('librustc_driver-*.so'))
    if not 1 <= len(libraries) <= 512 or len(drivers) != 1:
        raise ValueError('Bounded actual host standard-library/compiler closure')
    records = {str(p): record(p, 512 << 20) for p in libraries + drivers}
    if sum(r['bytes'] for r in records.values()) > 2 << 30:
        raise ValueError('Toolchain input byte cap')
    return {'python': python, 'rustc': rustc, 'linker_path': str(linker),
        'linker': record(linker, 32 << 20), 'rust_libraries': records,
        'scope': 'Selected compiler, system linker and host Rust libraries; not all transitively loaded OS libraries.'}

def limits(cpu, fsize=64 << 20):
    resource.setrlimit(resource.RLIMIT_CPU, cpu)
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (fsize, fsize))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))

def run_compiler(out, tag, command, env, wait, cpu):
    save(out / (tag + '.REQUEST.json'), {'command': command, 'cwd': str(out), 'wait_seconds': wait,
        'CPU_soft_hard': cpu, 'AS': 1 << 30, 'candidate_binary_execution': False,
        'normal_job_id': env['HEPTA_RUNTIME_JOB_ID']})
    child = None
    timeout = False
    code = None
    failure = None
    began = time.monotonic()
    try:
        with (out / (tag + '.stdout.original')).open('xb') as stdout, (out / (tag + '.stderr.original')).open('xb') as stderr:
            try:
                child = subprocess.Popen(command, cwd=out, env=env, stdin=subprocess.DEVNULL,
                    stdout=stdout, stderr=stderr, start_new_session=True, preexec_fn=lambda: limits(cpu))
                save(out / (tag + '.START.json'), {'pid': child.pid, 'actual_command': command})
                try:
                    code = child.wait(timeout=wait)
                except subprocess.TimeoutExpired:
                    timeout = True
                    os.killpg(child.pid, signal.SIGKILL)
                    code = child.wait()
            except BaseException as e:
                failure = {'type': type(e).__name__, 'message': str(e)}
            finally:
                if child is not None and child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                    code = child.wait()
                stdout.flush()
                stderr.flush()
                os.fsync(stdout.fileno())
                os.fsync(stderr.fileno())
    finally:
        # Full child streams/return survive even when a preceding START save failed.
        returned = {'exit_code': code, 'timed_out': timeout, 'error': failure,
            'wall_seconds': time.monotonic() - began,
            'stdout': record(out / (tag + '.stdout.original')) if (out / (tag + '.stdout.original')).exists() else None,
            'stderr': record(out / (tag + '.stderr.original')) if (out / (tag + '.stderr.original')).exists() else None}
        save(out / (tag + '.PROCESS.json'), returned)
    if failure or timeout or code != 0:
        raise RuntimeError('Actual compiler invocation failed: ' + tag)
    return returned

def archive(out):
    rows = []
    for p in sorted(out.rglob('*')):
        if p.is_symlink():
            raise ValueError('Archive cannot omit symbolic paths')
        if p.is_dir():
            continue
        rows.append({'name': str(p.relative_to(out)), **record(p)})
        if len(rows) > 128 or sum(r['bytes'] for r in rows) > 256 << 20:
            raise ValueError('Compilation preservation cap')
    save(out / 'FILE_MANIFEST.json', {'schema': 'ndu.multinoise.compile-files.v1', 'files': rows})
    rows.append({'name': 'FILE_MANIFEST.json', **record(out / 'FILE_MANIFEST.json')})
    zpath = Path(str(out) + '.original.zip')
    with zipfile.ZipFile(zpath, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True) as z:
        for row in rows:
            z.write(out / row['name'], row['name'])
    with zpath.open('rb') as f:
        os.fsync(f.fileno())
    before = record(zpath, 384 << 20)
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        if names != [r['name'] for r in rows] or len(set(names)) != len(names):
            raise ValueError('Exact archive membership')
        for row in rows:
            sha = hashlib.sha256()
            n = 0
            with z.open(row['name']) as f:
                while True:
                    chunk = f.read(1 << 20)
                    if not chunk:
                        break
                    n += len(chunk)
                    sha.update(chunk)
            if {'bytes': n, 'sha256': sha.hexdigest()} != {k: row[k] for k in ('bytes', 'sha256')}:
                raise ValueError('Whole member SHA/CRC/EOF')
    if record(zpath, 384 << 20) != before:
        raise ValueError('Archive changed')
    return {'archive': str(zpath), **before, 'members': len(rows), 'whole_SHA_CRC_EOF': True}

def main():
    a = argparse.ArgumentParser()
    for name in ('source-sha', 'executor-sha', 'publication-sha', 'authorization-sha', 'commit'):
        a.add_argument('--' + name, required=True)
    args = a.parse_args()
    start = time.monotonic()
    if Path(__file__) != ROOT / 'execution/COMPILE_ONLY.py' or Path.cwd() != ROOT:
        raise ValueError('Fixed owned preparation root')
    if sys.executable != '/usr/bin/python3.14' or platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise ValueError('Previously observed platform only')
    for key, value in vars(args).items():
        if re.fullmatch('[0-9a-f]{%d}' % (40 if key == 'commit' else 64), value) is None:
            raise ValueError('Actual immutable identities')
    job = os.environ.get('HEPTA_RUNTIME_JOB_ID', '')
    if re.fullmatch('[0-9a-f]+-[0-9a-f]+-[0-9a-f]+', job) is None:
        raise ValueError('Actual normal parent identity required')
    os.umask(0o077)
    limits((30, 200), 384 << 20)  # Child hard 90/10 stays below inherited hard 200.
    out = ROOT / 'first_compile_v1'
    path_ok(out)
    out.mkdir(exist_ok=False)
    failure = None
    errors = []
    passed = False
    children = []
    try:
        source = manifest(ROOT / 'source', 'SOURCE_MANIFEST.json', args.source_sha)
        executor = manifest(ROOT / 'execution', 'EXECUTOR_MANIFEST.json', args.executor_sha)
        published = [{**r, 'name': prefix + '/' + r['name']} for prefix, rows in (('source', source), ('execution', executor)) for r in rows]
        pub_raw = read(ROOT / 'ROOT_ACTUAL_PUBLICATION.json')
        auth_raw = read(ROOT / 'ROOT_COMPILE_AUTHORIZATION.json')
        write(out / 'PUBLICATION.original.json', pub_raw)
        write(out / 'AUTHORIZATION.original.json', auth_raw)
        if hashlib.sha256(pub_raw).hexdigest() != args.publication_sha or hashlib.sha256(auth_raw).hexdigest() != args.authorization_sha:
            raise ValueError('Actual controls hash')
        pub = parse(pub_raw)
        if (pub.get('schema') != 'ndu.multinoise.native-compile-publication.v1' or pub.get('commit') != args.commit
            or re.fullmatch('[0-9a-f]{40}', pub.get('tree', '')) is None or pub.get('publication_verified') is not True
            or pub.get('authorize_once') != 'first_compile_v1' or pub.get('files') != published):
            raise ValueError('Exact published compile-only source gate')
        if parse(auth_raw) != {'schema': 'ndu.multinoise.native-compile-authorization.v1',
            'source_manifest_sha256': args.source_sha, 'executor_manifest_sha256': args.executor_sha,
            'compile_only_authorized': True, 'candidate_execution_authorized': False,
            'model_native_test_calls': 0, 'automatic_retry': False}:
            raise ValueError('Only compilation authorized')
        save(out / 'SOURCE_BEFORE.json', {'files': published})
        for row in published:
            write(out / 'frozen_source' / row['name'], read(ROOT / row['name']))
        before = selected_environment()
        save(out / 'SELECTED_BUILD_INPUTS_BEFORE.json', before)
        free = shutil.disk_usage(out).free
        if free < 1 << 30:
            raise ValueError('1 GiB compilation/output reserve')
        save(out / 'ADMISSION.json', {'job_id': job, 'free_bytes': free, 'source_manifest_sha256': args.source_sha,
            'executor_manifest_sha256': args.executor_sha, 'commit': args.commit, 'per_child_CPU': [[5, 10], [75, 90], [75, 90]],
            'outer_CPU_soft_hard': [30, 200], 'AS': 1 << 30, 'normal_wall_seconds': 240,
            'sequential_only': True, 'scope': 'Builds worker and test executable; runs neither.'})
        (out / 'tmp').mkdir()
        (out / 'artifacts').mkdir()
        profile = read(ROOT / 'source/PROFILE.json')
        env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8', 'TZ': 'UTC',
            'TMPDIR': str(out / 'tmp'), 'HEPTA_RUNTIME_JOB_ID': job,
            'NDU_MULTINOISE_SOURCE_SHA256': args.source_sha,
            'NDU_MULTINOISE_PROFILE_SHA256': hashlib.sha256(profile).hexdigest()}
        if time.monotonic() - start >= 190:
            raise RuntimeError('Before-version total work boundary')
        children.append(run_compiler(out, 'VERSION', [str(RUSTC), '-vV'], env, 10, (5, 10)))
        main_rs = out / 'frozen_source/source/rust/main.rs'
        flags = [str(RUSTC), '--edition=2021', '--sysroot', str(SYSROOT), '-C', 'opt-level=2',
            '-C', 'codegen-units=1', '-C', 'debuginfo=0', '-C', 'overflow-checks=yes',
            '-C', 'target-cpu=x86-64', '-C', 'target-feature=-fma', '-C', 'panic=unwind',
            '-C', 'linker=' + before['linker_path']]
        for tag, extra, name in [('WORKER_BUILD', [], 'multinoise_reference'), ('TEST_BUILD', ['--test'], 'multinoise_tests')]:
            if time.monotonic() - start >= 200:
                raise RuntimeError('Before-next-build wall boundary')
            command = flags + extra + [str(main_rs), '-o', str(out / 'artifacts' / name)]
            children.append(run_compiler(out, tag, command, env, min(90, 200 - (time.monotonic() - start)), (75, 90)))
        artifacts = {p.name: record(p, 64 << 20) for p in sorted((out / 'artifacts').iterdir())}
        if set(artifacts) != {'multinoise_reference', 'multinoise_tests'}:
            raise ValueError('Exactly two unexecuted artifacts')
        save(out / 'ARTIFACTS.json', {'files': artifacts, 'candidate_executions': 0, 'test_executions': 0})
        after = selected_environment()
        save(out / 'SELECTED_BUILD_INPUTS_AFTER.json', after)
        if after != before or manifest(ROOT / 'source', 'SOURCE_MANIFEST.json', args.source_sha) != source or manifest(ROOT / 'execution', 'EXECUTOR_MANIFEST.json', args.executor_sha) != executor:
            raise ValueError('Compile inputs changed')
        save(out / 'SOURCE_AFTER.json', {'files': published, 'unchanged': True})
        passed = True
    except BaseException as e:
        failure = {'type': type(e).__name__, 'message': str(e), 'traceback': traceback.format_exc()}
    finally:
        def attempt(tag, f):
            try:
                return f()
            except BaseException as e:
                errors.append({'stage': tag, 'type': type(e).__name__, 'message': str(e)})
                return None
        if not (out / 'SOURCE_AFTER.json').exists():
            attempt('source_after_failure', lambda: save(out / 'SOURCE_AFTER.json', {
                'source': manifest(ROOT / 'source', 'SOURCE_MANIFEST.json', args.source_sha),
                'executor': manifest(ROOT / 'execution', 'EXECUTOR_MANIFEST.json', args.executor_sha),
                'source_manifest_sha256': args.source_sha, 'executor_manifest_sha256': args.executor_sha,
                'retained_after_failure': True}))
        attempt('error', lambda: save(out / 'ERROR.original.json', failure))
        result = {'schema': 'ndu.multinoise.native-compile-result.v1', 'passed': passed and failure is None,
            'error': failure, 'children': children, 'normal_job_id': job, 'wall_seconds': time.monotonic() - start,
            'candidate_numeric_executions': 0, 'test_executions': 0, 'model_native_target_calls': 0}
        attempt('result', lambda: save(out / 'RESULT.json', result))
        archived = attempt('archive', lambda: archive(out))
        receipt = {'passed': passed and failure is None and archived is not None and not errors,
            'result': result, 'archive': archived, 'finalization_errors': list(errors)}
        attempt('receipt', lambda: save(Path(str(out) + '.RECEIPT.json'), receipt))
        print(json.dumps({'passed': receipt['passed'] and not errors, 'error': failure, 'finalization_errors': errors,
            'archive': archived, 'candidate_numeric_executions': 0}, sort_keys=True, allow_nan=False))
    if not passed or failure is not None or errors:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
