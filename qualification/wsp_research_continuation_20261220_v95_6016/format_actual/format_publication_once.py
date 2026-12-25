"""Run the unchanged repository just fmt over the actual publication snapshot.

This is an isolated Git fixture with exact baseline support and old report bytes,
not a full repository checkout. It performs no model or scientific computation.
"""
from pathlib import Path
import hashlib
import io
import json
import os
import resource
import signal
import stat
import subprocess
import sys
import time
import zipfile

resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
resource.setrlimit(resource.RLIMIT_FSIZE, (16777216, 16777216))
resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
signal.alarm(50)
ROOT = Path('/home/qian-qi/.local/wsp601614-v95-publication-format-20261220')


def need(value, label):
    if not value:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def main():
    os.umask(0o077)
    need(len(sys.argv) == 3, 'bundle bytes and hash')
    need(ROOT.resolve(strict=True) == ROOT and ROOT.stat().st_uid == os.geteuid()
         and ROOT.stat().st_mode & 0o077 == 0, 'owned isolated directory')
    bundle = ROOT / 'FORMAT_INPUTS.zip'
    fd = os.open(bundle, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == int(sys.argv[1]) <= 8388608, 'bounded bundle')
        raw = stream.read(8388609)
        after = os.fstat(stream.fileno())
    need(len(raw) == before.st_size and sha(raw) == sys.argv[2]
         and all(getattr(before, k) == getattr(after, k) for k in
                 ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')), 'fixed bundle')
    archive = zipfile.ZipFile(io.BytesIO(raw))
    infos = archive.infolist()
    need(len(infos) < 250 and len({x.filename for x in infos}) == len(infos)
         and sum(x.file_size for x in infos) < 16777216, 'bounded member set')
    index = json.loads(archive.read('FORMAT_INPUT_MANIFEST.json'))
    need(set(archive.namelist()) == {'FORMAT_INPUT_MANIFEST.json'} | {x['member'] for x in index['files']}, 'exact indexed members')
    files = {}
    for item in index['files']:
        member = item['member']
        p = Path(item['path'])
        need(not p.is_absolute() and '..' not in p.parts, 'relative destination')
        data = archive.read(member)
        need((len(data), sha(data)) == (item['bytes'], item['sha256']), 'full member readback')
        files[member] = data
    checkout = ROOT / 'checkout'
    checkout.mkdir(mode=0o700)
    (checkout / 'codex-rs').mkdir(mode=0o700)
    receipts = ROOT / 'actual'
    receipts.mkdir(mode=0o700)
    start, cpu = time.monotonic(), time.process_time()
    commands = []

    def run(name, argv, cwd):
        began = time.monotonic()
        cp = subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=30, check=False,
                            env={**os.environ, 'GIT_CONFIG_NOSYSTEM': '1',
                                 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_TERMINAL_PROMPT': '0'})
        need(len(cp.stdout) < 1048576 and len(cp.stderr) < 1048576, 'bounded command output')
        save(receipts / (name + '.stdout'), cp.stdout)
        save(receipts / (name + '.stderr'), cp.stderr)
        commands.append({'name': name, 'argv': argv, 'cwd': str(cwd),
                         'exit_code': cp.returncode, 'wall_seconds': time.monotonic() - began,
                         'stdout_bytes': len(cp.stdout), 'stdout_sha256': sha(cp.stdout),
                         'stderr_bytes': len(cp.stderr), 'stderr_sha256': sha(cp.stderr)})
        need(cp.returncode == 0, 'command failed: ' + name)
        return cp.stdout

    result = {'schema': 'wsp-v95-actual-just-fmt-v1', 'full_repository_checkout': False,
              'fixture': 'exact baseline support and previous report; exact complete publication overlay',
              'input_bundle_sha256': sys.argv[2], 'input_manifest': index,
              'scientific_model_or_solver_calls': 0, 'commands': commands}
    try:
        for item in index['files']:
            if item['role'] == 'baseline':
                save(checkout / item['path'], files[item['member']])
        run('git_init', ['/usr/bin/git', 'init', '--quiet'], checkout)
        run('git_add_baseline', ['/usr/bin/git', 'add', '--all'], checkout)
        run('git_baseline_commit', ['/usr/bin/git', '-c', 'core.hooksPath=/dev/null',
                                   '-c', 'user.name=WSP qualification',
                                   '-c', 'user.email=wsp-qualification@localhost',
                                   '-c', 'commit.gpgsign=false', 'commit', '--quiet',
                                   '-m', 'Fixed formatting baseline'], checkout)
        for item in index['files']:
            if item['role'] == 'publication':
                target = checkout / item['path']
                if target.exists():
                    need(item['path'] == index['canonical_report_path'], 'only old report replacement')
                    target.write_bytes(files[item['member']])
                else:
                    save(target, files[item['member']])
        run('pending_diff', ['/usr/bin/git', 'status', '--porcelain=v1', '--untracked-files=all'], checkout)
        run('just_version', ['/home/qian-qi/.cargo/bin/just', '--version'], checkout / 'codex-rs')
        output = run('just_fmt', ['/home/qian-qi/.cargo/bin/just', 'fmt'], checkout / 'codex-rs')
        for item in index['files']:
            if item['role'] == 'publication' or item['path'] != index['canonical_report_path']:
                need((checkout / item['path']).read_bytes() == files[item['member']], 'source bytes changed')
        result.update({'completed': True, 'publication_bytes_unchanged': True,
                       'formatter_output': output.decode(),
                       'scope_note': 'qualification paths are outside the owning formatter groups; this is not a claim to format all research files'})
    except BaseException as exc:
        result.update({'completed': False, 'error_type': type(exc).__name__, 'error': str(exc)[:500]})
    result.update({'wall_seconds': time.monotonic() - start, 'controller_cpu_seconds': time.process_time() - cpu})
    data = encode(result)
    save(receipts / 'RESULT.json', data)
    signal.alarm(0)
    print(json.dumps({'completed': result['completed'], 'result_bytes': len(data), 'result_sha256': sha(data),
                      'commands': len(commands), 'formatter_output': result.get('formatter_output')}))
    if not result['completed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
