"""Create-only installation of one bounded, exact saved-consumer source ZIP."""
import ast
import base64
import hashlib
import io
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

KEY = 'ndu-allocation-gap-tightening-29c21622-v1'
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks') / KEY
START = time.monotonic()
CLOSING = False
END = START + 60
WRITTEN = []


def need(ok, message):
    if not ok:
        raise ValueError(message)


def close():
    global CLOSING, END
    if not CLOSING:
        CLOSING = True; END = min(START+75, time.monotonic()+15)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        signal.setitimer(signal.ITIMER_REAL, max(.001, END-time.monotonic()))


def alarm(_signum, _frame):
    if CLOSING:
        os._exit(124)
    close(); raise TimeoutError('Source installation work deadline')


def guard():
    if time.monotonic() >= END:
        if CLOSING:
            os._exit(124)
        close(); raise TimeoutError('Source installation work deadline')


def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def token(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def encode(o):
    return (json.dumps(o, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def sync(p):
    guard(); fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(path, raw, mode):
    guard(); fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        os.fchmod(fd, mode); offset = 0
        while offset < len(raw):
            guard(); n = os.write(fd, raw[offset:offset+65536]); need(n > 0, 'Complete source write'); offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
    sync(path.parent)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd); got = bytearray()
        while True:
            guard(); part = os.read(fd, 65536)
            if not part:
                break
            got.extend(part); need(len(got) <= len(raw), 'Bounded complete installed readback')
        end = os.fstat(fd)
        need(token(st) == token(end) == token(path.lstat()) and bytes(got) == raw
             and stat.S_IMODE(end.st_mode) == mode and stat.S_ISREG(end.st_mode),
             'Whole installed bytes, stable file and exact final mode')
    finally:
        os.close(fd)
    WRITTEN.append({'path': str(path), **pin(raw), 'mode': oct(mode)})


def main():
    created = False; error = None; mf_pin = None; zip_pin = None; ast_count = 0; closing_errors = []
    try:
        signal.signal(signal.SIGALRM, alarm); signal.signal(signal.SIGXCPU, alarm)
        signal.setitimer(signal.ITIMER_REAL, max(.001, END-time.monotonic()))
        for kind, want in ((resource.RLIMIT_AS, (256<<20, 256<<20)), (resource.RLIMIT_CPU, (30, 45)),
                           (resource.RLIMIT_FSIZE, (16<<20, 16<<20)), (resource.RLIMIT_NOFILE, (64, 64)),
                           (resource.RLIMIT_CORE, (0, 0))):
            old = resource.getrlimit(kind)
            resource.setrlimit(kind, tuple(w if p == resource.RLIM_INFINITY else min(w, p)
                                          for w, p in zip(want, old)))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        nice = os.getpriority(os.PRIO_PROCESS, 0)
        if nice < 15:
            os.nice(15-nice)
        raw = sys.stdin.buffer.read((1<<20)+1)
        need(len(raw) <= 1<<20, 'Whole install packet <= one MiB')
        packet = json.loads(raw)
        need(set(packet) == {'schema', 'root', 'source_manifest', 'source_zip', 'zip_base64'} and
             packet['schema'] == 'ndu.allocation-gap-tightening.install.v1' and packet['root'] == str(ROOT),
             'Fixed independent create-only install namespace')
        zb = base64.b64decode(packet['zip_base64'], validate=True); zip_pin = pin(zb)
        need(zip_pin == packet['source_zip'] and len(zb) <= 512<<10, 'Whole exact source ZIP')
        with zipfile.ZipFile(io.BytesIO(zb)) as z:
            infos = z.infolist(); need(1 <= len(infos) <= 48 and len(infos) == len(set(z.namelist())),
                                     'Complete unique bounded source ZIP')
            files = {}; total = 0
            for item in infos:
                guard(); p = PurePosixPath(item.filename)
                need(not p.is_absolute() and p.as_posix() == item.filename and
                     all(x not in ('', '.', '..') for x in p.parts) and not item.is_dir()
                     and not item.flag_bits & 1 and item.file_size <= 1<<20, 'Safe exact source member')
                b = z.read(item); total += len(b); need(total <= 1<<20 and len(b) == item.file_size,
                                                      'Full source CRC and expanded cap')
                files[item.filename] = b
        mf_pin = pin(files['SOURCE_MANIFEST.json'])
        need(mf_pin == packet['source_manifest'], 'Exact source manifest')
        mf = json.loads(files['SOURCE_MANIFEST.json'])
        need(set(files) == set(mf['files']) | {'SOURCE_MANIFEST.json'}, 'Every exact source member')
        for name, desc in mf['files'].items():
            need(pin(files[name]) == desc, 'Every source member SHA')
            if name.endswith('.py'):
                ast.parse(files[name], filename=name); ast_count += 1
        for p in reversed(ROOT.parents):
            need(stat.S_ISDIR(p.lstat().st_mode) and not p.is_symlink(), 'Existing non-symlink install ancestry')
        ROOT.mkdir(mode=0o700); created = True; sync(ROOT.parent)
        source = ROOT/'source_package'; source.mkdir(mode=0o700); sync(ROOT)
        directories = {source}
        write(ROOT/'INSTALL_INPUT.original.json', raw, 0o600)
        write(ROOT/'SOURCE_ORIGINALS.zip', zb, 0o444)
        for name, b in sorted(files.items()):
            guard(); p = source/name
            for d in reversed(p.parents):
                if source in d.parents and d not in directories:
                    d.mkdir(mode=0o700); sync(d.parent); directories.add(d)
            write(p, b, 0o444)
        need({p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()} == set(files),
             'All and only installed source files')
        sync(source); sync(ROOT); sync(ROOT.parent)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        close()
        result = {'schema': 'ndu.allocation-gap-tightening.install-result.v1', 'passed': error is None,
                  'root': str(ROOT), 'source_manifest': mf_pin, 'source_zip': zip_pin,
                  'files_written_and_whole_read': WRITTEN[:], 'AST_only_files': ast_count,
                  'error': error, 'preservation_errors': closing_errors, 'automatic_retry': False,
                  'project_function_or_checker_calls': 0, 'elapsed_seconds': time.monotonic()-START}
        if created:
            try:
                write(ROOT/'INSTALL_RESULT.json', encode(result), 0o600)
            except BaseException as exc:
                result['passed'] = False; closing_errors.append({'stage': 'result', 'error': repr(exc)})
        guard(); sys.stdout.buffer.write(encode(result)); sys.stdout.buffer.flush(); guard()
        os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
