"""Acquire four exact byte buffers; do not assert whole-model invariance.

The caller must first freeze the new KL manifest/patch/row pins from the sealed
science artifacts. This function has no fallback candidate, network, model,
optimizer, envelope-core call, output-file write, or actual-run entry point.
"""
from checkpoint_layernorm import (
    CHECKPOINT_BYTES, CHECKPOINT_SHA256, extract_layernorm, failed, new_trace, require,
)
from new_kl_parameter_patch import (
    MANIFEST_CAP, PATCH_CAP, read_new_kl_patch, validate_pin,
)

NAMES = ('parent_rows_f32', 'candidate_rows_f32', 'gamma_f32', 'beta_f32')
LENGTHS = (1536, 1536, 512, 512)
MAX_INPUT_FILE_BYTES = CHECKPOINT_BYTES + MANIFEST_CAP + PATCH_CAP


def acquire_new_kl_parameters(checkpoint_path, manifest_path, manifest_pin,
                              patch_path, patch_pin, candidate_rows_pin, trace=None):
    trace = new_trace(trace, 'acquire_only_new_kl_layernorm_inputs')
    try:
        validate_pin(manifest_pin, MANIFEST_CAP)
        validate_pin(patch_pin, PATCH_CAP)
        validate_pin(candidate_rows_pin, 1536, exact_size=1536)
        # Refuse a missing/bad new candidate before reading 28 MB of checkpoint.
        trace['new_kl_patch'] = {}
        patch = read_new_kl_patch(manifest_path, manifest_pin, patch_path, patch_pin,
                                  candidate_rows_pin, trace['new_kl_patch'])
        trace['layernorm_checkpoint'] = {}
        layernorm = extract_layernorm(checkpoint_path, trace['layernorm_checkpoint'])
        buffers = {**patch['buffers'], **layernorm['buffers']}
        require(set(buffers) == set(NAMES) and
                all(type(buffers[name]) is bytes and len(buffers[name]) == size
                    for name, size in zip(NAMES, LENGTHS)), 'EXACT_FOUR_BUFFER_BOUNDARY')
        identities = {**patch['identities'], **{
            name: {key: layernorm['identities'][name][key] for key in ('bytes', 'sha256')}
            for name in ('gamma_f32', 'beta_f32')}}
        io = [trace['new_kl_patch']['manifest_io'], trace['new_kl_patch']['patch_io'],
              trace['layernorm_checkpoint']]
        trace['input_files_completed'] = 3
        trace['input_file_bytes_returned'] = sum(x['file_bytes_returned'] for x in io)
        trace['input_file_bytes_hashed'] = sum(x['bytes_hashed'] for x in io)
        require(trace['input_file_bytes_returned'] == CHECKPOINT_BYTES + manifest_pin['bytes'] + patch_pin['bytes']
                == trace['input_file_bytes_hashed'] <= MAX_INPUT_FILE_BYTES, 'ACQUISITION_BYTE_LEDGER')
        result = {
            'schema': 'pft.ln6.parameter-acquisition.v1',
            'selected_candidate': 'new_KL_only', 'buffers': buffers, 'inputs': identities,
            'source': {
                'checkpoint': {'bytes': CHECKPOINT_BYTES, 'sha256': CHECKPOINT_SHA256},
                'checkpoint_targets': layernorm['identities'],
                'new_kl_manifest': dict(manifest_pin), 'new_kl_patch': dict(patch_pin),
                'new_kl_source_freeze_sha256': patch['source_freeze_sha256'],
                'capsule_pin': patch['capsule_pin'], 'parent_head_sha256': patch['parent_head_sha256']},
            'parameter_buffer_bytes': 4096,
            'core_binding_created': False, 'invariance_independently_verified': False,
            'envelope_core_executed': False, 'model_instances': 0,
            'old_npz_decodes': 0, 'new_small_patch_archives_decoded': 1,
            'other_checkpoint_tensor_numeric_decodes': 0,
            'scope_remaining_before_core': [
                'bind the sealed new KL actual and independent audit identities',
                'verify unchanged body, all 50301 outside rows, and head bias evidence',
                'bind the centered diagonal LayerNorm axis, divisor and positive epsilon',
                'construct the core six-key binding from those verified observations'],
        }
        trace.update(status='completed', completed=1, phase='returned', output_parameter_bytes=4096)
        return result
    except BaseException as error:
        failed(trace, error)
        raise
