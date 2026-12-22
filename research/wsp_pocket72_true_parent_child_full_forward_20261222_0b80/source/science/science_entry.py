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
