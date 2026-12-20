"""Immutable bounded I/O and root release checks. No scientific work on import."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import os
import stat
import sys
import zipfile


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    from fractions import Fraction
    def encode(v):
        if isinstance(v, Fraction):
            return str(v)
        raise TypeError(type(v).__name__)
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=False, allow_nan=False, default=encode)+'\n').encode()


def parse(raw):
    def pairs(items):
        d = {}
        for key, value in items:
            need(key not in d, 'duplicate JSON key')
            d[key] = value
        return d
    def bad(value):
        raise ValueError('nonfinite JSON: '+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def read_pin(pin, cap=64*1024**2):
    need(type(pin['bytes']) is int and 0 <= pin['bytes'] <= cap, 'bounded pinned byte extent')
    path = Path(pin['path'])
    need(path.is_absolute(), 'absolute pinned path')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == pin['bytes'], 'regular single-link pinned input')
        with os.fdopen(fd, 'rb', closefd=False) as f:
            raw = f.read(pin['bytes']+1)
        after = os.fstat(fd)
        current = os.stat(path, follow_symlinks=False)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink')
        need(all(getattr(before, k) == getattr(after, k) == getattr(current, k)
                 for k in fields), 'stable full file and path version')
    finally:
        os.close(fd)
    need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'complete pinned file identity')
    return raw


def load_json(pin, expanded_cap=128*1024**2):
    raw = read_pin(pin)
    if pin['path'].endswith('.gz'):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
            raw = f.read(expanded_cap+1)
        need(len(raw) <= expanded_cap, 'expanded JSON byte limit')
    return parse(raw)


def load_npz(np, pin, expected_keys, expanded_cap=64*1024**2):
    raw = read_pin(pin)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        need(len(names) == len(set(names)) and set(names) == {k+'.npy' for k in expected_keys},
             'exact NPZ members')
        need(sum(z.getinfo(n).file_size for n in names) <= expanded_cap, 'expanded NPZ byte limit')
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        result = {k: z[k].copy() for k in expected_keys}
    return result


def identity(path):
    path = Path(path)
    raw = path.read_bytes()
    return {'path': str(path.resolve()), 'bytes': len(raw), 'sha256': sha(raw)}


def save(path, value):
    path = Path(path)
    raw = canonical(value)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    pin = {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}
    need(read_pin(pin) == raw, 'new output full readback')
    return pin


def check_output(root, cap):
    root = Path(root)
    total, count = 0, 0
    if root.exists():
        for p in root.rglob('*'):
            s = p.lstat()
            need(not stat.S_ISLNK(s.st_mode), 'output contains no symlinks')
            if stat.S_ISREG(s.st_mode):
                total += s.st_size
                count += 1
            else:
                need(stat.S_ISDIR(s.st_mode), 'regular output file or directory')
    need(total <= cap, 'complete output byte budget')
    return {'files': count, 'bytes': total, 'cap': cap}


def bind_manifests(protocol):
    for key in ('catalog_pin', 'runtime_profile_pin', 'artificial_test_pin',
                'mathematical_contract_pin', 'acceptance_amendment_pin', 'implementation_method_pin'):
        read_pin(protocol[key])
    source = load_json(protocol['source_manifest_pin'])
    inputs = load_json(protocol['input_manifest_pin'])
    seen = {}
    for kind, rows in (('source', source['files']), ('input', inputs['files'])):
        for name, pin in rows.items():
            key = pin['path']
            if key in seen:
                need(seen[key] == pin, 'same physical dependency has one identity')
            else:
                read_pin(pin)
                seen[key] = pin
    return {'sources': len(source['files']), 'logical_inputs': len(inputs['files']),
            'unique_files': len(seen), 'unique_bytes': sum(p['bytes'] for p in seen.values()),
            'all_verified': True}


def load_protocol(path, expected_sha):
    path = Path(path)
    raw = path.read_bytes()
    need(len(raw) <= 256*1024 and sha(raw) == expected_sha, 'frozen protocol identity')
    p = parse(raw)
    need(p['status'] == 'FROZEN_APPROVED' and p['automatic_retry'] is False,
         'root-approved one-shot event')
    release = load_json(p['root_release_pin'])
    draft = dict(p, status='PREPARED_NOT_RELEASED', root_release_pin=None)
    need(release['status'] == 'APPROVED_ONCE' and release['event_key'] == p['event_key']
         and release['draft_sha256'] == sha(canonical(draft)), 'root binds unchanged draft')
    tests = load_json(p['artificial_test_pin'])
    need(tests['status'] == 'PASSED' and tests['scientific_calls'] == 0 and tests['artificial_cases'] == 16,
         'retained artificial-only qualification')
    source = load_json(p['source_manifest_pin'])['files']
    for name, digest in tests['sources'].items():
        need(source[name]['sha256'] == digest, 'actual source matches retained artificial qualification')
    for pin in source.values():
        read_pin(pin)
    need(str(Path(__file__).resolve()) == source['bound_io.py']['path'], 'actual support origin')
    return p, raw


def bind_runtime(protocol, np, scipy):
    from validation_support import numeric_profile
    import fractions
    import ctypes
    expected = load_json(protocol['runtime_profile_pin'])
    need(str(Path(sys.executable).resolve()) == expected['python_executable']
         and sys.version == expected['python_version'], 'actual Python process identity')
    need(str(Path(fractions.__file__).resolve()) == expected['fractions_origin'], 'actual Fraction source')
    for pin in expected['files'].values():
        read_pin(pin)
    now = numeric_profile(np, scipy)
    need(now == expected['original_numeric_profile'], 'unchanged original NumPy/SciPy/BLAS/FENV profile')
    for name, origin in expected['module_origins'].items():
        import importlib
        mod = importlib.import_module(name)
        need(str(Path(mod.__file__).resolve()) == origin, 'actual numeric module origin: '+name)
    f = ctypes.CDLL(None).fegetround
    f.restype = ctypes.c_int
    need(f() == 0, 'round to nearest remains active')
    return {'profile_sha256': protocol['runtime_profile_pin']['sha256'],
            'files': len(expected['files']), 'original_numeric_profile_matches': True,
            'scope': expected['scope']}


def install_parent_death_guard(expected_parent):
    import ctypes
    import signal
    need(expected_parent > 1 and os.getppid() == expected_parent, 'live exact owner parent')
    libc = ctypes.CDLL(None, use_errno=True)
    need(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0, 'PR_SET_PDEATHSIG')
    need(os.getppid() == expected_parent, 'owner survived guard installation')
