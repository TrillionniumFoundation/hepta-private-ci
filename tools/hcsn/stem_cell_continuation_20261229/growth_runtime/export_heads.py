"""Export bounded Q24 CellHead definitions, with production canonical digests."""
import hashlib
import struct
import numpy as np
from tools.hcsn.stem_cell_20261229.model import ROLES
from tools.hcsn.stem_cell_20261229.native import Q24, quantize


def u64(value):
    return struct.pack(">Q", value)


def vector(value):
    return u64(len(value)) + b"".join(struct.pack(">q", int(v)) for v in value)


def canonical_head(head):
    name = head["cell_id"].encode()
    raw = (b"hepta.neuron.cell-head.v1" + u64(len(name)) + name + u64(head["generation"])
        + bytes.fromhex(head["encoder_digest"]) + u64(head["input_width"]) + u64(head["action_width"])
        + struct.pack(">q", head["abstain_threshold_q24"]) + vector(head["weights_q24"])
        + vector(head["bias_q24"]))
    return hashlib.sha256(raw).hexdigest()


def export(model):
    width = 26 + model.stage
    uncertainty = np.zeros((1, width))
    uncertainty[0, 4] = 1
    value = model.weights[ROLES.index("Value"), 0:1, :]
    heads = []
    for i, role in enumerate(ROLES):
        weights = np.concatenate((model.weights[i], value, uncertainty), axis=0)
        head = dict(cell_id=f"cell:growth:{model.stage}:{role}", role=role,
            generation=model.encoder_generation, encoder_digest=model.encoder_digest,
            input_width=width, action_width=4, weights_q24=quantize(weights).ravel().tolist(),
            bias_q24=[0]*6, abstain_threshold_q24=Q24,
            feature_schema_id=model.schema_id, runtime_model_id=model.model_id)
        head["head_digest"] = canonical_head(head)
        heads.append(head)
    return dict(schema="hepta.hcsn.growth-runtime.cell-head-export.v1", runtime_model_id=model.model_id,
        feature_schema_id=model.schema_id, encoder_generation=model.encoder_generation,
        encoder_digest=model.encoder_digest, input_width=width, heads=heads,
        role_scope="eleven numerical readouts; no general semantic-role calibration",
        output_mapping="four original role outputs, shared Value[0], original event uncertainty")
