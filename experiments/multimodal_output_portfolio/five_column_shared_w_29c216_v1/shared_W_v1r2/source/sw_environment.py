"""A new cache-only execution context, using the exact prepared desktop tree.

Old desktop unit_config admits only original F/R jobs and is not patched or
called with a fabricated unit. This stage has a different binding and normal.
"""
import importlib
from pathlib import Path
import platform
import sys
import os
import sw_contract as R
from sw_sources import canonical, pin


def cached_environment(provider_root, preparation, *, retain, check, before=None):
    import gc_contract as C
    from eg_sources import read, parse
    root = Path(provider_root).resolve(strict=True)
    mf = parse(read(root / 'SOURCE_MANIFEST.json'))
    for name in ('desktop_io', 'desktop_contract', 'desktop_normal', 'desktop_admission', 'desktop_environment'):
        path = root / 'controls' / (name + '.py')
        read(path, mf['files']['controls/' + name + '.py'])
        loaded = sys.modules.get(name)
        if loaded is not None and Path(loaded.__file__).resolve() != path:
            raise ValueError('Actual original desktop control namespace')
    sys.path.insert(0, str(root / 'controls'))
    import desktop_contract as dc
    import desktop_environment as env
    import desktop_admission as admission
    if root != dc.SOURCE:
        raise ValueError('The actual installed desktop source root, not a relocated provider attestation')
    original = admission.preparation(preparation, R.PROVIDER_SOURCE, check, full_archive=True)
    contract, contract_raw = dc.contract(root, check)
    current = env.inventory(dc.SHARED, contract['limits'], check)
    if canonical(current) != canonical(parse(original['inventory_original'])):
        raise ValueError('Whole current prepared environment bytes, metadata and namespace unchanged')
    if (sys.executable != dc.PYTHON or str(Path(sys.executable).resolve()) != dc.PYTHON
            or sys.prefix != str(dc.SHARED / 'venv') or platform.python_version() != '3.12.3'
            or platform.system() != 'Linux' or platform.machine() != 'x86_64'
            or sys.byteorder != 'little' or len(os.sched_getaffinity(0)) != 1
            or env.actual_packages() != contract['packages']):
        raise ValueError('Exact actual prepared CPU environment, not an old F/R success flag')
    tfroot = dc.SHARED / 'venv/lib/python3.12/site-packages/transformers'
    sources = {}
    for name, wanted in contract['transformers_sources'].items():
        check(); sources[name] = read(tfroot / name, wanted, 1 << 20)
    kept = {}
    for name, body in ((k, v) for k, v in original.items() if type(v) is bytes):
        C.keep(retain, 'sw.environment.original_preparation', {'name': name, 'raw': body})
        kept[name] = pin(body)
    for name, body in original['normal_originals'].items():
        C.keep(retain, 'sw.environment.original_normal', {'name': name, 'raw': body})
        kept['normal:' + name] = pin(body)
    current_raw = canonical(current)
    C.keep(retain, 'sw.environment.complete_current_inventory', {'raw': current_raw})
    C.keep(retain, 'sw.environment.complete_implementation_sources', sources)
    C.keep(retain, 'sw.environment.complete_contract', {'raw': contract_raw})
    value = {'profile': R.PROFILE, 'stage': 'project',
        'original_preparation': kept, 'contract_original': pin(contract_raw),
        'current_inventory': pin(current_raw),
        'actual_transformer_source_originals': {k: pin(v) for k, v in sources.items()},
        'model_asset_bodies_read_by_new_calculation': 0,
        'old_F_normals_and_model_asset_origin_admitted_separately': True,
        'old_F_or_R_unit_admission_claimed': False}
    C.keep(retain, 'sw.environment.before' if before is None else 'sw.environment.after', value)
    if before is not None:
        if value != before: raise ValueError('New projection stage environment changed')
        return value
    for key in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS',
                'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS', 'RAYON_NUM_THREADS'):
        os.environ[key] = '1'
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
                      HF_HUB_DISABLE_TELEMETRY='1', TOKENIZERS_PARALLELISM='false')
    import numpy as np
    import torch
    if (torch.__version__ != '2.14.1+cpu' or torch.version.cuda is not None
            or torch.is_inference_mode_enabled() or np.__version__ != '2.4.6'):
        raise ValueError('Actual original CPU floating computation implementation')
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    return torch, np, value


def ndu_environment(record, *, retain):
    from eg_sources import descriptor, parse
    import gc_contract as C
    raw = descriptor(record); value = parse(raw)
    C.keep(retain, 'sw.ndu_environment.original', {'source': record, 'raw': raw})
    if (value.get('schema') != 'ndu.encoder-GC.current-environment.v1'
            or value.get('python_version') != sys.version
            or value.get('implementation') != sys.implementation.name
            or value['python_executable']['path'] != str(Path(sys.executable).resolve())
            or 'torch' in sys.modules):
        raise ValueError('Separate actual NDU process, with no Torch imported')
    descriptor(value['python_executable'], 64 << 20)
    import numpy as np
    actual = {'numpy': np, 'numpy_core': importlib.import_module('numpy._core._multiarray_umath')}
    if value['numpy_version'] != np.__version__ or set(value['modules']) != set(actual):
        raise ValueError('Actual NumPy/module identity')
    for name, module in actual.items():
        expected = value['modules'][name]
        if expected['path'] != str(Path(module.__file__).resolve()):
            raise ValueError('Actual loaded numeric file location')
        descriptor(expected, 64 << 20)
    return value
