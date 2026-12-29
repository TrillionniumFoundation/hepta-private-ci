"""Admission of the exact existing numeric/encoder/sampler source closures."""
from pathlib import Path
import importlib
import sys
import ld_contract as C
from ld_io import need, inventory, read, take, pin, parse


def configure(own_root, own_sha, binding, guard):
    own = inventory(own_root, own_sha, guard)
    need(binding['same_point_source_manifest_sha256'] == C.SAME_POINT_SHA
         and binding['forward_source_manifest_sha256'] in C.FORWARD_SOURCES
         and binding['sampler_source_manifest_sha256'] == C.SAMPLER_SHA,
         'Three independent original source identities, never relabelled')
    parent = inventory(binding['same_point_root'], C.SAME_POINT_SHA, guard)
    sampler = inventory(binding['sampler_root'], C.SAMPLER_SHA, guard)
    provider_sha = binding['forward_source_manifest_sha256']
    provider = inventory(binding['forward_source_root'], provider_sha, guard)
    sp = Path(binding['same_point_root']); fp = Path(binding['forward_source_root'])
    for n in ('eg_sources', 'eg_contract'):
        need(n not in sys.modules, 'Fresh same-point bootstrap module namespace')
    sys.path.insert(0, str(sp / 'source'))
    from eg_sources import configure as inherited
    configured = inherited(sp, C.SAME_POINT_SHA, fp, provider_sha)
    sys.path.insert(0, str(Path(binding['sampler_root'])))
    sys.path.insert(0, str(fp / 'controls'))
    sys.dont_write_bytecode = True
    # Source admission above precedes package import. No Torch, foundation
    # forward, native worker or target is invoked by this operation.
    import numpy as np
    need(sys.version_info[:2] == (3, 12), 'Explicit desktop Python3.12 caller, not old ROG3.14')
    environment = take(binding['current_environment'], 8 << 20, guard)
    wanted = parse(environment)
    need(wanted.get('schema') == 'ndu.encoder-GC.current-environment.v1'
         and wanted.get('python_version') == sys.version
         and wanted.get('implementation') == sys.implementation.name
         and Path(sys.executable).resolve() == Path(wanted['python_executable']['path']),
         'Same actual observed Python, not a copied environment label')
    take(wanted['python_executable'], 32 << 20, guard)
    core = importlib.import_module('numpy._core._multiarray_umath')
    need(np.__version__ == wanted['numpy_version'] and set(wanted['modules']) == {'numpy', 'numpy_core'},
         'Original current-environment module ABI')
    for name, module in (('numpy', np), ('numpy_core', core)):
        need(Path(module.__file__).resolve() == Path(wanted['modules'][name]['path']),
             'Actual loaded module path: ' + name)
        take(wanted['modules'][name], 32 << 20, guard)
    need('torch' not in sys.modules, 'NDU execution process does not load a foundation model')
    runtime = {'python_version': sys.version, 'executable': sys.executable,
               'resolved_python': wanted['python_executable'], 'numpy_version': np.__version__,
               'modules': wanted['modules'], 'root_environment_original': pin(environment),
               'historical_resource_sample_is_not_current_memory_or_load': True,
               'this_binary_observation_is_not_a_new_complete_environment_installation': True}
    return {'own': own, 'same_point': parent, 'sampler': sampler, 'forward_provider': provider,
            'inherited_bootstrap': configured, 'runtime': runtime}


def preserve_sources(before, writer, guard):
    for role in ('own', 'same_point', 'sampler', 'forward_provider'):
        item = before[role]; root = Path(item['root'])
        writer.raw('source/' + role + '/SOURCE_MANIFEST.json',
                   read(root / 'SOURCE_MANIFEST.json', 2 << 20, item['manifest'], guard))
        for name, wanted in item['files'].items():
            guard()
            writer.raw('source/' + role + '/' + name, read(root / name, 16 << 20, wanted, guard))


def after(before, guard):
    result = {}
    for role in ('own', 'same_point', 'sampler', 'forward_provider'):
        wanted = before[role]
        result[role] = inventory(wanted['root'], wanted['manifest']['sha256'], guard)
        need(result[role] == wanted, 'Full original source closure unchanged: ' + role)
    take(before['runtime']['resolved_python'], 32 << 20, guard)
    for descriptor in before['runtime']['modules'].values():
        take(descriptor, 32 << 20, guard)
    return result
