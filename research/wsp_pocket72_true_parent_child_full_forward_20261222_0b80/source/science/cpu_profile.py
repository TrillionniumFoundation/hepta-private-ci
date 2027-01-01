"""Observed CPU numerical configuration; no Torch import at module import."""
import collections
import importlib.metadata
import inspect
import math
import os
from pathlib import Path
import struct
import sys
import cloud_support as cs

def package_profile(expected):
    records = {}
    for name, pin in expected.items():
        dist = importlib.metadata.distribution(name)
        cs.need(dist.version == pin['version'], 'EXACT_CPU_DISTRIBUTION_VERSION:' + name)
        path = Path(dist._path) / 'METADATA'
        raw = cs.read_bound(path, pin, 512 << 10)
        records[name] = {'version': dist.version, 'metadata_bytes': len(raw),
                         'metadata_sha256': cs.sha(raw), 'metadata_path': str(path),
                         'wheel_native_bytes_fully_hashed': name not in ('torch', 'numpy')}
    return records

def safetensors_header(path, expected_bytes):
    """Read only the bounded header; no tensor instantiation or dtype conversion."""
    cs.need(path.stat().st_size == expected_bytes, 'HEADER_FILE_SIZE')
    with path.open('rb') as f:
        first = f.read(8); cs.need(len(first) == 8, 'SAFETENSORS_LENGTH')
        length = struct.unpack('<Q', first)[0]
        cs.need(0 < length <= 1 << 20 and 8 + length < expected_bytes, 'SAFETENSORS_HEADER_CAP')
        raw = f.read(length); cs.need(len(raw) == length, 'SAFETENSORS_HEADER_READ')
    header = cs.unique_json(raw); dtype_counts = collections.Counter(); ranges = []
    sizes = {'BOOL': 1, 'U8': 1, 'I8': 1, 'I16': 2, 'I32': 4, 'I64': 8,
             'F16': 2, 'BF16': 2, 'F32': 4, 'F64': 8}
    for name, item in header.items():
        if name == '__metadata__': continue
        cs.need(type(item) is dict and set(item) == {'dtype', 'shape', 'data_offsets'}
                and item['dtype'] in sizes and type(item['shape']) is list
                and all(type(v) is int and v >= 0 for v in item['shape']), 'SAFETENSORS_DESCRIPTOR')
        offsets = item['data_offsets']
        cs.need(type(offsets) is list and len(offsets) == 2
                and all(type(v) is int and 0 <= v <= expected_bytes - 8 - length for v in offsets)
                and offsets[1] - offsets[0] == math.prod(item['shape']) * sizes[item['dtype']],
                'SAFETENSORS_EXTENT')
        dtype_counts[item['dtype']] += 1; ranges.append(tuple(offsets))
    ranges.sort(); cursor = 0
    for lo, hi in ranges:
        cs.need(lo == cursor, 'SAFETENSORS_COMPLETE_NONOVERLAPPING_EXTENTS'); cursor = hi
    cs.need(cursor == expected_bytes - 8 - length, 'SAFETENSORS_COMPLETE_PAYLOAD')
    return {'header_bytes': length, 'header_sha256': cs.sha(raw),
            'tensor_count': len(ranges), 'stored_dtype_counts': dict(dtype_counts)}

def source_profile(cell):
    """Observed Python implementations, not a hash of every native library."""
    classes = [type(cell.model.encoder), type(cell.model.encoder.config)]
    items = []
    for cls in classes:
        filename = inspect.getsourcefile(cls)
        cs.need(filename is not None, 'MODEL_CLASS_SOURCE_MISSING')
        with open(filename, 'rb') as f: raw = f.read((2 << 20) + 1)
        cs.need(len(raw) <= 2 << 20, 'MODEL_CLASS_SOURCE_CAP')
        items.append({'class': cls.__module__ + '.' + cls.__qualname__, 'source_bytes': len(raw),
                      'source_sha256': cs.sha(raw)})
    return items

def observe(torch, cell, packages, snapshot):
    raw = cell.model
    state = list(cell.named_parameters()) + list(cell.named_buffers())
    floating = [(name, value) for name, value in state if value.is_floating_point()]
    cs.need(all(value.dtype == torch.float32 and value.device.type == 'cpu' for _, value in floating),
            'ALL_FLOATING_PARAMETERS_AND_BUFFERS_ARE_ACTUAL_CPU_F32')
    cs.need(type(raw.encoder).__name__ == 'ModernBertModel'
            and raw.encoder.config.hidden_size == 768 and raw.encoder.config.num_hidden_layers == 22
            and raw.encoder.config._attn_implementation == 'sdpa'
            and len(raw.head.layers) == 2, 'FIXED_ACTUAL_ARCHITECTURE')
    numeric = {'schema': 'hepta-pocket72-new-rog-cpu-epoch-v1', 'python': sys.version,
        'platform': {'system': os.uname().sysname, 'release': os.uname().release,
                     'version': os.uname().version, 'machine': os.uname().machine}, 'packages': packages, 'torch': str(torch.__version__),
        'CUDA': torch.version.cuda, 'HIP': torch.version.hip, 'device_name': 'CPU',
        'configured_training_amp_dtype': cs.unique_json((snapshot / 'rl_agent_config.json').read_bytes()).get('amp_dtype'),
        'compute_dtype': 'torch.float32', 'autocast_cpu_enabled': torch.is_autocast_enabled('cpu'),
        'default_dtype': str(torch.get_default_dtype()),
        'generic_fp32_precision': torch.backends.fp32_precision,
        'mkldnn_matmul_fp32_precision': torch.backends.mkldnn.matmul.fp32_precision,
        'mkldnn_conv_fp32_precision': torch.backends.mkldnn.conv.fp32_precision,
        'mkldnn_rnn_fp32_precision': torch.backends.mkldnn.rnn.fp32_precision,
        'denormal_flush_requested': False, 'denormal_setter_returned_true': True,
        'mkldnn_enabled': torch.backends.mkldnn.enabled,
        'mkldnn_deterministic': torch.backends.mkldnn.deterministic,
        'mkl_available': torch.backends.mkl.is_available(),
        'openmp_available': torch.backends.openmp.is_available(),
        'cpu_capability': torch.backends.cpu.get_cpu_capability(),
        'deterministic_algorithms_enabled': torch.are_deterministic_algorithms_enabled(),
        'intraop_threads': torch.get_num_threads(), 'interop_threads': torch.get_num_interop_threads(),
        'encoder_reference_compile_config': getattr(raw.encoder.config, 'reference_compile', None),
        'implementation_sources': source_profile(cell), 'floating_parameter_and_buffer_count': len(floating),
        'floating_parameter_and_buffer_bytes': sum(t.numel() * t.element_size() for _, t in floating),
        'seed': 20261007, 'same_as_historical_ROCm_producer': False,
        'same_as_T4_producer': False, 'parameter_profile_unchanged': True,
        'framework_compatibility_is_not_numerical_equivalence': True}
    cs.need(not numeric['autocast_cpu_enabled'] and numeric['intraop_threads'] == 2
            and numeric['interop_threads'] == 1
            and all(numeric[key] == 'ieee' for key in ('generic_fp32_precision',
                'mkldnn_matmul_fp32_precision', 'mkldnn_conv_fp32_precision', 'mkldnn_rnn_fp32_precision')),
            'FINAL_CPU_FP32_PROFILE')
    return numeric

def check_reference(actual, reference, arm):
    cs.need(arm in ("parent", "child"), "FIXED_PROFILE_ARM")
    fields = ("floating_parameter_and_buffer_count", "floating_parameter_and_buffer_bytes")
    expected = {k: v for k, v in reference.items() if k not in fields}
    observed = {k: v for k, v in actual.items() if k not in fields}
    cs.need(observed == expected, "COMMON_CPU_PROFILE_EQUALS_SAVED_REFERENCE")
    offset_count, offset_bytes = ((2, 264) if arm == "parent" else (0, 0))
    cs.need(actual[fields[0]] == reference[fields[0]] - offset_count and
            actual[fields[1]] == reference[fields[1]] - offset_bytes, "DECLARED_ARM_FLOATING_PARAMETER_PROFILE")
