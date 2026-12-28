"""Nonblind source-reproduction witness, not an actual editor submission."""
import json
import numpy as np
import torch
from nullspace_solver import solve_and_write


def apply_patch(model,calib_data):
    with torch.no_grad():
        features=torch.relu(model.encoder(calib_data['inputs']))
        original=model(calib_data['inputs'])
        residual=calib_data['targets']-original
        solve_and_write(model.decoder.weight,features.detach().cpu().numpy(),
                        residual.detach().cpu().numpy(),
                        np.empty((0,features.shape[1]),dtype=np.float64),
                        transpose=True,additive=True)
        # Diagnostic values come from this freshly regenerated model. The
        # trusted postprocessor, never the candidate, exports the native delta.
        print(json.dumps({'source_encoder_float64':model.encoder.weight.detach().cpu().tolist(),
                          'source_decoder_float64':model.decoder.weight.detach().cpu().tolist()},
                         allow_nan=False))
    return model
