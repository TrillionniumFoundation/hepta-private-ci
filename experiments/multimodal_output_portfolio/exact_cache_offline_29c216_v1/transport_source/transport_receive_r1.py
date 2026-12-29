"""Pack or receive exactly the 75 public range results, without HTTP or installs."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import tarfile
import time

AI = Path('/home/qq/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3')
DESKTOP = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3')
PLAN_PIN = {'bytes': 50619, 'sha256': 'c2f20052f2dd3c47b513028b8c450b279249b0e8364bd8562a8070de946823aa'}
WORKER_PIN = {'bytes': 17351, 'sha256': '65bb6e4f8e11600eb245cb4157ba1fcbbd21521a9df451e74fd7a45bc3292c94'}
BODY_BYTES = 226687266
MAX_TAR = 300 << 20


def need(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def parse(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def token(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_uid, s.st_nlink)


class Budget:
    def __init__(self):
        self.start = time.monotonic()
        self.deadline = self.start + 120
        self.closing = False
        signal.signal(signal.SIGALRM, self.expire)
        signal.signal(signal.SIGXCPU, self.expire)
        signal.setitimer(signal.ITIMER_REAL, 120)
        resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
        resource.setrlimit(resource.RLIMIT_CPU, (60, 70))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_TAR, MAX_TAR))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

    def hard(self, *args):
        os._exit(124)

    def close(self):
        if not self.closing:
            self.closing = True
            self.deadline = min(self.start + 150, time.monotonic() + 30)
        signal.signal(signal.SIGALRM, self.hard)
        signal.signal(signal.SIGXCPU, self.hard)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, self.deadline - time.monotonic()))
        self.check()

    def expire(self, *args):
        self.close()
        raise TimeoutError('Original transport work deadline')

    def check(self):
        if time.monotonic() >= self.deadline:
            self.hard() if self.closing else self.expire()


def safe(path):
    need(path.is_absolute() and path.resolve() == path
         and not any(p.is_symlink() for p in (path, *path.parents)), 'Canonical non-symlink path')


def read(path, cap, check, collect=True):
    check()
    safe(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and 0 <= before.st_size <= cap,
             'Bounded owned single-link regular file')
        chunks, size, digest = [], 0, hashlib.sha256()
        while True:
            check()
            data = os.read(fd, min(65536, cap - size + 1))
            if not data:
                break
            size += len(data)
            need(size <= before.st_size <= cap, 'Complete bounded bytes')
            digest.update(data)
            if collect:
                chunks.append(data)
        need(size == before.st_size and token(before) == token(os.fstat(fd))
             == token(path.lstat()), 'Stable descriptor, path and EOF')
        return (b''.join(chunks) if collect else None,
                {'bytes': size, 'sha256': digest.hexdigest()}, list(token(before)))
    finally:
        os.close(fd)


def syncdir(path, check):
    check()
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    check()


def sync_original(path, cap, check):
    check()
    safe(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and 0 <= before.st_size <= cap,
             'Owned bounded original before durability publication')
        os.fsync(fd)
        need(token(before) == token(os.fstat(fd)) == token(path.lstat()),
             'Same original inode through fsync')
    finally:
        os.close(fd)
    syncdir(path.parent, check)
    return list(token(before))


def create(path, raw, check):
    check()
    safe(path)
    need(path.parent.is_dir(), 'Previously claimed parent')
    with path.open('xb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    syncdir(path.parent, check)
    need(read(path, len(raw), check)[0] == raw, 'Whole durable destination readback')


def names():
    return ['segments/segment_%04d/%s' % (i, name)
            for i in range(75)
            for name in ('REQUEST.json', 'RESPONSE.json', 'RESULT.json', 'RECEIPT.json',
                         'segment_%04d.bin' % i)]


def add(tar, name, raw, check):
    check()
    info = tarfile.TarInfo(name)
    info.size, info.mode, info.mtime = len(raw), 0o600, 0
    tar.addfile(info, io.BytesIO(raw))
    check()


def build(output, budget):
    raw_plan, observed, _ = read(AI / 'frozen/data/FIXED_RANGE_PLAN.json', PLAN_PIN['bytes'], budget.check)
    need(observed == PLAN_PIN, 'Original fixed download plan')
    _, worker, _ = read(AI / 'frozen/source/range_worker.py', WORKER_PIN['bytes'], budget.check)
    need(worker == WORKER_PIN, 'Original fixed worker source')
    plan = parse(raw_plan)
    need(len(plan['segments']) == 75 and sum(s['bytes'] for s in plan['segments']) == BODY_BYTES,
         'All 75 exact public bodies')
    rows, total_body = {}, 0
    archive = output / 'SEGMENTS.original.tar'
    with archive.open('xb') as stream:
        try:
            with tarfile.open(fileobj=stream, mode='w', format=tarfile.USTAR_FORMAT) as tar:
                for i, segment in enumerate(plan['segments']):
                    need(segment['segment_id'] == i, 'Fixed segment order')
                    folder = AI / 'segments' / ('segment_%04d' % i)
                    expected_names = ['REQUEST.json', 'RESPONSE.json', 'RESULT.json', 'RECEIPT.json', 'segment_%04d.bin' % i]
                    need({p.name for p in folder.iterdir()} == set(expected_names), 'Only five original segment files')
                    data = {}
                    for name in expected_names:
                        body, observed, version = read(folder / name, 4 << 20 if name.endswith('.bin') else 65536, budget.check)
                        rel = (folder / name).relative_to(AI).as_posix()
                        rows[rel] = {**observed, 'source_path': str(folder / name), 'source_token': version}
                        data[name] = body
                    result, receipt = parse(data['RESULT.json']), parse(data['RECEIPT.json'])
                    need(result['passed'] is True and receipt['passed'] is True and result['errors'] == []
                         and result['segment_id'] == i and result['segment'] == segment
                         and result['response_eof'] is True and result['pending_unwritten_bytes'] == 0
                         and result['http_initial_requests'] == 1 and result['retry_count'] == 0,
                         'Saved successful exact segment, without replay')
                    need(result['source_before'] == result['source_after'] == WORKER_PIN
                         and result['plan_before'] == result['plan_after'] == PLAN_PIN,
                         'Same original worker and plan')
                    body_pin = {'path': str(folder / expected_names[-1]), **pin(data[expected_names[-1]])}
                    need(result['body'] == receipt['body'] == body_pin and body_pin['bytes'] == segment['bytes'],
                         'Every complete body matches the original actual return')
                    total_body += body_pin['bytes']
                    for name in expected_names:
                        add(tar, (folder / name).relative_to(AI).as_posix(), data[name], budget.check)
                need(list(rows) == names() and total_body == BODY_BYTES, 'Exact complete 375-member payload')
                manifest = {'schema': 'ndu.public-range-transport-manifest.v1', 'files': rows,
                    'source_host': 'ai395', 'source_root': str(AI), 'receiver_host': 'desktop',
                    'receiver_root': str(DESKTOP), 'body_bytes': total_body, 'plan': PLAN_PIN,
                    'worker': WORKER_PIN, 'normal_validation_is_separate_assembly_gate': True}
                raw_manifest = canonical(manifest)
                need(len(raw_manifest) <= 2 << 20, 'Finite manifest')
                add(tar, 'TRANSFER_MANIFEST.json', raw_manifest, budget.check)
        finally:
            stream.flush()
            os.fsync(stream.fileno())
    syncdir(output, budget.check)
    create(output / 'TRANSFER_MANIFEST.json', raw_manifest, budget.check)
    _, tar_pin, version = read(archive, MAX_TAR, budget.check, collect=False)
    need(read(AI / 'frozen/data/FIXED_RANGE_PLAN.json', PLAN_PIN['bytes'], budget.check)[1] == PLAN_PIN
         and read(AI / 'frozen/source/range_worker.py', WORKER_PIN['bytes'], budget.check)[1] == WORKER_PIN,
         'Frozen transport inputs remained unchanged')
    return {'archive': {'path': str(archive), **tar_pin}, 'archive_token': version,
        'manifest': {'path': str(output / 'TRANSFER_MANIFEST.json'), **pin(raw_manifest)},
        'payload_members': 375, 'archive_members': 376, 'body_bytes': total_body}


def receive(args, output, budget):
    archive = DESKTOP / 'incoming/SEGMENTS.original.tar'
    wanted = {'bytes': args.tar_bytes, 'sha256': args.tar_sha256}
    need(type(args.tar_bytes) is int and 0 < args.tar_bytes <= MAX_TAR
         and re.fullmatch('[0-9a-f]{64}', args.tar_sha256 or '')
         and re.fullmatch('[0-9a-f]{64}', args.manifest_sha256 or ''), 'Explicit actual whole transport pins')
    for parent in (DESKTOP / 'segments', DESKTOP):
        safe(parent)
        need(parent.is_dir() and parent.stat().st_uid == os.geteuid(), 'Owned claimed directory hierarchy')
        syncdir(parent, budget.check)
    durable = sync_original(archive, MAX_TAR, budget.check)
    _, actual, initial = read(archive, MAX_TAR, budget.check, collect=False)
    need(actual == wanted and durable == initial, 'Same durable complete received archive SHA')
    written = []
    with tarfile.open(archive, 'r:') as tar:
        members = tar.getmembers()
        need(len(members) == 376 and [x.name for x in members] == names() + ['TRANSFER_MANIFEST.json'],
             'Exact finite regular TAR namespace and order')
        need(all(x.isfile() and not x.issparse() and not x.pax_headers and x.mode == 0o600
                 and 0 <= x.size <= (4 << 20) for x in members), 'Only bounded original regular members')
        m = members[-1]
        need(m.size <= 2 << 20, 'Manifest cap before read')
        stream = tar.extractfile(m)
        raw_manifest = stream.read((2 << 20) + 1)
        need(len(raw_manifest) == m.size and pin(raw_manifest)['sha256'] == args.manifest_sha256,
             'Complete actual source manifest')
        manifest = parse(raw_manifest)
        need(manifest['schema'] == 'ndu.public-range-transport-manifest.v1'
             and manifest['source_host'] == 'ai395' and manifest['source_root'] == str(AI)
             and manifest['receiver_host'] == 'desktop' and manifest['receiver_root'] == str(DESKTOP)
             and manifest['body_bytes'] == BODY_BYTES and manifest['plan'] == PLAN_PIN
             and manifest['worker'] == WORKER_PIN and set(manifest['files']) == set(names()),
             'Original public source and receiver boundaries')
        for member in members[:-1]:
            budget.check()
            spec = manifest['files'][member.name]
            stream = tar.extractfile(member)
            raw = stream.read((4 << 20) + 1)
            need(len(raw) == member.size and pin(raw) == {k: spec[k] for k in ('bytes', 'sha256')}
                 and spec['source_path'] == str(AI / member.name), 'Full member bytes, SHA and declared source')
            destination = DESKTOP / member.name
            create(destination, raw, budget.check)
            written.append({'path': str(destination), **pin(raw)})
    _, after, final = read(archive, MAX_TAR, budget.check, collect=False)
    need(after == wanted and initial == final and len(written) == 375, 'Whole received archive unchanged')
    create(output / 'TRANSFER_MANIFEST.json', raw_manifest, budget.check)
    create(output / 'RECEIVED_FILES.json', canonical(written), budget.check)
    return {'archive': {'path': str(archive), **wanted}, 'manifest': pin(raw_manifest),
            'written_members': 375, 'body_bytes': BODY_BYTES, 'whole_wheel_admission': False}


def main():
    os.umask(0o077)
    budget = Budget()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('build', 'receive'))
    parser.add_argument('--tar-bytes', type=int)
    parser.add_argument('--tar-sha256')
    parser.add_argument('--manifest-sha256')
    args = parser.parse_args()
    root = AI if args.mode == 'build' else DESKTOP
    output = root / ('transport_bundle_v1' if args.mode == 'build' else 'transport_receive_v1')
    claimed = False
    result = {'schema': 'ndu.public-range-transport-result.v1', 'mode': args.mode,
              'passed': False, 'HTTP_calls': 0, 'model_calls': 0, 'install_commands': 0}
    try:
        safe(root)
        need(root.is_dir() and root.stat().st_uid == os.geteuid() and not output.exists(), 'New owned output')
        output.mkdir(mode=0o700)
        syncdir(root, budget.check)
        claimed = True
        result.update(build(output, budget) if args.mode == 'build' else receive(args, output, budget))
        result['passed'] = True
    except BaseException as exc:
        budget.close()
        result['passed'] = False
        result['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    budget.close()
    result['passed'] = result['passed'] is True and result.get('error') is None
    result['elapsed_seconds'] = time.monotonic() - budget.start
    if claimed:
        create(output / 'RESULT.original.json', canonical(result), budget.check)
    print(json.dumps(result, sort_keys=True), flush=True)
    budget.check()
    os._exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
