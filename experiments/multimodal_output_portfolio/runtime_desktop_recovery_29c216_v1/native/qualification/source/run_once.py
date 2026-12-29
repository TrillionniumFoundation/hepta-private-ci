"""One independently bounded six-command native compatibility qualification."""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction
import argparse
import json
import os
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
KEY = 'ndu-encoder-gc-worker-six-29c21622-v1r2'
PROFILE = 'ndu.encoder-GC.worker-six.v1'


def pin(raw): return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


def project(value):
    if type(value) is float:
        return {'type': 'binary64-word', 'big_endian_hex': struct.pack('>d', value).hex()}
    if type(value) is Fraction:
        return {'type': 'Fraction', 'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if type(value) is tuple: return {'type': 'tuple', 'items': [project(x) for x in value]}
    if type(value) is list: return [project(x) for x in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value): raise TypeError('String metadata keys')
        return {k: project(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool): return value
    raise TypeError('Unknown complete return type: ' + type(value).__name__)


def encoded(value):
    return json.dumps(project(value), sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def parse(raw):
    def pairs(rows):
        out = {}
        for k, v in rows:
            if k in out: raise ValueError('Duplicate input key')
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def read(path, expected=None, cap=1 << 20):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path or path.is_symlink():
        raise ValueError('Canonical regular complete file')
    with path.open('rb') as f:
        a = os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1 or not 0 <= a.st_size <= cap:
            raise ValueError('Bounded single-link file')
        body = f.read(cap + 1); b = os.fstat(f.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if token(a) != token(b) or len(body) != a.st_size: raise ValueError('Stable complete bytes/EOF')
    if expected is not None and pin(body) != expected: raise ValueError('Whole file identity')
    return body


def sync(path):
    fd = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def inventory(root, wanted):
    raw = read(root / 'SOURCE_MANIFEST.json')
    if pin(raw)['sha256'] != wanted: raise ValueError('Whole source manifest')
    mf = parse(raw); actual = {}; total = len(raw)
    for name, spec in mf['files'].items():
        p = Path(name)
        if p.is_absolute() or '..' in p.parts: raise ValueError('Relative source member')
        body = read(root / p, spec); total += len(body); actual[name] = pin(body)
        if total > 256 << 10: raise ValueError('Bounded source closure')
    if {p.relative_to(root).as_posix() for p in root.rglob('*.py')} != {
            n for n in mf['files'] if n.endswith('.py')}:
        raise ValueError('No unmanifested Python source')
    return {'manifest': pin(raw), 'files': actual}


class Writer:
    def __init__(self, root): self.root, self.files, self.total = root, {}, 0
    def raw(self, name, body):
        p = Path(name)
        if p.is_absolute() or '..' in p.parts or name in self.files: raise ValueError('Create-only evidence')
        if len(body) > 1 << 20 or len(self.files) >= 256 or self.total + len(body) > 8 << 20:
            raise ValueError('Complete evidence cap, no truncation')
        dest = self.root / p
        if not dest.parent.exists():
            dest.parent.mkdir(); sync(dest.parent); sync(dest.parent.parent)
        with dest.open('xb') as f: f.write(body); f.flush(); os.fsync(f.fileno())
        sync(dest.parent); self.files[name] = pin(body); self.total += len(body)
        if read(dest, self.files[name]) != body: raise ValueError('Exact durable readback')
        return {'path': str(dest), **self.files[name]}


def archive(writer, output, check):
    path = output / 'ORIGINALS.zip'
    with path.open('xb') as raw:
        with zipfile.ZipFile(raw, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
            for name, wanted in sorted(writer.files.items()):
                check(); body = read(writer.root / name, wanted)
                z.writestr(name, body)
                if raw.tell() > 9 << 20: raise ValueError('ZIP cap')
        raw.flush(); os.fsync(raw.fileno())
    sync(output); check(); body = read(path, cap=9 << 20)
    with zipfile.ZipFile(path) as z:
        if len(z.infolist()) != len(writer.files) or set(z.namelist()) != set(writer.files):
            raise ValueError('Whole ZIP members')
        for info in z.infolist():
            check(); value = z.read(info)
            if pin(value) != writer.files[info.filename]: raise ValueError('Full member SHA/CRC/EOF')
    return {'path': str(path), **pin(body), 'members': len(writer.files), 'passed': True}


def main():
    start = time.monotonic(); closing = None; expired = False
    def hard(*unused): os._exit(124)
    def close(now):
        nonlocal closing
        if closing is None: closing = min(start + 60, now + 20)
        signal.signal(signal.SIGALRM, hard); signal.signal(signal.SIGXCPU, hard)
        left = closing - time.monotonic()
        if left <= 0: hard()
        signal.setitimer(signal.ITIMER_REAL, left)
    def timeout(*unused):
        nonlocal expired
        expired = True; close(time.monotonic())
        raise RuntimeError('Work expired; fixed absolute closing deadline is already armed')
    signal.signal(signal.SIGALRM, timeout); signal.signal(signal.SIGXCPU, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, start + 40 - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    output = writer = result = before = args = None
    error = None; secondary = []; entries = []; archived = None
    def check():
        end = closing if closing is not None else start + 40
        if time.monotonic() >= end:
            if closing is None: timeout()
            hard()
    try:
        p = argparse.ArgumentParser()
        for n in ('root', 'source-sha', 'binding', 'binding-sha', 'output'):
            p.add_argument('--' + n, required=True)
        args = p.parse_args(); root = Path(args.root).resolve(strict=True)
        if root / 'source/run_once.py' != Path(__file__).resolve(): raise ValueError('This exact source entry')
        before = inventory(root, args.source_sha)
        output = Path(args.output)
        if not output.is_absolute() or output.resolve() != output: raise ValueError('Canonical unique output')
        output.mkdir(exist_ok=False); sync(output); sync(output.parent)
        run = output / 'run'; run.mkdir(); sync(run); sync(output); writer = Writer(run)
        raw = read(Path(args.binding)); writer.raw('BINDING.original.json', raw)
        if pin(raw)['sha256'] != args.binding_sha: raise ValueError('Whole actual input SHA')
        value = parse(raw)
        if (set(value) != {'schema', 'source_manifest_sha256', 'normal_key', 'execution_authorized',
                          'actual_native_binding', 'actual_binary'}
                or value['schema'] != 'ndu.encoder-GC.worker-input.v1'
                or value['source_manifest_sha256'] != args.source_sha or value['normal_key'] != KEY
                or value['execution_authorized'] is not True):
            raise ValueError('Actual root-authorized six-command profile')
        writer.raw('REQUEST.json', encoded(vars(args))); writer.raw('SOURCE_BEFORE.json', encoded(before))
        st = os.statvfs(output); free = st.f_bavail * st.f_frsize
        writer.raw('DISK_BEFORE.json', encoded({'free_bytes': free, 'required': 64 << 20}))
        if free < 64 << 20: raise ValueError('Full evidence disk gate')
        binary_pin = value['actual_binary']; binding = value['actual_native_binding']
        if (type(binary_pin) is not dict or set(binary_pin) != {'path', 'bytes', 'sha256'}
                or binary_pin['path'] != binding['binary_path'] or binary_pin['sha256'] != binding['binary_sha256']):
            raise ValueError('Same explicitly new binary descriptor and native binding')
        read(Path(binary_pin['path']), {k: binary_pin[k] for k in ('bytes', 'sha256')}, 16 << 20)
        def retain(label, returned):
            check(); sequence = len(entries) + 1
            body = encoded({'sequence': sequence, 'label': label, 'complete_return': returned})
            if sequence > 64 or len(body) > 65536: raise ValueError('Fixed complete worker record cap')
            file_pin = writer.raw('records/%03d.json' % sequence, body)
            item = {'sequence': sequence, 'label': label, **file_pin}; entries.append(item)
            return {'durable': True, **item}
        from qualify_worker import qualify
        result = qualify(binding, retain=retain, check=check)
        writer.raw('WORKER_RESULT.json', encoded(result))
        if len(entries) != 49: raise ValueError('49 complete records, including 15 native callbacks')
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        math_end = time.monotonic(); close(math_end)
        if writer is not None:
            check()
            if error is not None:
                try: writer.raw('FAILED_PREFIX.json', encoded(error))
                except BaseException as exc: secondary.append({'phase': 'primary', 'error': repr(exc)})
            try:
                check(); after = inventory(root, args.source_sha)
                writer.raw('SOURCE_AFTER.json', encoded(after))
                if after != before: raise ValueError('Source changed')
            except BaseException as exc: secondary.append({'phase': 'source_after', 'error': repr(exc)})
            check(); writer.raw('INDEX.json', encoded({'entries': entries, 'complete': error is None}))
            use = resource.getrusage(resource.RUSAGE_SELF)
            writer.raw('PROCESS.json', encoded({'math_wall_seconds': math_end-start, 'expired': expired,
                'user_cpu_seconds': use.ru_utime, 'system_cpu_seconds': use.ru_stime,
                'max_rss_kib': use.ru_maxrss, 'error': error, 'preservation_errors': secondary,
                'absolute_deadline_seconds': closing-start, 'no_retry': True}))
            try:
                check(); archived = archive(writer, output, check)
                outer = Writer(output); outer.raw('ARCHIVE_REPORT.json', encoded(archived))
            except BaseException as exc: secondary.append({'phase': 'archive', 'error': repr(exc)})
        passed = bool(error is None and not expired and not secondary and result is not None
                      and result['passed'] and len(entries) == 49 and archived and archived['passed'])
        receipt = {'schema': 'ndu.encoder-GC.worker-receipt.v1', 'passed': passed,
            'error': error, 'preservation_errors': secondary, 'archive': archived,
            'elapsed_seconds': time.monotonic()-start, 'absolute_deadline_seconds': closing-start,
            'only_prior_durable_prefix_guaranteed_on_resource_termination': True}
        check()
        if output is not None: Writer(output).raw('RECEIPT.json', encoded(receipt))
        check(); print(json.dumps({'passed': passed, 'records': len(entries), 'key': KEY}, sort_keys=True), flush=True)
        check(); os._exit(0 if passed else 1)


if __name__ == '__main__': main()
