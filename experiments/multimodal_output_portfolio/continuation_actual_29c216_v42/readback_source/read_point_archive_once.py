"""Read one completed point archive and every corresponding saved file."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import time
import traceback
import zipfile

START = time.monotonic()
SOURCE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-gc-same-point-29c21622-v1r1/first_same_point_v1r1')
OUTPUT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-point-archive-readback-29c21622-v1')
EXPECTED = {'bytes': 99597944, 'sha256': 'b4fc078cf17a2722508d60fbb348aa6ef3edba90497e5fa2eb47ba436b262bda'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def token(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def digest_file(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
             'Regular bounded whole original')
        h = hashlib.sha256(); count = 0
        for block in iter(lambda: f.read(65536), b''):
            count += len(block); h.update(block)
        after = os.fstat(f.fileno())
    need(token(before) == token(after) == token(path.lstat()) and count == before.st_size,
         'Original unchanged through complete EOF')
    return {'bytes': count, 'sha256': h.hexdigest()}


def expired(*unused):
    raise TimeoutError('Bounded archive readback deadline')


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 150))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, expired); signal.setitimer(signal.ITIMER_REAL, 150)
    claimed = False
    result = {'schema': 'ndu.point.whole-archive-byte-readback.v1', 'passed': False,
              'scientific_calls': 0, 'typed_graphs_reexecuted': 0, 'members_checked': 0}
    try:
        need(SOURCE.resolve() == SOURCE and OUTPUT.resolve() == OUTPUT and not OUTPUT.exists(),
             'Canonical original and independent create-only result')
        OUTPUT.mkdir(mode=0o700); claimed = True
        archive = SOURCE / 'ORIGINALS.zip'; before = archive.lstat()
        need(digest_file(archive, 100 << 20) == EXPECTED, 'Whole original archive SHA/EOF')
        report_path = SOURCE / 'ARCHIVE_REPORT.json'
        report_pin = digest_file(report_path, 128 << 20)
        report = json.loads(report_path.read_bytes())
        need(digest_file(report_path, 128 << 20) == report_pin, 'Stable complete producer report')
        members = report['members']
        need(report['passed'] is True and report['member_count'] == len(members) == 16775
             and report['bytes'] == EXPECTED['bytes'] and report['sha256'] == EXPECTED['sha256'],
             'The actual successful producer archive and complete namespace')
        found = set()
        for parent, dirs, files in os.walk(SOURCE / 'run', followlinks=False):
            for name in dirs:
                need(not (Path(parent) / name).is_symlink(), 'No symlinked source directory')
            for name in files:
                p = Path(parent) / name; found.add(p.relative_to(SOURCE / 'run').as_posix())
        need(found == set(members), 'All archived and standalone names agree')
        total = 0
        with zipfile.ZipFile(archive) as z:
            infos = z.infolist()
            need(len(infos) == len(members) and [i.filename for i in infos] == list(members)
                 and not z.comment, 'Exact complete central directory and order')
            for info in infos:
                name = info.filename; p = PurePosixPath(name)
                need(not p.is_absolute() and str(p) == name and '..' not in p.parts
                     and '\\' not in name and not info.is_dir() and not info.flag_bits & 1
                     and info.compress_type == zipfile.ZIP_STORED and info.file_size <= 64 << 20,
                     'Safe bounded original stored member')
                h = hashlib.sha256(); count = 0
                with z.open(info) as f:
                    for block in iter(lambda: f.read(65536), b''):
                        h.update(block); count += len(block)
                pin = {'bytes': count, 'sha256': h.hexdigest()}
                need(count == info.file_size and pin == members[name]
                     and digest_file(SOURCE / 'run' / name, 64 << 20) == pin,
                     'Every complete member CRC/SHA/EOF equals its original saved file')
                total += count; result['members_checked'] += 1
        need(token(before) == token(archive.lstat()) and digest_file(archive, 100 << 20) == EXPECTED,
             'Whole archive unchanged after every independent full member read')
        result.update(passed=True, archive={'path': str(archive), **EXPECTED},
                      report={'path': str(report_path), **report_pin}, member_bytes=total,
                      complete_namespace=True, every_member_SHA_CRC_EOF=True,
                      every_standalone_file_same_bytes=True, whole_archive_before_after_same=True)
    except BaseException as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    signal.setitimer(signal.ITIMER_REAL, 20)
    result['wall_seconds'] = time.monotonic() - START
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result['cpu_user_seconds'] = usage.ru_utime; result['cpu_system_seconds'] = usage.ru_stime
    raw = (json.dumps(result, sort_keys=True, separators=(',', ':')) + '\n').encode()
    if claimed:
        with (OUTPUT / 'RESULT.json').open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
    print(raw.decode(), end='', flush=True)
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
