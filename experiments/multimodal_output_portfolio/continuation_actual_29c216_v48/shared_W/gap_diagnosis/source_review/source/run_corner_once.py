"""One explicitly new interval corner, fixed work/closing caps, root-only use.

No call is made on import. This is not the missing actual trial-to-literal
extractor. Its two literal inputs require independent saved-data origin review.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'source'))
from counterfactual import evaluate_corner, CORNERS

WORK, CLOSE, TOTAL = 600, 120, 720
RECORD_BYTES, META_BYTES, ARCHIVE_BYTES = 320 << 20, 4 << 20, 328 << 20
MAX_FILES = 512


class WorkExpired(BaseException):
    pass


class Budget:
    def __init__(self):
        self.entry = time.monotonic()
        self.closing = False
        self.deadline = self.entry + WORK
        signal.signal(signal.SIGALRM, self.expired)
        self.arm()

    def arm(self):
        left = self.deadline - time.monotonic()
        if left <= 0:
            self.expired(None, None)
        signal.setitimer(signal.ITIMER_REAL, left)

    def close(self):
        if not self.closing:
            self.deadline = min(self.entry + TOTAL, time.monotonic() + CLOSE)
            self.closing = True
        self.arm()

    def expired(self, *_):
        if self.closing:
            os._exit(124)
        # Arm the immutable hard closing deadline BEFORE exception unwinding.
        self.close()
        raise WorkExpired('Fixed600 second corner work interval expired')

    def check(self):
        if time.monotonic() >= self.deadline:
            self.expired(None, None)


def pin(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode('ascii')


def read(path, cap, budget):
    budget.check()
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
        raise ValueError('Bounded single-link regular source/input')
    with path.open('rb') as f:
        body = f.read(cap + 1)
        if f.read(1):
            raise ValueError('Exact EOF')
    def identity(s):
        return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
                s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if len(body) > cap or identity(path.lstat()) != identity(before):
        raise ValueError('Complete stable source/input read')
    budget.check()
    return body


def source_inventory(expected, budget):
    raw = read(ROOT / 'SOURCE_MANIFEST.json', 1 << 20, budget)
    if pin(raw)['sha256'] != expected:
        raise ValueError('Exact frozen new caller source')
    files = json.loads(raw)['files']
    actual = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() or p.is_symlink()}
    if actual != set(files) | {'SOURCE_MANIFEST.json'}:
        raise ValueError('All and only the source closure')
    for name, wanted in files.items():
        if pin(read(ROOT / name, 2 << 20, budget)) != wanted:
            raise ValueError('Whole exact source file: ' + name)
    return {'manifest': pin(raw), 'files': files}


class Sink:
    def __init__(self, output, budget):
        self.budget, self.root, self.records = budget, output / 'run', []
        self.total = 0
        if output.exists() or ROOT == output or ROOT in output.parents:
            raise ValueError('New output namespace outside frozen source')
        output.parent.resolve(strict=True)
        output.mkdir(mode=0o700)
        self.sync(output.parent); self.sync(output)
        self.root.mkdir(mode=0o700); self.sync(output)
        (self.root / 'records').mkdir(mode=0o700); self.sync(self.root)

    def sync(self, path):
        self.budget.check()
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def put(self, relative, raw, cap):
        self.budget.check()
        if type(raw) is not bytes or len(raw) > cap:
            raise ValueError('Fixed complete-file byte cap')
        path = self.root / relative
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            at = 0
            while at < len(raw):
                self.budget.check()
                n = os.write(fd, raw[at:at + 65536])
                if n <= 0:
                    raise OSError('No write progress')
                at += n
            os.fsync(fd)
        finally:
            os.close(fd)
        self.sync(path.parent)
        if read(path, cap, self.budget) != raw:
            raise OSError('Complete saved original byte readback')
        return pin(raw)

    def retain(self, sequence, label, raw):
        if sequence != len(self.records) or len(self.records) >= 300 or self.total + len(raw) > RECORD_BYTES:
            raise ValueError('Ordered bounded complete mathematical returns')
        name = 'records/%03d.original' % sequence
        saved = self.put(name, raw, 4 << 20)
        self.records.append({'sequence': sequence, 'label': label, 'file': name, **saved})
        self.total += len(raw)
        return {'sequence': sequence, **saved, 'durable': True}


def archive(output, sink, budget):
    paths = sorted(p for p in sink.root.rglob('*') if p.is_file() or p.is_symlink())
    if len(paths) > MAX_FILES or sum(p.lstat().st_size for p in paths) > RECORD_BYTES + META_BYTES:
        raise ValueError('Complete archive namespace/byte envelope')
    destination = output / 'ORIGINALS.zip'
    with zipfile.ZipFile(destination, 'x', zipfile.ZIP_STORED) as z:
        for path in paths:
            budget.check()
            name = path.relative_to(sink.root).as_posix()
            if len(name.encode()) > 1024:
                raise ValueError('Bounded archive path')
            body = read(path, 4 << 20, budget)
            z.writestr(name, body)
    budget.check()
    if destination.stat().st_size > ARCHIVE_BYTES:
        raise ValueError('Complete STORED archive cap')
    fd = os.open(destination, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    sink.sync(output)
    h = hashlib.sha256()
    with destination.open('rb') as f:
        while True:
            budget.check(); part = f.read(65536)
            if not part:
                break
            h.update(part)
    with zipfile.ZipFile(destination) as z:
        if z.namelist() != [p.relative_to(sink.root).as_posix() for p in paths]:
            raise ValueError('Complete original archive member order')
        for path in paths:
            budget.check(); name = path.relative_to(sink.root).as_posix()
            if z.read(name) != read(path, 4 << 20, budget):
                raise ValueError('Full CRC/EOF/byte equality after archive')
    return {'path': str(destination), 'bytes': destination.stat().st_size,
            'sha256': h.hexdigest(), 'members': len(paths), 'full_readback': True}


def main():
    budget = Budget()
    resource.setrlimit(resource.RLIMIT_CPU, (480, 600))
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser()
    for name in ('source-sha', 'baseline', 'baseline-sha', 'trial', 'trial-sha', 'origin', 'origin-sha', 'output'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--corner', choices=CORNERS, required=True)
    args = parser.parse_args()
    sink = None; error = None; secondary = []; result = None; archived = None; before = None
    inputs = {}
    try:
        before = source_inventory(args.source_sha, budget)
        output = Path(args.output)
        if not output.is_absolute() or output.parent.resolve(strict=True) != output.parent:
            raise ValueError('Canonical existing output parent')
        free = os.statvfs(output.parent)
        if free.f_bavail * free.f_frsize < 800 << 20:
            raise ValueError('At least800 MiB free for complete originals plus STORED archive')
        sink = Sink(output, budget)
        sink.put('SOURCE_BEFORE.json', encoded(before), 1 << 20)
        for kind in ('baseline', 'trial', 'origin'):
            path = Path(getattr(args, kind))
            raw = read(path, (4 << 20) if kind != 'origin' else (64 << 10), budget)
            if pin(raw)['sha256'] != getattr(args, kind + '_sha'):
                raise ValueError('Root-bound complete ' + kind + ' original')
            inputs[kind] = (path, raw)
        origin = json.loads(inputs['origin'][1])
        if (origin.get('schema') != 'ndu.shared-W.corner-origin-review.v1'
                or origin.get('independent_saved_origin_review_completed') is not True
                or origin.get('new_model_native_codec_target_calls') != 0
                or any(origin.get(name) is not True for name in (
                    'same_original_target_law_and_terminal_definitions',
                    'same_ordered_two_observations', 'same_fee_values_and_positions'))
                or origin.get('baseline_input') != pin(inputs['baseline'][1])
                or origin.get('trial_input') != pin(inputs['trial'][1])):
            raise ValueError('Mandatory independent literal-origin admission; no generated default PASS')
        sink.put('ORIGIN_REVIEW.original.json', inputs['origin'][1], 64 << 10)
        result = evaluate_corner(inputs['baseline'][1], inputs['trial'][1], args.corner,
                                 retain=sink.retain, guard=budget.check)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        work_end = time.monotonic(); budget.close()
        if sink is not None:
            for name, operation in (
                ('failure', lambda: sink.put('ERROR.json', encoded(error), META_BYTES) if error else None),
                ('index', lambda: sink.put('RECORD_INDEX.json', encoded(sink.records), META_BYTES)),
                ('source_after', lambda: sink.put('SOURCE_AFTER.json', encoded(source_inventory(args.source_sha, budget)), 1 << 20))):
                budget.check()
                try:
                    operation()
                except BaseException as exc:
                    secondary.append({'phase': name, 'error': repr(exc)})
            try:
                for path, original in inputs.values():
                    if read(path, 4 << 20, budget) != original:
                        raise ValueError('Actual input changed during evaluation')
                usage = resource.getrusage(resource.RUSAGE_SELF)
                sink.put('PROCESS.json', encoded({'error': error, 'preservation_errors': secondary,
                    'corner': args.corner, 'records': len(sink.records), 'record_bytes': sink.total,
                    'measured_F64_seconds': {'work_wall': work_end - budget.entry,
                                            'user_CPU': usage.ru_utime, 'system_CPU': usage.ru_stime},
                    'maxRSS_KiB': usage.ru_maxrss, 'deadline_seconds': budget.deadline - budget.entry,
                    'new_model_native_codec_target_calls': 0}), META_BYTES)
                archived = archive(Path(args.output), sink, budget)
            except BaseException as exc:
                secondary.append({'phase': 'closing', 'error': repr(exc)})
        passed = error is None and not secondary and result is not None and archived is not None
        receipt = {'schema': 'ndu.shared-W.corner-receipt.v1', 'passed': passed, 'corner': args.corner,
            'source_manifest_sha256': args.source_sha, 'archive': archived, 'error': error,
            'preservation_errors': secondary, 'candidate_adoption': False,
            'hard_CPU_or_wall_deadline_promises_only_prior_durable_prefix': True}
        if sink is not None:
            budget.check(); sink.put('RECEIPT.json', encoded(receipt), META_BYTES)
        budget.check(); sys.stdout.buffer.write(encoded(receipt)); sys.stdout.buffer.flush()
        budget.check(); os._exit(0 if passed else 1)


if __name__ == '__main__':
    main()
