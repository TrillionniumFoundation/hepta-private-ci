"""Finish a named failed read's remaining ZIP members, without scientific work."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

START = time.monotonic()
SOURCE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-gc-same-point-29c21622-v1r1/first_same_point_v1r1')
PRIOR = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-point-archive-readback-29c21622-v1/RESULT.json')
OUTPUT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-point-archive-readback-tail-29c21622-v1')
ARCHIVE = {'bytes': 99597944, 'sha256': 'b4fc078cf17a2722508d60fbb348aa6ef3edba90497e5fa2eb47ba436b262bda'}
OLD_JOB = '1a2bd35f983-49c7-9e31'
OLD_SOURCE_SHA = 'd2d2f04de07fc9d471557fc4cb4bfb95b21e9da6b8f8f5590d35fdd92689ab2f'
PREFIX = 14637
TOTAL = 16775


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def token(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def full(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
             'Regular single-link bounded original')
        digest = hashlib.sha256(); size = 0
        for block in iter(lambda: f.read(65536), b''):
            digest.update(block); size += len(block)
        after = os.fstat(f.fileno())
    need(token(before) == token(after) == token(path.lstat()) and size == before.st_size,
         'Stable complete original EOF')
    return {'bytes': size, 'sha256': digest.hexdigest()}


def inner(wrapper):
    need(wrapper.get('isError') is False and wrapper.get('structuredContent') is None,
         'Complete original text-only tool return')
    parts = wrapper['content']
    need(len(parts) == 1 and parts[0]['type'] == 'text', 'One complete original JSON text')
    return json.loads(parts[0]['text'])


def write(name, raw):
    with (OUTPUT / name).open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return {'path': str(OUTPUT / name), **pin(raw)}


def expired(*unused):
    raise TimeoutError('Bounded remaining-members readback')


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 150))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, expired); signal.setitimer(signal.ITIMER_REAL, 180)
    claimed = False
    result = {'schema': 'ndu.point.archive-tail-readback.v1', 'passed': False,
              'scientific_calls': 0, 'typed_graphs_reexecuted': 0,
              'tail_members_checked': 0, 'prior_attempt_passed': False,
              'single_atomic_snapshot_claimed': False,
              'prefix_standalone_files_reread_now': False}
    try:
        raw = sys.stdin.buffer.read(65537)
        need(len(raw) <= 65536, 'Complete bounded original normal bundle')
        bundle = json.loads(raw)
        need(set(bundle) == {'request', 'start', 'status', 'logs'}, 'Exact prior controls')
        request, start, status, logs = bundle['request'], inner(bundle['start']), inner(bundle['status']), inner(bundle['logs'])
        need(start['job']['id'] == status['job_id'] == logs['job_id'] == OLD_JOB
             and start['reused'] is False and start['job']['args'] == request['args']
             and request['idempotency_key'] == start['job']['idempotency_key']
                 == 'ndu-point-archive-readback-29c21622-v1-first'
             and request['args'][:5] == ['-I', '-B', '-S', '-u', '-c']
             and hashlib.sha256(request['args'][5].encode()).hexdigest() == OLD_SOURCE_SHA,
             'Same real failed first execution and exact counter-increment source')
        need(status['state'] == 'failed' and status['exit_code'] == 1
             and status['output_complete'] is True and status['output_durable'] is True
             and status['timed_out'] is False, 'Preserve the actual failed normal')
        stdout = logs['stdout']; stderr = logs['stderr']
        prior_raw = stdout['text'].encode()
        need(stdout['offset'] == 0 and stdout['eof'] is True
             and stdout['size'] == stdout['next_offset'] == len(prior_raw)
             and bytes.fromhex(stdout['bytes_hex']) == prior_raw
             and stderr['offset'] == stderr['size'] == stderr['next_offset'] == 0
             and stderr['eof'] is True and stderr['text'] == stderr['bytes_hex'] == '',
             'Complete actual failure logs')
        need(full(PRIOR, 65536) == pin(prior_raw) and PRIOR.read_bytes() == prior_raw,
             'The saved failed original equals its complete actual stdout')
        previous = json.loads(prior_raw)
        need(previous['passed'] is False and previous['members_checked'] == PREFIX
             and previous['scientific_calls'] == previous['typed_graphs_reexecuted'] == 0
             and previous['error']['type'] == 'TimeoutError'
             and previous['error']['message'] == 'Bounded archive readback deadline',
             'Exactly the diagnosed partial prefix, no invented success')
        need(SOURCE.resolve() == SOURCE and OUTPUT.resolve() == OUTPUT and not OUTPUT.exists(),
             'Canonical originals and independent create-only tail result')
        OUTPUT.mkdir(mode=0o700); claimed = True
        controls_pin = write('PRIOR_NORMALS.original.json', raw)
        archive = SOURCE / 'ORIGINALS.zip'; before = archive.lstat()
        need(full(archive, 100 << 20) == ARCHIVE, 'Whole original archive identity before tail')
        rp = SOURCE / 'ARCHIVE_REPORT.json'; report_pin = full(rp, 128 << 20)
        report = json.loads(rp.read_bytes())
        need(full(rp, 128 << 20) == report_pin, 'Stable complete producer report')
        members = report['members']
        need(report['passed'] is True and report['member_count'] == len(members) == TOTAL
             and report['bytes'] == ARCHIVE['bytes'] and report['sha256'] == ARCHIVE['sha256'],
             'Complete original namespace')
        with zipfile.ZipFile(archive) as z:
            infos = z.infolist()
            need(len(infos) == TOTAL and [i.filename for i in infos] == list(members)
                 and not z.comment, 'Same exact ZIP order defining the original prefix')
            tail = infos[PREFIX:]
            need(len(tail) == 2138, 'Exactly the unread remainder')
            for info in tail:
                name = info.filename; path = PurePosixPath(name)
                need(not path.is_absolute() and str(path) == name and '..' not in path.parts
                     and '\\' not in name and not info.is_dir() and not info.flag_bits & 1
                     and info.compress_type == zipfile.ZIP_STORED and info.file_size <= 64 << 20,
                     'Safe bounded stored original member')
                digest = hashlib.sha256(); size = 0
                with z.open(info) as f:
                    for block in iter(lambda: f.read(65536), b''):
                        digest.update(block); size += len(block)
                got = {'bytes': size, 'sha256': digest.hexdigest()}
                need(size == info.file_size and got == members[name]
                     and full(SOURCE / 'run' / name, 64 << 20) == got,
                     'Complete tail CRC/SHA/EOF and matching standalone original')
                result['tail_members_checked'] += 1
        need(token(before) == token(archive.lstat()) and full(archive, 100 << 20) == ARCHIVE,
             'Whole archive unchanged across the new read')
        names_pin = write('TAIL_NAMES.json', (json.dumps([i.filename for i in tail], separators=(',', ':')) + '\n').encode())
        result.update(passed=True, archive={'path': str(archive), **ARCHIVE},
                      producer_report={'path': str(rp), **report_pin},
                      prior_normal_originals=controls_pin, tail_names=names_pin,
                      prior_job=OLD_JOB, prior_members_checked=PREFIX,
                      combined_members_checked=PREFIX + result['tail_members_checked'],
                      complete_archive_member_SHA_CRC_EOF_across_two_reads=True,
                      standalone_bytes_matched_at_each_respective_read=True)
    except BaseException as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    signal.setitimer(signal.ITIMER_REAL, 20)
    result['wall_seconds'] = time.monotonic() - START
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result.update(cpu_user_seconds=usage.ru_utime, cpu_system_seconds=usage.ru_stime)
    raw = (json.dumps(result, sort_keys=True, separators=(',', ':')) + '\n').encode()
    if claimed:
        write('RESULT.json', raw)
    print(raw.decode(), end='', flush=True)
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
