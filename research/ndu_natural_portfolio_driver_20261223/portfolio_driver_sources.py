"""Pinned adapters; the frozen 59df activator owns the first a237/core import."""
import hashlib
import json
from pathlib import Path
import stat
import sys
import types

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT.parent
POSTERIOR_DRIVER = RESEARCH / 'ndu_natural_posterior_driver_20261223'
SOLVER = RESEARCH / 'ndu_natural_portfolio_solver_20261223'
POSTERIOR_DRIVER_SHA = '59df215de5342c681cb44c3eaf0c04fdc597591b41df1daca12654af87907236'
SOLVER_SHA = '6f921f0f1d170624c78c9ea7a31f205c6b83332aa85b06aafd08ac52b4ef020b'
POSTERIOR_SHA = 'a237258c11ed076f763fd7d7c4f9337f91e1bc2308d42732b33ab512caffe889'
READER_SHA = 'b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
OWN_FILES = {'portfolio_driver_sources.py', 'portfolio_driver_inputs.py',
    'portfolio_driver_graphs.py', 'portfolio_driver.py', 'portfolio_driver_gate.py',
    'portfolio_fixture.py', 'qualify_portfolio_driver.py',
    'PROTOCOL.json', 'QUALIFICATION_PROTOCOL.json', 'README_ZH.md'}
SOLVER_FILES = {'solver_types.py', 'solver_sources.py', 'solver_adapter.py', 'solver.py',
    'solver_lp.py', 'solver_fixture.py', 'qualify_solver_cases.py', 'qualify_solver.py',
    'DESIGN_ZH.md', 'IMPLEMENTATION_ZH.md', 'QUALIFICATION_PROTOCOL.json'}
TRAIN_PREFIXES = ('train_initial', 'round_01/actual', 'round_02/actual',
                  'round_03/actual', 'round_04/actual')
ARMS = ('plain', 'phase_fixed', 'phase_trainable')
FORBIDDEN = {'torch', 'numpy', 'scipy', 'mpmath', 'transformers', 'model_bridge',
             'phase_initial', 'neural_media_model', 'neural_media_tree', 'neural_media_codecs'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def bootstrap():
    """Read only two pinned ordinary source files before using the frozen loader."""
    words = {}
    for name in ('SOURCE_MANIFEST.json', 'posterior_driver_sources.py'):
        path = POSTERIOR_DRIVER / name
        need(path.resolve() == path, 'Canonical frozen bootstrap source')
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 < before.st_size <= 262144, 'Bounded ordinary bootstrap source')
        raw = path.read_bytes()
        after = path.lstat()
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        need(len(raw) == before.st_size and tuple(getattr(before, k) for k in fields)
             == tuple(getattr(after, k) for k in fields), 'Bootstrap source remained unchanged')
        words[name] = raw
    need(sha(words['SOURCE_MANIFEST.json']) == POSTERIOR_DRIVER_SHA, 'Exact original posterior driver closure')
    manifest = json.loads(words['SOURCE_MANIFEST.json'])
    body = words['posterior_driver_sources.py']
    need(manifest['files']['posterior_driver_sources.py'] == dict(bytes=len(body), sha256=sha(body)),
         'Exact original source loader before execution')
    name = 'posterior_driver_sources'
    path = POSTERIOR_DRIVER / (name + '.py')
    if name in sys.modules:
        module = sys.modules[name]
        need(getattr(module, '__file__', None) == str(path)
             and getattr(module, '_portfolio_driver_bootstrap_sha256', None) == sha(body),
             'Fresh process or exactly this previously admitted source loader')
    else:
        module = types.ModuleType(name)
        module.__file__ = str(path)
        sys.modules[name] = module
        try:
            exec(compile(body, str(path), 'exec'), module.__dict__)
        except BaseException:
            sys.modules.pop(name, None)
            raise
        module._portfolio_driver_bootstrap_sha256 = sha(body)
    io, io_words = module.bootstrap_io()
    return module, io, {**{'posterior/' + n: b for n, b in words.items()},
                        **{'retainer/' + n: b for n, b in io_words.items()}}


def admit(expected, old):
    need(digest(expected), 'External new driver source manifest identity')
    old_words, old_ids, old_paths, old_manifests = old.admit(POSTERIOR_DRIVER_SHA)
    words = {'old/' + key: value for key, value in old_words.items()}
    identities = {'old/' + key: value for key, value in old_ids.items()}
    paths = {'old/' + key: value for key, value in old_paths.items()}
    for label, root, wanted, names, schema in (
        ('driver', ROOT, expected, OWN_FILES, 'fixed-generator-original-portfolio-driver-source-v1'),
        ('solver', SOLVER, SOLVER_SHA, SOLVER_FILES, 'fixed-generator-public-floor-count-source-v1')):
        raw, info = old.read_file(root / 'SOURCE_MANIFEST.json', 65536)
        need(info['sha256'] == wanted, 'Pinned complete new driver or unchanged solver manifest')
        manifest = json.loads(raw)
        need(manifest['schema'] == schema and set(manifest['files']) == names,
             'Exact closed source namespace')
        for name in ('SOURCE_MANIFEST.json', *sorted(names)):
            body, item = (raw, info) if name == 'SOURCE_MANIFEST.json' else old.read_file(root / name)
            if name != 'SOURCE_MANIFEST.json':
                need(manifest['files'][name] == dict(bytes=len(body), sha256=sha(body)), 'Every source byte bound')
            key = label + '/' + name
            words[key], identities[key], paths[key] = body, item, root / name
    need(len(words) == 63 and sum(map(len, words.values())) <= 3 * 1024**2,
         'Complete bounded source closure: old40, solver12, driver11')
    return words, identities, paths, old_words, old_manifests


def activate(old, old_words, words):
    need(not any(name.split('.')[0] in FORBIDDEN for name in sys.modules), 'No ML or generator imports')
    modules = old.activate(old_words)
    gate = old.load_module('posterior_driver_gate', POSTERIOR_DRIVER / 'posterior_driver_gate.py',
                          old_words['driver/posterior_driver_gate.py'])
    for name in ('solver_types', 'solver_sources', 'solver', 'solver_adapter'):
        modules[name] = old.load_module(name, SOLVER / (name + '.py'), words['solver/' + name + '.py'])
    math = modules['solver_sources'].load_math()
    need(math['posterior_sources'] is modules['source']
         and math['posterior_types'] is modules['types']
         and math['posterior_constructor'] is modules['constructor'], 'One unchanged a237/core type instance')
    modules.update(math=math, posterior_gate=gate)
    return modules


def postcheck(old, paths, identities, modules=None):
    result = old.postcheck(paths, identities)
    if modules is not None:
        modules['solver_sources'].postcheck(modules['math'])
    need(not any(name.split('.')[0] in FORBIDDEN for name in sys.modules), 'No expanded science execution')
    return result


def new_output(io, destination, inputs, posterior_root):
    destination = Path(destination).absolute()
    need(destination.resolve() == destination and not destination.exists() and not destination.is_symlink(),
         'New canonical output before any directory creation')
    need(not destination.is_relative_to(RESEARCH)
         and not destination.is_relative_to(Path(posterior_root).resolve()),
         'Never write inside frozen sources or original posterior evidence')

    class Output(io.PrivateOutput):
        finalizing = False

        def write(self, name, raw, cap=1048576):
            if not self.finalizing:
                need(self.total + len(raw) <= 120 * 1024**2 and len(self.attempts) < 176,
                     'Reserve eight MiB and sixteen entries for complete failure/finalization evidence')
            return super().write(name, raw, cap)

    return Output(destination, (*inputs, posterior_root))
