"""Closed, bounded reads of explicitly pinned existing output files."""
from pathlib import Path
import hashlib,json,math,os,re,stat,zlib
from gate_support import need

FILE_CAP = 4 << 20
EXPANDED_CAP = 16 << 20


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def identity(ref):
    need(type(ref) is dict and type(ref['bytes']) is int and 0 <= ref['bytes'] <= FILE_CAP and
         type(ref['sha256']) is str and re.fullmatch('[0-9a-f]{64}', ref['sha256']), 'bounded input identity')
    return {key: ref[key] for key in ('bytes', 'sha256')}


def unique(raw):
    need(type(raw) is bytes and len(raw) <= EXPANDED_CAP, 'bounded JSON')
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, 'duplicate JSON key')
            value[key] = item
        return value
    def integer(text):
        need(len(text.lstrip('-')) <= 2500, 'bounded JSON integer')
        return int(text)
    def floating(text):
        value = float(text)
        need(math.isfinite(value), 'finite JSON float')
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_int=integer, parse_float=floating,
        parse_constant=lambda _: need(False, 'nonfinite JSON constant'))


def read(ref, allowed, log, budget):
    expected = identity(ref)
    path = Path(ref['path'])
    need(path.is_absolute() and '..' not in path.parts and str(path) in allowed,
         'explicit fixed input path')
    for part in (path, *path.parents):
        need(not part.is_symlink(), 'no input symlink')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size == expected['bytes'], 'regular exact input extent')
        chunks = []
        remaining = before.st_size
        while remaining:
            budget()
            chunk = os.read(fd, min(remaining, 65536))
            need(bool(chunk), 'complete descriptor input')
            chunks.append(chunk)
            remaining -= len(chunk)
        after = os.fstat(fd)
        keys = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        need(tuple(getattr(before, k) for k in keys) == tuple(getattr(after, k) for k in keys),
             'stable pinned file descriptor')
    finally:
        os.close(fd)
    raw = b''.join(chunks)
    need(pin(raw) == expected, 'complete fixed input bytes')
    need(len(log) < 2048, 'bounded explicit read log')
    log.append(dict(path=str(path), **pin(raw)))
    return raw


def expanded(raw, counts):
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    data = decoder.decompress(raw, EXPANDED_CAP + 1)
    need(len(data) <= EXPANDED_CAP and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail, 'single complete bounded gzip member')
    counts['expanded_bytes'] += len(data)
    need(counts['expanded_bytes'] <= 256 << 20, 'total expanded input budget')
    return data


def manifest(rows):
    need(type(rows) is list and len(rows) <= 2048, 'bounded output manifest')
    result = {}
    for row in rows:
        name = row['name']
        need(type(name) is str and not name.startswith('/') and '..' not in Path(name).parts and
             name not in result, 'unique relative output file')
        result[name] = identity(row)
    return result


def unwrap(value):
    if value.get('structuredContent') is not None:
        return value['structuredContent']
    texts = [row['text'] for row in value['content'] if row['type'] == 'text']
    need(len(texts) == 1, 'single complete original tool text')
    return unique(texts[0].encode())
