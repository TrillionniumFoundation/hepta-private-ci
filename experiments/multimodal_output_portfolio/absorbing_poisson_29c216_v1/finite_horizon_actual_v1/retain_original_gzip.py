"""Lossless transfer copy of a completed original ZIP; no scientific imports."""
from pathlib import Path
import gzip
import hashlib
import json
import os
import resource
import stat
import time

SOURCE = Path('/home/qian-qi/work/ndu-absorbing-poisson-finite-horizon-29c21622-20261227-v1/first_finite_horizon_v1.original.zip')
EXPECTED = {'bytes': 24453995, 'sha256': '8c5337b0d313dea41551225c316483dadcee2659194f60945bd398db73674062'}
START = time.monotonic()


def bounded():
    if time.monotonic() - START > 45:
        raise TimeoutError('Lossless transfer wall bound')


def identity(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def main():
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 40))
    dest = SOURCE.with_name(SOURCE.name + '.gz')
    before = SOURCE.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != EXPECTED['bytes']:
        raise ValueError('Pinned ordinary original ZIP required')
    h = hashlib.sha256()
    total = 0
    fd = os.open(SOURCE, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as src, dest.open('xb') as dst:
        if identity(os.fstat(src.fileno())) != identity(before):
            raise ValueError('Original descriptor identity changed')
        with gzip.GzipFile(filename='', mode='wb', fileobj=dst, compresslevel=6, mtime=0) as gz:
            for block in iter(lambda: src.read(65536), b''):
                bounded()
                total += len(block)
                if total > EXPECTED['bytes']:
                    raise ValueError('Original grew')
                h.update(block)
                gz.write(block)
        if {'bytes': total, 'sha256': h.hexdigest()} != EXPECTED or identity(os.fstat(src.fileno())) != identity(before):
            raise ValueError('Original full byte pin changed')
        dst.flush()
        os.fsync(dst.fileno())
    dfd = os.open(SOURCE.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
    restored_hash = hashlib.sha256()
    restored_size = 0
    with gzip.open(dest, 'rb') as stream:
        for block in iter(lambda: stream.read(65536), b''):
            bounded()
            restored_size += len(block)
            if restored_size > EXPECTED['bytes']:
                raise ValueError('Restored expansion exceeds original')
            restored_hash.update(block)
    if {'bytes': restored_size, 'sha256': restored_hash.hexdigest()} != EXPECTED or identity(SOURCE.lstat()) != identity(before):
        raise ValueError('Lossless gzip full roundtrip failed')
    compressed_hash = hashlib.sha256()
    compressed_size = 0
    with dest.open('rb') as stream:
        for block in iter(lambda: stream.read(65536), b''):
            bounded()
            compressed_size += len(block)
            compressed_hash.update(block)
    report = {'passed': True, 'scope': 'lossless transport only', 'original': EXPECTED,
              'original_untouched': True, 'gzip': {'path': str(dest), 'bytes': compressed_size, 'sha256': compressed_hash.hexdigest()},
              'full_gzip_crc_eof_sha_roundtrip': True, 'scientific_model_native_calls': 0,
              'wall_seconds': time.monotonic()-START, 'normal_job': os.environ.get('HEPTA_RUNTIME_JOB_ID')}
    raw = (json.dumps(report, sort_keys=True) + '\n').encode()
    with SOURCE.with_name('first_finite_horizon_v1.TRANSFER_PROCESS.json').open('xb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    print(raw.decode(), end='', flush=True)


if __name__ == '__main__':
    main()
