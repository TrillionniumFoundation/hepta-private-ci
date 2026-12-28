"""Copy a completed namespace to new private evidence; no HIA/owner/model call."""
from pathlib import Path
import hashlib
import json
import os
import resource
import stat
import time
import zipfile

ROOT = Path('/home/qian-qi/.local/share/hepta-research/wsp601614-target012-f64-whole-v10-native-v1')
SOURCE = ROOT / 'run'
DEST = ROOT / 'RETAINED_WHOLE_LIFECYCLE_EVIDENCE_V1.private.zip'
INDEX = ROOT / 'RETAINED_EVIDENCE_INDEX_V1.json'
RESULT_SHA = 'a828a9bd633246a2a48c4396a2d19cf835396710d3f12de8f22c00af3c3bc482'
START = time.monotonic()

def need(ok, why):
    if not ok:
        raise RuntimeError(why)

def budget():
    need(time.monotonic()-START < 25 and time.process_time() < 9, 'bounded export')

def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
resource.setrlimit(resource.RLIMIT_FSIZE, (33554432, 33554432))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS, 0) < 15:
    os.setpriority(os.PRIO_PROCESS, 0, 15)
need(stat.S_ISDIR(SOURCE.lstat().st_mode), 'fixed original directory')
need(not DEST.exists() and not INDEX.exists(), 'create-only export')
result = (SOURCE/'RESULT.json').read_bytes()
need(pin(result)['sha256'] == RESULT_SHA and json.loads(result)['completed'] is True,
     'exact completed original lifecycle')
files, queue, directories = [], [SOURCE], 0
while queue:
    budget()
    directory = queue.pop(); directories += 1
    for entry in sorted(os.scandir(directory), key=lambda e: e.name):
        info = entry.stat(follow_symlinks=False)
        if stat.S_ISDIR(info.st_mode):
            queue.append(Path(entry.path))
        else:
            need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'ordinary original')
            need(0 <= info.st_size <= 16 << 20, 'bounded file')
            files.append((Path(entry.path), info.st_size))
        need(directories+len(queue)+len(files) <= 2048, 'bounded namespace')
need(sum(size for _, size in files) <= 64 << 20, 'bounded total extent')
records = []
fd = os.open(DEST, os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
with os.fdopen(fd, 'w+b') as stream:
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path, size in sorted(files):
            budget(); name = path.relative_to(SOURCE).as_posix(); digest = hashlib.sha256()
            source_fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW)
            try:
                before = os.fstat(source_fd)
                need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == size,
                     'original stable before read')
                item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                item.compress_type = zipfile.ZIP_DEFLATED; item.external_attr = 0o100600 << 16
                with archive.open(item, 'w') as target:
                    remaining = size
                    while remaining:
                        raw = os.read(source_fd, min(65536, remaining)); need(bool(raw), 'complete original')
                        target.write(raw); digest.update(raw); remaining -= len(raw); budget()
                    need(not os.read(source_fd, 1), 'original did not grow')
                after = os.fstat(source_fd)
                need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns) ==
                     (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
                     'original stable during read')
            finally:
                os.close(source_fd)
            records.append({'path':name,'bytes':size,'sha256':digest.hexdigest(),
                            'mode':stat.S_IMODE(before.st_mode)})
        manifest = {'schema':'complete-retained-native-lifecycle-evidence-v1',
                    'original_result_sha256':RESULT_SHA,'original_count':len(records),
                    'original_bytes':sum(r['bytes'] for r in records),'records':records,
                    'new_native_or_model_or_owner_calls':0,'original_files_written':0}
        archive.writestr('EXPORT_MANIFEST.json', wire(manifest))
    stream.flush(); os.fsync(stream.fileno())
with zipfile.ZipFile(DEST) as archive:
    need(len(archive.namelist()) == len(records)+1 and archive.testzip() is None, 'complete archive CRC')
    for record in records:
        budget(); digest = hashlib.sha256(); total = 0
        with archive.open(record['path']) as member:
            while raw := member.read(65536):
                digest.update(raw); total += len(raw)
        need(total == record['bytes'] and digest.hexdigest() == record['sha256'], 'full archive readback')
need((SOURCE/'RESULT.json').read_bytes() == result, 'original result unchanged')
manifest['archive'] = {'path':str(DEST), **pin(DEST.read_bytes())}
manifest['all_archive_members_readback_verified'] = True
manifest['elapsed_seconds'] = time.monotonic()-START
fd = os.open(INDEX, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
with os.fdopen(fd, 'wb') as stream:
    stream.write(wire(manifest)); stream.flush(); os.fsync(stream.fileno())
fd = os.open(ROOT, os.O_RDONLY|os.O_DIRECTORY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
print(json.dumps({'completed':True,'archive':manifest['archive'],
                  'index':{'path':str(INDEX), **pin(INDEX.read_bytes())},
                  'original_count':len(records),'original_bytes':manifest['original_bytes'],
                  'new_native_or_model_or_owner_calls':0,'original_files_written':0},sort_keys=True))
