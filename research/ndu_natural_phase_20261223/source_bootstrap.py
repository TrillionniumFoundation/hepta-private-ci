"""Verify an exact source closure before importing scientific dependencies."""
import hashlib
import importlib
import importlib.metadata
import json
import os
import stat
from pathlib import Path
import sys

LOCAL = ('model_bridge.py', 'bank_input.py', 'output_store.py', 'tree_records.py',
         'source_bootstrap.py', 'run_worker.py')
UPSTREAM = ('neural_media_model.py', 'neural_media_tree.py', 'neural_media_codecs.py',
            'neural_media_worker.py', 'empirical_entropic_interval.py', 'SOURCE_MANIFEST.json')
PHASE = ('bridge.py', 'source_loader.py', 'SOURCE_MANIFEST.json',
         'vectorized.py', 'backward.py', 'phase_initial.py')
REFERENCE = ('fixed_upper_cost_20261222/fixed_upper.py',
             'fixed_upper_phase_20261222/phase.py',
             'fixed_upper_phase_network_20261222/network.py')


def read(root, name, cap):
    if name.startswith('/') or any(p in ('', '.', '..') for p in name.split('/')):
        raise ValueError('Bounded source-relative path required')
    path = root
    for part in name.split('/'):
        path /= part
        if path.is_symlink():
            raise ValueError('Source symlink forbidden')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 <= info.st_size <= cap:
            raise ValueError('Bounded regular source required')
        raw = stream.read(cap+1)
    if len(raw) > cap:
        raise ValueError('Source file bound exceeded')
    return raw


def verify(root, expected):
    raw = read(root, 'SOURCE_MANIFEST.json', 65536)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('Externally bound complete source manifest differs')
    manifest = json.loads(raw)
    names = set(LOCAL) | {'upstream/'+n for n in UPSTREAM}
    names |= {'phase/'+n for n in PHASE} | {'reference/'+n for n in REFERENCE}
    if manifest['schema'] != 'natural-phase-source-closure-v1' or set(manifest['files']) != names:
        raise ValueError('Exact source closure required')
    if sum(v['bytes'] for v in manifest['files'].values())+len(raw) > 512*1024:
        raise ValueError('Complete source-copy budget exceeded')
    for name, identity in manifest['files'].items():
        body = read(root, name, 262144)
        if len(body) != identity['bytes'] or hashlib.sha256(body).hexdigest() != identity['sha256']:
            raise ValueError('Source identity differs: '+name)
    return manifest


def resource_guard(memory, output_parent):
    if sys.platform != 'linux' or memory != 4294967296:
        raise ValueError('The admitted Linux 4 GiB profile is required')
    lines = Path('/proc/self/cgroup').read_text().splitlines()
    groups = [s[3:] for s in lines if s.startswith('0::')]
    if len(groups) != 1 or '..' in groups[0].split('/'):
        raise ValueError('Exact cgroup v2 leaf required')
    leaf = Path('/sys/fs/cgroup') / groups[0].lstrip('/')
    mem = (leaf/'memory.max').read_text().strip()
    cpu = (leaf/'cpu.max').read_text().strip()
    if mem != str(memory) or cpu != '100000 100000':
        raise ValueError('Actual leaf memory/CPU limits differ')
    allowed = os.sched_getaffinity(0)
    if not allowed:
        raise ValueError('Empty CPU affinity')
    os.sched_setaffinity(0, {min(allowed)})
    after = os.sched_getaffinity(0)
    if len(after) != 1 or not after <= allowed:
        raise ValueError('Single CPU narrowing failed')
    storage = os.statvfs(output_parent)
    free = storage.f_bavail*storage.f_frsize
    if free < 1024**3:
        raise ValueError('One GiB observed private-host free storage required')
    return dict(observed_private_free_bytes=free, storage_reservation_claimed=False,
                memory_max=mem, cpu_max=cpu, affinity_before_count=len(allowed),
                affinity_after=sorted(after))


def load(root, manifest):
    names = ('neural_media_codecs', 'neural_media_model', 'neural_media_tree',
             'neural_media_worker', 'empirical_entropic_interval',
             'bridge', 'source_loader', 'vectorized', 'backward', 'phase_initial',
             'model_bridge', 'bank_input', 'tree_records')
    if any(name in sys.modules for name in names):
        raise ValueError('Fresh verified scientific module namespace required')
    sys.path[:0] = [str(root), str(root/'upstream'), str(root/'phase')]
    versions = manifest['environment']
    if set(versions['packages']) != {'torch', 'numpy', 'scipy', 'mpmath'}:
        raise ValueError('Four explicitly admitted package versions required')
    if sys.version.split()[0] != versions['python']:
        raise ValueError('Admitted Python version differs')
    observed = {n: importlib.metadata.version(n) for n in versions['packages']}
    if observed != versions['packages']:
        raise ValueError('Admitted package metadata versions differ')
    packages = {n: importlib.import_module(n) for n in observed}
    module_versions = {n: str(p.__version__) for n, p in packages.items()}
    if module_versions != observed:
        raise ValueError('Actual imported versions differ from admitted metadata')
    module_entries = {}
    for name, package in packages.items():
        raw = Path(package.__file__).read_bytes()
        if len(raw) > 1024**2:
            raise ValueError('Unexpected module entry size')
        module_entries[name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    torch = packages['torch']
    if torch.__version__ != '2.14.1+cpu' or torch.version.cuda is not None:
        raise ValueError('Original CPU Torch contract differs')
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    if torch.get_default_dtype() != torch.float32:
        raise ValueError('Original F32 default required')
    reference = importlib.import_module('source_loader').load_reference(root/'reference')
    engine = importlib.import_module('vectorized').VectorizedPhaseBridge(reference)
    modules = {name: importlib.import_module(name) for name in
               ('model_bridge', 'bank_input', 'tree_records', 'neural_media_tree',
                'empirical_entropic_interval')}
    return modules, engine, dict(python=sys.version, packages=observed,
        actual_module_versions=module_versions, module_entry_identities=module_entries,
        entire_dependency_package_rehash_claimed=False,
        torch_version=torch.__version__, torch_num_threads=torch.get_num_threads(),
        torch_num_interop_threads=torch.get_num_interop_threads(), foundation_encoder_loaded=False)
