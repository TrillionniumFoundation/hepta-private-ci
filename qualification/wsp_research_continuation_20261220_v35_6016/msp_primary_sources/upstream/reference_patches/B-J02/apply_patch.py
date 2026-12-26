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

class Residual(nn.Module):
    def __init__(self, width, output):
        super().__init__()
        self.coefficients = nn.Parameter(torch.zeros(width,output), requires_grad=False)
    def forward(self, value):
        return value @ self.coefficients

def _repair(model,calib_data):
    folded, difference = model.response_features(calib_data['inputs'])
    before = model.readout(folded)
    model.branch = Residual(model.input_dim,model.output_dim)
    if not torch.equal(before,model.readout(folded)+model.branch(difference)):
        raise AssertionError('zero branch changed original calibration-feature output')
    residual = (calib_data['target']-before).double().cpu().numpy()
    normal = np.zeros((len(calib_data['source_index']),model.input_dim))
    solve_and_write(model.branch.coefficients,difference.double().cpu().numpy(),residual,normal)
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
