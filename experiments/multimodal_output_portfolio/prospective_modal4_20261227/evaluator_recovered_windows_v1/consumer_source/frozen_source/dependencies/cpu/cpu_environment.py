"""Current CPU environment gate, including the newly pinned image processor."""
import importlib.metadata as metadata
import os
from pathlib import Path
import platform
import sys
from gpu_io import checked, descriptor, hash_file, need, parse, stable


def observe(requirement, check):
    need(requirement['schema'] == 'ndu.cpu28.environment-requirement.v1', 'CPU-specific environment contract')
    python = requirement['python']
    need(platform.python_version() == '3.12.3' and sys.platform == 'linux'
         and sys.executable == python['executable']
         and str(Path(sys.executable).resolve()) == python['path'], 'Actual CPU interpreter invocation and file')
    need(hash_file(Path(python['path']), 16 << 20, check) == {k: python[k] for k in ('bytes', 'sha256')}, 'Whole original interpreter')
    packages = {}
    for dist in metadata.distributions():
        name = dist.metadata['Name'].lower().replace('_', '-').replace('.', '-')
        need(name not in packages, 'No ambiguous installed package name')
        packages[name] = dist.version
    need(packages == requirement['packages'] and packages['torch'] == '2.14.1+cpu', 'Original exact 39-package CPU environment')
    root = Path(metadata.distribution('transformers').locate_file('transformers'))
    need(len(requirement['transformers_sources']) == 11
         and 'models/gemma4/image_processing_gemma4.py' in requirement['transformers_sources'], 'Ten historical plus one explicit image source')
    originals = {}
    for name, record in requirement['transformers_sources'].items():
        check(); originals[name] = checked(root / name, record, 1 << 20)
    return {'python': python, 'packages': packages, 'transformers_sources': {k: descriptor(v) for k, v in originals.items()},
            'original_transformer_sources': {k: {'original_utf8': v.decode('utf-8'), **descriptor(v)} for k,v in originals.items()},
            'affinity': sorted(os.sched_getaffinity(0)),
            'device': 'cpu', 'cuda_device_access': False,
            'identity_scope': 'whole interpreter, exact distribution versions, eleven full Transformers sources; not all transitive library files'}


def source_gate(source, expected_sha):
    source = Path(source)
    raw = stable(source / 'SOURCE_MANIFEST.json', 1 << 20)
    need(descriptor(raw)['sha256'] == expected_sha, 'Frozen CPU backend manifest')
    mf = parse(raw); need(mf['schema'] == 'ndu.cpu28.source-manifest.v1', 'Independent CPU source version')
    need(len(mf['files']) <= 64, 'Bounded complete CPU source closure')
    namespace = set()
    for item in source.rglob('*'):
        need(not item.is_symlink(), 'No source namespace symlink')
        if item.is_file(): namespace.add(item.relative_to(source).as_posix())
        need(len(namespace) <= 65, 'No expanded or untracked source namespace')
    need(namespace == set(mf['files']) | {'SOURCE_MANIFEST.json'}, 'Every source-directory file is declared')
    actual = {}
    for name, record in mf['files'].items():
        need('/' not in name and name not in ('', '.', '..'), 'Flat frozen CPU source namespace')
        actual[name] = descriptor(checked(source / name, record, 2 << 20))
        if name.endswith('.py') and name[:-3] in sys.modules:
            loaded = Path(sys.modules[name[:-3]].__file__).resolve()
            need(descriptor(stable(loaded, 2 << 20)) == record, 'Loaded local module bytes match the frozen port: ' + name)
    return {'same': True, 'source_manifest_sha256': expected_sha, 'files': actual}
