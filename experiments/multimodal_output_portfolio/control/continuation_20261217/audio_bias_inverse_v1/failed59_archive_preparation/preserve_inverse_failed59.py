#!/usr/bin/env python3
"""Preserve 59 saved originals of a failed audio-bias run; no archived code runs."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time
import zipfile

SOURCE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-audio-bias-inverse-failed59-preserve-20261218-v1.py')
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-audio-bias-inverse-20261218-v1/run_01')
OUT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-audio-bias-inverse-failed59-preservation-20261218-v1')
RAW_CAP = ZIP_CAP = 96 << 20
ONE_CAP = 4 << 20
D = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
T0, C0 = time.monotonic(), time.process_time()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'duplicate JSON key')
        result[key] = value
    return result

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))

def stamp(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink]

def limited(kind, soft, hard):
    old = resource.getrlimit(kind)
    new = tuple(min(a, b) if b != resource.RLIM_INFINITY else a for a, b in zip((soft, hard), old))
    resource.setrlimit(kind, new)
    return list(new)

def deadline(_s, _f):
    raise TimeoutError('110 second preservation deadline')

def open_root(path):
    fd = os.open('/', D)
    try:
        for part in path.parts[1:]:
            new = os.open(part, D, dir_fd=fd)
            os.close(fd)
            fd = new
        return fd
    except BaseException:
        os.close(fd)
        raise

def parts(name):
    need(type(name) is str and 0 < len(name) <= 512, 'bounded relative name')
    row = name.split('/')
    need(len(row) <= 8 and all(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}', s) for s in row), 'canonical relative path')
    return row

def read(rootfd, name, pin):
    path = parts(name)
    need(type(pin) is dict and type(pin['bytes']) is int and 0 <= pin['bytes'] <= ONE_CAP, 'single-file cap')
    need(re.fullmatch(r'[0-9a-f]{64}', pin['sha256']) is not None, 'SHA identity')
    fd = os.dup(rootfd)
    try:
        for component in path[:-1]:
            new = os.open(component, D, dir_fd=fd)
            os.close(fd)
            fd = new
        child = os.open(path[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(child, 'rb') as stream:
            before = os.fstat(stream.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == pin['bytes'], 'fixed regular original')
            raw = stream.read(ONE_CAP + 1)
            after = os.fstat(stream.fileno())
            current = os.stat(path[-1], dir_fd=fd, follow_symlinks=False)
        need(stamp(before) == stamp(after) == stamp(current), 'stable original')
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'complete original bytes')
        return raw, stamp(before)
    finally:
        os.close(fd)

def names(rootfd):
    result = set()
    def walk(fd, prefix):
        for name in os.listdir(fd):
            relative = prefix + name
            parts(relative)
            item = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISDIR(item.st_mode):
                child = os.open(name, D, dir_fd=fd)
                try:
                    walk(child, relative + '/')
                finally:
                    os.close(child)
            else:
                need(stat.S_ISREG(item.st_mode) and item.st_nlink == 1, 'only ordinary originals')
                result.add(relative)
                need(len(result) <= 59, 'bounded namespace')
    walk(rootfd, '')
    return result

def main():
    need(len(sys.argv) == 4 and Path(sys.argv[0]) == SOURCE and sha(SOURCE.read_bytes()) == sys.argv[1], 'fixed source')
    need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, 'isolated source invocation')
    mp = {'bytes': int(sys.argv[2]), 'sha256': sys.argv[3]}
    need(mp == {'bytes': 7950, 'sha256': '0bb08a33046c930f7ef71852085eba1eb05a2f15e6c1477806636dbabcb29037'}, 'actual failed-prefix manifest pin')
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 110)
    limits = {'cpu': limited(resource.RLIMIT_CPU, 60, 61), 'fsize': limited(resource.RLIMIT_FSIZE, ZIP_CAP, ZIP_CAP), 'core': limited(resource.RLIMIT_CORE, 0, 0)}
    fd = open_root(ROOT)
    try:
        manifest_raw, mstat = read(fd, 'ARTIFACT_MANIFEST.json', mp)
        manifest = parse(manifest_raw)
        need(manifest['schema'] == 'audio-bias-inverse-artifact-manifest.v1'
             and manifest['manifest_excludes_itself'] is True and manifest['complete'] is False
             and manifest['expected_success_file_count_including_manifest'] == 85,
             'actual manifest records an incomplete scientific run')
        entries = manifest['files']
        need(type(entries) is list and len(entries) == 58
             and all(type(e) is dict and set(e) == {'name', 'bytes', 'sha256'} for e in entries),
             '58 actual saved entries')
        pins = {e['name']: {'bytes': e['bytes'], 'sha256': e['sha256']} for e in entries}
        need(len(pins) == 58 and 'ARTIFACT_MANIFEST.json' not in pins, 'unique original names')
        pins = {**pins, 'ARTIFACT_MANIFEST.json': mp}
        expected = set(pins)
        need(names(fd) == expected, 'complete exact 59-file failed-prefix namespace')
        total = sum(p['bytes'] for p in pins.values())
        need(total == 23352245 <= RAW_CAP and manifest['total_before_manifest'] == total-mp['bytes'],
             'actual saved-prefix bytes, not the 85-file success schedule')
        receipt = parse(read(fd, 'process_receipt.json', pins['process_receipt.json'])[0])
        verification = parse(read(fd, 'verification.json', pins['verification.json'])[0])
        need(receipt['schema'] == 'audio-bias-inverse-single-process-receipt.v1'
             and receipt['complete'] is False and receipt['program_exit_code'] == 1
             and receipt['committed'] is False and receipt['deployment_accepted'] is False
             and receipt['completed_before_receipt'] == [e for e in entries if e['name'] != 'process_receipt.json']
             and receipt['bytes_before_receipt'] == total-mp['bytes']-pins['process_receipt.json']['bytes'],
             'preserve the actual failed scientific receipt and its prefix')
        need(verification['schema'] == 'neural-media-audio-bias-inverse-verification.v1'
             and verification['complete'] is False and verification['program_exit_code'] == 1
             and verification['committed'] is False and verification['deployment_accepted'] is False
             and manifest['verification_sha256'] == pins['verification.json']['sha256'],
             'failed verification is not scientific acceptance')
        OUT.mkdir(mode=0o700, exist_ok=False)
        archive, rows = OUT / 'originals_59_failed_prefix.zip', []
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
            for name in sorted(pins):
                raw, observed = read(fd, name, pins[name])
                zi = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                zi.compress_type, zi.external_attr = zipfile.ZIP_STORED, 0o100600 << 16
                z.writestr(zi, raw, compress_type=zipfile.ZIP_STORED)
                rows.append({'name': name, 'bytes': len(raw), 'sha256': sha(raw), 'stat': observed})
        for row in rows:
            _, observed = read(fd, row['name'], row)
            need(observed == row['stat'], 'original unchanged at final read')
        need(read(fd, 'ARTIFACT_MANIFEST.json', mp) == (manifest_raw, mstat) and names(fd) == expected, 'unchanged full namespace')
        with zipfile.ZipFile(archive) as z:
            need(len(z.infolist()) == 59 and {i.filename for i in z.infolist()} == expected and all(i.compress_type == zipfile.ZIP_STORED for i in z.infolist()) and z.testzip() is None, '59 stored failed-prefix CRCs')
        size = archive.stat().st_size
        need(size == 23360175 <= ZIP_CAP, 'actual STORED ZIP projection and cap')
        h, g = hashlib.sha256(), hashlib.sha1(b'blob ' + str(size).encode() + b'\0')
        with open(archive, 'rb') as stream:
            os.fsync(stream.fileno())
            for block in iter(lambda: stream.read(65536), b''):
                h.update(block)
                g.update(block)
        receipt = {'schema': 'hepta.audio-bias-inverse.failed-prefix-preservation.v1', 'complete': True, 'original_scope': 'all59_saved_failed_prefix_only', 'scientific_complete': False, 'scientific_program_exit_code': 1, 'scientific_committed': False, 'deployment_accepted': False, 'archive_compression': 'ZIP_STORED', 'whole_stream_compression': None, 'source_sha256': sys.argv[1], 'manifest': mp, 'files': rows, 'original_bytes': total, 'archive_bytes': size, 'archive_sha256': h.hexdigest(), 'archive_git_blob': g.hexdigest(), 'limits': limits, 'wall_seconds': time.monotonic()-T0, 'cpu_seconds': time.process_time()-C0, 'peak_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024, 'science_or_archived_code_executed': False, 'codec_rescoring_performed': False, 'resource_snapshot_before_receipt': True}
        with open(OUT / 'receipt.json', 'x', encoding='utf-8') as stream:
            stream.write(json.dumps(receipt, sort_keys=True, separators=(',', ':')) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({k: receipt[k] for k in ('complete', 'archive_bytes', 'archive_sha256', 'original_bytes')}), flush=True)
    finally:
        os.close(fd)

if __name__ == '__main__':
    main()
