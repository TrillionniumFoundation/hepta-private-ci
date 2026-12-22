"""Actual parent72 + current child72 on one fixed CPU producer; no fit/edit.

Only the controller may open labels, after the actual full raw-output seal.
Normal return means this attempt was reported, not that it passed its gates.
"""
import gc
import os
from pathlib import Path
import resource
import shutil
import sys
import time
import traceback
import weakref
import cloud_support as cs
import cpu_profile as profile
import capture_saved_inputs as capture
import paired_quality as quality

ARM_KEYS = capture.COUNT_KEYS + ('model_loader_started', 'model_loader_returned',
    'cell_constructor_started', 'cell_constructor_returned', 'restore_started', 'restore_returned',
    'encoder_host_started', 'encoder_host_returned', 'scorer_host_started', 'scorer_host_returned',
    'ACT_host_started', 'ACT_host_returned', 'numeric_profile_observations')

def read_json_file(inputs, protocol, name, cap):
    return cs.unique_json(cs.read_bound(inputs / name, protocol['private_files'][name], cap))

def one_arm(torch, arm, plan, protocol, inputs, snapshot, base_manifest, reference,
            fixed_input_root, writer, ledger):
    from laya_cell.model import load_verified_laya, TradingDecisionCell
    from laya_cell.resident_model import ResidentDecisionCell
    from safetensors.torch import load_file
    began = time.monotonic(); cpu = time.process_time()
    counts = ledger['arms'][arm]
    counts['model_loader_started'] += 1
    raw, tokenizer, base_id = load_verified_laya(snapshot, base_manifest, enforce_gpu=False)
    counts['model_loader_returned'] += 1
    cs.need(base_id == protocol['base_id'], 'FIXED_COMMON_BASE_LOGICAL_ID')
    counts['cell_constructor_started'] += 1
    cell = TradingDecisionCell(raw, base_id) if arm == 'parent' else ResidentDecisionCell(raw, base_id)
    counts['cell_constructor_returned'] += 1
    factors = load_file(str(inputs / protocol['arms'][arm]['adapter_file']), device='cpu')
    expected = plan['arms'][arm]['tensor_words']
    cs.need(set(factors) == set(expected) and all(t.dtype == torch.float32 and t.device.type == 'cpu'
            and list(t.shape) == expected[n]['shape'] for n, t in factors.items()),
            'ACTUAL_F32_ARM_FACTORS_BEFORE_RESTORE')
    counts['restore_started'] += 1
    if arm == 'parent':
        cell.restore_trainable(factors)
    else:
        cell.restore_parent(factors, allow_scorer_only=False)
    counts['restore_returned'] += 1
    del factors
    cell.train(False)
    packages = profile.package_profile(protocol['installed_package_metadata'])
    numeric_before = profile.observe(torch, cell, packages, snapshot)
    counts['numeric_profile_observations'] += 1
    profile.check_reference(numeric_before, reference, arm)
    writer.json(arm + '_NUMERIC_BEFORE.json', numeric_before)
    handles = []
    def increment(key):
        def callback(*_): counts[key] += 1
        return callback
    try:
        for module, name in ((cell.model.encoder, 'encoder'), (cell.model.scorer, 'scorer'),
                             (cell.model.act_head, 'ACT')):
            handles.append(module.register_forward_pre_hook(increment(name + '_host_started')))
            handles.append(module.register_forward_hook(increment(name + '_host_returned')))
        captured = capture.capture(torch, cell, plan, arm, fixed_input_root, writer, counts)
    finally:
        for handle in reversed(handles): handle.remove()
    cs.need(all(counts[name + side] == 72 for name in ('encoder', 'scorer', 'ACT')
                for side in ('_host_started', '_host_returned')), 'FIXED_COMPONENT_72_AXIS')
    packages_after = profile.package_profile(protocol['installed_package_metadata'])
    numeric_after = profile.observe(torch, cell, packages_after, snapshot)
    counts['numeric_profile_observations'] += 1
    profile.check_reference(numeric_after, reference, arm)
    cs.need(numeric_before == numeric_after, 'ARM_NUMERIC_PROFILE_CHANGED')
    writer.json(arm + '_NUMERIC_AFTER.json', numeric_after)
    result = {'arm': arm, 'capture': captured, 'numeric_before': numeric_before,
              'numeric_after': numeric_after, 'ledger': dict(counts),
              'cpu_seconds_through_final_profile': time.process_time() - cpu,
              'wall_seconds_through_final_profile': time.monotonic() - began,
              'constructor_base_hash_passes': 1, 'final_base_hash_passes': 1,
              'logical_snapshot_hash_bytes': cs.BASE_TOTAL,
              'norm_report_called': False, 'merged_effective_weights_used_for_forward': False}
    # Weak references expose lifetime only. They do not measure native allocator release.
    refs = (weakref.ref(cell), weakref.ref(raw))
    return result, refs

def scientific_run(protocol, inputs, source_root, writer, ledger, label_reader):
    cs.need('torch' not in sys.modules and sys.byteorder == 'little', 'NO_EARLY_TORCH')
    plan = read_json_file(inputs, protocol, 'INPUT_PLAN.json', 256 << 10)
    base_manifest = read_json_file(inputs, protocol, 'BASE_MANIFEST.json', 16384)
    reference = read_json_file(inputs, protocol, 'REFERENCE_NUMERIC_PROFILE.json', 65536)
    candidates = {a: read_json_file(inputs, protocol, protocol['arms'][a]['manifest_file'], 256 << 10)
                  for a in ('parent', 'child')}
    from laya_cell.integrity import digest
    for arm in ('parent', 'child'):
        c = candidates[arm]; expected = protocol['arms'][arm]
        cs.need(c['candidate_id'] == expected['candidate_id'] ==
                digest({k:v for k,v in c.items() if k != 'candidate_id'})
                and c['base_id'] == protocol['base_id'] and c['pretrained_base_unchanged'] is True
                and c['adapter_sha256'] == protocol['private_files'][expected['adapter_file']]['sha256']
                == plan['arms'][arm]['adapter_sha256'], 'EXACT_ARM_LINEAGE_AND_MANIFEST')
    parent, child = candidates['parent'], candidates['child']
    cs.need(parent['action_head_trained'] is False and child['action_head_trained'] is True
            and child['parent_id'] == parent['candidate_id']
            and child['base_revision'] == parent['base_revision'] == base_manifest['revision']
            and child['action_adapter_validation']['parent_manifest_sha256'] ==
                protocol['private_files']['parent_candidate.json']['sha256']
            and child['action_adapter_validation']['parent_adapter_sha256'] == parent['adapter_sha256']
            and child['price_input_profile'] == child['parent_price_input_profile'] == 'LEGACY_RAW_CAUSAL_QUOTES_V1',
            'TRUE_PARENT_AND_SAVED_LEGACY_INPUT_LINEAGE')
    cs.need(shutil.disk_usage(Path.cwd()).free >= 2 << 30, 'OWN_STORAGE_RESERVE')
    cache = Path.cwd() / 'owned-caches'; cache.mkdir(mode=0o700, exist_ok=False)
    os.environ.update(CUDA_CACHE_PATH=str(cache / 'cuda'), TRITON_CACHE_DIR=str(cache / 'triton'),
        TORCHINDUCTOR_CACHE_DIR=str(cache / 'inductor'), XDG_CACHE_HOME=str(cache / 'xdg'))
    snapshot = Path(protocol['public_snapshot_path'])
    headers = {'base': profile.safetensors_header(snapshot / 'model.safetensors', 643835514)}
    for arm in ('parent', 'child'):
        name = protocol['arms'][arm]['adapter_file']; pin = protocol['private_files'][name]
        cs.read_bound(inputs / name, pin, 16384)
        headers[arm] = profile.safetensors_header(inputs / name, pin['bytes'])
        cs.need(headers[arm]['stored_dtype_counts'] == {'F32': 4 if arm == 'parent' else 6},
                'ACTUAL_ARM_FILE_F32_FACTOR_COUNT')
    writer.json('STORED_DTYPE_HEADERS.json', headers)
    ledger['torch_import_started'] += 1
    import torch
    ledger['torch_import_returned'] += 1
    cs.need(str(torch.__version__) == '2.15.0+cpu' and torch.version.hip is None
            and torch.version.cuda is None and torch.get_default_dtype() == torch.float32
            and not torch.is_autocast_enabled('cpu'), 'EXACT_F32_CPU_BUILD')
    torch.set_num_threads(2); torch.set_num_interop_threads(1); torch.manual_seed(20261007)
    ledger['interop_thread_set_calls'] += 1
    torch.backends.fp32_precision = 'ieee'; torch.backends.mkldnn.matmul.fp32_precision = 'ieee'
    torch.backends.mkldnn.conv.fp32_precision = 'ieee'; torch.backends.mkldnn.rnn.fp32_precision = 'ieee'
    cs.need(torch.set_flush_denormal(False), 'CPU_DENORMAL_CONTROL_SUPPORTED')
    fixed_input_root = Path.cwd() / 'saved-tensors'
    cs.need(len(protocol['input_pack_inventory']) == 360
            and sum(v['bytes'] for v in protocol['input_pack_inventory']) == 952664, 'EXACT_360_INPUT_BYTES')
    cs.unpack_exact(inputs / 'INPUT_PACK.zip', fixed_input_root, protocol['input_pack_inventory'], total_cap=1 << 20)
    arms = {}
    for arm in ('parent', 'child'):
        arms[arm], refs = one_arm(torch, arm, plan, protocol, inputs, snapshot, base_manifest,
                                 reference, fixed_input_root, writer, ledger)
        collected = gc.collect()
        released = all(r() is None for r in refs)
        ledger['released_model_arms'] += int(released)
        writer.json(arm + '_RELEASE.json', {'arm': arm, 'weak_model_references_dead': released,
                    'gc_collected_objects': collected, 'native_allocator_release_claimed': False})
        cs.need(released, 'FRESH_NEXT_ARM_REQUIRES_RELEASED_PREVIOUS_MODEL')
    seal, seal_pin = quality.seal_raw_outputs(writer, arms, protocol['event'])
    ledger['raw_outputs_sealed'] = True
    cs.need(seal['all_finite'], 'NONFINITE_SAVED_OUTPUTS_PRESERVED')
    label_raw = label_reader(seal_pin)
    ledger['label_reads_after_full_raw_seal'] += 1
    evaluated = quality.evaluate(writer, arms, label_raw, protocol['label_source_binding'])
    for row in protocol['source_pack_inventory']:
        cs.read_bound(source_root / row['name'], row, 128 << 10)
    return {'arms': arms, 'raw_seal': seal, 'raw_seal_pin': seal_pin, 'quality': evaluated,
            'numeric_qualification_passed': evaluated['common_upstream_all_byte_identical'],
            'actual_true_parent_and_current_child': True, 'calibrated_deployed_stack_comparison': False}

def main(protocol, inputs, source_root, label_reader):
    started = time.monotonic(); cpu = time.process_time()
    ledger = {'arms': {a: dict.fromkeys(ARM_KEYS, 0) for a in ('parent', 'child')},
              'torch_import_started': 0, 'torch_import_returned': 0, 'interop_thread_set_calls': 0,
              'released_model_arms': 0, 'label_reads_after_full_raw_seal': 0,
              'raw_outputs_sealed': False, 'warmup_calls': 0, 'optimizer_steps': 0,
              'experimental_parameter_edits': 0}
    writer = cs.Writer(Path.cwd() / 'scientific-output')
    writer.json('START.json', {'event': protocol['event'], 'ledger': ledger})
    result = None; failure = None
    try:
        result = scientific_run(protocol, inputs, source_root, writer, ledger, label_reader)
    except Exception as exc:
        failure = {'class': type(exc).__name__, 'message': str(exc)[:2048],
                   'traceback': traceback.format_exc()[-8192:], 'ledger': ledger}
        writer.json('FAILURE.json', failure, emergency=True)
    report = {'schema': 'parent-child72-CPU-report-v1', 'event': protocol['event'],
              'science_completed': failure is None,
              'numeric_qualification_passed': failure is None and result['numeric_qualification_passed'],
              'result': result, 'failure': failure, 'ledger': ledger,
              'production_adoption': False, 'WATCH226_used': False, 'new_fit_or_edit': False,
              'heldout_generalization_claimed': False, 'original552_and_all_previous_failures_preserved': True,
              'raw_PRICE_and_ACT_are_not_V3_or_runtime_gate_or_financial_utility': True,
              'cpu_seconds_before_report': time.process_time() - cpu,
              'wall_seconds_before_report': time.monotonic() - started,
              'maxRSS_KiB_before_report': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    writer.json('RESULT.json', report, emergency=True)
    writer.seal(Path.cwd() / 'SCIENCE_RESULT_BUNDLE.zip')
    print(cs.jb({'event': protocol['event'], 'science_completed': report['science_completed'],
                 'numeric_qualification_passed': report['numeric_qualification_passed'], 'ledger': ledger}).decode(),
          flush=True)
