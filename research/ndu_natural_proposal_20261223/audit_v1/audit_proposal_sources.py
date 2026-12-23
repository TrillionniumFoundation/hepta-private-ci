"""Pin unchanged standard-library readers before any original semantic access."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parent.parent
READER = RESEARCH/'ndu_natural_phase_20261223'/'audit_v1'
READER_MANIFEST = 'NATURAL_AUDIT_SOURCE_MANIFEST.json'
READER_SHA = 'b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
IO_PATH = RESEARCH/'ndu_natural_model_law_20261223'/'law_driver_io.py'
IO_SHA = '7f2f481361e932c864e7086728c5919b686644f338c40d899d7b35f6fa201757'
PROTOCOL_SHA = 'd8995ef74f215e6a27ccaaa4225a8673c94382d9a79121550885b0620211937e'
ORDER = ('audit_bundle', 'audit_codec', 'audit_interval', 'audit_tree', 'audit_batches',
         'audit_bank', 'audit_state')
FORBIDDEN = ('torch', 'numpy', 'scipy', 'mpmath')


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stamp(info):
    return tuple(getattr(info, field) for field in
        ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def original(path, cap):
    path = Path(path).absolute()
    need(path.resolve() == path, 'Canonical original file path without symlink')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= cap,
         'Bounded single-link original source or external binding')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Opened original identity')
        raw = stream.read(cap+1)
    need(len(raw) == before.st_size and stamp(path.lstat()) == stamp(before),
         'Original unchanged during complete byte read')
    return raw, dict(bytes=len(raw), sha256=sha(raw), stat=list(stamp(before)))


def load_module(name, path, raw):
    existing = sys.modules.get(name)
    expected = sha(raw)
    if existing is not None:
        need(getattr(existing, '_proposal_audit_sha256', None) == expected
             and getattr(existing, '__file__', None) == str(path),
             'Do not replace any unbound same-name imported reader')
        return existing
    module = types.ModuleType(name)
    module.__file__ = str(path)
    module._proposal_audit_sha256 = expected
    sys.modules[name] = module
    try:
        exec(compile(raw, str(path), 'exec'), module.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def bootstrap():
    sys.dont_write_bytecode = True
    need(not any(name.split('.')[0] in FORBIDDEN for name in sys.modules),
         'Independent auditor starts without any ML/numerical producer library import')
    io_raw, identity = original(IO_PATH, 262144)
    need(identity['sha256'] == IO_SHA, 'Unchanged complete private output preservation helper')
    return load_module('law_driver_io', IO_PATH, io_raw)


def admit_reader():
    raw, identity = original(READER/READER_MANIFEST, 65536)
    need(identity['sha256'] == READER_SHA, 'Frozen b86 full source identity, not its old complete pass')
    manifest = json.loads(raw)
    need(len(manifest['files']) == 11, 'All eleven inherited reader files')
    words, identities, paths = {'reader/'+READER_MANIFEST:raw}, {'reader/'+READER_MANIFEST:identity}, {}
    paths['reader/'+READER_MANIFEST] = READER/READER_MANIFEST
    for name, item in manifest['files'].items():
        need(type(name) is str and name.endswith('.py') and '/' not in name, 'Fixed reader source basename')
        data, item_identity = original(READER/name, 262144)
        need(set(item) == {'bytes', 'sha256'}
             and item == {key:item_identity[key] for key in item}, 'Every inherited reader source byte')
        key = 'reader/'+name
        words[key], identities[key], paths[key] = data, item_identity, READER/name
    protocol, protocol_identity = original(READER/'COMPLETE_READER_PROTOCOL.json', 65536)
    need(protocol_identity['sha256'] == manifest['protocol']['sha256'] == PROTOCOL_SHA,
         'Unchanged inherited complete-reader protocol')
    key = 'reader/COMPLETE_READER_PROTOCOL.json'
    words[key], identities[key], paths[key] = protocol, protocol_identity, READER/'COMPLETE_READER_PROTOCOL.json'
    return words, identities, paths


def activate_reader(words):
    modules = {}
    for name in ORDER:
        modules[name] = load_module(name, READER/(name+'.py'), words['reader/'+name+'.py'])
    return modules


def activate(words):
    modules = activate_reader(words)
    order = ('numeric', 'bindings', 'admission', 'identity', 'training', 'actual',
             'qual_arrays', 'qual_fd', 'qualification', 'schedule', 'execution')
    for suffix in order:
        name = 'audit_proposal_'+suffix
        modules[name] = load_module(name, ROOT/(name+'.py'), words['auditor/'+name+'.py'])
    return modules


def own_sources(expected_manifest_sha256):
    raw, identity = original(ROOT/'SOURCE_MANIFEST.json', 131072)
    need(identity['sha256'] == expected_manifest_sha256, 'Externally pinned new auditor source closure')
    manifest = json.loads(raw)
    need(manifest['schema'] == 'natural-proposal-independent-auditor-source-v1'
         and type(manifest['files']) is dict and 5 <= len(manifest['files']) <= 24,
         'New complete auditor manifest; unchanged old audit is never relabelled')
    words = {'auditor/SOURCE_MANIFEST.json':raw}
    identities = {'auditor/SOURCE_MANIFEST.json':identity}
    paths = {'auditor/SOURCE_MANIFEST.json':ROOT/'SOURCE_MANIFEST.json'}
    for name, item in manifest['files'].items():
        need(type(name) is str and '/' not in name and name not in ('.', '..')
             and name.endswith(('.py', '.json', '.md')), 'Bounded new auditor source basename')
        data, current = original(ROOT/name, 262144)
        need(item == {key:current[key] for key in ('bytes', 'sha256')},
             'Every frozen new auditor source/protocol byte')
        key = 'auditor/'+name
        words[key], identities[key], paths[key] = data, current, ROOT/name
    need('auditor/PROTOCOL.json' in words, 'Prospective new audit protocol included')
    return words, identities, paths


def postcheck(paths, expected):
    checked = {}
    for name, path in paths.items():
        _raw, identity = original(path, 262144)
        need(identity == expected[name], 'All reader and auditor original sources unchanged')
        checked[name] = identity
    need(not any(name.split('.')[0] in FORBIDDEN for name in sys.modules),
         'No ML/producer library imported during the independent audit')
    return checked
