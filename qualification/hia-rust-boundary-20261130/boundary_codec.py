"""Bounded canonical research ingress; exact bytes still pass the original Rust codec."""
import json
import struct

FIELDS = ["profile", "cell_id", "generation", "encoder_digest", "head_digest",
          "input_width", "action_width", "weights_q24", "bias_q24", "abstain_threshold_q24"]


def wire_head(head):
    body = {"profile": "cell-head-affine-q24-v1"}
    for key in FIELDS[1:]:
        value = head[key]
        body[key] = list(bytes.fromhex(value)) if key.endswith("_digest") else value
    return json.dumps(body, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def load_head(raw, compiler):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate field")
            result[key] = value
        return result
    if len(raw) > 1_048_576:
        raise ValueError("byte limit")
    body = json.loads(raw, object_pairs_hook=pairs)
    if type(body) is not dict or set(body) != set(FIELDS) or body["profile"] != "cell-head-affine-q24-v1":
        raise ValueError("profile or fields")
    head = {key: body[key] for key in FIELDS[1:]}
    for key in ("encoder_digest", "head_digest"):
        value = head[key]
        if type(value) is not list or len(value) != 32 or any(type(x) is not int or not 0 <= x <= 255 for x in value):
            raise ValueError("digest bytes")
        head[key] = bytes(value).hex()
    compiler.validate_head(head)
    if wire_head(head) != raw:
        raise ValueError("noncanonical bytes")
    return head


def request(head, binding, features, compiler):
    return {"encoder_digest": head["encoder_digest"], "generation": head["generation"],
            "cell_ids": [head["cell_id"]], "layout_sha256": binding["layout_sha256"],
            "feature_digest": compiler.feature_digest(features), "features_q24": features}


def action_digest(head, features, values, compiler):
    name = head["cell_id"].encode()
    data = b"hepta.neuron.cell-head.action.v1" + struct.pack(">Q", len(name)) + name
    data += struct.pack(">Q", head["generation"]) + bytes.fromhex(head["encoder_digest"])
    data += bytes.fromhex(head["head_digest"])
    data += bytes.fromhex(input_digest(features, compiler)) + bytes.fromhex(compiler.feature_digest(features))
    actions = values[:head["action_width"]]
    data += struct.pack(">Q", len(actions)) + b"".join(struct.pack(">q", x) for x in actions)
    data += struct.pack(">qqB", values[-2], values[-1], values[-1] > head["abstain_threshold_q24"])
    return compiler.sha(data)


def input_digest(features, compiler):
    raw = b"hepta.neuron.shared-encoder.input.q24.v1" + struct.pack(">Q", len(features))
    return compiler.sha(raw + b"".join(struct.pack(">q", x) for x in features))
