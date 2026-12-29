import time
BEGAN = time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import traceback

ROOT = Path('/home/qian-qi/ndu-shared-endpoint-enclosure-282018-v1')
KEY = 'ndu-shared-endpoint-enclosure-282018-v1'
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink',
          'st_size', 'st_mtime_ns', 'st_ctime_ns')
CAP_STDIN = 1048576
owned = False
primary = None
late = []
error_objects = {}
deployed = []
outputs = []
missing_outputs = []
owner_read_bytes = 0
owner_written_bytes = 0
progress = None
entry_attempts = 0
entry_return = None
exit_code = 1
payload = None
raw = b''
source_text = ''


def tick(final=False):
    if time.monotonic()-BEGAN > (590 if final else 480):
        raise TimeoutError('absolute bootstrap deadline')


def meta(value):
    return [str(getattr(value, name)) for name in FIELDS]


def error_record(error, where):
    global primary
    previous = error_objects.get(id(error))
    if previous is not None and previous[0] is error:
        return previous[1]
    item = {'type': type(error).__name__, 'message': str(error)[:8192],
            'where': where, 'traceback': ''.join(traceback.format_exception(
                type(error), error, error.__traceback__))[-32768:]}
    if primary is None:
        primary = item
    else:
        late.append(item)
    error_objects[id(error)] = (error, item)
    return item


def close(fd, first, where):
    try:
        os.close(fd)
    except BaseException as error:
        error_record(error, where)
        if first is None:
            first = error
    return first


def bytes_json(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False)+'\n').encode('ascii')


def write_new(path, data, *, final=False, readonly=False):
    global owner_written_bytes, progress
    tick(final)
    cap = 1048576 if final else 2097152
    total_cap = 3145728 if final else 2097152
    if len(data) > cap or owner_written_bytes+len(data) > total_cap:
        raise ValueError('bootstrap physical output cap')
    fd = None
    first = None
    progress = {'path': str(path), 'expected_bytes': len(data), 'written_bytes': 0}
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        while progress['written_bytes'] < len(data):
            tick(final)
            offset = progress['written_bytes']
            count = os.write(fd, memoryview(data)[offset:offset+65536])
            if count <= 0:
                raise OSError('bootstrap write made no progress')
            progress['written_bytes'] += count
            owner_written_bytes += count
        if readonly:
            os.fchmod(fd, 0o444)
        tick(final)
        os.fsync(fd)
        created = meta(os.fstat(fd))
    except BaseException as error:
        first = error
        error_record(error, 'bootstrap_write:' + str(path))
    finally:
        if fd is not None:
            first = close(fd, first, 'bootstrap_write_close:' + str(path))
    if first is not None:
        raise first
    directory = None
    try:
        tick(final)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        os.fsync(directory)
    except BaseException as error:
        first = error
        error_record(error, 'bootstrap_directory_sync:' + str(path))
    finally:
        if directory is not None:
            first = close(directory, first, 'bootstrap_directory_close:' + str(path))
    if first is not None:
        raise first
    progress = None
    return {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'metadata_decimal': created}


def identity(path, expected=None):
    global owner_read_bytes, progress
    tick(True)
    path = str(path)
    if os.path.realpath(path) != path:
        raise ValueError('bootstrap named file must not be symlinked')
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= 8388608:
        raise ValueError('bootstrap read file type/size')
    if owner_read_bytes+before.st_size > 67108864:
        raise ValueError('bootstrap aggregate read cap')
    fd = None
    first = None
    digest = hashlib.sha256()
    progress = {'path': path, 'bytes_read': 0, 'expected_bytes': before.st_size}
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        if meta(os.fstat(fd)) != meta(before):
            raise ValueError('bootstrap opened identity changed')
        remaining = before.st_size
        while remaining:
            tick(True)
            block = os.read(fd, min(remaining, 65536))
            if not block:
                raise OSError('bootstrap output short read')
            digest.update(block)
            owner_read_bytes += len(block)
            progress['bytes_read'] += len(block)
            remaining -= len(block)
        extra = os.read(fd, 1)
        owner_read_bytes += len(extra)
        if extra or meta(os.fstat(fd)) != meta(before) or meta(os.lstat(path)) != meta(before):
            raise ValueError('bootstrap output changed during complete read')
        if os.path.realpath(path) != path:
            raise ValueError('bootstrap output route changed')
    except BaseException as error:
        first = error
        error_record(error, 'bootstrap_identity:' + path)
    finally:
        if fd is not None:
            first = close(fd, first, 'bootstrap_read_close:' + path)
    if first is not None:
        raise first
    row = {'path': path, 'bytes': before.st_size, 'sha256': digest.hexdigest(),
           'metadata_decimal': meta(before)}
    if expected is not None and any(row[key] != expected[key]
                                    for key in ('bytes', 'sha256', 'metadata_decimal')):
        raise ValueError('bootstrap final output/source identity mismatch')
    progress = None
    return row


try:
    if sys.orig_argv[-2] != '-c':
        raise ValueError('exact direct -c source route required')
    source_text = sys.orig_argv[-1]
    raw = sys.stdin.buffer.read(CAP_STDIN+1)
    if len(raw) > CAP_STDIN:
        raise ValueError('stdin byte cap')
    payload = json.loads(raw)
    if payload['root'] != str(ROOT) or payload['key'] != KEY:
        raise ValueError('fixed root and key')
    if hashlib.sha256(source_text.encode('utf-8')).hexdigest() != payload['owner_sha256']:
        raise ValueError('actual argv owner source identity')
    members = payload['files']
    if not 1 <= len(members) <= 32 or len({r['filename'] for r in members}) != len(members):
        raise ValueError('unique bounded deployment members')
    by_name = {row['filename']: row for row in members}
    freeze = json.loads(by_name['SOURCE_FREEZE.json']['content'])
    expected_names = set(r['filename'] for r in freeze['files']) | {'SOURCE_FREEZE.json'}
    if set(by_name) != expected_names:
        raise ValueError('exact source freeze closure')
    for record in freeze['files']:
        actual = by_name[record['filename']]
        if any(actual[key] != record[key] for key in ('bytes', 'sha256')):
            raise ValueError('source freeze member pin')
    for member in members:
        path = Path(member['filename'])
        if path.is_absolute() or '..' in path.parts or len(path.parts) > 3:
            raise ValueError('local bounded source path')
        data = member['content'].encode('utf-8')
        if len(data) != member['bytes'] or hashlib.sha256(data).hexdigest() != member['sha256']:
            raise ValueError('payload source byte identity')
    ROOT.mkdir(mode=0o700, parents=False, exist_ok=False)
    owned = True
    for directory in ['source', 'source/enclosure', 'output', 'output/cases']:
        (ROOT/directory).mkdir(mode=0o700, parents=False, exist_ok=False)
    deployed.append(write_new(ROOT/'OWNER.py', source_text.encode('utf-8'), readonly=True))
    deployed.append(write_new(ROOT/'PAYLOAD.json', raw, readonly=True))
    for member in members:
        deployed.append(write_new(ROOT/member['filename'], member['content'].encode('utf-8'), readonly=True))
    os.chmod(ROOT/'source/enclosure', 0o555)
    os.chmod(ROOT/'source', 0o555)
    menu = json.loads(by_name['MENU.json']['content'])
    intent = {'schema': 'ndu.shared-endpoint.run-intent.v1', 'root': str(ROOT), 'key': KEY,
              'payload': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
              'source_freeze_sha256': by_name['SOURCE_FREEZE.json']['sha256'],
              'deployed': deployed, 'fixed_counts': menu['fixed_counts'],
              'new_model_calls': 0, 'scientific_entry_started': False}
    deployed.append(write_new(ROOT/'RUN_INTENT.json', bytes_json(intent), readonly=True))
    sys.path.insert(0, str(ROOT/'source'))
    import endpoint_run
    tick()
    entry_attempts = 1
    entry_return = endpoint_run.run(str(ROOT), BEGAN, deployed)
    if not entry_return['complete']:
        primary = entry_return['first_error'] or {'type': 'Incomplete', 'message': 'endpoint menu not complete'}
    exit_code = 0 if entry_return['complete'] else 1
except BaseException as error:
    error_record(error, 'owner')
    exit_code = 1
finally:
    source_after = []
    if owned:
        for record in deployed:
            try:
                source_after.append(identity(record['path'], record))
            except BaseException as error:
                error_record(error, 'owner_source_after')
                exit_code = 1
        if payload is not None:
            menu_text = next((r['content'] for r in payload['files'] if r['filename']=='MENU.json'), None)
            if menu_text is not None:
                menu = json.loads(menu_text)
                names = [name for case in menu['cases'] for name in (case['attempt_output'], case['result_output'])]
                names += ['SOURCE_BEFORE.json', 'INPUT_BINDING.json', 'RUNTIME_BEFORE.json',
                          'GAIN_COMPARISONS.json', 'INPUT_AFTER.json', 'RUNTIME_AFTER.json',
                          'SOURCE_AFTER.json', 'IO_AUDIT.json', 'RESULT.json']
                expected_output = {} if entry_return is None else {
                    r['path']: r for r in entry_return['output_records'] if r.get('complete') is True}
                for name in names:
                    path = ROOT/'output'/name
                    try:
                        if not path.exists():
                            missing_outputs.append(name)
                            continue
                        outputs.append(identity(path, expected_output.get(str(path))))
                    except BaseException as error:
                        error_record(error, 'owner_output:' + name)
                        exit_code = 1
                if exit_code == 0 and (missing_outputs or len(outputs) != 89):
                    error_record(ValueError('complete 89-file output menu required'), 'owner_output_count')
                    exit_code = 1
    receipt = {'schema': 'ndu.shared-endpoint.bootstrap.v1', 'complete': exit_code==0 and primary is None,
               'entry_attempts': entry_attempts, 'entry_return': entry_return,
               'first_error': primary, 'late_errors': late, 'source_after': source_after,
               'outputs': outputs, 'missing_outputs': missing_outputs, 'progress': progress,
               'owner_read_bytes': owner_read_bytes, 'owner_written_bytes_before_receipt': owner_written_bytes,
               'elapsed_before_receipt_seconds': time.monotonic()-BEGAN,
               'new_child_processes': 0, 'new_model_calls': 0,
               'snapshot_excludes_own_receipt_write': True}
    receipt_pin = None
    if owned:
        try:
            receipt_pin = write_new(ROOT/'BOOTSTRAP.json', bytes_json(receipt), final=True)
        except BaseException as error:
            error_record(error, 'owner_receipt')
            exit_code = 1
    print(json.dumps({'schema': 'ndu.shared-endpoint.stdout.v1',
                      'complete': exit_code==0 and primary is None,
                      'first_error': primary, 'late_errors': late,
                      'entry_attempts': entry_attempts,
                      'counts': None if entry_return is None else entry_return['counts'],
                      'work': None if entry_return is None else entry_return['work'],
                      'result': None if entry_return is None else entry_return['result'],
                      'bootstrap': receipt_pin, 'output_count': len(outputs),
                      'missing_outputs': missing_outputs,
                      'owner_read_bytes': owner_read_bytes, 'owner_written_bytes': owner_written_bytes,
                      'elapsed_seconds': time.monotonic()-BEGAN}, sort_keys=True), flush=True)
raise SystemExit(exit_code)
