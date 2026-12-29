"""New simultaneous-output finite task with an independent saved reader."""
from pathlib import Path
import base64
import hashlib
import io
import json
import os
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time
import zipfile

PAYLOAD_B64 = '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'
PAYLOAD_PIN = {'bytes': 21362, 'sha256': '5950b14eac754f59d538e59087e3015a6e2f358c8ee86ff96f3051f03048b5b7'}
RUNTIME_FILES = {'RUN_SOURCE.py': {'bytes': 30182, 'sha256': 'f445b7d89d7c16e5eaf106615505e6fcfa3303aa4a91abff6412069d1f360b3e'}, 'SAVED_READER.py': {'bytes': 36668, 'sha256': '83cc795387185467e1cad130b61a4945f9f2289c11191663459e1879de0186a1'}}
TASK = 'ndu-coupled-output-portfolio-29c21622-v1'
PROFILE = 'public-ml-600s-work1g-art32m-v1'
SOURCE_PIN = {'bytes': 30182, 'sha256': 'f445b7d89d7c16e5eaf106615505e6fcfa3303aa4a91abff6412069d1f360b3e'}
READER_PIN = {'bytes': 36668, 'sha256': '83cc795387185467e1cad130b61a4945f9f2289c11191663459e1879de0186a1'}
SOURCE_MANIFEST = {'bytes': 4273, 'sha256': '64c9663b04557add23cdf985a81513237e0e01fd92a519c6eb1eff46d84a4f38'}
TOKEN = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
ACTIVE = None


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def parse(body):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'Duplicate JSON member')
            out[key] = value
        return out
    def bad(_):
        raise ValueError('Nonfinite JSON')
    return json.loads(body, object_pairs_hook=pairs, parse_constant=bad)


def read(path, cap=32 << 20, expected=None):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'Absolute canonical original path')
    for part in (path, *path.parents):
        need(not part.is_symlink(), 'No original symlink component')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
             'Bounded single-link original regular file')
        chunks = []; count = 0
        while True:
            block = stream.read(min(65536, cap + 1 - count))
            if not block:
                break
            chunks.append(block); count += len(block)
            need(count <= cap, 'Bounded full original read')
        after = os.fstat(stream.fileno())
    named = path.lstat(); body = b''.join(chunks)
    need(len(body) == before.st_size and all(getattr(before, key) == getattr(after, key) == getattr(named, key)
         for key in TOKEN), 'Stable complete original EOF')
    if expected is not None:
        need(pin(body) == expected, 'Whole original bytes and SHA')
    return body, {'path': str(path), 'pin': pin(body), 'token': {key: getattr(before, key) for key in TOKEN}}


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(path, body):
    need(len(body) <= 32 << 20, 'Single artifact finite size')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(body); stream.flush(); os.fsync(stream.fileno())
    sync(path.parent); read(path, expected=pin(body))
    return pin(body)


def write(path, value):
    return create(path, (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode())


def parent_limits():
    def lower(kind, soft, hard):
        old_soft, old_hard = resource.getrlimit(kind)
        cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
        hard = cap(old_hard, hard)
        resource.setrlimit(kind, (min(cap(old_soft, soft), hard), hard))
        return list(resource.getrlimit(kind))
    values = {'CPU': lower(resource.RLIMIT_CPU, 540, 550),
              'AS': lower(resource.RLIMIT_AS, 512 << 20, 512 << 20),
              'FSIZE': lower(resource.RLIMIT_FSIZE, 32 << 20, 32 << 20),
              'NOFILE': lower(resource.RLIMIT_NOFILE, 64, 64), 'CORE': lower(resource.RLIMIT_CORE, 0, 0)}
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    return {'rlimits': values, 'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.nice(0),
            'cgroup_enforced': False, 'aggregate_memory_or_CPU_quota_claimed': False}


BOOTSTRAP = r'''import json,os,resource,runpy,sys
os.umask(0o077);sys.dont_write_bytecode=True
soft,hard,size=map(int,sys.argv[1:4]);source=sys.argv[4];rest=sys.argv[5:]
def lower(kind,a,b):
    x,y=resource.getrlimit(kind);cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
    b=cap(y,b);resource.setrlimit(kind,(min(cap(x,a),b),b));return list(resource.getrlimit(kind))
limits={'CPU':lower(resource.RLIMIT_CPU,soft,hard),'AS':lower(resource.RLIMIT_AS,512<<20,512<<20),
        'FSIZE':lower(resource.RLIMIT_FSIZE,size,size),'NOFILE':lower(resource.RLIMIT_NOFILE,48,48),
        'CORE':lower(resource.RLIMIT_CORE,0,0)}
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.nice(0)<15:os.nice(15-os.nice(0))
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','RAYON_NUM_THREADS'):os.environ[key]='1'
record={'limits':limits,'affinity':sorted(os.sched_getaffinity(0)),'nice':os.nice(0),'pid':os.getpid(),
        'python':sys.version,'source':source,'source_args':rest,'cgroup_enforced':False}
with open('CHILD_RESOURCES.json','x') as stream:
    json.dump(record,stream,sort_keys=True,separators=(',',':'));stream.flush();os.fsync(stream.fileno())
fd=os.open('.',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW);os.fsync(fd);os.close(fd)
sys.argv=[source]+rest
runpy.run_path(source,run_name='__main__')
'''


def extract(root):
    body = base64.b64decode(PAYLOAD_B64, validate=True)
    need(pin(body) == PAYLOAD_PIN and len(body) < 512 << 10, 'Exact bounded synthetic source payload')
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        need(not archive.comment and len(archive.namelist()) == len(set(archive.namelist()))
             and set(archive.namelist()) == set(RUNTIME_FILES), 'Complete source-only runtime names')
        payload = {name: archive.read(name) for name in archive.namelist()}
        for name, raw in payload.items():
            need('/' not in name and pin(raw) == RUNTIME_FILES[name], 'Whole frozen runtime source')
    root.mkdir(mode=0o700); sync(root.parent)
    for name, raw in sorted(payload.items()):
        create(root / name, raw); os.chmod(root / name, 0o400)
    sync(root); os.chmod(root, 0o500); sync(root.parent)


def snapshot(root):
    need({path.name for path in root.iterdir()} == set(RUNTIME_FILES), 'Complete runtime source namespace')
    out = {}
    for name, expected in RUNTIME_FILES.items():
        _, out[name] = read(root / name, 128 << 10, expected)
    return out


def kill_owned(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def child(root, source, args, wall, task_work_deadline):
    global ACTIVE
    root.mkdir(mode=0o700); sync(root.parent)
    started = time.monotonic(); reason = None
    deadline = min(started + wall, task_work_deadline)
    need(deadline > started, 'Positive remaining absolute task budget before new child')
    argv = [sys.executable, '-I', '-B', '-c', BOOTSTRAP, '270', '280', str(16 << 20), str(source), *args]
    counts = {'stdout': 0, 'stderr': 0}; eof = {'stdout': False, 'stderr': False}
    selector = selectors.DefaultSelector()
    stdout_path, stderr_path = root / 'stdout.log', root / 'stderr.log'
    with stdout_path.open('xb') as stdout, stderr_path.open('xb') as stderr:
        ACTIVE = subprocess.Popen(argv, cwd=root, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        try:
            write(root / 'START.json', {'schema': 'ndu.coupled-output.carrier-child-start.v1', 'pid': ACTIVE.pid,
                  'source': str(source), 'args': args, 'bootstrap_sha256': hashlib.sha256(BOOTSTRAP.encode()).hexdigest(),
                  'wall_limit_seconds': wall, 'requested_cpu_soft_hard': [270, 280],
                  'requested_file_bytes': 16 << 20, 'process_created': True,
                  'absolute_child_deadline_monotonic': deadline,
                  'absolute_task_work_deadline_monotonic': task_work_deadline})
            for stream, name, target in [(ACTIVE.stdout, 'stdout', stdout), (ACTIVE.stderr, 'stderr', stderr)]:
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ, (name, target))
            while selector.get_map():
                if time.monotonic() >= deadline and reason is None:
                    reason = 'CHILD_WALL_LIMIT'; kill_owned(ACTIVE)
                for key, _events in selector.select(.25):
                    name, target = key.data
                    try:
                        block = os.read(key.fileobj.fileno(), 65536)
                    except BlockingIOError:
                        continue
                    if not block:
                        eof[name] = True; selector.unregister(key.fileobj); key.fileobj.close(); continue
                    target.write(block); counts[name] += len(block)
                    if counts[name] > 256 << 10 and reason is None:
                        reason = 'CHILD_LOG_LIMIT'; kill_owned(ACTIVE)
            code = ACTIVE.wait(timeout=5); pid = ACTIVE.pid; ACTIVE = None
        finally:
            selector.close(); stdout.flush(); stderr.flush()
            os.fsync(stdout.fileno()); os.fsync(stderr.fileno()); sync(root)
    sb, sm = read(stdout_path, 1 << 20); _eb, em = read(stderr_path, 1 << 20)
    record = {'schema': 'ndu.coupled-output.carrier-child.v1', 'source': str(source), 'args': args,
              'pid': pid, 'exit_code': code, 'failure_reason': reason, 'stdout': sm, 'stderr': em,
              'complete_eof': eof, 'elapsed_seconds': time.monotonic() - started,
              'absolute_child_deadline_monotonic': deadline,
              'absolute_task_work_deadline_monotonic': task_work_deadline,
              'bootstrap_sha256': hashlib.sha256(BOOTSTRAP.encode()).hexdigest()}
    write(root / 'PROCESS.json', record)
    return record, sb


def main():
    global ACTIVE
    os.umask(0o077); sys.dont_write_bytecode = True
    started = time.monotonic(); out = Path.cwd().resolve(); work = out / 'CP_RUN'
    work_deadline = started + 560; close_deadline = started + 590
    owned = False; passed = False; error = None; preservation = []; children = []
    before = after = outer_before = outer_after = resources = bundle = None
    source = work / 'source'
    def alarm(_signal, _frame):
        raise TimeoutError('Carrier 560-second work and 30-second close limits')
    def hard_close_alarm(_signal, _frame):
        try:
            if ACTIVE is not None:
                kill_owned(ACTIVE)
        finally:
            os._exit(124)
    signal.signal(signal.SIGALRM, alarm); signal.setitimer(signal.ITIMER_REAL, 560)
    try:
        resources = parent_limits(); need(not work.exists(), 'Create-only owned public experiment directory')
        work.mkdir(mode=0o700); owned = True; sync(work.parent)
        _entry, outer_before = read(Path(__file__).resolve(), 1 << 20)
        write(work / 'CARRIER_SOURCE_BEFORE.json', outer_before)
        write(work / 'CARRIER_RESOURCES.json', resources)
        extract(source); before = snapshot(source); write(work / 'SOURCE_BEFORE.json', before)
        need(RUNTIME_FILES == {'RUN_SOURCE.py': SOURCE_PIN, 'SAVED_READER.py': READER_PIN},
             'Exact frozen coupled-output two-entry runtime, no replacement helpers')
        mathdir = work / 'math'
        record, stdout = child(mathdir, source / 'RUN_SOURCE.py', [], 285, work_deadline); children.append(record)
        need(record['exit_code'] == 0 and record['failure_reason'] is None
             and all(record['complete_eof'].values()) and record['stderr']['pin']['bytes'] == 0,
             'Actual scientific producer complete success')
        actual = parse(stdout)
        need(actual['schema'] == 'ndu.coupled-output.process.v1' and actual['passed'] is True
             and actual['error'] is None and actual['preservation_errors'] == [], 'Complete successful original scientific process')
        process_raw, process_original = read(mathdir / 'CP_PROCESS.json', 64 << 10)
        need(process_raw == stdout and parse(process_raw) == actual, 'Exact original process-file/stdout identity')
        gzip_pin = {key: actual['artifact'][key] for key in ('bytes', 'sha256')}
        need(actual['artifact']['path'] == 'COUPLED_ACTUAL.json.gz' and gzip_pin['bytes'] <= 12 << 20,
             'Original successful gzip identity')
        gzip_path = mathdir / 'COUPLED_ACTUAL.json.gz'
        read(gzip_path, 12 << 20, gzip_pin)
        need(actual['progress']['path'] == 'CP_PROGRESS.jsonl', 'Original progress identity')
        read(mathdir / 'CP_PROGRESS.jsonl', 64 << 10, {key: actual['progress'][key] for key in ('bytes', 'sha256')})
        reader_args = ['--source', str(source / 'RUN_SOURCE.py'), '--result', str(gzip_path),
                       '--process', str(mathdir / 'CP_PROCESS.json'), '--progress', str(mathdir / 'CP_PROGRESS.jsonl')]
        write(work / 'READER_INPUT.json', {'schema': 'ndu.coupled-output.saved-input.v1',
              'producer_source': SOURCE_PIN, 'reader_source': READER_PIN, 'source_manifest': SOURCE_MANIFEST,
              'gzip': gzip_pin, 'logical_json': actual['logical_result'],
              'process_original': process_original, 'argv': reader_args, 'scientific_result_preexisting': True})
        readerdir = work / 'reader'
        record, stdout = child(readerdir, source / 'SAVED_READER.py', reader_args, 265, work_deadline); children.append(record)
        need(record['exit_code'] == 0 and record['failure_reason'] is None
             and all(record['complete_eof'].values()) and record['stderr']['pin']['bytes'] == 0,
             'Actual independent saved reader complete success')
        reader_raw, _reader_original = read(readerdir / 'CP_SAVED_READER_RESULT.json', 64 << 10)
        need(reader_raw == stdout, 'Exact original reader-file/stdout identity')
        result = parse(reader_raw)
        need(result['schema'] == 'ndu.coupled-output.saved-reader.v1' and result['passed'] is True
             and result['error'] is None and result['source_sha256'] == SOURCE_PIN['sha256']
             and result['model_solver_training_FD_calls'] == 0 and result['producer_imported_or_executed'] is False,
             'Complete independent mathematical saved admission')
        after = snapshot(source); need(before == after, 'Complete source before/after unchanged')
        _entry, outer_after = read(Path(__file__).resolve(), 1 << 20, outer_before['pin'])
        need(outer_before == outer_after, 'Carrier original full bytes/token unchanged')
        passed = True
    except Exception as exc:
        error = {'class': type(exc).__name__, 'message': str(exc)[:4000]}
    finally:
        signal.signal(signal.SIGALRM, hard_close_alarm)
        signal.setitimer(signal.ITIMER_REAL, max(.001, min(30, close_deadline - time.monotonic())))
        if ACTIVE is not None:
            try:
                kill_owned(ACTIVE); ACTIVE.wait(timeout=5)
            except Exception as exc:
                preservation.append('owned-child-close:' + str(exc)[:400])
            ACTIVE = None
        if owned:
            try:
                if before is not None:
                    after = snapshot(source)
                    need(before == after, 'Failure/success source preservation')
                    write(work / 'SOURCE_AFTER.json', after)
                if outer_before is not None:
                    _entry, outer_after = read(Path(__file__).resolve(), 1 << 20, outer_before['pin'])
                    need(outer_before == outer_after, 'Failure/success outer source preservation')
                    write(work / 'CARRIER_SOURCE_AFTER.json', outer_after)
            except Exception as exc:
                preservation.append('source-after:' + type(exc).__name__ + ':' + str(exc)[:1000])
            try:
                write(work / 'RUN_STATUS.json', {'schema': 'ndu.coupled-output.carrier-run.v1',
                      'passed': passed and not preservation, 'error': error, 'children': children,
                      'resources': resources, 'elapsed_seconds': time.monotonic() - started,
                      'absolute_work_deadline_monotonic': work_deadline,
                      'absolute_close_deadline_monotonic': close_deadline,
                      'preservation_errors': preservation, 'platform_actual': None, 'task_namespace': TASK,
                      'operator_identity': 'Finite simultaneous-output G+ control with Stop, reset and cash',
                      'ordinary_paid_J_adoption': False, 'real_encoder_execution': None})
                files = {}
                for path in sorted(work.rglob('*')):
                    if path.is_file():
                        files[path.relative_to(work).as_posix()] = pin(read(path, 32 << 20)[0])
                need(len(files) <= 40 and sum(item['bytes'] for item in files.values()) <= 30 << 20,
                     'Finite complete failure/success prefix')
                write(work / 'BUNDLE_MANIFEST.json', {'schema': 'ndu.coupled-output.complete-prefix-manifest.v1',
                      'files': files, 'passed': passed and not preservation,
                      'producer_source': SOURCE_PIN, 'reader_source': READER_PIN,
                      'exact_member_scope': 'all owned regular files before this manifest'})
                target = out / 'CP_BUNDLE.zip'
                fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, 'w+b') as sink:
                    with zipfile.ZipFile(sink, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
                        for path in sorted(work.rglob('*')):
                            if path.is_file():
                                raw, _original = read(path, 32 << 20)
                                zi = zipfile.ZipInfo(path.relative_to(work).as_posix(), (1980, 1, 1, 0, 0, 0))
                                zi.create_system = 3; zi.external_attr = (stat.S_IFREG | 0o600) << 16
                                archive.writestr(zi, raw)
                    sink.flush(); os.fsync(sink.fileno())
                sync(out); archive_raw, _original = read(target, 31 << 20)
                with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
                    need(archive.testzip() is None and set(archive.namelist()) == set(files) | {'BUNDLE_MANIFEST.json'},
                         'Complete archive CRC and names')
                    for name, expected in files.items():
                        need(pin(archive.read(name)) == expected, 'Every complete prefix member SHA/EOF')
                bundle = pin(archive_raw)
            except Exception as exc:
                preservation.append('prefix-preservation:' + type(exc).__name__ + ':' + str(exc)[:1000])
        state = {'schema': 'ndu.coupled-output.public-carrier-state.v1',
                 'passed': passed and not preservation and bundle is not None,
                 'error': error, 'preservation_errors': preservation, 'bundle': bundle,
                 'task_namespace': TASK, 'profile': PROFILE, 'account_identity': None, 'platform_actual': None,
                 'source_manifest': SOURCE_MANIFEST, 'science_source': SOURCE_PIN, 'reader_source': READER_PIN,
                 'completed_children': len(children), 'elapsed_seconds': time.monotonic() - started,
                 'absolute_work_deadline_monotonic': work_deadline,
                 'absolute_close_deadline_monotonic': close_deadline,
                 'ordinary_paid_J_adoption': False, 'real_encoder_abstraction_admission': None}
        try:
            write(out / 'CP_STATE.json', state)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({'passed': state['passed'], 'bundle': bundle, 'state': 'CP_STATE.json',
                      'completed_children': len(children)}, sort_keys=True, separators=(',', ':')), flush=True)
    return 0 if state['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
