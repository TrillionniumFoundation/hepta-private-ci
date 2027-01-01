"""Gate-body V2 encoder only. This module does not implement a gate query.
New packed-u32 body layout is distinct from original fixed12 u64 layout.
"""
from codec_v2_contract import (
    DIM, RECORD_BYTES, GATE_RADIUS_CAP, GATE_MAGIC, SCOPE,
    need, public_call, encoded_bytes)
from codec_v2_exact import read_record, read_word, f32_units
from codec_v2 import _checked_bundle

GATE_HEADER_BYTES = 32
GATE_RECORD_BYTES = 520
MAX_GATE_BODY_BYTES = 33312
GATE_STATUS = {
    "parent_miss": "0",
    "cell_hit": "1..n_cells",
    "invalid_query_parent": "0x80000000",
    "invalid_body_reject": "0x80000001",
    "allocation_failure_reject": "0x80000002",
    "generation_mismatch_reject": "0x80000003",
    "all_other_values": "reject",
}


def _encode_gate(work, container, parent, context, roster, expected):
    payload, count, gen, obj, pins = _checked_bundle(
        work, container, parent, context, roster, expected)
    # Parent identity alone is not a finite-F32 check.
    for j in range(384):
        f32_units(work, read_word(work, parent, 4 * j, 4))
    records = []
    for i in range(count):
        _, center, _, _, radius = read_record(
            work, payload[i * RECORD_BYTES:(i + 1) * RECORD_BYTES])
        need(radius <= GATE_RADIUS_CAP, "GATE_RADIUS_CAP")
        records.append((center, radius))
    size = GATE_HEADER_BYTES + GATE_RECORD_BYTES * count
    need(size <= MAX_GATE_BODY_BYTES, "GATE_BODY_BYTES_CAP")
    body = bytearray(size)
    body[:8] = GATE_MAGIC
    body[8:12] = (2).to_bytes(4, "little")
    body[12:16] = count.to_bytes(4, "little")
    body[16:24] = gen.to_bytes(8, "little")
    body[24:28] = DIM.to_bytes(4, "little")
    body[28:32] = bytes(4)
    for i, (center, radius) in enumerate(records):
        base = GATE_HEADER_BYTES + GATE_RECORD_BYTES * i
        for j, q in enumerate(center):
            biased = work.op("body_center_bias", lambda: q + (1 << 24))
            need(0 <= biased <= 1 << 25, "BODY_CENTER_RANGE")
            offset = base + 4 * j
            need(offset + 4 <= size, "BODY_CENTER_OFFSET")
            body[offset:offset + 4] = biased.to_bytes(4, "little")
        offset = base + 512
        need(offset + 8 <= size, "BODY_RADIUS_OFFSET")
        body[offset:offset + 8] = radius.to_bytes(8, "little")
    raw = bytes(body)
    return {
        "schema": "pft.cell-factor.gate-body.encode.v2",
        "status": "encoded_body_only",
        "abi": "q16_cell_index_bounded_v2", "n_cells": count,
        "generation": str(gen), "input_pins": pins,
        "ordered_cell_ids": [r["cell_id"] for r in obj["records"]],
        "body_bytes": len(raw), "body_sha256": work.sha(raw),
        "body_b64": encoded_bytes(raw), "status_codes": dict(GATE_STATUS),
        "limits": {"codec_radius": str(1 << 57),
                   "gate_radius": str(GATE_RADIUS_CAP),
                   "packed_center_max": str(1 << 25),
                   "maximum_body_bytes": MAX_GATE_BODY_BYTES},
        "scope": dict(SCOPE, gate_implementation_present=False,
                      VM_or_ABI_admitted=False, patches_generated=False,
                      candidate_RNE_overflow_checked=False),
    }


def encode_gate_body(container, parent, context_json, roster_json, expected, trace):
    return public_call("encode_gate_body", trace, _encode_gate, container, parent,
                       context_json, roster_json, expected)
