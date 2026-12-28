# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Full-container admission for one existing 3072-word F32 tensor.

This module is host-side exact byte/integer validation. It does not evaluate BA,
run a model, create a parameter node, or claim HIA-native budget arithmetic.
"""
from hashlib import sha256
import json
import math
import struct

from owner_metadata_v2 import OwnerRejected, wire
from f32_page import finite

SCHEMA = "hepta.wsp.safetensors-full-cohort.v1"
WORDS = 3072
SHAPE = [4, 768]
MAX_CONTAINER_BYTES = 1024 * 1024
FIELDS = {
    "schema", "execution_scope", "word_count", "shape", "tensor_name",
    "parent_sha256", "candidate_sha256", "container_bytes", "write_set_sha256",
    "header_sha256", "non_target_sha256", "target_start", "target_end",
    "storage_radius_f64_le", "source_plan_sha256", "planning_evidence_sha256",
    "storage_factor_policy", "effective_parent_policy", "behavior_policy",
    "production_applied", "stage_request_key", "inverse_request_key",
}


def require(ok, code, message):
    if not ok:
        raise OwnerRejected(code, message)


def digest(raw):
    return sha256(raw).hexdigest()


def is_digest(value):
    return (type(value) is str and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "E_WSP_CONTAINER", "duplicate JSON key")
        result[key] = value
    return result


def finite_constant(_):
    raise OwnerRejected("E_WSP_CONTAINER", "non-JSON numeric constant")


def inspect_container(raw, tensor_name, shape):
    require(type(raw) is bytes and 8 < len(raw) <= MAX_CONTAINER_BYTES,
            "E_WSP_CONTAINER", "bounded complete container bytes required")
    count = struct.unpack_from("<Q", raw)[0]
    require(2 <= count <= 16384 and count + 8 < len(raw) and raw[8:9] == b"{",
            "E_WSP_CONTAINER", "invalid bounded safetensors header")
    try:
        header = json.loads(raw[8:8 + count].decode("utf-8"),
                            object_pairs_hook=unique_pairs, parse_constant=finite_constant)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise OwnerRejected("E_WSP_CONTAINER", "invalid complete JSON header") from exc
    require(type(header) is dict and 1 <= len(header) <= 65,
            "E_WSP_CONTAINER", "bounded tensor map required")
    spans = []
    found = None
    for name, spec in header.items():
        require(type(name) is str and 1 <= len(name) <= 256,
                "E_WSP_CONTAINER", "bounded tensor name required")
        if name == "__metadata__":
            require(type(spec) is dict and len(spec) <= 64
                    and all(type(k) is str and type(v) is str
                            and len(k) <= 256 and len(v) <= 4096 for k, v in spec.items()),
                    "E_WSP_CONTAINER", "metadata must be bounded string pairs")
            continue
        require(type(spec) is dict and set(spec) == {"dtype", "shape", "data_offsets"}
                and spec["dtype"] == "F32", "E_WSP_CONTAINER",
                "this version admits existing F32-only containers")
        dims, offsets = spec["shape"], spec["data_offsets"]
        require(type(dims) is list and 1 <= len(dims) <= 8
                and all(type(x) is int and 1 <= x <= MAX_CONTAINER_BYTES for x in dims)
                and type(offsets) is list and len(offsets) == 2
                and all(type(x) is int for x in offsets),
                "E_WSP_CONTAINER", "nonempty exact integer shape and offsets required")
        start, end = offsets
        require(0 <= start < end <= len(raw) - 8 - count
                and start % 4 == 0 and end % 4 == 0
                and end - start == 4 * math.prod(dims),
                "E_WSP_CONTAINER", "tensor extent and shape differ")
        spans.append((start, end, name))
        if name == tensor_name:
            require(wire(dims) == wire(shape), "E_WSP_CONTAINER_SHAPE", "target shape differs")
            found = (8 + count + start, 8 + count + end)
    require(found is not None and spans, "E_WSP_CONTAINER", "existing target is absent")
    position = 0
    for start, end, _ in sorted(spans):
        require(start == position, "E_WSP_CONTAINER", "alias, hole or overlapping tensor extent")
        position = end
    require(position == len(raw) - 8 - count, "E_WSP_CONTAINER", "unmapped container suffix")
    start, end = found
    require(all(finite(x[0]) for x in struct.iter_unpack("<I", raw[start:end])),
            "E_WSP_NONFINITE", "target contains nonfinite F32 storage")
    return {"container_bytes": len(raw), "header_bytes": 8 + count,
            "header_sha256": digest(raw[:8 + count]),
            "target_start": start, "target_end": end,
            "non_target_sha256": digest(raw[:start] + raw[end:]),
            "target_sha256": digest(raw[start:end]), "tensor_count": len(spans)}


def radius_parts(encoded):
    require(type(encoded) is str and len(encoded) == 16
            and all(c in "0123456789abcdef" for c in encoded),
            "E_WSP_STORAGE_RADIUS", "canonical F64 little-endian radius required")
    word = int.from_bytes(bytes.fromhex(encoded), "little")
    # Positive F64 ordering is bit ordering. Keep the existing 64.0 storage cap.
    require(0 < word <= 0x4050000000000000,
            "E_WSP_STORAGE_RADIUS", "storage radius must be finite, positive and at most 64")
    exponent, fraction = (word >> 52) & 0x7ff, word & ((1 << 52) - 1)
    return ((fraction, -1074) if exponent == 0
            else ((1 << 52) | fraction, exponent - 1023 - 52))


def validate_scope(scope):
    scope = json.loads(wire(scope))
    require(type(scope) is dict and set(scope) == FIELDS and scope["schema"] == SCHEMA,
            "E_WSP_CONTAINER_SCOPE", "exact versioned whole-container scope required")
    require(scope["execution_scope"] == "isolated_immutable_artifact"
            and type(scope["word_count"]) is int and scope["word_count"] == WORDS
            and wire(scope["shape"]) == wire(SHAPE)
            and type(scope["tensor_name"]) is str and 1 <= len(scope["tensor_name"]) <= 256
            and type(scope["container_bytes"]) is int
            and 8 + 4 * WORDS < scope["container_bytes"] <= MAX_CONTAINER_BYTES
            and type(scope["target_start"]) is int and type(scope["target_end"]) is int
            and 8 <= scope["target_start"] < scope["target_end"] <= scope["container_bytes"]
            and scope["target_end"] - scope["target_start"] == 4 * WORDS,
            "E_WSP_CONTAINER_SCOPE", "this contract requires one complete existing [4,768] F32 tensor")
    for key in ("parent_sha256", "candidate_sha256", "write_set_sha256", "header_sha256",
                "non_target_sha256", "source_plan_sha256", "planning_evidence_sha256",
                "stage_request_key", "inverse_request_key"):
        require(is_digest(scope[key]), "E_WSP_CONTAINER_SCOPE", "complete source identities required")
    require(scope["parent_sha256"] != scope["candidate_sha256"]
            and scope["stage_request_key"] != scope["inverse_request_key"]
            and scope["storage_factor_policy"] == "exact_f32_storage_only"
            and scope["effective_parent_policy"] == "not_evaluated_by_this_owner"
            and scope["behavior_policy"] == "not_qualified"
            and scope["production_applied"] is False,
            "E_WSP_CONTAINER_SCOPE", "storage, effective-parent and behavior states must stay separate")
    radius_parts(scope["storage_radius_f64_le"])
    return scope


def validate_layout(raw, scope, identity):
    require(digest(raw) == scope[identity], "E_WSP_CONTAINER_IDENTITY", "complete object identity differs")
    layout = inspect_container(raw, scope["tensor_name"], scope["shape"])
    for key in ("container_bytes", "header_sha256", "non_target_sha256", "target_start", "target_end"):
        require(wire(layout[key]) == wire(scope[key]), "E_WSP_CONTAINER_IDENTITY",
                "header, nonedited bytes or target span differs")
    return layout


def f32_units(word):
    require(type(word) is int and 0 <= word < 1 << 32 and finite(word),
            "E_WSP_NONFINITE", "finite canonical F32 word required")
    exponent, fraction = (word >> 23) & 255, word & 0x7fffff
    value = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
    return -value if word >> 31 else value


def storage_gate(edits, encoded_radius):
    total = 0
    for _, old, new in edits:
        total += (f32_units(new) - f32_units(old)) ** 2
    require(total.bit_length() <= 576, "E_WSP_STORAGE_ACCUMULATOR", "storage accumulator scope exceeded")
    mantissa, exponent = radius_parts(encoded_radius)
    shift = 2 * exponent + 298
    passed = (total <= (mantissa * mantissa) << shift if shift >= 0
              else total << -shift <= mantissa * mantissa)
    return {"schema": "hepta.wsp.exact-f32-storage-l2.v1", "passed": passed,
            "delta_squared_integer": str(total), "binary_scale_exponent": -298,
            "radius_f64_le": encoded_radius, "integer_bits": total.bit_length(),
            "arithmetic_owner": "host_exact_integer", "effective_parent_evaluated": False,
            "behavior_evaluated": False}


def admit_write_set(before, edits, scope, *, inverse=False):
    source_key = "candidate_sha256" if inverse else "parent_sha256"
    target_key = "parent_sha256" if inverse else "candidate_sha256"
    layout = validate_layout(before, scope, source_key)
    require(type(edits) is list and len(edits) == WORDS,
            "E_WSP_CONTAINER_WRITE_SET", "one complete 3072-word write set required")
    candidate = bytearray(before)
    forward = []
    for expected_index, edit in enumerate(edits):
        require(type(edit) is list and len(edit) == 3 and all(type(x) is int for x in edit),
                "E_WSP_CONTAINER_WRITE_SET", "canonical exact integer triples required")
        index, old, new = edit
        require(index == expected_index and old != new and 0 <= old < 1 << 32
                and 0 <= new < 1 << 32 and finite(old) and finite(new),
                "E_WSP_CONTAINER_WRITE_SET", "full ordered finite changed-word scope required")
        offset = layout["target_start"] + 4 * index
        require(struct.unpack_from("<I", before, offset)[0] == old,
                "E_WSP_CONTAINER_CAS", "observed original word differs")
        struct.pack_into("<I", candidate, offset, new)
        forward.append([index, new, old] if inverse else [index, old, new])
    require(digest(wire(forward)) == scope["write_set_sha256"],
            "E_WSP_CONTAINER_WRITE_SET", "complete write set differs from frozen source")
    candidate = bytes(candidate)
    validate_layout(candidate, scope, target_key)
    gate = storage_gate(edits, scope["storage_radius_f64_le"])
    require(gate["passed"], "E_WSP_STORAGE_BUDGET", "complete stored-factor update exceeds its own budget")
    return candidate, gate, layout
