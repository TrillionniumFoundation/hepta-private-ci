"""Source/environment/publication gates; original numerical functions untouched."""
from pathlib import Path
import hashlib
import json
import os
import re
import sys
from fixed_io import identity, read_exact, stream_identity, write_new, mkdir_new
from runtime_contract import PROFILE, OPERATION_KEY, LIMITS


def load_manifest(root, expected_sha):
    root = Path(root)
    raw = read_exact(root / 'SOURCE_MANIFEST.json', 1 << 20)
    if identity(raw)['sha256'] != expected_sha:
        raise ValueError('Exact published complete source manifest')
    value = json.loads(raw)
    if value.get('schema') != 'ndu.direct-text.fixed-static15.source-manifest.v1':
        raise ValueError('New source schema')
    actual = {}
    for name, pin in value['files'].items():
        p = Path(name)
        if p.is_absolute() or '..' in p.parts or not name:
            raise ValueError('Relative immutable source member')
        data = read_exact(root / p, 2 << 20, pin)
        actual[name] = identity(data)
    if actual != value['files']:
        raise ValueError('Full source closure')
    names = set()
    entries = 0
    for path in root.rglob('*'):
        entries += 1
        if entries > 4096 or path.is_symlink():
            raise ValueError('Bounded source namespace without symlinks')
        if path.is_dir():
            continue
        names.add(path.relative_to(root).as_posix())
    if names != set(actual) | {'SOURCE_MANIFEST.json'}:
        raise ValueError('No undeclared source or bytecode files')
    return {'manifest': identity(raw), 'files': actual}


def environment(source):
    source = Path(source)
    lock = json.loads((source / 'vendor_parent/bindings/ENVIRONMENT_LOCK.json').read_bytes())
    if (sys.version.split()[0] != lock['version'] or sys.byteorder != lock['byteorder']
            or str(Path(sys.executable).resolve()) != str(Path(lock['python']['path']).resolve())
            or stream_identity(lock['python']['path'], 16 << 20) != {k: lock['python'][k] for k in ('bytes', 'sha256')}):
        raise ValueError('Exact original Python word/runtime lock')
    observed = {}
    for name, pin in lock['dependency_files'].items():
        actual = stream_identity(pin['path'], 32 << 20)
        if actual != {k: pin[k] for k in ('bytes', 'sha256')}:
            raise ValueError('Original numerical dependency file: ' + name)
        observed[name] = dict(actual, path=pin['path'])
    return {'lock': lock, 'python_executable': sys.executable,
            'python_resolved': str(Path(sys.executable).resolve()),
            'selected_dependencies': observed,
            'scope': 'Selected original executable/NumPy lock; not an entire operating-system proof'}


def publication(source, source_sha, publication_path, publication_sha, authorization_path, authorization_sha):
    pr = read_exact(publication_path, 1 << 20)
    au = read_exact(authorization_path, 1 << 20)
    if identity(pr)['sha256'] != publication_sha or identity(au)['sha256'] != authorization_sha:
        raise ValueError('Actual operator control byte identities')
    p, a = json.loads(pr), json.loads(au)
    commit = p.get('source_commit')
    if (p.get('schema') != 'ndu.direct-text.fixed-static15.publication.v1'
            or p.get('publication_verified') is not True or p.get('profile') != PROFILE
            or p.get('source_manifest_sha256') != source_sha
            or type(commit) is not str or re.fullmatch('[0-9a-f]{40}', commit) is None):
        raise ValueError('Root verified actual published new source required')
    if (a.get('schema') != 'ndu.direct-text.fixed-static15.authorization.v1'
            or a.get('execution_authorized') is not True or a.get('profile') != PROFILE
            or a.get('operation_key') != OPERATION_KEY or a.get('source_commit') != commit
            or a.get('source_manifest_sha256') != source_sha
            or a.get('limits') != LIMITS or a.get('fixed_rows') != ['P18_08', 'P31_06']
            or a.get('fixed_mask') != 15 or a.get('no_automatic_retry') is not True
            or a.get('data_bindings_sha256') != identity((Path(source) / 'DATA_BINDINGS.json').read_bytes())['sha256']):
        raise ValueError('This exact once-only fixed dataset/word/profile authorization')
    return {'publication_raw': pr, 'authorization_raw': au, 'publication': p,
            'authorization': a, 'publication_pin': identity(pr), 'authorization_pin': identity(au)}


def preserve_source(source, output, admitted):
    source, output = Path(source), mkdir_new(output)
    directories = {Path('.')}
    for name in ['SOURCE_MANIFEST.json', *sorted(admitted['files'])]:
        p = Path(name)
        for parent in reversed(p.parents):
            if parent not in directories:
                mkdir_new(output / parent)
                directories.add(parent)
        raw = read_exact(source / p, 2 << 20)
        expected = admitted['manifest'] if name == 'SOURCE_MANIFEST.json' else admitted['files'][name]
        if identity(raw) != expected:
            raise ValueError('Source changed before complete preservation')
        write_new(output / p, raw, 2 << 20)
    return {'files': len(admitted['files']) + 1, 'all_original_bytes_preserved': True}


def loaded_numerical_files(source):
    source = Path(source).resolve()
    paths = set()
    for module in tuple(sys.modules.values()):
        path = getattr(module, '__file__', None)
        if not isinstance(path, str):
            continue
        p = Path(path)
        if p.suffix == '.pyc' and p.parent.name == '__pycache__':
            continue
        if str(p).startswith(str(source)) or '/numpy/' in str(p):
            if p.is_file():
                paths.add(str(p.resolve()))
    try:
        maps = Path('/proc/self/maps').read_text()
    except OSError:
        maps = ''
    for line in maps.splitlines():
        parts = line.split()
        if len(parts) >= 6 and parts[-1].startswith('/') and ('.so' in parts[-1] or 'python' in parts[-1]):
            p = Path(parts[-1])
            if p.is_file():
                paths.add(str(p.resolve()))
    if len(paths) > 1024:
        raise ValueError('Bounded actual loaded source/native file inventory')
    return {'files': {name: stream_identity(name, 128 << 20) for name in sorted(paths)},
            'maps_text': maps, 'scope': 'Actual observed loaded files; no claim all were independently prequalified'}
