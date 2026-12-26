"""Admit unchanged all8 numerical source and decode already-qualified F64 words."""
import importlib
import importlib.metadata
import os
from pathlib import Path
import platform
import struct
import sys
from prepared400_io import BINDING_KEYS, identity, pins

ENVIRONMENT = {'python': '3.12.16', 'numpy': '2.3.5', 'pillow': '13.0.0'}


def admit(study):
    actual = {'python': platform.python_version(),
              **{name: importlib.metadata.version(name) for name in ('numpy', 'pillow')}}
    if actual != ENVIRONMENT:
        raise ValueError('Frozen numerical comparison environment differs')
    names = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')
    if any(os.environ.get(name) != '1' for name in names):
        raise ValueError('Four reference thread limits must be one')
    metadata = pins()
    for name, expected in metadata['reference_files'].items():
        if identity((study.parent/name).read_bytes()) != expected:
            raise ValueError('Frozen scientific dependency differs: '+name)
    helpers = study/'native_parity_v1'
    for name, expected in metadata['reference_helpers'].items():
        if identity((helpers/name).read_bytes()) != expected:
            raise ValueError('Unchanged comparison helper differs: '+name)
        if Path(name).stem in sys.modules:
            raise ValueError('Fresh reference helper namespace required')
    sys.path.insert(0, str(helpers))
    support = importlib.import_module('native_compare_support')
    comparison = importlib.import_module('compare_all_boundary_control')
    for module in (support, comparison):
        if Path(module.__file__).resolve() != helpers/(module.__name__+'.py'):
            raise ValueError('Conflicting comparison helper origin')
    modules = support.source_admission(study)
    if modules[-1] != metadata['reference_source_manifest_sha256']:
        raise ValueError('Wrong original all8 manifest')
    return support, comparison.Checks, modules, actual


def decode(artifacts, binding, support):
    import numpy as np
    output, control = artifacts['model.hcsno'], artifacts['control.hcsnc']
    output_header = b'HCSNO002'+struct.pack('>II', 2, 1)
    output_header += bytes.fromhex(binding['checkpoint_digest'])+bytes.fromhex(binding['previous_checkpoint_digest'])
    control_header = b'HCSNC002'+struct.pack('>II', 2, 1)
    control_header += b''.join(bytes.fromhex(binding[key]) for key in BINDING_KEYS)
    control_header += struct.pack('>IIII', 38, 16, 2, 0)+struct.pack('<ddd', .25, 4., .0005)
    if (len(output) != 7208 or output[:80] != output_header
            or len(control) != 648 or control[:184] != control_header):
        raise ValueError('Previously qualified model envelope headers differ')
    arrays = {}
    for raw, offset, layout in ((output, 80, support.OUTPUT), (control, 184, support.CONTROL)):
        for name, shape in layout:
            size = 8*int(np.prod(shape))
            words = raw[offset:offset+size]
            value = np.frombuffer(words, dtype='<f8').reshape(shape).copy()
            if (not np.isfinite(value).all() or np.any(np.abs(value) > 16)
                    or support.words(value) != words):
                raise ValueError('A model parameter changed or exceeded its finite box')
            arrays[name] = value
            offset += size
        if offset != len(raw):
            raise ValueError('Trailing model words')
    mean = arrays.pop('observed_fit_mean')
    encoder = b'hepta.hcsn.qvi.initial-state.v1.f64.5-features.8-cells.2400-affine-parameters'
    encoder += b'\0'+support.words(arrays['adapter'])+bytes(2352*8)
    return arrays, mean, identity(encoder)['sha256']


def unchanged(study):
    metadata = pins()
    for name, expected in metadata['reference_files'].items():
        if identity((study.parent/name).read_bytes()) != expected:
            raise ValueError('Scientific source changed during comparison')
    for name, expected in metadata['reference_helpers'].items():
        if identity((study/'native_parity_v1'/name).read_bytes()) != expected:
            raise ValueError('Original helper changed during comparison')
