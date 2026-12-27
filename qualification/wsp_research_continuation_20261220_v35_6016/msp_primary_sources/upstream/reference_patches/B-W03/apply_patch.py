import json
import time
import numpy as np
import torch
from torch import nn
from nullspace_solver import solve_and_write

def _counter_node(model):
    core = model.features.backbone
    if model.features.kind == 'resnet50':
        return core.avgpool
    if model.features.kind == 'clip_vit_b16':
        return core.vision_model.embeddings.patch_embedding
    return core.embeddings.tok_embeddings

def _repair(model,calib_data):
    features = model.features(calib_data['inputs'])
    residual = (calib_data['target']-model.readout(features)).double().cpu().numpy()
    solve_and_write(model.readout.weight, features.double().cpu().numpy(), residual,
                    np.zeros((len(features),features.shape[1])), transpose=True)
    return model

def apply_patch(model,calib_data):
    counter = {'actual_backbone_forwards':0}
    began = time.monotonic()
    def charge(module,args):
        if counter['actual_backbone_forwards'] >= 100:
            raise RuntimeError('known-reference editing forward cap reached')
        if time.monotonic()-began >= 900:
            raise TimeoutError('known-reference editing wallclock cap reached')
        counter['actual_backbone_forwards'] += 1
    hook = _counter_node(model).register_forward_pre_hook(charge)
    try:
        with torch.no_grad():
            patched = _repair(model,calib_data)
    finally:
        hook.remove()
        counter['seconds'] = time.monotonic()-began
        print(json.dumps({'known_reference_editing_counter':counter,
                          'future_editor_budget_certification':False}))
    return patched
