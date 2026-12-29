"""Exact small new source plus the complete separately installed B R1 parent."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import ascii94_contract as R


def pin(raw): return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}

def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result: raise ValueError('Duplicate JSON key')
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def read(path, expected=None, cap=4 << 20):
    p = Path(path)
    if not p.is_absolute() or p.resolve() != p or p.is_symlink():
        raise ValueError('Canonical complete path')
    fd = os.open(p, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1 or not 0 <= a.st_size <= cap:
            raise ValueError('Regular single-link bounded original')
        chunks = bytearray()
        while len(chunks) <= cap:
            b = os.read(fd, min(1 << 20, cap + 1 - len(chunks)))
            if not b: break
            chunks.extend(b)
        z = os.fstat(fd)
    finally: os.close(fd)
    identity = lambda s: (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    raw = bytes(chunks)
    if identity(a) != identity(z) or len(raw) != a.st_size or len(raw) > cap:
        raise ValueError('Stable full original through EOF')
    if expected is not None and pin(raw) != expected: raise ValueError('Full original pin')
    return raw


def descriptor(value, cap=4 << 20):
    if type(value) is not dict or set(value) != {'path','bytes','sha256'}:
        raise ValueError('Exact file descriptor')
    return read(value['path'], {k:value[k] for k in ('bytes','sha256')}, cap)


def inventory(root, expected):
    root = Path(root)
    if not root.is_absolute() or root.resolve(strict=True) != root:
        raise ValueError('Canonical source root')
    raw = read(root/'SOURCE_MANIFEST.json')
    if pin(raw)['sha256'] != expected: raise ValueError('Whole frozen manifest')
    files = parse(raw)['files']; total = len(raw)
    if type(files) is not dict or not 1 <= len(files) <= 768: raise ValueError('Bounded source files')
    for n, p in files.items():
        rel = Path(n)
        if rel.is_absolute() or '..' in rel.parts or rel.as_posix() != n:
            raise ValueError('Canonical relative source name')
        total += len(read(root/rel, p, 16 << 20))
        if total > 32 << 20: raise ValueError('Complete source byte cap')
    if {p.relative_to(root).as_posix() for p in root.rglob('*.py')} != {n for n in files if n.endswith('.py')}:
        raise ValueError('No unmanifested Python source')
    return {'source_manifest_sha256': expected, 'members': len(files), 'bytes': total}


def configure(root, source_sha, parent_root, projection_root, projection_sha):
    own = inventory(root, source_sha); root = Path(root); parent = Path(parent_root)
    if projection_sha != R.PROVIDER_SOURCE: raise ValueError('Actual successful original V5 F only')
    raw = read(parent/'SOURCE_MANIFEST.json')
    if pin(raw)['sha256'] != R.PARENT_RETENTION_SOURCE: raise ValueError('Exact complete B R1 parent')
    files = parse(raw)['files']
    # Verify both bootstrap files before importing them. The inherited configure
    # then verifies all607 parent files and the actual full provider/engine.
    for name in ('tl_sources','tl_contract'):
        path = parent/'source'/(name+'.py'); read(path, files['source/'+name+'.py'])
        loaded = sys.modules.get(name)
        if loaded is not None and Path(loaded.__file__).resolve() != path:
            raise ValueError('Parent bootstrap namespace from another installation')
    for p in (root/'source').glob('*.py'):
        loaded = sys.modules.get(p.stem)
        if loaded is not None and Path(loaded.__file__).resolve() != p:
            raise ValueError('New caller namespace from another installation')
    sys.path.insert(0, str(parent/'source'))
    import tl_sources
    inherited = tl_sources.configure(parent, R.PARENT_RETENTION_SOURCE, projection_root, projection_sha)
    sys.path.insert(0, str(root/'source')); sys.dont_write_bytecode = True
    return {'own': own, 'complete_parent': inherited, 'parent_root': str(parent),
            'new_candidate_invocations_in_source_admission': 0}
