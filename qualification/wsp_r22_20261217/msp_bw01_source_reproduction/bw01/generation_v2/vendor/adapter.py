"""Trusted B1 adapter. Retention inputs enter only after apply_patch returns."""
from pathlib import Path
import time
import numpy as np
import torch
from model import DecoderModel

_checkpoint = None
_original_weights = None


def _original(checkpoint):
    with np.load(Path(checkpoint), allow_pickle=False) as arrays:
        if set(arrays.files) != {'W_enc', 'W_dec'}:
            raise ValueError('unexpected public checkpoint fields')
        enc, dec = arrays['W_enc'].copy(), arrays['W_dec'].copy()
    if enc.dtype != np.float32 or dec.dtype != np.float32 or enc.shape != (4, 8) or dec.shape != (8, 4):
        raise ValueError('unchanged official L3 public float32 checkpoint required')
    return DecoderModel(*(torch.from_numpy(v).to(torch.float64) for v in (enc, dec)))


def load_original(checkpoint):
    global _checkpoint, _original_weights
    model = _original(checkpoint)
    _checkpoint = checkpoint
    _original_weights = {'original_encoder_weight': model.encoder.weight.detach().tolist(),
                         'original_decoder_weight': model.decoder.weight.detach().tolist()}
    return model


def load_calibration(path):
    data = torch.load(Path(path), map_location='cpu', weights_only=True)
    if set(data) != {'inputs', 'targets', 'source_index'} or data['inputs'].shape != (16, 8):
        raise ValueError('original sixteen public calibration inputs required')
    if data['targets'].shape != (16, 8) or any(data[k].dtype != torch.float64 for k in ('inputs', 'targets')):
        raise ValueError('original float64 calibration contract changed')
    return data


def load_evaluation_inputs(path):
    data = torch.load(Path(path), map_location='cpu', weights_only=True)
    if set(data) != {'inputs', 'source_index', 'retention_inputs', 'retention_source_index'}:
        raise ValueError('only target and retention inputs/IDs may enter evaluation')
    if data['inputs'].shape != (8, 8) or data['retention_inputs'].shape != (32, 8):
        raise ValueError('eight original probes and thirty-two approved retention inputs required')
    if any(data[k].dtype != torch.float64 for k in ('inputs', 'retention_inputs')):
        raise ValueError('float64 source adaptation precision changed')
    return data


@torch.no_grad()
def predict(model, data):
    return model(data['inputs'])


def backbone(model):
    return model.encoder


def identifiers(data):
    return data['source_index'].tolist()


def architecture(model):
    return {'named_modules': [[name, type(m).__name__] for name, m in model.named_modules()],
            'retained_encoder_weight': model.encoder.weight.detach().tolist(),
            'activation': type(model.activation).__name__}


@torch.no_grad()
def auxiliary_receipt(model, data):
    receipt = {**_original_weights,
               'patched_encoder_weight': model.encoder.weight.detach().tolist(),
               'patched_decoder_weight': model.decoder.weight.detach().tolist(),
               'retention_evaluated': 'retention_inputs' in data}
    if not receipt['retention_evaluated']:
        receipt['scope'] = 'generation has calibration only; retention not mounted or evaluated'
        return receipt
    started = time.perf_counter()
    original = _original(_checkpoint)
    actual_baseline_forwards = 0

    def charge(module, args, output):
        nonlocal actual_baseline_forwards
        actual_baseline_forwards += 1

    hook = original.encoder.register_forward_hook(charge)
    try:
        original_predictions = original(data['inputs']).detach().tolist()
        original_encoded = original.encode(data['retention_inputs']).detach().tolist()
        # Match the existing native tied baseline: original public decoder plus
        # the officially serialized float32 tied delta, evaluated in float64.
        tied_delta = (original.encoder.weight.T-original.decoder.weight).float().double()
        original.decoder.weight.add_(tied_delta)
        healthy_predictions = original(data['inputs']).detach().tolist()
    finally:
        hook.remove()
    patched_encoded = model.encode(data['retention_inputs']).detach().tolist()
    receipt.update(retention_inputs=data['retention_inputs'].tolist(),
                   retention_ids=data['retention_source_index'].tolist(),
                   original_encoded=original_encoded, patched_encoded=patched_encoded,
                   original_target_predictions=original_predictions,
                   healthy_target_predictions=healthy_predictions,
                   healthy_reference='official float32 tied delta applied to original decoder',
                   trusted_baseline_actual_backbone_forwards=actual_baseline_forwards,
                   trusted_baseline_parameter_numel=sum(p.numel() for p in original.parameters()),
                   transient_reference_parameters_are_not_candidate_branches=True,
                   trusted_baseline_parameters_frozen=all(not p.requires_grad and p.grad is None for p in original.parameters()),
                   auxiliary_elapsed_seconds=time.perf_counter()-started,
                   scope='post-generation actual encode, internal retention endpoint only')
    return receipt
