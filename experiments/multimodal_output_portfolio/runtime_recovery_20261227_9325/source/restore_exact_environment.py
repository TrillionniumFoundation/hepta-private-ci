"""Rebuild one isolated CPU environment from the 39 original retained wheels.

No network, resolver, package upgrades, model import, media access or retry.
Relocatable environment metadata is compared separately from package code.
"""
from pathlib import Path
import hashlib
import base64
import csv
import io
import json
import os
import signal
import stat
import subprocess
import sys
import time
import traceback


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def write(path, raw):
    with Path(path).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return {'path': str(path), **pin(raw)}


def file_pin(path, maximum):
    path = Path(path)
    assert path.is_absolute() and all(not p.is_symlink() for p in (path, *path.parents))
    before = path.stat()
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= maximum
    h = hashlib.sha256()
    with path.open('rb') as f:
        while True:
            raw = f.read(1 << 20)
            if not raw:
                break
            h.update(raw)
    after = path.stat()
    fields = ('st_dev', 'st_ino', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    assert all(getattr(before, k) == getattr(after, k) for k in fields)
    return {'bytes': before.st_size, 'sha256': h.hexdigest()}


INSPECT = r'''
import hashlib,importlib.metadata,json,os,platform,sys
from pathlib import Path
req=json.load(sys.stdin)
assert platform.python_version()=='3.12.3' and sys.platform=='linux'
packages={}
for d in importlib.metadata.distributions():
 n=d.metadata['Name'].lower().replace('_','-').replace('.','-')
 assert n not in packages
 packages[n]=d.version
assert packages==req['packages']
tf=Path(importlib.metadata.distribution('transformers').locate_file('transformers'))
checked={}
for n,want in req['transformers_sources'].items():
 p=tf/n;assert p.is_file() and not p.is_symlink() and p.stat().st_nlink==1
 b=p.read_bytes();got={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
 assert got==want
 checked[n]=got
exe=Path(sys.executable);b=exe.read_bytes()
assert len(b)==req['python']['bytes'] and hashlib.sha256(b).hexdigest()==req['python']['sha256']
print(json.dumps({'schema':'ndu.cpu28.recovered-environment-observation.v1','python':{'executable':str(exe),'path':str(exe.resolve()),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},'packages':packages,'transformers_sources':checked,'model_or_tensor_imports':0,'network_calls':0},sort_keys=True,separators=(',',':')))
'''


def main():
    spec = json.load(sys.stdin)
    root = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-cpu28-runtime-93254713-v1')
    old = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-recovery-20261226-v4/environment_v4')
    assert not (old / 'venv').exists(), 'An independently restored old environment requires reconciliation'
    assert all(not p.is_symlink() for p in (root, *root.parents))
    expected_python = {k: spec['environment_requirement']['python'][k] for k in ('bytes', 'sha256')}
    assert file_pin('/usr/bin/python3.12', 16 << 20) == expected_python
    original_tree = old / 'VENV_FILE_MANIFEST.json'
    assert file_pin(original_tree, 8 << 20) == spec['original_venv_manifest']
    previous = json.loads(original_tree.read_bytes())
    wheels = spec['wheels']
    assert len(wheels) == 39 and set(wheels) == set(spec['environment_requirement']['packages'])
    for name, record in wheels.items():
        path = Path(record['path'])
        assert path.parent in {Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1/root_continuation_93254713_v1/cpu_wheels_recovery_v1'),Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1/root_continuation_93254713_v1/cpu_wheels_recovery_v2')} and path.suffix == '.whl'
        assert file_pin(path, 512 << 20) == {k: record[k] for k in ('bytes', 'sha256')}
    wheel_result = spec['wheel_recovery_result']
    assert file_pin(wheel_result['path'], 1 << 20) == {k:wheel_result[k] for k in ('bytes','sha256')}
    recovered_wheels = json.loads(Path(wheel_result['path']).read_bytes())
    assert recovered_wheels['passed'] is True and len(recovered_wheels['files']) == 39
    assert {x['name']:x['file'] for x in recovered_wheels['files']} == wheels
    root.mkdir(mode=0o700, exist_ok=False)
    write(root / 'RECOVERY_INPUT.original.json', canonical(spec))
    write(root / 'OLD_VENV_MANIFEST.original.json', original_tree.read_bytes())
    write(root / 'WHEEL_RECOVERY_RESULT.original.json', Path(wheel_result['path']).read_bytes())
    start = time.monotonic()
    env = {'PATH': '/usr/bin:/bin', 'PIP_CONFIG_FILE': '/dev/null', 'PIP_NO_INDEX': '1',
           'PIP_DISABLE_PIP_VERSION_CHECK': '1', 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTHONNOUSERSITE': '1', 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
           'MKL_NUM_THREADS': '1', 'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1'}
    commands = []
    def run(name, command, stdin=None):
        assert time.monotonic() - start < 600
        with (root / (name + '.stdout')).open('xb') as stdout, (root / (name + '.stderr')).open('xb') as stderr:
            child = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                                     stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                child.communicate(stdin, timeout=max(1, 600 - (time.monotonic() - start)))
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=10)
                stdout.flush(); stderr.flush(); os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
        record = {'name': name, 'argv': command, 'exit_code': child.returncode,
                  'stdout': file_pin(root / (name + '.stdout'), 4 << 20),
                  'stderr': file_pin(root / (name + '.stderr'), 4 << 20)}
        write(root / (name + '.PROCESS.json'), canonical(record))
        commands.append(record)
        assert child.returncode == 0, 'Offline isolated environment command must succeed'
        return (root / (name + '.stdout')).read_bytes()
    failure = None
    result = None
    try:
        venv = root / 'venv'
        run('01_create', ['/usr/bin/python3.12', '-I', '-S', '-B', '-m', 'venv', '--copies', '--without-pip', str(venv)])
        py = venv / 'bin/python'
        assert file_pin(py, 16 << 20) == expected_python
        requirements = ''.join(record['path'] + ' --hash=sha256:' + record['sha256'] + '\n'
                               for _, record in sorted(wheels.items())).encode()
        write(root / 'requirements.local.lock', requirements)
        bootstrap = "import sys;sys.path.insert(0,sys.argv[1]);from pip._internal.cli.main import main;raise SystemExit(main(sys.argv[2:]))"
        run('02_install', [str(py), '-I', '-B', '-c', bootstrap, wheels['pip']['path'], '--isolated',
                          '--require-virtualenv', '--disable-pip-version-check', '--no-cache-dir', '--retries', '0',
                          '--timeout', '20', 'install', '--no-index', '--no-deps', '--only-binary=:all:',
                          '--require-hashes', '--no-compile', '--report', str(root / 'INSTALLATION.original.json'),
                          '-r', str(root / 'requirements.local.lock')])
        run('03_check', [str(py), '-I', '-B', '-m', 'pip', '--isolated', '--require-virtualenv',
                        '--disable-pip-version-check', '--no-cache-dir', 'check'])
        raw = run('04_inspect', [str(py), '-I', '-B', '-c', INSPECT], canonical(spec['environment_requirement']))
        observation = json.loads(raw)
        write(root / 'OBSERVATION.json', raw)
        tree = {}
        for p in sorted(venv.rglob('*')):
            assert time.monotonic() - start < 600
            name = p.relative_to(venv).as_posix()
            if p.is_symlink():
                tree[name] = {'symlink': os.readlink(p)}
            elif p.is_file():
                tree[name] = file_pin(p, 1 << 30)
            assert len(tree) <= 100000
        tree_pin = write(root / 'VENV_FILE_MANIFEST.json', canonical({'members': tree, 'bytes': sum(x.get('bytes', 0) for x in tree.values())}))
        old_tree = previous['members']
        assert set(tree) == set(old_tree), 'Complete installed namespace must match the original environment'
        differences = {name: {'original': old_tree[name], 'recovery': tree[name]}
                       for name in tree if tree[name] != old_tree[name]}
        def relocatable(name):
            return name.startswith('bin/') or name == 'pyvenv.cfg' or name.endswith(('.dist-info/RECORD','.dist-info/direct_url.json'))
        assert all(relocatable(name) for name in differences), 'Package code/native bytes may not change'
        relocated_bytes = {}
        for name in differences:
            if name.startswith('bin/') or name == 'pyvenv.cfg' or name.endswith('.dist-info/direct_url.json'):
                data = (venv / name).read_bytes().replace(str(venv).encode(), str(old / 'venv').encode())
                for directory in {str(Path(v['path']).parent) for v in wheels.values()}:
                    data = data.replace(directory.encode(), str(old / 'wheelhouse').encode())
                assert pin(data) == old_tree[name], 'Only the explicit venv pathname may change generated launchers'
                relocated_bytes[name] = data
        for name in differences:
            if name.endswith('.dist-info/RECORD'):
                rows = list(csv.reader(io.StringIO((venv / name).read_text())))
                for row in rows:
                    target = ('bin/' + row[0].split('/')[-1] if row[0].startswith('../../../bin/')
                              else 'lib/python3.12/site-packages/' + row[0])
                    if target in relocated_bytes:
                        data = relocated_bytes[target]
                        row[1] = 'sha256=' + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b'=').decode()
                        row[2] = str(len(data))
                output = io.StringIO(newline='')
                csv.writer(output, lineterminator='\r\n').writerows(rows)
                assert pin(output.getvalue().encode()) == old_tree[name], 'RECORD differences must exactly follow relocated script hashes'
        for name, record in wheels.items():
            assert file_pin(record['path'], 512 << 20) == {k: record[k] for k in ('bytes', 'sha256')}
        result = {'schema': 'ndu.cpu28.isolated-environment-recovery.v1', 'passed': True,
                  'python': observation['python'], 'observation': observation,
                  'complete_environment_manifest': tree_pin,
                  'original_environment_manifest': spec['original_venv_manifest'],
                  'complete_namespace_identical': True, 'identical_file_records': len(tree) - len(differences),
                  'relocatable_metadata_differences': differences,
                  'all_package_code_and_native_bytes_identical': True,
                  'metadata_relocation_scope': ['venv interpreter/script path','local exact-wheel file URL'],
                  'all_metadata_differences_exactly_explained_by_explicit_path_relocation': True,
                  'exact_original_wheels_recovered': 39, 'new_network_or_resolver_calls_in_installation': 0,
                  'preceding_asset_recovery': wheel_result,
                  'preceding_asset_recovery_HEAD_attempts': recovered_wheels['HEAD_attempts'],
                  'preceding_asset_recovery_GET_attempts': recovered_wheels['GET_attempts'],
                  'preceding_asset_recovery_bytes': recovered_wheels['received_bytes'],
                  'new_model_or_tensor_imports': 0, 'original_missing_environment_modified': False,
                  'normal_job': os.environ.get('HEPTA_RUNTIME_JOB_ID'),
                  'elapsed_seconds': time.monotonic() - start}
        write(root / 'RESULT.json', canonical(result))
    except BaseException as exc:
        failure = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        process = {'passed': result is not None and failure is None, 'failure': failure,
                   'commands': commands, 'elapsed_seconds': time.monotonic() - start,
                   'automatic_retry': False, 'normal_job': os.environ.get('HEPTA_RUNTIME_JOB_ID')}
        write(root / 'PROCESS.json', canonical(process))
        print(json.dumps({'passed': process['passed'], 'failure': failure,
                          'result': None if result is None else pin(canonical(result)),
                          'process': pin(canonical(process)), 'completed_commands': len(commands),
                          'scientific_calls': 0}, sort_keys=True, separators=(',', ':')))
    return 0 if failure is None else 1


if __name__ == '__main__':
    raise SystemExit(main())

