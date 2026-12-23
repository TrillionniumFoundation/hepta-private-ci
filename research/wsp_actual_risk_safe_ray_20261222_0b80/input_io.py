"""Bounded closed-domain original-byte reader for saved own-law inputs."""
from pathlib import Path
import hashlib
import json
import math
import os
import re
import stat
import zlib


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def unique(raw):
    need(type(raw) is bytes and len(raw) <= 16 << 20, 'bounded JSON bytes')
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def integer(text):
        need(len(text.lstrip('-')) <= 4933, 'bounded JSON integer')
        return int(text)
    def floating(text):
        result = float(text)
        need(math.isfinite(result), 'finite JSON float')
        return result
    return json.loads(raw, object_pairs_hook=pairs, parse_int=integer, parse_float=floating,
                      parse_constant=lambda _: need(False, 'nonfinite JSON constant'))


def read(ref, allowed, log):
    need(type(ref['bytes']) is int and 0 <= ref['bytes'] <= 4 << 20 and
         re.fullmatch('[0-9a-f]{64}', ref['sha256']), 'complete bounded file identity')
    path = Path(ref['path'])
    need(path.is_absolute() and '..' not in path.parts and str(path) in allowed, 'closed absolute path')
    for parent in (path, *path.parents):
        need(not parent.is_symlink(), 'no input symlink')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == ref['bytes'], 'regular exact extent')
        chunks, left = [], before.st_size
        while left:
            part = os.read(fd, min(left, 65536))
            need(bool(part), 'complete input read')
            chunks.append(part)
            left -= len(part)
        after = os.fstat(fd)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        need(all(getattr(before, key) == getattr(after, key) for key in fields), 'stable input descriptor')
    finally:
        os.close(fd)
    raw = b''.join(chunks)
    need(pin(raw) == {key: ref[key] for key in ('bytes', 'sha256')}, 'full input bytes/SHA')
    need(len(log) < 1024, 'fixed read count cap')
    log.append(dict(path=str(path), **pin(raw)))
    return raw


def expand(raw):
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    data = decoder.decompress(raw, (16 << 20) + 1)
    need(len(data) <= 16 << 20 and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail, 'one bounded complete gzip member')
    return data
