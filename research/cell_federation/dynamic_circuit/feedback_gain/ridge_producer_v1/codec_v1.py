"""Lossless wire helpers for the separate finite ridge producer."""
import math
import struct

from research.cell_federation.memory_router_adapter.records import (
    decoded, digest, encoded, is_digest, require)

API_SOURCE_COMMIT = "08e013ee3bb077a906c60fa9c4798ada5dadbebc"
PROFILE = "hepta.memory-ridge.producer.v1:one-observation;D=8;H=1;K=4;source=U4090-coordinate1;query=registered-corner;prelabel=actual-port-predict;synthetic-head0=16777216;other-targets=actual-prior;weight=1;lambda-raw=16777216;identity-capacity=1;fresh-propose=1;L2=3/4096;raw-bound=16384;replace-residual=8192;minimum-improvement=402653184;provenance=predeclared-source-recipe-v2;candidate=actual-returned-bytes;wide-integer=canonical-decimal;f64=exact-hex-bits".encode()
S, Q = 4096, 1 << 24
QUERY_WORDS = (-S, S, S, S, -S, -S, -S, -S)
QUERY_BYTES = b"".join(word.to_bytes(2, "little", signed=True) for word in QUERY_WORDS)
SOURCE_WORDS = (0, S, 0, 0, 0, 0, 0, 0, 0, 4090, -S, S//2, -S//2, 0, 0, 0, 0)
EXPECTED_CANDIDATE_WORDS = (*SOURCE_WORDS[:9], 4092, -S, S//2, -S//2, 2, 0, 0, 0)
Q12_PROFILE = (b"hepta.memory.hard-tanh.q12.v1:input-round=floor(x*4096+0.5);"
    b"hidden=clip(floor((dot+2048)/4096),-4096,4096);logit=int64-dot;bit=logit>=0;"
    b"bit-order=little;weights=int16le;matrix-order=C;bias=last-row")
DRIVE_PROFILE = (b"hepta.memory.port-drive.q24.v1:raw=int64-logit;"
    b"clip=[-134217728,134217728];width=max(output_bits,5);padding=zero;prediction=zero")
RIDGE_PROFILE = b"hepta.memory.anchored-ridge.v1:feature=actual-q12-hidden-with-bias;target=raw-q24;weight=u16;lambda=raw-integer;statistics=checked-i128;anchor=once;merge=disjoint;removal=tombstone;max-hidden=256;max-bits=16;max-identities=4096"
SOLVER_PROFILE = b"hepta.memory.ridge.cholesky.v1:centered-exact-rhs;scale=1;order=feature-output;f64;no-jitter;no-fallback;componentwise-backward-diagnostic<=1e-10"


def fields(value, names, reason):
    require(type(value) is dict and set(value) == set(names), reason)
    return value


def equal(actual, expected, reason):
    require(encoded(actual) == encoded(expected), reason)


def integer(value, low=0, high=(1 << 128)-1):
    return type(value) is int and low <= value <= high


def decimal(value, *, signed=False):
    require(type(value) is str and 1 <= len(value) <= 40, "ridge_decimal_shape")
    number = int(value)
    require(value == str(number), "ridge_decimal_canonical")
    low, high = (-(1 << 127), (1 << 127)-1) if signed else (0, (1 << 128)-1)
    require(low <= number <= high, "ridge_decimal_range")
    return number


def binary64(value):
    require(type(value) is str and len(value) == 16
            and all(c in "0123456789abcdef" for c in value), "ridge_binary64_hex")
    number = struct.unpack(">d", bytes.fromhex(value))[0]
    require(math.isfinite(number), "ridge_binary64_finite")
    return number


def limits():
    return dict(lambda_raw=Q, observation_weight=1, identity_capacity=1,
        maximum_delta_l2_binary64_hex=struct.pack(">d", 3/S).hex(),
        maximum_raw_logit_delta_q24=4*S, maximum_constraint_residual_q24=2*S,
        minimum_objective_improvement=str(24*Q), maximum_native_public_calls=7,
        maximum_full_predictions=1, maximum_ridge_proposals=1,
        internal_counts_are_source_derived_not_release_telemetry=True)


def words(raw):
    require(type(raw) is bytes and len(raw) == 58 and raw[:8] == b"HMCELL3\0"
            and struct.unpack("<4H2I", raw[8:24]) == (1, 8, 1, 4, S, 17),
            "ridge_complete_fixed_artifact_shape")
    return struct.unpack("<17h", raw[24:])


def artifact_value(raw):
    words(raw)
    weights = digest(raw)
    return dict(weights_digest=weights,
        head_digest=digest(b"hepta.memory.integer-head.v1" + bytes.fromhex(weights) + Q12_PROFILE),
        input_dimension=8, hidden_width=1, output_bits=4, port_output_width=5)


def attachment(name, raw):
    return dict(path=name, bytes=len(raw), sha256=digest(raw))


def source_recipe_digest(request, source_weights):
    data = bytearray(b"hepta.memory-ridge.producer-source-recipe.v2\0" + PROFILE)
    for name in ("source_model_identity", "producer_build_identity",
                 "epoch_id", "observation_id", "objective_digest", "target_projection_digest"):
        require(is_digest(request[name]) and request[name] != "0"*64, "ridge_scope_digest")
        data.extend(bytes.fromhex(request[name]))
    require(is_digest(source_weights), "ridge_scope_weights")
    data.extend(bytes.fromhex(source_weights))
    generation = request["source"]["selected"]["generation"]
    require(integer(generation, 1, (1 << 64)-2), "ridge_serving_generation")
    data.extend(generation.to_bytes(8, "little"))
    require(bytes(request["source"]["query_bytes"]) == QUERY_BYTES, "ridge_registered_query")
    data.extend(QUERY_BYTES)
    return digest(bytes(data))
