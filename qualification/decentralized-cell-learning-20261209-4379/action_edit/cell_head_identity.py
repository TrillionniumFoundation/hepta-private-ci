"""Strict CellHeadV1 identity adapter for the actual Rust canonical preimage.

Source: hepta-private-ci 3ffe1e370c2759322f6598b1221e11e7521f4c8e,
codex-rs/hepta-neuron/src/cell_head.rs, canonical_cell_head_digest_v1.
cell_head.rs SHA256: 1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7.
This validates model identity, not source-use permission or attestation truth.
"""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import struct


Q = 1 << 24
BOUND = 8 * Q
MAX_U64 = (1 << 64) - 1
RUST_BASE = "3ffe1e370c2759322f6598b1221e11e7521f4c8e"
RUST_SOURCE_SHA256 = "1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7"
HEAD_FIELDS = {"cell_id", "input_width", "action_width", "weights_q24", "bias_q24",
               "abstain_threshold_q24"}


def _integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name}: integer type/range")
    return value


def _digest(value, name):
    if (type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None
            or value == "0" * 64):
        raise ValueError(f"{name}: nonzero lowercase Digest32")
    return bytes.fromhex(value)


def canonical_cell_head_digest_v1(head, encoder_digest, generation):
    """Validate native domains and recompute all parameter bytes, never a label."""
    if type(head) is not dict or not HEAD_FIELDS <= set(head) <= HEAD_FIELDS | {"expected_head_digest"}:
        raise ValueError("head fields")
    cell = head["cell_id"]
    if type(cell) is not str or re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", cell) is None:
        raise ValueError("cell_id: native StableId grammar")
    generation = _integer(generation, 1, MAX_U64, "generation")
    encoder = _digest(encoder_digest, "encoder_digest")
    width = _integer(head["input_width"], 1, 4096, "input_width")
    actions = _integer(head["action_width"], 1, 16, "action_width")
    threshold = _integer(head["abstain_threshold_q24"], 0, BOUND, "threshold")
    count = (actions + 2) * width
    if count > 262144:
        raise ValueError("parameter bound")
    weights, bias = head["weights_q24"], head["bias_q24"]
    if type(weights) is not list or type(bias) is not list or len(weights) != count or len(bias) != actions + 2:
        raise ValueError("parameter shape")
    if "expected_head_digest" in head:
        _digest(head["expected_head_digest"], "expected_head_digest")
    raw_cell = cell.encode("ascii")
    payload = bytearray(b"hepta.neuron.cell-head.v1")
    payload += struct.pack(">Q", len(raw_cell)) + raw_cell
    payload += struct.pack(">Q", generation) + encoder
    payload += struct.pack(">QQq", width, actions, threshold)
    for name, values in [("weight", weights), ("bias", bias)]:
        payload += struct.pack(">Q", len(values))
        for value in values:
            payload += struct.pack(">q", _integer(value, -BOUND, BOUND, name))
    return hashlib.sha256(payload).hexdigest()


def verify_cell_head_identity(head, encoder_digest, generation):
    """Reject changed parameters even when expected_head_digest is left intact."""
    if type(head) is not dict or "expected_head_digest" not in head:
        raise ValueError("expected_head_digest missing")
    expected = _digest(head["expected_head_digest"], "expected_head_digest").hex()
    actual = canonical_cell_head_digest_v1(head, encoder_digest, generation)
    if actual != expected:
        raise ValueError(f"canonical CellHead identity mismatch: expected {expected}, computed {actual}")
    return actual


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def load_identity_json(path):
    """Bounded source parsing; duplicate members and NaN/Infinity are rejected."""
    with Path(path).open("rb") as stream:
        raw = stream.read(16 * 1024 * 1024 + 1)
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("identity JSON exceeds 16 MiB")

    def invalid_constant(value):
        raise ValueError(f"nonfinite JSON constant: {value}")

    return json.loads(raw, object_pairs_hook=_unique_object, parse_constant=invalid_constant)


def substitution_controls(head, encoder_digest, generation):
    """Independent actual-head controls: retain the old claimed digest throughout."""
    accepted = verify_cell_head_identity(head, encoder_digest, generation)
    changed = []
    for field in ("weights_q24", "bias_q24"):
        value = deepcopy(head)
        value[field][0] += -1 if value[field][0] == BOUND else 1
        changed.append((field, value, encoder_digest, generation))
    value = deepcopy(head)
    value["abstain_threshold_q24"] += -1 if value["abstain_threshold_q24"] == BOUND else 1
    changed.append(("threshold", value, encoder_digest, generation))
    value = deepcopy(head)
    value["cell_id"] = "changed-cell" if value["cell_id"] != "changed-cell" else "other-cell"
    changed.append(("cell_id", value, encoder_digest, generation))
    other_encoder = ("1" if encoder_digest[0] != "1" else "2") + encoder_digest[1:]
    changed.append(("encoder", deepcopy(head), other_encoder, generation))
    changed.append(("generation", deepcopy(head), encoder_digest, generation - 1 if generation == MAX_U64 else generation + 1))
    for field in ("input_width", "action_width"):
        value = deepcopy(head)
        value[field] += 1
        changed.append((field, value, encoder_digest, generation))
    for label, replacement in [("boolean-weight", True), ("float-weight", 1.0), ("out-of-range-weight", BOUND + 1)]:
        value = deepcopy(head)
        value["weights_q24"][0] = replacement
        changed.append((label, value, encoder_digest, generation))
    value = deepcopy(head)
    value["unexpected"] = 1
    changed.append(("unknown-field", value, encoder_digest, generation))
    rejected = []
    for label, value, encoder, epoch in changed:
        try:
            verify_cell_head_identity(value, encoder, epoch)
        except ValueError:
            rejected.append(label)
        else:
            raise AssertionError(f"identity substitution accepted: {label}")
    return {"accepted_head_digest": accepted, "rejected_substitutions": rejected,
            "same_expected_digest_preserved": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    profile, candidate = load_identity_json(args.profile), load_identity_json(args.candidate)
    if candidate["encoder_digest"] != profile["encoder_digest"] or candidate["generation"] != profile["generation"]:
        raise ValueError("candidate/profile encoder or generation mismatch")
    heads = [("parent", profile["router"]), ("candidate", candidate["head"])]
    heads += [(f"child:{index}", branch["head"]) for index, branch in enumerate(profile["branches"])]
    controls = {name: substitution_controls(head, profile["encoder_digest"], profile["generation"])
                for name, head in heads}
    result = {"schema": "hepta.cell-head-canonical-identity-controls.v1", "completed": True,
              "adapter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "rust_base": RUST_BASE, "rust_source_sha256": RUST_SOURCE_SHA256,
              "inputs": {name: {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                         for name, path in [("profile", args.profile), ("candidate", args.candidate)]},
              "heads": controls, "native_head_forwards": 0, "authority_claimed": False}
    with args.out.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"completed": True, "actual_heads_verified": len(controls),
                      "substitutions_rejected": sum(len(row["rejected_substitutions"]) for row in controls.values())}))


if __name__ == "__main__":
    main()
