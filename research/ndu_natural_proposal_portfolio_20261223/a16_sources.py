"""Bind complete new and inherited source words before importing any mathematics."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import types

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parent
AUDITOR = RESEARCH/'ndu_natural_proposal_20261223'/'audit_v1'
A16_SHA = 'a16b06ca0ba67cc910f9ecce53900856752560775a28b5c2a59d0fa63b5a1550'
A16_LOADER_SHA = '8ab27d8b8683bc99bdb2d70ad23b1c60e38f85dc9dd9f848c76df4e52e4c658c'
IO_SHA = '7f2f481361e932c864e7086728c5919b686644f338c40d899d7b35f6fa201757'
INTERVAL_SHA = '404eb90c9949297d47d3002fbdfea126726c963258cc60a30a1915127d11f651'
FIXTURE_SHA = 'dfc6cce19345be9d8041cac270210daeee0910ebdeb3690e1435d90474473d2f'
BASES = {
    'ndu_natural_model_law_20261223': '5eb39b93ad50763872155fff4e702c4c944e817891ce225bd6c35644d48323b0',
    'ndu_natural_posterior_20261223': 'a237258c11ed076f763fd7d7c4f9337f91e1bc2308d42732b33ab512caffe889',
    'ndu_natural_portfolio_solver_20261223': '6f921f0f1d170624c78c9ea7a31f205c6b83332aa85b06aafd08ac52b4ef020b',
}
PORTS = {
    'a16_law_types.py': ('ndu_natural_model_law_20261223', 'typed_law.py'),
    'a16_tree.py': ('ndu_natural_model_law_20261223', 'natural_tree_adapter.py'),
    'a16_posterior_types.py': ('ndu_natural_posterior_20261223', 'posterior_types.py'),
    'a16_posterior.py': ('ndu_natural_posterior_20261223', 'posterior_constructor.py'),
    'a16_model_types.py': ('ndu_natural_portfolio_solver_20261223', 'solver_types.py'),
    'a16_model.py': ('ndu_natural_portfolio_solver_20261223', 'solver_adapter.py'),
    'a16_solver.py': ('ndu_natural_portfolio_solver_20261223', 'solver.py'),
}
PYTHON = ('a16_admission.py','a16_driver.py','a16_evidence.py','a16_fixture.py',
    'a16_gate.py','a16_gate_math.py','a16_graphs.py','a16_law_types.py','a16_model.py',
    'a16_model_types.py','a16_posterior.py','a16_posterior_types.py','a16_process.py',
    'a16_records.py','a16_solver.py','a16_sources.py','a16_tree.py','qualify_a16_adapter.py')
OWN = set(PYTHON) | {'PROTOCOL.json','QUALIFICATION_PROTOCOL.json','README_ZH.md','PORTING_MAP.json'}
OWN |= {'ports/'+name+'.diff' for name in PORTS}
FORBIDDEN = {'torch','numpy','scipy','mpmath','transformers','proposal_worker','proposal_numerics',
             'proposal_training','neural_media_tree','neural_media_model'}
_ACTIVE = None


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def sha(raw):
    need(type(raw) is bytes, 'Exact immutable bytes')
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 4*1024**2, 'Bounded strict source metadata')
    def pairs(rows):
        out = {}
        for key, value in rows:
            need(key not in out, 'Duplicate metadata field')
            out[key] = value
        return out
    def number(token):
        result = float(token)
        need(math.isfinite(result), 'Finite metadata number')
        return result
    def invalid(_value):
        raise ValueError('Nonfinite JSON constant')
    return json.loads(raw, object_pairs_hook=pairs, parse_float=number, parse_constant=invalid)


def stamp(info):
    return tuple(getattr(info, key) for key in
                 ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))


def read_file(path, cap):
    path = Path(path).absolute()
    need(path.resolve() == path, 'Canonical single-link original path')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
         'Bounded regular original file')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Descriptor-bound original')
        raw = stream.read(cap+1)
        need(stamp(os.fstat(stream.fileno())) == stamp(before), 'Opened original unchanged during full read')
    need(len(raw) == before.st_size and stamp(path.lstat()) == stamp(before),
         'Complete original unchanged during read')
    return raw, dict(bytes=len(raw), sha256=sha(raw), stat=list(stamp(before)))


def load_once(name, path, raw):
    path = Path(path)
    expected = sha(raw)
    existing = sys.modules.get(name)
    if existing is not None:
        need(getattr(existing, '_a16pp_source_sha256', None) == expected
             and getattr(existing, '__file__', None) == str(path), 'Unique admitted module type universe')
        return existing
    module = types.ModuleType(name)
    module.__file__ = str(path)
    module._a16pp_source_sha256 = expected
    sys.modules[name] = module
    try:
        exec(compile(raw, str(path), 'exec'), module.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def admit(expected_manifest_sha256):
    global _ACTIVE
    need(_ACTIVE is None and digest(expected_manifest_sha256), 'Fresh process and external complete source pin')
    need(not any(k.split('.')[0] in FORBIDDEN for k in sys.modules), 'No ML or producer imports')
    raw, ident = read_file(ROOT/'SOURCE_MANIFEST.json', 131072)
    need(ident['sha256'] == expected_manifest_sha256, 'Exact new adapter closure')
    manifest = parse(raw)
    need(manifest['schema'] == 'a16-proposal-portfolio-source-v1'
         and set(manifest['files']) == OWN, 'Complete new source namespace')
    words = {'adapter/SOURCE_MANIFEST.json':raw}
    identities = {'adapter/SOURCE_MANIFEST.json':ident}
    paths = {'adapter/SOURCE_MANIFEST.json':ROOT/'SOURCE_MANIFEST.json'}
    def add(key, path, expected=None):
        data, item = read_file(path, 262144)
        need(item['bytes'] > 0 and (expected is None or expected == {k:item[k] for k in ('bytes','sha256')}),
             'Exact frozen source byte identity')
        need(key not in words, 'Unique source snapshot key')
        words[key], identities[key], paths[key] = data, item, Path(path)
        return data
    for name, item in manifest['files'].items():
        need(type(name) is str and '\\' not in name and all(p not in ('','.','..') for p in name.split('/')),
             'Explicit bounded relative source path')
        add('adapter/'+name, ROOT/name, item)
    current = sys.modules[__name__]
    need(Path(current.__file__).resolve() == ROOT/'a16_sources.py'
         and words['adapter/a16_sources.py'] == read_file(current.__file__, 262144)[0], 'Current admitted loader')
    current._a16pp_source_sha256 = sha(words['adapter/a16_sources.py'])
    base_manifests = {}
    for directory, expected in BASES.items():
        base_raw = add('ported_base/'+directory+'/SOURCE_MANIFEST.json', RESEARCH/directory/'SOURCE_MANIFEST.json')
        need(sha(base_raw) == expected, 'Exact published static-port base manifest')
        base_manifests[directory] = parse(base_raw)
    mapping = parse(words['adapter/PORTING_MAP.json'])
    need(mapping['schema'] == 'a16-explicit-static-port-map-v1'
         and mapping['base_manifests'] == BASES and set(mapping['files']) == set(PORTS),
         'All explicit static ports and original base closures')
    for new, (directory, old) in PORTS.items():
        item = mapping['files'][new]
        expected = base_manifests[directory]['files'][old]
        old_raw = add('ported_base/'+directory+'/'+old, RESEARCH/directory/old, expected)
        need(item['old_path'] == 'research/'+directory+'/'+old and item['old'] == expected
             and item['new'] == manifest['files'][new]
             and item['diff'] == manifest['files']['ports/'+new+'.diff'],
             'Old/new/full-diff identities are explicit; no runtime source transformation')
    loader_raw, loader_ident = read_file(AUDITOR/'audit_proposal_sources.py', 262144)
    need(loader_ident['sha256'] == A16_LOADER_SHA, 'Frozen a16 loader before importing it')
    loader = load_once('audit_proposal_sources', AUDITOR/'audit_proposal_sources.py', loader_raw)
    io = loader.bootstrap()
    for wordset, identityset, pathset in (loader.own_sources(A16_SHA), loader.admit_reader()):
        need(not set(wordset) & set(words), 'Inherited sources cannot shadow new types')
        words.update(wordset); identities.update(identityset); paths.update(pathset)
    add('preservation/law_driver_io.py', loader.IO_PATH, dict(bytes=9726,sha256=IO_SHA))
    add('qualification_base/qualify_codec_tree.py', loader.READER/'qualify_codec_tree.py',
        dict(bytes=14049,sha256=FIXTURE_SHA))
    need(sha(words['reader/audit_interval.py']) == INTERVAL_SHA, 'Unchanged exact interval kernel')
    need(len(words) <= 96 and sum(map(len, words.values())) <= 4*1024**2,
         'Finite complete source retention budget')
    _ACTIVE = dict(words=words,identities=identities,paths=paths,io=io,loader=loader,
                   source_manifest_sha256=expected_manifest_sha256,modules=None)
    return _ACTIVE


def activate(context):
    need(context is _ACTIVE and context['modules'] is None, 'One source-admitted import sequence')
    loader = context['loader']
    modules = loader.activate_reader(context['words'])
    for suffix in ('numeric','bindings','gate'):
        name = 'audit_proposal_'+suffix
        modules[name] = loader.load_module(name,AUDITOR/(name+'.py'),context['words']['auditor/'+name+'.py'])
    order = ('a16_law_types','a16_tree','a16_evidence','a16_posterior_types','a16_posterior',
             'a16_model_types','a16_model','a16_solver','a16_process','a16_admission',
             'a16_records','a16_graphs','a16_gate_math')
    for name in order:
        modules[name] = load_once(name,ROOT/(name+'.py'),context['words']['adapter/'+name+'.py'])
    modules['interval'] = modules['audit_interval']
    context['modules'] = modules
    postcheck_current()
    return modules


def postcheck_current(modules=None):
    need(_ACTIVE is not None and (modules is None or modules is _ACTIVE['modules']),
         'Same source-bound module universe')
    checked = {}
    for name, path in _ACTIVE['paths'].items():
        raw, identity = read_file(path, 262144)
        need(identity == _ACTIVE['identities'][name] and raw == _ACTIVE['words'][name],
             'Every inherited and new source word unchanged')
        checked[name] = identity
    need(not any(k.split('.')[0] in FORBIDDEN for k in sys.modules), 'No producer or ML execution')
    return checked
