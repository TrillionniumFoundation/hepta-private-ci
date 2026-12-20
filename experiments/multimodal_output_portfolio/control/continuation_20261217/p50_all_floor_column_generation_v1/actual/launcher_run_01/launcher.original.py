"""One bounded local science child; no scientific computation in this parent."""
import hashlib
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time

SCHEMA = 'hepta.fixed677d.p50-all-floor.local-carrier.v1'
PYTHON = '/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12'
FLAGS = ['-I', '-S', '-B', '-u']
CHILD_SECONDS, TERM_GRACE, KILL_GRACE, PARENT_SECONDS = 180, 2, 3, 200
CAPS = {'launcher.original.py': 32768, 'launch.original.json': 16384,
        'STDOUT.txt': 524288, 'STDERR.txt': 524288,
        'LAUNCHER_RECEIPT.json': 65536, 'LAUNCHER_MANIFEST.json': 16384}
CHILD = None


def need(ok, label):
    if not ok:
        raise ValueError(label)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def parsed(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            need(k not in d, 'duplicate JSON key')
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def safe_path(path):
    p = Path(path)
    need(p.is_absolute() and '..' not in p.parts, 'absolute normalized path')
    need(not any(q.is_symlink() for q in (p, *p.parents)), 'no symlink path')
    return p


def read_file(path, cap, wanted=None):
    p = safe_path(path)
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and 0 <= a.st_size <= cap, 'bounded regular file')
        with os.fdopen(fd, 'rb', closefd=False) as f:
            raw = f.read(cap + 1)
        b = os.fstat(fd)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        need(all(getattr(a, k) == getattr(b, k) for k in fields), 'unchanged input')
        need(len(raw) == a.st_size, 'complete bounded file')
        need(wanted is None or hashlib.sha256(raw).hexdigest() == wanted, 'SHA256')
        return raw
    finally:
        os.close(fd)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'computed_git_object': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def kill_group(sig):
    if CHILD is not None and CHILD.poll() is None:
        try:
            os.killpg(CHILD.pid, sig)
        except ProcessLookupError:
            pass


def fatal(sig, _frame):
    kill_group(signal.SIGKILL)
    os._exit(124 if sig == signal.SIGALRM else 125)


def parent_limits():
    # The inherited hard limits permit the child to set its separately frozen limits.
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 151))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    allowed = sorted(os.sched_getaffinity(0))
    need(bool(allowed), 'nonempty affinity')
    os.sched_setaffinity(0, {allowed[0]})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    signal.signal(signal.SIGXCPU, fatal)
    return {name: list(resource.getrlimit(getattr(resource, 'RLIMIT_' + name)))
            for name in ('AS', 'CPU', 'FSIZE', 'NOFILE', 'CORE')}


def cleanup(report):
    if CHILD is None or CHILD.poll() is not None:
        return True
    first = report.get('termination_started_monotonic')
    if first is None:
        first = time.monotonic()
        report['termination_started_monotonic'] = first
        kill_group(signal.SIGTERM)
    remaining = first+TERM_GRACE-time.monotonic()
    if remaining > 0:
        try:
            CHILD.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            pass
    if CHILD.poll() is None:
        kill_group(signal.SIGKILL)
        remaining = first+TERM_GRACE+KILL_GRACE-time.monotonic()
        if remaining > 0:
            try:
                CHILD.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                pass
    return CHILD.poll() is not None


def save(root, name, raw, written):
    need(name in CAPS and name not in written and len(raw) <= CAPS[name], 'parent output cap')
    need(sum(v['bytes'] for v in written.values()) + len(raw) <= 2 << 20, 'parent cumulative cap')
    with (root / name).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need(read_file(root / name, CAPS[name]) == raw, 'parent output readback')
    written[name] = identity(raw)


def observe(argv, cwd, root, report, written):
    global CHILD
    started = time.monotonic()
    report['child_started_monotonic'] = started
    CHILD = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, cwd=cwd, close_fds=True,
                             start_new_session=True, shell=False)
    report.update(child_pid=CHILD.pid, spawn_seconds=time.monotonic()-started)
    sel, streams, hashes = selectors.DefaultSelector(), {}, {}
    sizes = {'STDOUT.txt': 0, 'STDERR.txt': 0}
    eof = {'STDOUT.txt': False, 'STDERR.txt': False}
    stop_at, reaped_at = None, None
    try:
        for pipe, name in ((CHILD.stdout, 'STDOUT.txt'), (CHILD.stderr, 'STDERR.txt')):
            os.set_blocking(pipe.fileno(), False)
            sel.register(pipe, selectors.EVENT_READ, name)
            streams[name] = (root / name).open('xb')
            hashes[name] = hashlib.sha256()
        while True:
            now = time.monotonic()
            if CHILD.poll() is not None and reaped_at is None:
                reaped_at = now
                report['child_elapsed_to_observed_reap_seconds'] = now-started
            if now-started >= CHILD_SECONDS and stop_at is None:
                report['child_wall_timeout'] = True
                stop_at = now
                report['termination_started_monotonic'] = stop_at
                kill_group(signal.SIGTERM)
            if reaped_at is not None and not sel.get_map():
                break
            if stop_at is not None and now-stop_at >= TERM_GRACE:
                kill_group(signal.SIGKILL)
            if stop_at is not None and now-stop_at >= TERM_GRACE+KILL_GRACE:
                report['cleanup_deadline_reached'] = CHILD.poll() is None
                break
            if reaped_at is not None and now-reaped_at >= TERM_GRACE:
                report['pipe_EOF_deadline_reached'] = bool(sel.get_map())
                break
            for key, _ in sel.select(timeout=0.1):
                try:
                    chunk = os.read(key.fd, 65536)
                except BlockingIOError:
                    continue
                name = key.data
                if not chunk:
                    eof[name] = True
                    sel.unregister(key.fileobj)
                    key.fileobj.close()
                    continue
                room = CAPS[name]-sizes[name]
                kept = chunk[:room]
                streams[name].write(kept)
                hashes[name].update(kept)
                sizes[name] += len(kept)
                if len(chunk) > room:
                    report['log_overflow'] = name
                    if stop_at is None:
                        stop_at = time.monotonic()
                        report['termination_started_monotonic'] = stop_at
                        kill_group(signal.SIGTERM)
    finally:
        for key in list(sel.get_map().values()):
            sel.unregister(key.fileobj)
            key.fileobj.close()
        sel.close()
        for name, f in streams.items():
            f.flush()
            os.fsync(f.fileno())
            f.close()
            raw = read_file(root / name, CAPS[name])
            need(len(raw) == sizes[name] and hashlib.sha256(raw).hexdigest() == hashes[name].hexdigest(),
                 'full saved log readback')
            written[name] = identity(raw)
        report['log_EOF'] = eof
        report['logs_complete'] = all(eof.values()) and report['log_overflow'] is None
    report['child_returncode'] = CHILD.poll()
    report['child_reaped'] = CHILD.returncode is not None
    report['child_phase_elapsed_seconds'] = time.monotonic()-started


def inspect_child(root, caps, argv):
    need(root.is_dir(), 'child output directory exists')
    names = {p.name for p in root.iterdir()}
    need(names <= set(caps) and 'ARTIFACT_MANIFEST.json' in names, 'declared child prefix')
    manifest_raw = read_file(root / 'ARTIFACT_MANIFEST.json', caps['ARTIFACT_MANIFEST.json'])
    manifest = parsed(manifest_raw)
    need(manifest['schema'] == 'hepta.fixed677d.p50-all-floor-column-generation.v1.artifacts'
         and manifest['manifest_excludes_itself'] is True
         and manifest['complete_publication'] is True, 'child manifest schema/self boundary')
    rows = manifest['files']
    need(len(rows) == len({r['name'] for r in rows}), 'unique child records')
    need({r['name'] for r in rows} | {'ARTIFACT_MANIFEST.json'} == names, 'all actual child files')
    total = 0
    for row in rows:
        name = row['name']
        need(name in caps and name != 'ARTIFACT_MANIFEST.json', 'child name')
        raw = read_file(root / name, caps[name], row['sha256'])
        need(identity(raw) == {k: row[k] for k in ('bytes', 'sha256', 'computed_git_object')},
             'child full identity')
        total += len(raw)
    need(total == manifest['total_before_manifest'] and total+len(manifest_raw) <= 16 << 20,
         'child total bytes')
    result = parsed(read_file(root / 'RESULT.json', caps['RESULT.json']))
    receipt = parsed(read_file(root / 'RECEIPT.json', caps['RECEIPT.json']))
    need(receipt['argv'] == argv[5:] and receipt['exit_code'] == CHILD.returncode
         and receipt['source_sha256'] == argv[6] and receipt['input_sha256'] == argv[8],
         'actual child argv/exit and source/input identity')
    need(result['status'] == receipt['status'] == manifest['status'], 'same child status')
    complete = names == set(caps)
    if result['status'] == 'EXACT_ALL_ROOTS_CLOSED':
        need(complete and result['all_roots_exact'] is True and CHILD.returncode == 0,
             'exact closure requires all21 originals and zero exit')
    else:
        need(result['all_roots_exact'] is False and CHILD.returncode != 0,
             'unknown/invalid is not exact closure')
    return {'manifest': identity(manifest_raw), 'files': len(names), 'bytes': total+len(manifest_raw),
            'all_present_files_SHA_verified': True, 'complete21': complete,
            'scientific_status': result['status'], 'all_rational_lower_LPs_closed':
            result['all_roots_exact'], 'not_neural_adoption': True}


def main():
    started, written, root = time.monotonic(), {}, None
    signal.signal(signal.SIGALRM, fatal)
    signal.setitimer(signal.ITIMER_REAL, PARENT_SECONDS)
    need(sys.version_info[:3] == (3, 12, 16) and sys.platform == 'linux', 'fixed Python')
    need(sys.executable == PYTHON and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode and sys.stdout.write_through, 'absolute -I-S-B-u parent')
    limits = parent_limits()
    need(len(sys.argv) == 5, 'launcher SOURCE_SHA RUN RUN_SHA one-child')
    source = read_file(sys.argv[0], CAPS['launcher.original.py'], sys.argv[1])
    run_raw = read_file(sys.argv[2], CAPS['launch.original.json'], sys.argv[3])
    run = parsed(run_raw)
    # The literal final token makes the one-child launcher mode explicit.
    need(sys.argv[4] == 'one-child', 'explicit single child launcher mode')
    need(run['schema'] == SCHEMA+'.run' and run['launcher_sha256'] == identity(source)['sha256'],
         'launcher/run binding')
    child_source = read_file(run['source']['path'], 49152, run['source']['sha256'])
    child_input = read_file(run['input']['path'], 16384, run['input']['sha256'])
    need(len(child_source) == run['source']['bytes'] and len(child_input) == run['input']['bytes'],
         'frozen child bytes')
    spec = parsed(child_input)
    need(spec['source_sha256'] == run['source']['sha256'] and spec['python'] == PYTHON, 'child binding')
    caps = spec['output_caps']
    need(len(caps) == 21 and sum(caps.values()) <= 16 << 20, 'child declared output budgets')
    data = safe_path(run['data_root'])
    child_out, root = safe_path(run['child_out']), safe_path(run['parent_out'])
    cwd = safe_path(run['cwd'])
    need(data.is_dir() and cwd.is_dir() and len({data, child_out, root}) == 3, 'independent paths')
    need(not child_out.exists() and not root.exists(), 'new create-only run')
    argv = [PYTHON, *FLAGS, run['source']['path'], run['source']['sha256'],
            run['input']['path'], run['input']['sha256'], str(data), str(child_out)]
    need(run['child_argv'] == argv, 'complete fixed child argv')
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    report = {'schema': SCHEMA+'.receipt', 'actual_parent_argv': list(sys.argv), 'child_argv': argv,
              'one_parent_plus_one_child': True, 'child_processes_created': 0, 'cgroup_claim': False,
              'parent_limits': limits, 'child_wall_limit_seconds': CHILD_SECONDS,
              'parent_self_hard_exit_seconds': PARENT_SECONDS, 'child_wall_timeout': False,
              'log_overflow': None, 'cleanup_deadline_reached': False,
              'child_reaped': False, 'child_returncode': None,
              'child_semantic_status': 'UNKNOWN_UNTIL_COMPLETE_CHILD_MANIFEST',
              'receipt_precedes_manifest_and_normal_terminal': True}
    code = 1
    try:
        save(root, 'launcher.original.py', source, written)
        save(root, 'launch.original.json', run_raw, written)
        observe(argv, str(cwd), root, report, written)
        report['child_processes_created'] = 1
        if report['child_reaped']:
            report['child_artifacts'] = inspect_child(child_out, caps, argv)
            report['child_semantic_status'] = report['child_artifacts']['scientific_status']
        code = 0 if (report['child_returncode'] == 0 and report['logs_complete']
                     and not report['child_wall_timeout'] and not report['cleanup_deadline_reached']) else 1
    except Exception as exc:
        report['error'] = type(exc).__name__ + ': ' + str(exc)
    finally:
        report['cleanup_reaped'] = cleanup(report)
        report['child_processes_created'] = int(CHILD is not None)
        if CHILD is not None:
            report['child_returncode'] = CHILD.poll()
            report['child_reaped'] = CHILD.returncode is not None
            if report['child_reaped'] and 'child_elapsed_to_observed_reap_seconds' not in report:
                report['child_elapsed_to_observed_reap_seconds'] = (
                    time.monotonic()-report['child_started_monotonic'])
        report['parent_exit_code'] = code
        report['parent_elapsed_before_publication_seconds'] = time.monotonic()-started
        report['parent_CPU_seconds'] = time.process_time()
        report['parent_maxrss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report['child_reaped_CPU_seconds'] = usage.ru_utime+usage.ru_stime
        report['child_reaped_maxrss_bytes'] = usage.ru_maxrss*1024
        report['RSS_not_summed_or_claimed_as_group_limit'] = True
        save(root, 'LAUNCHER_RECEIPT.json', canonical(report), written)
        save(root, 'LAUNCHER_MANIFEST.json', canonical({'schema': SCHEMA+'.artifacts',
             'files': [{'name': k, **v} for k, v in sorted(written.items())],
             'manifest_excludes_itself': True,
             'total_before_manifest': sum(v['bytes'] for v in written.values())}), written)
    print(json.dumps({'parent_exit_code': code, 'child_returncode': report['child_returncode'],
                      'parent_files': len(written), 'publication_complete': True}, sort_keys=True))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
