"""Standard-library-only identity, manifest and argument contract for owned runs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SCIENCE = HERE.parent/'selected_trajectory_training_20261221'
OWN_NAMES = ('ownership.py', 'io_common.py', 'stage.py', 'collect.py', 'PROTOCOL.md')
SCIENCE_NAMES = ('DESIGN_ZH.md', 'PROTOCOL_CANDIDATE.md', 'PATH_API.md', 'QUALIFICATION_PROTOCOL.md',
    'path_math.py', 'selected_paths.py', 'estimators.py', 'experiment_io.py', 'qualification_paths.py',
    'qualification_gradients.py', 'qualification_baselines.py', 'qualify.py', 'complete_diagnostics.py',
    'training_state.py', 'train.py')
OWNER_SHA = 'a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372'
WAITS = {'qualification': 900, 'training': 7200}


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


def seal(root):
    dump(Path(root)/'MANIFEST.json', files(root))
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


def options():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--mode', choices=tuple(WAITS), required=True)
    for name in ('inputs', 'reference-model', 'runtime-prefix', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('freeze-sha256', 'publication', 'execution-freeze-sha256', 'execution-publication'):
        parser.add_argument('--'+name, required=True)
    for name in ('qualification', 'qualification-receipt'):
        parser.add_argument('--'+name, type=Path)
    parser.add_argument('--qualification-receipt-sha256')
    return parser.parse_args()


def snapshot(args):
    require(not sys.flags.optimize and sys.version_info[:3] == (3, 14, 4), 'Fixed interpreter with assertions required')
    require(Path(sys.prefix).resolve() == args.runtime_prefix.resolve(), 'Isolated runtime prefix mismatch')
    for value in (args.publication, args.execution_publication):
        require(len(value) == 40 and all(c in '0123456789abcdef' for c in value), 'Published Git identity required')
    extra = (args.qualification, args.qualification_receipt, args.qualification_receipt_sha256)
    require(all(v is not None for v in extra) if args.mode == 'training' else all(v is None for v in extra),
            'Qualification arguments must match the stage mode')
    own_freeze, scientific_freeze = HERE/'SOURCE_FREEZE.json', SCIENCE/'SOURCE_FREEZE.json'
    require(identity(own_freeze)['sha256'] == args.execution_freeze_sha256
            and identity(scientific_freeze)['sha256'] == args.freeze_sha256, 'Wrong source freeze')
    own, scientific = json.loads(own_freeze.read_bytes()), json.loads(scientific_freeze.read_bytes())
    require(own['schema'] == 'hepta.selected-trajectory-execution.freeze.v1' and set(own['files']) == set(OWN_NAMES),
            'Execution freeze inventory')
    execution = dict(source_freeze=identity(own_freeze), sources={name: identity(HERE/name) for name in OWN_NAMES})
    require(execution['sources'] == own['files'] and execution['sources']['ownership.py']['sha256'] == OWNER_SHA,
            'Changed wrapper or ownership implementation')
    require(scientific['schema'] == 'hepta.selected-trajectory-training.freeze.v1'
            and set(scientific['sources']) == set(SCIENCE_NAMES) and len(scientific['inputs']) == 7,
            'Scientific freeze inventory')
    science = dict(source_freeze=identity(scientific_freeze), sources={name: identity(SCIENCE/name) for name in SCIENCE_NAMES},
        inputs={name: identity(args.inputs/name) for name in scientific['inputs']}, reference_model=identity(args.reference_model))
    require(science['sources'] == scientific['sources'] and science['inputs'] == scientific['inputs']
            and science['reference_model'] == scientific['reference_model'], 'Changed scientific dependency')
    require(scientific['plan']['qualification_wait_seconds'] == 900 and scientific['plan']['training_wait_seconds'] == 7200,
            'Different scientific waits')
    if args.mode == 'training':
        require(identity(args.qualification_receipt)['sha256'] == args.qualification_receipt_sha256,
                'Changed qualification receipt')
    return dict(execution=execution, science=science, interpreter=identity(Path(sys.executable).resolve()))


def new_output(args):
    protected = (HERE, SCIENCE, args.inputs, args.reference_model.parent, args.runtime_prefix)
    for path in protected:
        require(not args.output.resolve().is_relative_to(path.resolve()), 'Output must be isolated')
    if args.mode == 'training':
        require(not args.output.resolve().is_relative_to(args.qualification.resolve()), 'Training output inside qualification')
    args.output.mkdir(parents=True, exist_ok=False)


def arguments(args, output, execution):
    names = ['inputs', 'reference-model', 'runtime-prefix', 'freeze-sha256', 'publication']
    if execution:
        names += ['mode', 'execution-freeze-sha256', 'execution-publication']
    if args.mode == 'training':
        names += ['qualification', 'qualification-receipt', 'qualification-receipt-sha256']
    result = ['--output', str(output.resolve())]
    for name in names:
        value = getattr(args, name.replace('-', '_'))
        result += ['--'+name, str(value.resolve() if isinstance(value, Path) else value)]
    return result
