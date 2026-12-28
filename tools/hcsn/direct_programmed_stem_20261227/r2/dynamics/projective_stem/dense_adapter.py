"""Compose the raw-event core with an unchanged, hash-checked original dense stem."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch
from torch.nn import functional as F

from artifact import Q, FIELDS, canonical, sha
from projective_model import load_model


class DenseProjectiveStem(torch.nn.Module):
    def __init__(self, core, runtime, readout):
        super().__init__()
        self.core = core
        self.runtime = runtime
        self.body = runtime.model
        readout = Path(readout)
        metadata = json.loads((readout / "manifest.json").read_text())
        identity = metadata.pop("identity")
        if hashlib.sha256(canonical(metadata)).hexdigest() != identity:
            raise ValueError("readout identity mismatch")
        metadata["identity"] = identity
        if (metadata["parent_identity"] != runtime.identity
                or metadata["parent_manifest_sha256"] != sha(runtime.root / "manifest.json")
                or metadata["feature_fields"] != list(FIELDS)
                or sha(readout / "weights.npz") != metadata["weight_sha256"]):
            raise ValueError("readout, parent, or feature contract mismatch")
        with np.load(readout / "weights.npz", allow_pickle=False) as z:
            shapes = dict(readout_weight=(10, runtime.config.width), readout_bias=(10,), feature_encoder=(32, 9))
            if set(z.files) != set(shapes):
                raise ValueError("readout inventory mismatch")
            for name, shape in shapes.items():
                a = z[name]
                if a.dtype != np.dtype("<f4") or a.shape != shape or not np.isfinite(a).all():
                    raise ValueError("invalid readout tensor")
                self.register_buffer(name, torch.from_numpy(a.copy()).to(core.device))
        self.readout_metadata = canonical(metadata)
        self.identity = hashlib.sha256(canonical(dict(schema="hcsn.projective-dense-composition.v1",
            core=core.identity, dense=runtime.identity, readout=identity, source=sha(__file__)))).hexdigest()
        self.eval()

    @torch.inference_mode()
    def forward(self, raw_q24, price_profile, core_state, dense_state=None, mode="full"):
        if mode not in ("full", "lane", "compact"):
            raise ValueError("unknown composed execution mode")
        # No posterior or budget feature is accepted as a token input by this module.
        core_result = self.core(raw_q24, price_profile, core_state)
        semantic = core_result["feature_q24"].to(torch.float64) / Q
        if mode == "compact":
            return dict(core=core_result, semantic=semantic, semantic_q24=core_result["feature_q24"],
                        selected_action=core_result["selected_action"], body_probe=None, dense_state=None)
        encoded = F.linear(semantic.to(torch.float32), self.feature_encoder)
        if mode == "full":
            result = self.body(encoded, state=dense_state)
            hidden, final_dense = result["hidden"], result["state"]
        else:
            hidden, final_dense = self.body.input_projection(encoded), None
        outputs = F.linear(hidden, self.readout_weight, self.readout_bias)
        quantized = torch.round(outputs[..., :9].to(torch.float64) * Q).to(torch.int64)
        return dict(core=core_result, semantic=outputs[..., :9], semantic_q24=quantized,
                    selected_action=quantized[..., [8, 3, 4]].argmax(-1),
                    body_probe=outputs[..., 9], dense_state=final_dense)


def load_dense(weights, parent, readout, source_root, expected_core_identity):
    sys.path.insert(0, str(Path(source_root).resolve()))
    from runtime import DirectStemRuntime
    core = load_model(weights, "cuda", expected_core_identity)
    runtime = DirectStemRuntime(parent, device="cuda")
    return DenseProjectiveStem(core, runtime, readout)
