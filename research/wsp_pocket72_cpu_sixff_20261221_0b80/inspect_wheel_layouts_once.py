"""Read the fixed public wheel closure's byte identities and ZIP directories only."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import zipfile

EVENT = 'wsp0b80-pocket72-wheel-layout-inspection-v1'
ROOT = Path('/home/qian-qi/wsp0b80-pocket72-rog-cpu-public-completion-v1')
PRIOR = Path('/home/qian-qi/wsp0b80-pocket72-rog-cpu-public-download-v1')

def need(ok, code):
    if not ok: raise ValueError(code)

def identity(s):
    return tuple(getattr(s, k) for k in ('st_dev','st_ino','st_size','st_mode',
        'st_uid','st_gid','st_nlink','st_mtime_ns','st_ctime_ns'))

def open_pinned(path, pin, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == 1000
             and not before.st_mode & 0o022 and before.st_size == pin['bytes'] <= cap,
             'PINNED_REGULAR_EXTENT')
        stream = os.fdopen(fd, 'rb'); fd = None
        return stream, before
    finally:
        if fd is not None: os.close(fd)

def read_metadata(path, pin):
    stream, before = open_pinned(path, pin, 128 << 10)
    with stream:
        raw = stream.read((128 << 10) + 1); after = os.fstat(stream.fileno())
    need(identity(before) == identity(after) and len(raw) == pin['bytes']
         and hashlib.sha256(raw).hexdigest() == pin['sha256'], 'METADATA_IDENTITY')
    return json.loads(raw)

def timeout(*_): raise TimeoutError('FIVE_SECOND_METADATA_BOUNDARY')

def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (2,3))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (32,32))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    signal.signal(signal.SIGALRM, timeout); signal.alarm(5)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    p = json.loads(sys.argv[1]); source = sys.orig_argv[sys.orig_argv.index('-c')+1].encode()
    need(p['event'] == EVENT and p['source'] == {'bytes':len(source),
         'sha256':hashlib.sha256(source).hexdigest()} and os.geteuid() == 1000
         and sys.flags.isolated and sys.flags.no_site, 'BOUND_SOURCE')
    rows = []; total = 0; failure = None
    try:
        lock = read_metadata(ROOT / 'DEPENDENCY_LOCK.json', p['dependency_lock'])
        completed = read_metadata(ROOT / 'RESULT.json', p['completion_result'])
        need(completed['complete'] is True and completed['failure'] is None
             and len(lock['wheels']) == lock['wheel_count'] == 32
             and lock['wheel_bytes'] == 36450525, 'COMPLETE_FIXED_CLOSURE')
        locations = {r['name']:r['path'] for r in completed['objects']}
        need(len(locations) == len(completed['objects']) == 37, 'SOURCE_AXIS')
        for wheel in lock['wheels']:
            rel = 'wheels/' + wheel['filename']; path = Path(locations[rel])
            need(path in (ROOT/rel, PRIOR/rel), 'TWO_KNOWN_ROOTS_ONLY')
            stream, before = open_pinned(path, wheel, 16 << 20)
            with stream:
                h = hashlib.sha256(); count = 0
                while True:
                    block = stream.read(min(65536, wheel['bytes'] - count + 1))
                    if not block: break
                    count += len(block); total += len(block)
                    need(count <= wheel['bytes'] and total <= 36450525, 'READ_BUDGET')
                    h.update(block)
                need(count == wheel['bytes'] and h.hexdigest() == wheel['sha256'], 'WHOLE_WHEEL_SHA')
                stream.seek(0)
                with zipfile.ZipFile(stream) as archive:
                    members = archive.infolist(); need(len(members) <= 12000, 'DIRECTORY_CAP')
                    names = [r.filename for r in members]
                    need(len(set(names)) == len(names), 'UNIQUE_NAMES')
                    prefix = '-'.join(wheel['filename'].split('-')[:2]) + '.dist-info/'
                    files = [r for r in members if not r.is_dir()]
                    special = []
                    for row in members:
                        parts = PurePosixPath(row.filename).parts
                        need(len(row.filename) <= 512 and parts, 'NAME_CAP')
                        if parts[0].endswith('.data'):
                            need(len(special) < 128, 'SPECIAL_MEMBER_CAP')
                            special.append({'name':row.filename,'bytes':row.file_size,
                                'is_directory':row.is_dir(),'scheme':parts[1] if len(parts)>1 else None})
                    item = {'name':wheel['name'],'filename':wheel['filename'],
                        'bytes':count,'sha256':h.hexdigest(),'members':len(members),
                        'root_metadata':{k:prefix+k in names for k in ('RECORD','METADATA','WHEEL')},
                        'data_members':special,'inert_pth_names':[r.filename for r in files
                            if r.filename.endswith('.pth')]}
                need(identity(before) == identity(os.fstat(stream.fileno())), 'STABLE_WHEEL')
            rows.append(item)
        need(len(rows) == 32 and total == 36450525, 'COMPLETE_INSPECTION')
    except BaseException as exc:
        failure = {'class':type(exc).__name__,'message':str(exc)[:512]}
    result = {'event':EVENT,'complete':failure is None,'failure':failure,
        'wheels':rows,'whole_wheel_bytes_read':total,'metadata_input_bytes':
        p['dependency_lock']['bytes']+p['completion_result']['bytes'],
        'zip_payload_decompressions':0,'package_imports':0,'installations':0,'models':0,
        'CPU_before_stdout':time.process_time(),'wall_before_stdout':time.monotonic()-started}
    raw = json.dumps(result,sort_keys=True,allow_nan=False)
    need(len(raw.encode())+1 <= 32768, 'STDOUT_CAP'); print(raw,flush=True)
    need(failure is None and time.process_time()<2 and time.monotonic()-started<5,
         'FINAL_METADATA_COMPLETE_AND_BUDGET')

if __name__ == '__main__': main()
