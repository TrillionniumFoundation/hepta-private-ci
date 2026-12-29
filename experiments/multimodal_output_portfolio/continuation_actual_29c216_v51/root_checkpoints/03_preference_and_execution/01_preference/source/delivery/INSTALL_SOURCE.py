"""Create-only complete source installation. AST/compile only, no import/call."""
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

ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-state-preference-two-cut-29c21622-v1')
SOURCE_SHA = '8826d74d632c047107f61909e1ca0b78a9c287e5fed0712a2a5dead893918673'
ZIP_BYTES = 389556
ZIP_SHA = '9c3b5458643d57218ad7d169bb5eb0e20ffe69c305257a247273fcd05d004c06'
PAYLOAD_COUNT = 59
AST_COUNT = 32

class Expired(BaseException):
    pass

def main():
    started = time.monotonic(); deadline = started + 120; closing = False
    def expired(*_):
        nonlocal deadline, closing
        if closing:
            os._exit(124)
        closing = True; deadline = min(started + 180, time.monotonic() + 60)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, deadline - time.monotonic()))
        raise Expired('Source installation work deadline')
    def guard():
        if time.monotonic() >= deadline:
            expired()
    signal.signal(signal.SIGALRM, expired); signal.setitimer(signal.ITIMER_REAL, 120)
    resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def need(ok, msg):
        if not ok:
            raise ValueError(msg)
    def pin(raw):
        return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    def encode(v):
        return (json.dumps(v, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')
    def token(s):
        return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    def sync(p):
        guard(); fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    def write(p, raw):
        guard(); fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            at = 0
            while at < len(raw):
                guard(); n = os.write(fd, raw[at:at + 65536]); need(n > 0, 'Write progress'); at += n
            os.fchmod(fd, 0o444); os.fsync(fd)
        finally:
            os.close(fd)
    def read(p, cap):
        guard(); fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap, 'Regular bounded source original')
            parts = []; n = 0
            while True:
                guard(); b = os.read(fd, min(65536, cap + 1 - n))
                if not b:
                    break
                n += len(b); need(n <= cap, 'Whole file cap'); parts.append(b)
            need(n == before.st_size and token(before) == token(os.fstat(fd)) == token(p.lstat()), 'Full EOF and same descriptor/path')
            return b''.join(parts), token(before)
        finally:
            os.close(fd)
    passed = False; error = None; secondary = []; created = False; report = None
    names = []; completed = []; dirs = set(); source = ROOT / 'source_package'
    try:
        raw = sys.stdin.buffer.read((1 << 20) + 1)
        need(len(raw) <= 1 << 20 and sys.stdin.buffer.read(1) == b'', 'Complete finite formal stdin')
        packet = json.loads(raw)
        need(set(packet) == {'source_manifest_sha256', 'source_zip_bytes', 'source_zip_sha256', 'source_zip_base64'}
            and packet['source_manifest_sha256'] == SOURCE_SHA and packet['source_zip_bytes'] == ZIP_BYTES
            and packet['source_zip_sha256'] == ZIP_SHA, 'Frozen complete source packet')
        packed = base64.b64decode(packet['source_zip_base64'], validate=True)
        need(pin(packed) == {'bytes': ZIP_BYTES, 'sha256': ZIP_SHA}, 'Whole source ZIP original')
        need(ROOT.parent.resolve(strict=True) == ROOT.parent and not ROOT.exists(), 'New canonical root, no symlink/overwrite')
        ROOT.mkdir(mode=0o700); created = True; dirs.update((ROOT.parent, ROOT))
        source.mkdir(mode=0o700); dirs.add(source)
        write(ROOT / 'SOURCE_PACKET.original.json', raw)
        write(ROOT / 'SOURCE_ORIGINALS.zip', packed)
        with zipfile.ZipFile(io.BytesIO(packed)) as z:
            info = z.infolist()
            need(len(info) == PAYLOAD_COUNT + 1 and len({x.filename for x in info}) == len(info)
                and sum(x.file_size for x in info) <= 4 << 20, 'Complete bounded source ZIP set')
            mfraw = z.read('SOURCE_MANIFEST.json'); need(pin(mfraw)['sha256'] == SOURCE_SHA, 'Frozen source manifest')
            mf = json.loads(mfraw); files = mf['files']
            need(set(files) | {'SOURCE_MANIFEST.json'} == {x.filename for x in info}, 'All and only manifest members')
            count = 0; written = {}
            for member in info:
                guard(); p = PurePosixPath(member.filename)
                need(not p.is_absolute() and str(p) == member.filename and '..' not in p.parts
                    and not member.is_dir() and not stat.S_ISLNK((member.external_attr >> 16) & 0xffff)
                    and member.file_size <= 1 << 20, 'Safe bounded complete member')
                with z.open(member) as stream:
                    body = stream.read(member.file_size + 1)
                    need(len(body) == member.file_size and stream.read(1) == b'', 'Every original member CRC/EOF')
                wanted = pin(mfraw) if member.filename == 'SOURCE_MANIFEST.json' else files[member.filename]
                need(pin(body) == wanted, 'Every exact source member SHA')
                dest = source / p; names.append(member.filename)
                parents = []
                parent = dest.parent
                while parent != source and not parent.exists():
                    parents.append(parent); parent = parent.parent
                for d in reversed(parents):
                    d.mkdir(mode=0o700); dirs.add(d)
                write(dest, body); completed.append(member.filename)
                current, identity = read(dest, 1 << 20)
                need(current == body and stat.S_IMODE(dest.lstat().st_mode) == 0o444, 'Complete source readback and sealed permissions')
                written[member.filename] = {'pin': wanted, 'stat': identity}
                if member.filename.endswith('.py'):
                    tree = ast.parse(body, filename=member.filename); compile(tree, member.filename, 'exec'); count += 1
            need(count == AST_COUNT, 'Every original Python AST/compile; zero imports')
        # Each mutated directory is synced once after all its entries are complete.
        for directory in sorted(dirs, key=lambda p: (-len(p.parts), str(p))):
            sync(directory)
        actual = set()
        for parent, children, leafs in os.walk(source, followlinks=False):
            guard()
            for d in children:
                need(stat.S_ISDIR((Path(parent) / d).lstat().st_mode), 'No source directory link')
            for name in leafs:
                actual.add((Path(parent) / name).relative_to(source).as_posix())
        need(actual == set(names), 'Complete installed source set')
        for name, expected in written.items():
            body, identity = read(source / name, 1 << 20)
            need(pin(body) == expected['pin'] and identity == tuple(expected['stat']), 'Source whole bytes/stat unchanged after closure')
        report = {'schema': 'ndu.preference-cut.source-installation.v1', 'passed': True,
            'source_manifest_sha256': SOURCE_SHA, 'source_zip': pin(packed), 'installed_files': written,
            'files': len(written), 'AST_only': count, 'candidate_imports': 0, 'math_or_model_calls': 0,
            'directory_sync_policy': 'one per mutated directory after complete file fsync; root resynced for final report'}
        passed = True
    except BaseException as exc:
        passed = False
        error = {'type': type(exc).__name__, 'message': str(exc)[:4096], 'traceback': traceback.format_exc()[-8192:]}
    finally:
        if not closing:
            closing = True; deadline = min(started + 180, time.monotonic() + 60)
            signal.setitimer(signal.ITIMER_REAL, max(0.000001, deadline - time.monotonic()))
        guard()
        if report is None:
            report = {'schema': 'ndu.preference-cut.source-installation.v1', 'passed': False, 'source_manifest_sha256': SOURCE_SHA,
                      'attempted_members': names, 'completed_members': completed, 'error': error, 'math_or_model_calls': 0}
        report['passed'] = bool(passed and error is None)
        report['error'] = error
        try:
            if created:
                for directory in sorted(dirs, key=lambda p: (-len(p.parts), str(p))):
                    sync(directory)
                body = encode(report); write(ROOT / 'INSTALL_RESULT.json', body); sync(ROOT)
                observed, _ = read(ROOT / 'INSTALL_RESULT.json', 1 << 20)
                need(observed == body, 'Whole installation result readback')
                result_pin = pin(body)
            else:
                result_pin = None
        except BaseException as exc:
            passed = False; secondary.append({'type': type(exc).__name__, 'message': str(exc)[:2048]})
            result_pin = None
        receipt = {'passed': bool(passed and error is None and not secondary), 'source_manifest_sha256': SOURCE_SHA,
                   'result': result_pin, 'error': error, 'preservation_errors': secondary, 'math_calls': 0}
        guard(); sys.stdout.buffer.write(encode(receipt)); sys.stdout.buffer.flush()
        guard(); os._exit(0 if receipt['passed'] else 1)

if __name__ == '__main__':
    main()
