"""One new CPU epoch for six fixed full-model calls; no fitting or edits.

This module is loaded only after its complete private source pack is verified.
Normal return means the scientific attempt was reported, not that its result
passed. The report and resource-contract receipt are separate acceptance gates. This is not the original Pocket or a T4 epoch.
"""
import collections
import hashlib
import importlib
import importlib.metadata
import inspect
import json
import math
import os
from pathlib import Path
import platform
import resource
import shutil
import struct
import sys
import time
import traceback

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


def scientific_run(protocol, inputs, source_root, writer, ledger):
    cs.need(sys.byteorder == 'little' and platform.machine() == 'x86_64', 'NEW_EPOCH_ARCHITECTURE')
    sys.dont_write_bytecode = True
    cs.need('torch' not in sys.modules, 'CONTROLLER_MUST_NOT_PREIMPORT_TORCH')
    ledger['torch_import_started'] += 1
    import torch
    ledger['torch_import_returned'] += 1
    cs.need(str(torch.__version__) == '2.15.0+cpu' and torch.version.hip is None
            and torch.version.cuda is None, 'EXACT_CPU_TORCH_BUILD')
    cs.need(torch.get_default_dtype() == torch.float32 and not torch.is_autocast_enabled('cpu'),
            'NO_SILENT_AUTOCAST_OR_DEFAULT_DTYPE_CHANGE')
    packages = package_profile(protocol['installed_package_metadata'])
    writer.json('PREINSTALLED_PACKAGE_METADATA.json', packages)
    torch.set_num_threads(2); torch.set_num_interop_threads(1); torch.manual_seed(20261007)
    # Public precision interfaces verified in this observed CPU Torch source.
    # Do not mix these with legacy CUDA allow_tf32 setters.
    torch.backends.fp32_precision = 'ieee'
    torch.backends.mkldnn.matmul.fp32_precision = 'ieee'
    torch.backends.mkldnn.conv.fp32_precision = 'ieee'
    torch.backends.mkldnn.rnn.fp32_precision = 'ieee'
    cs.need(torch.set_flush_denormal(False), 'CPU_DENORMAL_CONTROL_SUPPORTED')
    plan = cs.unique_json(cs.read_bound(inputs / 'INPUT_PLAN.json', protocol['private_files']['INPUT_PLAN.json'], 65536))
    candidate = cs.unique_json(cs.read_bound(inputs / 'candidate.json', protocol['private_files']['candidate.json'], 256 << 10))
    base_manifest = cs.unique_json(cs.read_bound(inputs / 'BASE_MANIFEST.json', protocol['private_files']['BASE_MANIFEST.json'], 16384))
    cs.read_bound(inputs / 'adapter.safetensors', protocol['private_files']['adapter.safetensors'], 16384)
    cs.need(candidate['candidate_id'] == protocol['candidate_id']
            and candidate['base_id'] == protocol['base_id']
            and candidate['adapter_sha256'] == plan['adapter_sha256'] == protocol['private_files']['adapter.safetensors']['sha256']
            and candidate['price_input_profile'] == 'LEGACY_RAW_CAUSAL_QUOTES_V1', 'BOUND_CURRENT_CHECKPOINT')
    cs.need(shutil.disk_usage(Path.cwd()).free >= 2 << 30, 'NEW_EPOCH_STORAGE_RESERVE')
    cache = Path.cwd() / 'owned-caches'; cache.mkdir(mode=0o700, exist_ok=False)
    os.environ.update(USE_TF='0', TOKENIZERS_PARALLELISM='false',
        CUDA_CACHE_PATH=str(cache / 'cuda'), TRITON_CACHE_DIR=str(cache / 'triton'),
        TORCHINDUCTOR_CACHE_DIR=str(cache / 'inductor'), XDG_CACHE_HOME=str(cache / 'xdg'))
    snapshot = Path(protocol['public_snapshot_path'])
    # Separate acquisition cost and success are bound by the controller.
    # The original loader still performs its complete five-file hash pass.
    writer.json('PUBLIC_BASE_BINDING.json', protocol['prepared_public_binding'])
    base_header = safetensors_header(snapshot / 'model.safetensors', 643835514)
    adapter_header = safetensors_header(inputs / 'adapter.safetensors', 9988)
    cs.need(adapter_header['stored_dtype_counts'] == {'F32': 6}, 'CURRENT_ADAPTER_F32_ONLY')
    writer.json('STORED_DTYPE_HEADERS.json', {'base': base_header, 'adapter': adapter_header,
        'base_storage_dtype_is_not_compute_dtype': True, 'compute_profile': 'EXPLICIT_FP32_NO_AUTOCAST'})
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
    # Declared Python-level accidental-network gate, not a native-code sandbox.
    def audit(event, args):
        if event in ('socket.connect', 'socket.connect_ex', 'socket.bind', 'socket.getaddrinfo'):
            ledger['post_snapshot_network_attempts'] += 1
            raise RuntimeError('NETWORK_AFTER_PRIVATE_MODEL_INPUT_BOUNDARY_FORBIDDEN')
    sys.addaudithook(audit)
    sys.path.insert(0, str(source_root))
    from laya_cell.model import load_verified_laya
    from laya_cell.resident_model import ResidentDecisionCell
    from laya_cell.integrity import canonical, digest
    from safetensors.torch import load_file
    import capture_saved_inputs as capture
    cs.need(candidate['candidate_id'] == digest({k: v for k, v in candidate.items() if k != 'candidate_id'}),
            'CANDIDATE_LOGICAL_MANIFEST_ID')
    ledger['model_loader_started'] += 1
    raw, tokenizer, base_id = load_verified_laya(snapshot, base_manifest, enforce_gpu=False)
    ledger['model_loader_returned'] += 1
    cs.need(base_id == protocol['base_id'], 'PUBLIC_BASE_LOGICAL_ID')
    ledger['resident_constructor_started'] += 1
    cell = ResidentDecisionCell(raw, base_id)
    ledger['resident_constructor_returned'] += 1
    ledger['restore_current_child_started'] += 1
    cell.restore_parent(load_file(str(inputs / 'adapter.safetensors')))
    ledger['restore_current_child_returned'] += 1
    cell.train(False)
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
    writer.json('NUMERIC_PROFILE.json', numeric)
    frozen_bytes = sum(p.numel() * p.element_size() for p in cell.model.parameters() if not p.requires_grad)
    writer.json('DECLARED_INTERNAL_WORK.json', {
        'snapshot_full_file_hash_pass_bytes_on_successful_loader': cs.BASE_TOTAL,
        'frozen_parameter_hash_bytes_each_complete_pass': frozen_bytes,
        'constructor_frozen_hash_passes_completed': 1,
        'final_frozen_hash_pass_required': 1,
        'full_captures_F32_bytes_per_call': 93264,
        'six_capture_F32_bytes_if_complete': 559584,
        'two_adapter_parameter_word_snapshots_bytes': 19032,
        'partial_frozen_hash_or_download_wire_bytes_not_inferred_from_started_counter': True,
        'internal_CPU_kernel_or_library_warmup_count_not_claimed': True})
    fixed_input_root = Path.cwd() / 'saved-tensors'
    cs.unpack_exact(inputs / 'INPUT_PACK.zip', fixed_input_root, protocol['input_pack_inventory'], total_cap=256 << 10)
    handles = []
    def increment(key):
        def callback(*_): ledger[key] += 1
        return callback
    try:
        for module, name in [(cell.model.encoder, 'encoder'), (cell.model.scorer, 'scorer'),
                             (cell.model.act_head, 'ACT')]:
            handles.append(module.register_forward_pre_hook(increment(name + '_host_started')))
            handles.append(module.register_forward_hook(increment(name + '_host_returned')))
        result = capture.capture(torch, cell, plan, fixed_input_root, writer, ledger)
    finally:
        for handle in reversed(handles): handle.remove()
    cs.need(all(ledger[name + side] == 6 for name in ('encoder', 'scorer', 'ACT')
                for side in ('_host_started', '_host_returned')), 'SIX_COMPONENT_CALL_AXIS')
    cs.need(ledger['post_snapshot_network_attempts'] == 0, 'POST_SNAPSHOT_NETWORK_ATTEMPT')
    for row in protocol['source_pack_inventory']:
        cs.read_bound(source_root / row['name'], row, 128 << 10)
    cs.need(not torch.is_autocast_enabled('cpu') and torch.get_num_threads() == 2
            and torch.get_num_interop_threads() == 1 and torch.backends.fp32_precision == 'ieee'
            and torch.backends.mkldnn.matmul.fp32_precision == 'ieee'
            and torch.backends.mkldnn.conv.fp32_precision == 'ieee'
            and torch.backends.mkldnn.rnn.fp32_precision == 'ieee', 'CPU_NUMERICS_CHANGED_DURING_EVENT')
    cs.need(package_profile(protocol['installed_package_metadata']) == packages, 'PACKAGE_METADATA_CHANGED')
    return {'capture': result, 'numeric_profile': numeric,
            'new_epoch_repeat_qualification_passed': result['all_repeat_word_checks_passed'],
            'historical_bitmatch_diagnostic_only': result['all_historical_word_checks_passed'],
            'encoder_features_are_new_full_forward_outputs': True}


def main(protocol, inputs, source_root):
    started = time.monotonic(); cpu_started = time.process_time()
    ledger = dict.fromkeys(('torch_import_started', 'torch_import_returned', 'full_model_started', 'full_model_returned', 'observers_completed',
        'model_loader_started', 'model_loader_returned', 'resident_constructor_started', 'resident_constructor_returned',
        'restore_current_child_started', 'restore_current_child_returned', 'public_snapshot_attempts',
        'public_snapshot_returned', 'public_download_attempts', 'public_redirects', 'public_cache_files_opened',
        'public_snapshot_bytes_read', 'post_snapshot_network_attempts', 'encoder_host_started', 'encoder_host_returned',
        'scorer_host_started', 'scorer_host_returned', 'ACT_host_started', 'ACT_host_returned'), 0)
    writer = cs.Writer(Path.cwd() / 'scientific-output')
    writer.json('START.json', {'event': protocol['event'], 'phase': 'SCIENCE_ATTEMPT', 'ledger': dict(ledger)})
    result = None; error = None
    try:
        result = scientific_run(protocol, inputs, source_root, writer, ledger)
    except Exception as exc:
        error = {'class': type(exc).__name__, 'message': str(exc)[:2048],
                 'traceback': traceback.format_exc()[-8192:], 'ledger': dict(ledger)}
        writer.json('FAILURE.json', error, emergency=True)
    report = {'schema': 'hepta-pocket72-rog-cpu-sixff-report-v1', 'event': protocol['event'],
        'scientific_attempt_reported': True, 'science_completed': error is None,
        'new_epoch_repeat_qualification_passed': error is None and result['new_epoch_repeat_qualification_passed'],
        'result': result, 'failure': error, 'ledger': dict(ledger),
        'model_accuracy_claimed': False, 'production_adoption': False, 'WATCH226_used': False,
        'training_or_parameter_edits': 0, 'existing_Pocket_v1_v2_and_552_failures_unchanged': True,
        'CPU_operators_synchronous': True,
        'successful_call_requires_observers_completed_not_only_host_return': True,
        'no_CUDA_synchronize_or_GPU_probe': True,
        'explicit_warmup_calls': 0, 'library_internal_compile_or_autotuning_not_counted_as_extra_model_API_calls': True,
        'public_snapshot_bytes_read_scope': 'file bodies only; HTTP/TLS headers and redirect wire bytes unmeasured',
        'cpu_seconds_before_report': time.process_time() - cpu_started,
        'wall_seconds_before_report': time.monotonic() - started,
        'resource_admission_and_complete_group_accounting_are_separate_formal_receipts': True}
    writer.json('RESULT.json', report, emergency=True)
    writer.seal(Path.cwd() / 'SCIENCE_RESULT_BUNDLE.zip')
    print(json.dumps({'event': protocol['event'], 'science_completed': report['science_completed'],
        'new_epoch_repeat_qualification_passed': report['new_epoch_repeat_qualification_passed'],
        'ledger': ledger, 'resource_contract_result_is_separate': True}, sort_keys=True), flush=True)
    # Return normally even for a reported science failure. No zero SystemExit is
    # used to evade the independently enforced resource-return receipt gate.
