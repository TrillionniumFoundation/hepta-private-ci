"""Standard-library ownership/source contract; never open evaluation data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SCIENCE = HERE.parent/'selected_trajectory_evaluation_20261221'
OWN_NAMES = ('ownership.py', 'io_common.py', 'collect.py', 'PROTOCOL.md')
SCIENCE_NAMES = ('eval_common.py', 'checkpoint_gate.py', 'laws.py', 'paths.py', 'export.py',
                 'baseline_gate.py', 'score.py', 'score_stats.py', 'PROTOCOL.md')
OWNER_SHA = 'a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372'
PYTHON_SHA = '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
WAITS = {'export': 900, 'score': 900}
BUSINESS = {'export': ('training', 'training-terminal', 'inputs', 'reference'),
           'score': ('export', 'export-receipt', 'export-receipt-sha256', 'targets', 'baselines', 'baseline-receipt')}

def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Expected a regular non-symlink file')
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
    return dict(bytes=path.stat().st_size, sha256=h.hexdigest())


def dump(path, value):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def files(root):
    entries = sorted(Path(root).rglob('*'))
    require(all(not p.is_symlink() for p in entries), 'Symlink in owned output')
    return {p.relative_to(root).as_posix(): identity(p) for p in entries
            if p.is_file() and p != Path(root)/'MANIFEST.json'}


def sync_tree(root):
    # Persist files then directory entries; these operations have no absolute I/O bound.
    for path in sorted(Path(root).rglob('*')):
        if path.is_file():
            with path.open('rb') as f:
                os.fsync(f.fileno())
    directories = [Path(root).parent, Path(root), *(p for p in Path(root).rglob('*') if p.is_dir())]
    for path in sorted(directories, key=lambda p: len(p.parts), reverse=True):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return identity(Path(root)/'MANIFEST.json')


def verify_manifest(root):
    stored = json.loads((Path(root)/'MANIFEST.json').read_bytes())
    require(stored == files(root), 'Incomplete or changed output manifest')
    return identity(Path(root)/'MANIFEST.json')


def seal(root):
    dump(Path(root)/'MANIFEST.json', files(root))
    return sync_tree(root)


def options():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--mode', choices=tuple(WAITS), required=True)
    for name in ('arguments', 'runtime-prefix', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    for name in ('freeze-sha256', 'publication', 'execution-freeze-sha256', 'execution-publication'):
        p.add_argument('--'+name, required=True)
    return p.parse_args()


def snapshot(args):
    require(not sys.flags.optimize and sys.version_info[:3] == (3, 14, 4), 'Fixed interpreter/assertions required')
    require(Path(sys.prefix).resolve() == args.runtime_prefix.resolve(), 'Wrong isolated runtime')
    for value in (args.publication, args.execution_publication):
        require(len(value) == 40 and all(c in '0123456789abcdef' for c in value), 'Published Git identity required')
    own_path, source_path = HERE/'SOURCE_FREEZE.json', SCIENCE/'SOURCE_FREEZE.json'
    require(identity(own_path)['sha256'] == args.execution_freeze_sha256
            and identity(source_path)['sha256'] == args.freeze_sha256, 'Freeze identity changed')
    own, science = json.loads(own_path.read_bytes()), json.loads(source_path.read_bytes())
    require(own['schema'] == 'hepta.selected-trajectory-evaluation-execution.freeze.v1'
            and set(own['files']) == set(OWN_NAMES), 'Wrong execution inventory')
    require(science['schema'] == 'hepta.selected-trajectory-evaluation.freeze.v1'
            and set(science['sources']) == set(SCIENCE_NAMES), 'Wrong scientific inventory')
    ours = {n: identity(HERE/n) for n in OWN_NAMES}
    theirs = {n: identity(SCIENCE/n) for n in SCIENCE_NAMES}
    require(ours == own['files'] and ours['ownership.py']['sha256'] == OWNER_SHA
            and theirs == science['sources'], 'Frozen source changed')
    interpreter = identity(Path(sys.executable).resolve())
    require(interpreter['sha256'] == PYTHON_SHA, 'Interpreter bytes differ')
    return dict(execution_freeze=identity(own_path), execution=ours,
                scientific_freeze=identity(source_path), science=theirs,
                arguments=identity(args.arguments), interpreter=interpreter)

def business_arguments(args):
    values = json.loads(args.arguments.read_bytes())
    require(isinstance(values, dict) and set(values) == set(BUSINESS[args.mode]), 'Different argument inventory')
    for key, value in values.items():
        require(isinstance(value, str), 'Arguments must be strings')
        if key.endswith('-sha256'):
            require(len(value) == 64 and all(c in '0123456789abcdef' for c in value), 'Invalid receipt SHA')
        else:
            require(Path(value).is_absolute(), 'Explicit absolute data paths required')
    return values


def new_output(args, business):
    protected = [HERE, SCIENCE, args.runtime_prefix]
    for key, value in business.items():
        if key.endswith('-sha256'):
            continue
        path = Path(value)
        protected.append(path if key in ('training', 'reference', 'export', 'baselines') else path.parent)
    require(args.output.is_absolute() and all(not args.output.resolve().is_relative_to(p.resolve())
            for p in protected), 'Output must be isolated')
    args.output.mkdir(parents=True, exist_ok=False)


def command(args, inner, business):
    argv = [sys.executable, '-B', str(SCIENCE/(args.mode+'.py')), '--output', str(inner.resolve()),
            '--freeze-sha256', args.freeze_sha256, '--publication', args.publication]
    for key in BUSINESS[args.mode]:
        argv.extend(['--'+key, business[key]])
    return argv
