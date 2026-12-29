"""Exact source joins. Actual F provider whole-MF is supplied, never guessed."""
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import eg_contract as R


def pin(raw):
    return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out: raise ValueError('Duplicate JSON key')
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def read(path, expected=None, cap=4 << 20):
    p = Path(path)
    if not p.is_absolute() or p.resolve() != p or p.is_symlink():
        raise ValueError('Canonical regular input/source path')
    with p.open('rb') as f:
        a = os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1 or not 0 <= a.st_size <= cap:
            raise ValueError('Bounded single-link complete file')
        raw = f.read(cap + 1); b = os.fstat(f.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if token(a) != token(b) or len(raw) != a.st_size:
        raise ValueError('Complete stable bytes and EOF')
    if expected is not None and pin(raw) != expected:
        raise ValueError('Exact input/source pin')
    return raw


def descriptor(row, cap=4 << 20):
    if type(row) is not dict or set(row) != {'path', 'bytes', 'sha256'}:
        raise ValueError('Path/full-byte SHA descriptor')
    return read(row['path'], {k: row[k] for k in ('bytes', 'sha256')}, cap)


def inventory(root, source_sha):
    root = Path(root).resolve(strict=True)
    raw = read(root / 'SOURCE_MANIFEST.json')
    if sha256(raw).hexdigest() != source_sha: raise ValueError('Whole source manifest')
    mf = parse(raw); total = len(raw)
    for name, wanted in mf['files'].items():
        p = Path(name)
        if p.is_absolute() or '..' in p.parts: raise ValueError('Relative complete source name')
        body = read(root / p, wanted, 16 << 20); total += len(body)
        if total > 32 << 20: raise ValueError('Bounded complete source closure')
    if {p.relative_to(root).as_posix() for p in root.rglob('*.py')} != {
            n for n in mf['files'] if n.endswith('.py')}:
        raise ValueError('No unmanifested Python code')
    return {'source_manifest_sha256': source_sha, 'members': len(mf['files']), 'bytes': total}


def configure(root, source_sha, projection_root, projection_sha):
    root = Path(root).resolve(strict=True); projection_root = Path(projection_root).resolve(strict=True)
    own = inventory(root, source_sha)
    for path in (root / 'source').glob('*.py'):
        loaded = sys.modules.get(path.stem)
        if loaded is not None and Path(loaded.__file__).resolve() != path:
            raise ValueError('Same-process new caller namespace belongs to another source root')
    hard = root / 'dependencies/hard_gc'
    sys.path.insert(0, str(hard / 'source'))
    import gh_bootstrap
    old = gh_bootstrap.configure(hard, R.HARD_GC_SOURCE)
    reference = root / 'dependencies/projection_reference'
    ref_raw = read(reference / 'SOURCE_MANIFEST.json')
    if sha256(ref_raw).hexdigest() != R.PROJECTION_REFERENCE_SOURCE:
        raise ValueError('Exact inherited projection algorithm manifest')
    ref = parse(ref_raw)
    # The provider wrapper/environment authorization has its own actual MF.
    # All algorithms and typed readers used here remain exactly these bytes.
    keys = tuple('source/' + n + '.py' for n in R.PROJECTION_MODULES)
    keys += tuple('dependencies/encoder/' + n + '.py' for n in R.PROJECTION_HELPERS)
    keys += ('NDU_BOUNDARY_SOURCE_PINS.json',)
    for name in keys:
        read(projection_root / name, ref['files'][name])
    desktop_raw = read(root / 'dependencies/projection_desktop/SOURCE_MANIFEST.json')
    if sha256(desktop_raw).hexdigest() != R.DESKTOP_PROJECTION_REFERENCE_SOURCE:
        raise ValueError('Exact new desktop boundary manifest')
    desktop = parse(desktop_raw)
    read(projection_root / 'source/ep_environment.py', desktop['files']['source/ep_environment.py'])
    read(projection_root / 'source/ep_entry.py', desktop['files']['source/ep_entry.py'])
    for name in R.PROJECTION_MODULES:
        prev = sys.modules.get(name)
        if prev is not None and Path(prev.__file__).resolve() != projection_root / 'source' / (name + '.py'):
            raise ValueError('Projection reader namespace belongs to another provider')
    sys.path.insert(0, str(projection_root / 'source'))
    bootstrap = importlib.import_module('ep_bootstrap')
    _, _, actual = bootstrap.admit(projection_root, projection_sha)
    sys.dont_write_bytecode = True
    return {'own': own, 'hard_GC': old, 'projection_actual_manifest': actual,
        'projection_algorithm_members_equal_to_reference': keys,
        'projection_environment': 'exact declared desktop boundary; actual complete provider MF and controls require independent root admission',
        'projection_reference_not_used_as_actual_provider_identity': True}
