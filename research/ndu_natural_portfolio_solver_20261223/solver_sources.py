"""Source admission only; no original artifact, bank or ML library is read."""
import json
from pathlib import Path
import stat
import sys
import types

from solver_types import need, sha

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parent
POSTERIOR = RESEARCH/'ndu_natural_posterior_20261223'
POSTERIOR_SHA = 'a237258c11ed076f763fd7d7c4f9337f91e1bc2308d42732b33ab512caffe889'
INTERVAL = RESEARCH/'ndu_natural_phase_20261223'/'audit_v1'/'audit_interval.py'
INTERVAL_SHA = '404eb90c9949297d47d3002fbdfea126726c963258cc60a30a1915127d11f651'
FORBIDDEN = ('torch', 'numpy', 'scipy', 'mpmath')


def read(path):
    path = Path(path).absolute()
    need(path.resolve() == path, 'Frozen source has a canonical non-symlink path')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= 262144,
         'Bounded ordinary single-link source')
    raw = path.read_bytes()
    after = path.lstat()
    names = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(len(raw) == before.st_size and tuple(getattr(before, k) for k in names)
         == tuple(getattr(after, k) for k in names), 'Frozen source unchanged during full read')
    return raw


def load(name, path, raw):
    expected = sha(raw)
    if name in sys.modules:
        module = sys.modules[name]
        need(getattr(module, '__file__', None) == str(path)
             and (getattr(module, '_portfolio_source_sha256', None) == expected
                  or getattr(module, '_posterior_driver_sha256', None) == expected),
             'Fresh process or exactly the prior source-admitted immutable-model module')
        return module
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    try:
        exec(compile(raw, str(path), 'exec'), module.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    module._portfolio_source_sha256 = expected
    return module


def source_words():
    raw = read(POSTERIOR/'SOURCE_MANIFEST.json')
    need(sha(raw) == POSTERIOR_SHA, 'Exact unchanged posterior closure')
    manifest = json.loads(raw)
    need(manifest['schema'] == 'natural-observable-posterior-source-manifest-v1'
         and len(manifest['files']) == 9, 'Complete a237 source namespace')
    words = {'posterior/SOURCE_MANIFEST.json': raw}
    for name, item in manifest['files'].items():
        need(type(name) is str and '/' not in name and name not in ('.', '..'),
             'Exact frozen component basename')
        body = read(POSTERIOR/name)
        need(item == dict(bytes=len(body), sha256=sha(body)), 'Every original posterior source byte')
        words['posterior/'+name] = body
    raw = read(INTERVAL)
    need(sha(raw) == INTERVAL_SHA, 'Unchanged independent rational interval primitive')
    words['interval/audit_interval.py'] = raw
    return words


def load_math():
    need(not any(key.split('.')[0] in FORBIDDEN for key in sys.modules),
         'Standard-library mathematical postprocessing, without ML imports')
    sys.dont_write_bytecode = True
    words = source_words()
    modules = {}
    for name in ('posterior_sources', 'posterior_types', 'posterior_constructor'):
        modules[name] = load(name, POSTERIOR/(name+'.py'), words['posterior/'+name+'.py'])
    source = modules['posterior_sources']
    need(modules['posterior_types'].typed is source.typed
         and modules['posterior_constructor'].typed is source.typed,
         'One exact occurrence/posterior type identity')
    modules['interval'] = load('_portfolio_frozen_interval', INTERVAL, words['interval/audit_interval.py'])
    need(modules['interval'].BITS == 256 and modules['interval'].EXP_DEGREE == 80
         and modules['interval'].LOG_TERMS == 512, 'Fixed numerical profile, no precision tuning')
    modules['source_identities'] = tuple((name, sha(raw)) for name, raw in sorted(words.items()))
    source.core_postcheck()
    return modules


def postcheck(modules):
    need(tuple((name, sha(raw)) for name, raw in sorted(source_words().items()))
         == modules['source_identities'], 'Every frozen mathematical source still unchanged')
    modules['posterior_sources'].core_postcheck()
    need(not any(key.split('.')[0] in FORBIDDEN for key in sys.modules), 'No ML import during solver work')
