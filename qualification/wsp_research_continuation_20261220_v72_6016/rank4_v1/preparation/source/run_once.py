"""SOURCE_ONLY normal local supervisor; no invocation in source preparation."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import resource
import signal
import stat
import subprocess
import sys
import time
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def emit(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with Path(path).open('xb') as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if Path(path).read_bytes() != raw:
        raise OSError('parent original readback')


def set_limit(which, pair):
    old = resource.getrlimit(which)
    if old[1] != resource.RLIM_INFINITY and old[1] < pair[1]:
        raise ValueError('existing host hard limit below frozen contract')
    resource.setrlimit(which, tuple(pair))


def platform_matches(py):
    for pin in [py] + py['platform_files']:
        p = Path(pin['path'])
        st = p.stat()
        if p.resolve() != p or not stat.S_ISREG(st.st_mode):
            return False
        if (st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode), st.st_nlink) != (pin['uid'], pin['gid'], pin['mode'], pin['nlink']):
            return False
        if st.st_size != pin['bytes'] or sha(p.read_bytes()) != pin['sha256']:
            return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--protocol', required=True)
    args = ap.parse_args()
    start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
    qpath = Path(args.protocol).resolve()
    qraw = qpath.read_bytes()
    q = json.loads(qraw)
    os.umask(0o077)
    if q['key'] != 'wsp601614-pocket4-rank4-same-input-compatibility-20261221-v1' or q['schema'] != 'pocket4.rank4-compatibility.protocol.v1':
        raise ValueError('normal independent scientific key')
    root = qpath.parent
    root_out, claim = Path(q['execution_root']), Path(q['claim'])
    if not root_out.is_absolute() or not claim.is_absolute() or q['scientific_output'] != str(root_out / 'scientific'):
        raise ValueError('fixed independent normal output layout')
    if root_out.exists() or claim.exists():
        raise ValueError('claim or execution already exists; never replay')
    pins = []
    for role, pin in q['inputs'].items():
        pins.append((role, Path(pin['path']), pin))
    for name, pin in q['sources'].items():
        pins.append(('source:' + name, root / 'source' / name, pin))
    before = {}
    for role, p, pin in pins:
        st = p.lstat()
        if not stat.S_ISREG(st.st_mode) or p.is_symlink() or st.st_nlink != 1:
            raise ValueError('ordinary immutable task file:' + role)
        raw = p.read_bytes()
        if len(raw) != pin['bytes'] or sha(raw) != pin['sha256']:
            raise ValueError('source/input pin:' + role)
        before[role] = raw
    py = q['python']
    python = Path(py['path'])
    if not platform_matches(py):
        raise ValueError('platform Python/standard-library/mapped-library identity')
    for directory, minimum in [(claim.parent, 1048576), (root_out.parent, 67108864)]:
        v = os.statvfs(directory)
        if v.f_bavail * v.f_frsize < minimum:
            raise ValueError('unchanged normal free-space gate')
    emit(claim, {'key': q['key'], 'protocol_sha256': sha(qraw), 'child_intent': 1,
                 'automatic_retry': False, 'owner_pid': os.getpid()})
    root_out.mkdir(mode=0o700)
    set_limit(resource.RLIMIT_CPU, [5, 50])
    set_limit(resource.RLIMIT_AS, [1073741824, 1073741824])
    set_limit(resource.RLIMIT_FSIZE, [33554432, 33554432])
    set_limit(resource.RLIMIT_NOFILE, [64, 64])
    os.nice(15)
    def child_limits():
        set_limit(resource.RLIMIT_CPU, [45, 46])
        set_limit(resource.RLIMIT_AS, [1073741824, 1073741824])
        set_limit(resource.RLIMIT_FSIZE, [20971520, 20971520])
        set_limit(resource.RLIMIT_NOFILE, [32, 32])
    argv = [str(python), '-I', '-B', str(root / 'source/run_diagnostic.py'), '--protocol', str(qpath)]
    cleanup = None
    wait_status = None
    usage = None
    child_created = False
    proc = None
    error = None
    child_wall_start = time.monotonic_ns()
    try:
        with (root_out / 'STDOUT.log').open('xb') as sout, (root_out / 'STDERR.log').open('xb') as serr:
            proc = subprocess.Popen(argv, cwd=str(root), stdin=subprocess.DEVNULL,
                                    stdout=sout, stderr=serr, preexec_fn=child_limits,
                                    env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'})
            child_created = True
            set_limit(resource.RLIMIT_CPU, [5, 8])
            while True:
                pid, status, ru = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    wait_status, usage = status, ru
                    proc.returncode = os.waitstatus_to_exitcode(status)
                    break
                if time.monotonic_ns() - child_wall_start >= 60000000000:
                    # Ordinary exhausted-budget cleanup of this sole owned child,
                    # never a deliberate fault/crash/recovery experiment.
                    cleanup = 'normal_wall_budget_SIGKILL'
                    os.kill(proc.pid, signal.SIGKILL)
                    _, wait_status, usage = os.wait4(proc.pid, 0)
                    proc.returncode = os.waitstatus_to_exitcode(wait_status)
                    break
                time.sleep(0.01)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc)}
        if proc is not None and proc.returncode is None:
            cleanup = 'normal_supervision_error_owned_child_cleanup'
            try:
                os.kill(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            _, wait_status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(wait_status)
    child_wall_ns = time.monotonic_ns() - child_wall_start
    unchanged, value = False, None
    try:
        unchanged = all(p.read_bytes() == before[role] for role, p, _ in pins)
        unchanged = unchanged and qpath.read_bytes() == qraw and platform_matches(py)
        scientific = root_out / 'scientific/RESULT.json'
        value = json.loads(scientific.read_bytes()) if scientific.exists() else None
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'previous': error}
    allowed = ('COMPLETED', 'UNRESOLVED_RESOURCE_CAP')
    accepted_terminal = (child_created and proc is not None and proc.returncode == 0 and cleanup is None and error is None
                         and unchanged and value is not None and value['status'] in allowed
                         and value['input_source_pins_unchanged'] is True
                         and value['evidence_complete_index_written'] is True)
    process = {'schema': 'pocket4.rank4-compatibility.normal-process.v1', 'key': q['key'],
               'protocol_sha256': sha(qraw), 'child_created': child_created,
               'child_returncode': proc.returncode if proc else None,
               'cleanup_signal': cleanup, 'error': error,
               'new_scientific_launches': int(child_created), 'automatic_retry': False,
               'accepted_complete_terminal': accepted_terminal,
               'accepted_mathematical_decision': accepted_terminal and value['status'] == 'COMPLETED',
               'input_source_platform_unchanged': unchanged,
               'child_cpu_user_s': usage.ru_utime if usage else None,
               'child_cpu_system_s': usage.ru_stime if usage else None,
               'child_wall_ns': child_wall_ns,
               'parent_cpu_ns_before_collection': time.process_time_ns()-start_cpu}
    emit(root_out / 'PROCESS_RECEIPT.json', process)
    files = []
    raw_total = 0
    for p in sorted(root_out.rglob('*')):
        if p.is_file():
            v = p.read_bytes()
            raw_total += len(v)
            if raw_total > 25165824 or len(files) >= 16:
                raise ValueError('complete original raw evidence cap')
            files.append({'name': str(p.relative_to(root_out)), 'bytes': len(v), 'sha256': sha(v)})
    manifest = {'schema': 'pocket4.rank4-compatibility.collection.v1', 'files': files,
                'raw_bytes': raw_total, 'scope': 'complete prefix including unresolved/failed results'}
    emit(root_out / 'OUTPUT_MANIFEST.json', manifest)
    archive = root_out / 'OUTPUTS.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_STORED) as z:
        for record in files:
            z.write(root_out / record['name'], record['name'])
        z.write(root_out / 'OUTPUT_MANIFEST.json', 'OUTPUT_MANIFEST.json')
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError('archive CRC')
        for record in files:
            v = z.read(record['name'])
            if len(v) != record['bytes'] or sha(v) != record['sha256'] or v != (root_out / record['name']).read_bytes():
                raise ValueError('archive full original bytes')
    if archive.stat().st_size > 33554432:
        raise ValueError('archive hard cap')
    completion = {'key': q['key'], 'accepted_complete_terminal': accepted_terminal,
                  'accepted_mathematical_decision': process['accepted_mathematical_decision'],
                  'archive_bytes': archive.stat().st_size, 'archive_sha256': sha(archive.read_bytes()),
                  'parent_cpu_ns_before_completion': time.process_time_ns()-start_cpu,
                  'wall_ns_before_completion': time.monotonic_ns()-start_wall,
                  'collection_wall_is_observed_not_hard_bounded': True,
                  'automatic_retry': False}
    emit(root_out / 'COMPLETION.json', completion)
    print(json.dumps(completion, sort_keys=True))
    return 0 if accepted_terminal else 1


if __name__ == '__main__':
    sys.exit(main())
