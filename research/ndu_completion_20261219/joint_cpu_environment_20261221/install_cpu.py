"""Create one new, task-specific CPU environment from fixed official wheels."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import sysconfig
import time
import traceback
import urllib.parse
import urllib.request

ROOT = Path('/home/qian-qi/.cache/hepta-ndu-joint-282018167c22')
HOSTS = {'download-r2.pytorch.org', 'download.pytorch.org', 'files.pythonhosted.org'}
VERIFY = r'''import importlib.metadata as md, json, pathlib, sys, torch, numpy
p=pathlib.Path(sys.argv[1]).resolve(); lock=json.loads(pathlib.Path(sys.argv[2]).read_bytes())
assert sys.version_info[:3]==(3,14,4) and pathlib.Path(sys.prefix).resolve()==p and sys.prefix!=sys.base_prefix
assert torch.__version__=='2.14.0+cpu' and numpy.__version__=='2.3.5'
assert torch.version.cuda is None and torch.version.hip is None and not torch.cuda.is_available()
modules={name:str(pathlib.Path(module.__file__).resolve()) for name,module in [('torch',torch),('numpy',numpy)]}
assert all(pathlib.Path(v).is_relative_to(p) for v in modules.values())
versions={row['name']:md.version(row['name']) for row in lock['wheels']}
assert versions=={row['name']:row['version'] for row in lock['wheels']}
print(json.dumps(dict(python=sys.version,executable=sys.executable,prefix=sys.prefix,base_prefix=sys.base_prefix,
 versions=versions,module_paths=modules,torch_cuda_build=torch.version.cuda,torch_hip_build=torch.version.hip,
 cuda_available=False,training_executed=False,tensor_operations_executed=False),sort_keys=True))
'''


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2); stream.write('\n')


class OfficialRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_url(url):
    parsed = urllib.parse.urlsplit(url)
    require(parsed.scheme == 'https' and parsed.hostname in HOSTS
            and parsed.username is None and parsed.password is None, 'Nonofficial wheel URL')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-sha256', required=True)
    parser.add_argument('--lock-sha256', required=True)
    args = parser.parse_args()
    source, lockpath = Path(__file__).resolve(), Path(__file__).resolve().with_name('WHEELS.json')
    require(digest(source) == args.source_sha256 and digest(lockpath) == args.lock_sha256, 'Unreviewed installer/lock')
    require(sys.version_info[:3] == (3, 14, 4) and platform.python_implementation() == 'CPython'
            and platform.system() == 'Linux' and platform.machine() == 'x86_64'
            and not sysconfig.get_config_var('Py_GIL_DISABLED')
            and Path(sys.executable).resolve() == Path('/usr/bin/python3.14'), 'Unexpected system interpreter')
    require(not ROOT.exists() and not ROOT.is_symlink(), 'Task directory already exists; no reuse or retry')
    ROOT.mkdir(mode=0o700)
    evidence, wheelhouse, temporary, venv = [ROOT / name for name in ('evidence', 'wheels', 'tmp', 'venv')]
    for path in (evidence, wheelhouse, temporary):
        path.mkdir()
    lock = json.loads(lockpath.read_bytes())
    (evidence / 'install_cpu.py').write_bytes(source.read_bytes())
    (evidence / 'WHEELS.json').write_bytes(lockpath.read_bytes())
    started, deadline = time.monotonic(), time.monotonic() + 600
    record = dict(schema='hepta.joint-cpu-environment-install.v1', started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  source_sha256=args.source_sha256, lock_sha256=args.lock_sha256, automatic_retry=False,
                  root=str(ROOT), downloads=[], commands=[], training_executed=False, system_packages_modified=False)
    dump(evidence / 'START.json', record)
    child_env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'PIP_CONFIG_FILE': '/dev/null',
                 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1', 'TMPDIR': str(temporary)}

    def run(label, command):
        entry = dict(label=label, command=[str(x) for x in command], timed_out=False)
        before = time.monotonic()
        with (evidence / (label + '.stdout.log')).open('xb') as out, (evidence / (label + '.stderr.log')).open('xb') as err:
            remaining = deadline - time.monotonic()
            require(remaining > 0, 'Installation deadline exhausted')
            process = subprocess.Popen(command, cwd=ROOT, env=child_env, stdout=out, stderr=err, start_new_session=True)
            dump(evidence / (label + '.start.json'), dict(entry, child_pid=process.pid))
            try:
                entry['exit_code'] = process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                entry['timed_out'] = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    entry['exit_code'] = process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    entry.update(exit_code=None, cleanup_incomplete=True)
        entry['elapsed_seconds'] = time.monotonic() - before
        record['commands'].append(entry); dump(evidence / (label + '.result.json'), entry)
        require(not entry['timed_out'] and entry['exit_code'] == 0, 'Failed step: ' + label)

    code = 1
    try:
        require(lock['schema'] == 'hepta.joint-cpu-wheel-lock.v1' and len(lock['wheels']) == 12, 'Wheel lock shape')
        opener = urllib.request.build_opener(OfficialRedirect())
        for row in lock['wheels']:
            check_url(row['url']); require(Path(row['filename']).name == row['filename'] and row['filename'].endswith('.whl'), 'Wheel filename')
            partial = wheelhouse / (row['filename'] + '.partial'); h = hashlib.sha256(); size = 0
            with opener.open(row['url'], timeout=min(30, max(1, deadline-time.monotonic()))) as response, partial.open('xb') as out:
                check_url(response.url)
                while chunk := response.read(1024 * 1024):
                    size += len(chunk); require(size <= row['bytes'] and time.monotonic() < deadline, 'Download size/deadline')
                    h.update(chunk); out.write(chunk)
                resolved = response.url
            require(size == row['bytes'] and h.hexdigest() == row['sha256'], 'Wheel bytes/hash differ')
            partial.rename(wheelhouse / row['filename'])
            item = dict(name=row['name'], url=row['url'], resolved_url=resolved, bytes=size, sha256=h.hexdigest())
            record['downloads'].append(item); dump(evidence / (row['name'] + '.download.json'), item)
        requirements = ''.join(f"{row['name']}=={row['version']} --hash=sha256:{row['sha256']}\n" for row in lock['wheels'])
        (evidence / 'requirements.txt').write_text(requirements)
        run('venv', [sys.executable, '-I', '-B', '-m', 'venv', '--copies', '--without-scm-ignore-files', str(venv)])
        python = str(venv / 'bin/python')
        pip = [python, '-I', '-B', '-m', 'pip', '--isolated', '--disable-pip-version-check', '--no-input', '--no-cache-dir']
        run('pip_install', pip + ['install', '--no-index', '--find-links', str(wheelhouse), '--only-binary=:all:',
            '--require-hashes', '--no-compile', '--retries', '0', '--timeout', '30', '--report', str(evidence / 'pip_report.json'),
            '-r', str(evidence / 'requirements.txt')])
        run('pip_check', pip + ['check']); run('pip_list', pip + ['list', '--format=json'])
        run('verify', [python, '-I', '-B', '-c', VERIFY, str(venv), str(lockpath)])
        record['verified'] = json.loads((evidence / 'verify.stdout.log').read_bytes()); code = 0
    except BaseException:
        record['failure'] = traceback.format_exc()
    try:
        record['identity_after'] = dict(source_sha256=digest(source), lock_sha256=digest(lockpath))
    except BaseException:
        record['identity_after'] = dict(read_failure=traceback.format_exc())
    if record['identity_after'] != dict(source_sha256=args.source_sha256, lock_sha256=args.lock_sha256):
        code = 1
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic()-started,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(evidence / 'RESULT.json', record)
    dump(evidence / 'MANIFEST.json', {p.name: dict(bytes=p.stat().st_size, sha256=digest(p)) for p in sorted(evidence.iterdir()) if p.is_file()})
    print(json.dumps(dict(passed=code == 0, exit_code=code, result=str(evidence / 'RESULT.json'))), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
