"""Explicit CellHeadV1 constructor adapter for this structured HCSN stem.

``export_cell`` writes a NEW constructor description, not a Rust wire format.
``export_population`` writes the existing bounded native-population JSON format,
whose encoder is identity: HCSN features must be supplied by their host. No Rust
runtime owner is installed. Numerical references here are Python, not Rust.
"""

import hashlib
import json
from pathlib import Path
import re
import struct

import numpy as np

from .model import ACTIONS, CORE_ID, FEATURE_NAMES, ROLES, StemCell
from .native import Q24, quantize

FORMAT = "hepta.hcsn.cell-head-constructor-description.v1"
MAX_Q24 = 8 * Q24
INPUT_WIDTH, ACTION_WIDTH, ROW_COUNT = 26, 4, 6
SOURCE_COMMIT = "4d328bcbf01400e869a8cb0206411a577e471ec0"
SOURCE_PATH = "codex-rs/hepta-neuron/src/cell_head.rs"
SOURCE_BLOB = "43e2259fd71a000c953cad69b85f024e506de1e3"
SOURCE_SHA256 = "1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7"
POPULATION_PATH = "codex-rs/hepta-neuron/src/bin/hepta-cell-population/models.rs"
POPULATION_BLOB = "f8ccc8057eb200f8be88d5607e53005ccb2312cd"
POPULATION_SHA256 = "78ba455f0890a698eee813446b9d8c04f059513b37c6f223d66cf961dcdc6e4e"
IDENTITY_ENCODER_DIGEST = hashlib.sha256(b"hepta.native-population.identity-q24-encoder.v1").hexdigest()
RUNTIME_BLOCKERS = (
    "Current CellHeadV1 exposes an in-memory constructor, not a decoder for this JSON.",
    "The 26-feature stateful HCSN encoder is not registered with SharedEncoderOwnerV1.",
    "The runtime owner must bind the encoder digest, positive generation and cell membership.",
    "Typed role adoption and action dispatch, including the source budget gate, are not installed.",
    "The remaining source role outputs are not represented by this six-row action/value head.",
)


def _integer(value, lower, upper, name):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(f"{name} must be an integer in [{lower},{upper}]")
    return value


def _digest_bytes(value, name):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(f"{name} must be 64 lowercase hex characters")
    raw = bytes.fromhex(value)
    if not any(raw):
        raise ValueError(f"{name} must be nonzero")
    return raw


def _stable_id(value, name):
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", value) is None:
        raise ValueError(f"{name} does not satisfy codex_hepta_types StableId::new")
    return value


def _validate_constructor(args, *, check_digest=True):
    _stable_id(args["cell_id"], "cell_id")
    _integer(args["generation"], 1, (1 << 64) - 1, "runtime generation")
    _digest_bytes(args["encoder_digest"], "encoder_digest")
    if (type(args["input_width"]) is not int or args["input_width"] != INPUT_WIDTH
            or type(args["action_width"]) is not int or args["action_width"] != ACTION_WIDTH):
        raise ValueError("this adapter requires 26 inputs and four action rows")
    _integer(args["abstain_threshold_q24"], 0, MAX_Q24, "abstain threshold")
    for name, count in (("weights_q24", ROW_COUNT * INPUT_WIDTH), ("bias_q24", ROW_COUNT)):
        if not isinstance(args[name], (list, tuple)) or len(args[name]) != count:
            raise ValueError(f"invalid {name} shape")
        for value in args[name]:
            _integer(value, -MAX_Q24, MAX_Q24, name)
    if check_digest:
        _digest_bytes(args["head_digest"], "head_digest")
        if args["head_digest"] != canonical_head_digest(args):
            raise ValueError("constructor parameter digest mismatch")


def canonical_head_digest(args):
    """Port the current canonical hash preimage; this is not a wire encoder."""
    _validate_constructor(args, check_digest=False)
    raw_id = args["cell_id"].encode("ascii")
    data = bytearray(b"hepta.neuron.cell-head.v1")
    data += struct.pack(">Q", len(raw_id)) + raw_id
    data += struct.pack(">Q", args["generation"])
    data += bytes.fromhex(args["encoder_digest"])
    data += struct.pack(">QQq", args["input_width"], args["action_width"], args["abstain_threshold_q24"])
    for key in ("weights_q24", "bias_q24"):
        data += struct.pack(">Q", len(args[key]))
        for value in args[key]:
            data += struct.pack(">q", value)
    return hashlib.sha256(data).hexdigest()


def domain_bounds_q24(args):
    """Exact affine extrema on bias=1 and each other feature in [0,1].

    Each corner is Q24-exact, so these are also exact integer extrema after
    Rust's final division. This box is a superset of reachable HCSN states.
    """
    _validate_constructor(args)
    result = []
    for index, bias in enumerate(args["bias_q24"]):
        row = args["weights_q24"][index * INPUT_WIDTH:(index + 1) * INPUT_WIDTH]
        result.append([bias + row[0] + sum(min(0, value) for value in row[1:]),
                       bias + row[0] + sum(max(0, value) for value in row[1:])])
    return result


def _validate_adapter(args):
    bounds = domain_bounds_q24(args)
    if any(low < -MAX_Q24 or high > MAX_Q24 for low, high in bounds):
        raise ValueError("head may exceed the runtime +/-8 output bound on its feature domain")
    uncertainty = [0] * INPUT_WIDTH
    uncertainty[FEATURE_NAMES.index("uncertainty")] = Q24
    if args["weights_q24"][-INPUT_WIDTH:] != uncertainty or args["bias_q24"][-1] != 0:
        raise ValueError("uncertainty must be the unmodified nonnegative input feature")
    return bounds


def constructor_adapter(model, *, cell_id, encoder_digest, runtime_generation,
                        abstain_threshold_q24=Q24 // 2):
    """Extract Decision[0:4], Value[0] and raw uncertainty from real weights.

    ``runtime_generation`` is explicit because the model starts at zero and
    Rust Generation::new rejects zero. The supplied encoder digest identifies a
    proposed binding; creating this description does not register an encoder.
    """
    if not isinstance(model, StemCell) or model.role is not None:
        raise ValueError("a shared undifferentiated StemCell is required for Decision and Value")
    if len(FEATURE_NAMES) != INPUT_WIDTH or tuple(ACTIONS) != ("ACT", "WAIT", "OBSERVE", "STOP"):
        raise ValueError("source feature/action contract changed")
    snapshot = StemCell(model.weights, scope=model.scope, role=model.role,
                        backend=model.backend, generation=model.generation)
    if model.core_id != CORE_ID or model.model_id != snapshot.model_id or model.arithmetic != snapshot.arithmetic:
        raise ValueError("source model identity does not match its actual parameters")
    rows = np.vstack((snapshot.weights[ROLES.index("Decision")],
                      snapshot.weights[ROLES.index("Value"), 0], np.zeros(INPUT_WIDTH)))
    rows[-1, FEATURE_NAMES.index("uncertainty")] = 1
    weights = quantize(rows)
    args = dict(cell_id=cell_id, generation=runtime_generation, encoder_digest=encoder_digest,
                input_width=INPUT_WIDTH, action_width=ACTION_WIDTH,
                weights_q24=weights.reshape(-1).tolist(), bias_q24=[0] * ROW_COUNT,
                abstain_threshold_q24=abstain_threshold_q24)
    args["head_digest"] = canonical_head_digest(args)
    bounds = _validate_adapter(args)
    return dict(
        format=FORMAT, description_kind="new CellHeadV1 constructor adapter; not a runtime wire codec",
        runtime_owner_adopted=False, rust_execution_verified=False,
        source_contract=dict(commit=SOURCE_COMMIT, path=SOURCE_PATH, git_blob=SOURCE_BLOB,
                             sha256=SOURCE_SHA256,
                             digest_type_path="codex-rs/hepta-types/src/digest.rs",
                             digest_type_blob="c85e530f710878c4e0bcaaf58b3e0908a19e5b06",
                             identity_type_path="codex-rs/hepta-types/src/identity.rs",
                             identity_type_blob="5dd1c69efc956909c17662932ce08daf973c178c"),
        source_model=dict(model_id=snapshot.model_id, core_id=snapshot.core_id,
                          generation=snapshot.generation, arithmetic=snapshot.arithmetic,
                          weights_sha256=hashlib.sha256(snapshot.weights.tobytes()).hexdigest(),
                          available_roles=list(ROLES)),
        constructor=args,
        feature_contract=dict(names=list(FEATURE_NAMES), bias_index=0, bias_q24=Q24,
                              other_features_min_q24=0, other_features_max_q24=Q24,
                              source="actual StemCell.step features"),
        rows=[dict(kind="action", label=action, source_role="Decision", source_row=i)
              for i, action in enumerate(ACTIONS)]
             + [dict(kind="value", source_role="Value", source_row=0),
                dict(kind="uncertainty", source_feature="uncertainty", feature_index=4)],
        numerical_contract=dict(parameter_quantization="nearest-even signed Q24",
                                feature_quantization="nearest-even Q24",
                                accumulator="Rust checked i128; Python integer reference",
                                final_division="toward zero", domain_bounds_q24=bounds,
                                max_absolute_output_bound=max(abs(x) for row in bounds for x in row) / Q24,
                                max_parameter_quantization_error=float(np.max(np.abs(rows - weights / Q24)))),
        semantic_scope="six numeric readouts only; no action selection, source budget gate or device dispatch",
        abstention_scope="caller-specified CellHeadV1 threshold; no source StemCell abstention policy is claimed",
        construction="coefficient extraction and Q24 conversion; this adapter performs no optimization",
        runtime_blockers=list(RUNTIME_BLOCKERS),
    )


def quantize_features(features):
    """Validate and quantize one actual 26-dimensional StemCell feature row."""
    array = np.asarray(features)
    if array.shape != (INPUT_WIDTH,) or array.dtype.kind not in "fiu":
        raise ValueError("expected 26 real features")
    if not np.isfinite(array).all() or array[0] != 1 or np.any(array < 0) or np.any(array > 1):
        raise ValueError("features must have bias=1 and other coordinates in [0,1]")
    return quantize(array, bound=1.0).tolist()


def evaluate_integer_reference(description, features_q24):
    """Numerical constructor-contract reference, not a Rust/runtime execution."""
    if description["format"] != FORMAT:
        raise ValueError("unknown constructor description")
    args = description["constructor"]
    _validate_adapter(args)
    if not isinstance(features_q24, (list, tuple)) or len(features_q24) != INPUT_WIDTH:
        raise ValueError("expected 26 integer features")
    for value in features_q24:
        _integer(value, 0, Q24, "feature")
    if features_q24[0] != Q24:
        raise ValueError("feature zero must be the exact unit bias")
    scores = []
    for index, bias in enumerate(args["bias_q24"]):
        row = args["weights_q24"][index * INPUT_WIDTH:(index + 1) * INPUT_WIDTH]
        accumulator = bias * Q24 + sum(w * x for w, x in zip(row, features_q24, strict=True))
        score = abs(accumulator) // Q24 * (1 if accumulator >= 0 else -1)
        scores.append(score)
    return dict(scores_q24=scores, action_logits_q24=scores[:ACTION_WIDTH], value_q24=scores[4],
                uncertainty_q24=scores[5], abstain=scores[5] > args["abstain_threshold_q24"],
                verification="Python integer contract reference; Rust not executed")


def export_cell(model, path, **binding):
    """Write a reviewable new constructor description without overwriting files."""
    description = constructor_adapter(model, **binding)
    raw = json.dumps(description, indent=2, allow_nan=False) + "\n"
    with Path(path).open("x", encoding="utf-8") as handle:
        handle.write(raw)
    return description


def population_adapter(model, *, cell_id, principal_id, scope_id, runtime_generation,
                       abstain_threshold_q24=Q24 // 2):
    """Map to the *existing* native-population identity-encoder consumer.

    The payload is exactly its serde Population/Head/Context shape. Keep the
    separate description outside that payload (deny_unknown_fields applies).
    Names are host declarations, not credentials; no installation occurs here.
    """
    description = constructor_adapter(
        model, cell_id=cell_id, encoder_digest=IDENTITY_ENCODER_DIGEST,
        runtime_generation=runtime_generation, abstain_threshold_q24=abstain_threshold_q24)
    args = description["constructor"]
    head = {key: args[key] for key in ("cell_id", "action_width", "weights_q24",
                                      "bias_q24", "abstain_threshold_q24")}
    population = dict(context=dict(principal_id=_stable_id(principal_id, "principal_id"),
                                   scope_id=_stable_id(scope_id, "scope_id")),
                      encoder_generation=runtime_generation, input_width=INPUT_WIDTH, heads=[head])
    description["existing_consumer"] = dict(
        commit=SOURCE_COMMIT, path=POPULATION_PATH, git_blob=POPULATION_BLOB, sha256=POPULATION_SHA256,
        command_schema="hepta.native-population.command.v1", profile="native-q24-affine-reference.v1",
        encoder="existing identity encoder; features supplied by the host",
        encoder_digest=IDENTITY_ENCODER_DIGEST, payload_type="Population",
        rust_execution_verified=False, installed=False)
    description["runtime_blockers"] = [
        "The existing bounded native-population consumer has not been executed in this adapter test.",
        "Only precomputed 26-dimensional features pass through its identity encoder; HCSN state remains on the host.",
        "Agentd still requires scoped cohort selection, artifact loading, request admission and role adoption.",
        "The remaining role outputs, source budget gate and device dispatch are not implemented by this affine consumer.",
    ]
    return dict(population=population, description=description)


def export_population(model, path, **binding):
    """Write exact existing Population JSON, with provenance returned separately."""
    bundle = population_adapter(model, **binding)
    raw = json.dumps(bundle["population"], indent=2, allow_nan=False) + "\n"
    with Path(path).open("x", encoding="utf-8") as handle:
        handle.write(raw)
    return bundle
