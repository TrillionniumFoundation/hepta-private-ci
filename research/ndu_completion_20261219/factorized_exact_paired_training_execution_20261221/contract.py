"""Dedicated paired-training entry; frozen support and byte gates only."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SCIENCE = HERE.parent/'factorized_exact_paired_training_20261221'
OWN_NAMES = ('contract.py', 'collect.py', 'PROTOCOL.md')
SCIENCE_NAMES = ('DESIGN_ZH.md', 'PROTOCOL_CANDIDATE.md', 'objectives.py', 'paired_contract.py',
                 'paired_state.py', 'paired_fit.py', 'train.py', 'compare_saved.py')
SUPPORT_NAMES = ('ownership.py', 'io_common.py', 'collect.py', 'PROTOCOL.md')
SUPPORT_FREEZE = dict(bytes=621, sha256='b599ffb7c092e43c88c9754383f4e088bc791984f4d0ca96e6deeb074766f621')
PYTHON_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
WAIT_SECONDS = 7200


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Expected regular non-symlink file')
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''):
            h.update(b)
    return dict(bytes=path.stat().st_size, sha256=h.hexdigest())


def options():
    p = argparse.ArgumentParser(__doc__)
    for name in ('inputs', 'helpers', 'reference-model', 'shared-source', 'qualification', 'qualification-terminal',
                 'runtime-prefix', 'execution-support', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    for name in ('freeze-sha256', 'publication', 'execution-freeze-sha256', 'execution-publication'):
        p.add_argument('--'+name, required=True)
    args = p.parse_args()
    for name in ('inputs', 'helpers', 'reference_model', 'shared_source', 'qualification', 'qualification_terminal',
                 'runtime_prefix', 'execution_support', 'output'):
        require(getattr(args, name).is_absolute(), 'Explicit absolute path required: '+name)
    for name in ('publication', 'execution_publication', 'freeze_sha256', 'execution_freeze_sha256'):
        value = getattr(args, name)
        require(len(value) == (64 if name.endswith('sha256') else 40)
                and all(c in '0123456789abcdef' for c in value), 'Invalid published identity: '+name)
    return args


def inventories(args):
    require(not sys.flags.optimize and sys.version_info[:3] == (3, 14, 4), 'Fixed Python/assertions required')
    require(Path(sys.prefix).resolve() == args.runtime_prefix.resolve(), 'Wrong isolated runtime')
    interpreter = identity(Path(sys.executable).resolve())
    require(interpreter['sha256'] == PYTHON_SHA, 'Interpreter bytes changed')
    own_path, science_path = HERE/'SOURCE_FREEZE.json', SCIENCE/'SOURCE_FREEZE.json'
    support_path = args.execution_support/'SOURCE_FREEZE.json'
    require(identity(own_path)['sha256'] == args.execution_freeze_sha256, 'Execution freeze changed')
    require(identity(science_path)['sha256'] == args.freeze_sha256, 'Scientific freeze changed')
    require(identity(support_path) == SUPPORT_FREEZE, 'Wrong immutable execution support')
    own, science, support = [json.loads(p.read_bytes()) for p in (own_path, science_path, support_path)]
    require(own['schema'] == 'hepta.factorized-paired-training-execution.freeze.v1'
            and set(own['files']) == set(OWN_NAMES) and own['support_freeze'] == SUPPORT_FREEZE
            and own['scientific_freeze'] == identity(science_path), 'Different execution contract')
    require(science['schema'] == 'hepta.factorized-paired-training.freeze.v1'
            and set(science['sources']) == set(SCIENCE_NAMES), 'Different eight-source paired training')
    require(support['schema'] == 'hepta.selected-trajectory-evaluation-execution.freeze.v1'
            and set(support['files']) == set(SUPPORT_NAMES), 'Wrong support inventory')
    observed = {}
    for label, root, wanted in (('execution', HERE, own['files']),
                               ('scientific_sources', SCIENCE, science['sources']),
                               ('support', args.execution_support, support['files'])):
        observed[label] = {name: identity(root/name) for name in wanted}
        require(observed[label] == wanted, 'Changed '+label+' bytes')
    return dict(**observed, execution_freeze=identity(own_path), scientific_freeze=identity(science_path),
                support_freeze=identity(support_path), interpreter=interpreter)


def load_at(name, path):
    require(name not in sys.modules, 'Unexpected preloaded gate: '+name)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    require(Path(module.__file__).resolve() == path.resolve(), 'Wrong gate import origin')
    return module


def snapshot(args, modules):
    result = inventories(args)
    origins = dict(io=args.execution_support/'io_common.py', owner=args.execution_support/'ownership.py',
                   gate=SCIENCE/'paired_contract.py')
    for name, path in origins.items():
        require(Path(modules[name].__file__).resolve() == path.resolve(), 'Gate origin changed: '+name)
    # bind is a frozen stdlib-only byte/previous-exit gate, never a Torch/model import.
    result['science'] = modules['gate'].bind(args)
    return result


def bootstrap(args):
    inventories(args)  # Verify every source before any support/gate import.
    modules = dict(io=load_at('_paired_owned_io', args.execution_support/'io_common.py'),
                   owner=load_at('_paired_owned_owner', args.execution_support/'ownership.py'),
                   gate=load_at('_paired_byte_gate', SCIENCE/'paired_contract.py'))
    require(modules['gate'].PLAN['science_wait_seconds'] == WAIT_SECONDS, 'Changed wait window')
    return modules, snapshot(args, modules)


def new_output(args):
    protected = (HERE, SCIENCE, args.execution_support, args.helpers, args.inputs,
                 args.reference_model.parent, args.runtime_prefix, args.shared_source,
                 args.qualification, args.qualification_terminal.parent)
    out = args.output.resolve()
    require(all(not out.is_relative_to(p.resolve()) and not p.resolve().is_relative_to(out)
                for p in protected), 'Output must be separate from every protected input/source')
    args.output.mkdir(parents=True, exist_ok=False)


def command(args, inner):
    argv = [sys.executable, '-B', str(SCIENCE/'train.py'), '--output', str(inner.resolve()),
            '--freeze-sha256', args.freeze_sha256, '--publication', args.publication]
    for name in ('inputs', 'helpers', 'reference-model', 'shared-source', 'qualification', 'qualification-terminal', 'runtime-prefix'):
        argv.extend(['--'+name, str(getattr(args, name.replace('-', '_')))])
    return argv
