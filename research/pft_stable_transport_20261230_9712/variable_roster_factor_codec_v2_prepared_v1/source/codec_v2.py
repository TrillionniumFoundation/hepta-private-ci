"""Public pure-byte Cell factor V2 APIs. All inputs remain immutable bytes.
Structural encoding/append is not numeric, geometric or owner admission.
"""
from codec_v2_contract import (
    CodecError, DIM, ROWS, MAX_CELLS, RECORD_BYTES, HEADER_BYTES,
    MAX_CONTAINER_BYTES, PARENT_BYTES, CONTEXT_CAP, ROSTER_CAP,
    MAX_INPUT_BYTES, FACTOR_MAGIC, U64_MAX, CONTEXT_SCHEMA, ROSTER_SCHEMA,
    PIN_KEYS, SCOPE, need, exact_keys, hex_digest, decimal_u64, byte_input,
    cell_id, canonical, strict_json, public_call, context_parse, encoded_bytes)
from codec_v2_exact import decode_records


def _get(work, raw, offset, size):
    need(0 <= offset and offset + size <= len(raw), "HEADER_READ_BOUNDS")
    return work.op("header_integer_read",
                   lambda: int.from_bytes(raw[offset:offset + size], "little"))


def _pins(work, container, parent, context, roster, generation,
          parent_hash, context_hash, roster_hash):
    return {
        "container_sha256": work.sha(container),
        "parent_rows_sha256": parent_hash,
        "context_json_sha256": work.sha(context),
        "roster_json_sha256": work.sha(roster),
        "common_context_sha256": context_hash,
        "roster_sha256": roster_hash,
        "generation": str(generation),
    }


def _check_ids(ids, count):
    need(type(ids) is list and len(ids) == count, "CELL_ID_COUNT")
    seen = set()
    for value in ids:
        cell_id(value)
        need(value not in seen, "CELL_ID_DUPLICATE")
        seen.add(value)


def _build(work, payload, parent, context, ids, generation):
    byte_input(payload, RECORD_BYTES * MAX_CELLS, "PAYLOAD")
    byte_input(parent, PARENT_BYTES, "PARENT", exact=PARENT_BYTES)
    byte_input(context, CONTEXT_CAP, "CONTEXT")
    count, remainder = divmod(len(payload), RECORD_BYTES)
    need(remainder == 0 and 1 <= count <= MAX_CELLS, "PAYLOAD_RECORD_COUNT")
    _check_ids(ids, count)
    gen = decimal_u64(generation, "GENERATION_TEXT")
    parent_hash = work.sha(parent)
    _, context_hash = context_parse(work, context, parent_hash)
    roster_obj = {
        "schema": ROSTER_SCHEMA, "generation": str(gen), "n_cells": count,
        "common_context_sha256": context_hash,
        "records": [{"index": i, "cell_id": ids[i],
                     "record_sha256": work.sha(
                         payload[i * RECORD_BYTES:(i + 1) * RECORD_BYTES])}
                    for i in range(count)],
    }
    roster = canonical(roster_obj)
    need(len(roster) <= ROSTER_CAP, "ROSTER_CAP")
    roster_hash = work.sha(ROSTER_SCHEMA.encode("ascii") + b"\0" + roster)
    payload_hash = work.sha(payload)
    header = bytearray(HEADER_BYTES)
    header[:8] = FACTOR_MAGIC
    fields = ((8, 2, 2), (10, 2, HEADER_BYTES), (12, 4, 0),
              (16, 4, count), (20, 4, RECORD_BYTES), (24, 4, DIM),
              (28, 4, 3), (32, 8, gen), (40, 4, ROWS[0]),
              (44, 4, ROWS[1]), (48, 4, ROWS[2]), (52, 4, 0),
              (56, 8, len(payload)))
    for offset, width, value in fields:
        header[offset:offset + width] = value.to_bytes(width, "little")
    header[64:96] = bytes.fromhex(parent_hash)
    header[96:128] = bytes.fromhex(context_hash)
    header[128:160] = bytes.fromhex(roster_hash)
    header[160:192] = bytes.fromhex(payload_hash)
    container = bytes(header) + payload
    need(len(container) <= MAX_CONTAINER_BYTES, "CONTAINER_CAP")
    need(len(container) + len(parent) + len(context) + len(roster)
         <= MAX_INPUT_BYTES, "FOUR_INPUT_BYTES_CAP")
    pins = _pins(work, container, parent, context, roster, gen,
                 parent_hash, context_hash, roster_hash)
    return container, roster, roster_obj, pins, count


def _encoded_result(container, roster, pins, count):
    return {
        "schema": "pft.cell-factor.encode.v2",
        "status": "encoded_structure_only", "n_cells": count,
        "container_bytes": len(container), "container_b64": encoded_bytes(container),
        "roster_json_ascii": roster.decode("ascii"), "input_pins": pins,
        "scope": dict(SCOPE, numeric_records_validated=False,
                      absolute_patches_generated=False),
    }


def _encode(work, payload, parent, context, ids, generation):
    container, roster, _, pins, count = _build(
        work, payload, parent, context, ids, generation)
    return _encoded_result(container, roster, pins, count)


def encode_container(payload, parent, context_json, cell_ids, generation, trace):
    return public_call("encode_container", trace, _encode,
                       payload, parent, context_json, cell_ids, generation)


def _checked_bundle(work, container, parent, context, roster, expected):
    byte_input(container, MAX_CONTAINER_BYTES, "CONTAINER")
    byte_input(parent, PARENT_BYTES, "PARENT", exact=PARENT_BYTES)
    byte_input(context, CONTEXT_CAP, "CONTEXT")
    byte_input(roster, ROSTER_CAP, "ROSTER")
    need(len(container) + len(parent) + len(context) + len(roster)
         <= MAX_INPUT_BYTES, "FOUR_INPUT_BYTES_CAP")
    exact_keys(expected, PIN_KEYS, "PIN_FIELDS")
    generation = decimal_u64(expected["generation"], "EXPECTED_GENERATION_TEXT")
    for key in PIN_KEYS - {"generation"}:
        hex_digest(expected[key], "PIN_DIGEST")
    actual = {
        "container_sha256": work.sha(container),
        "parent_rows_sha256": work.sha(parent),
        "context_json_sha256": work.sha(context),
        "roster_json_sha256": work.sha(roster),
    }
    for key, digest in actual.items():
        need(digest == expected[key], "INPUT_IDENTITY_" + key)
    need(len(container) >= HEADER_BYTES, "CONTAINER_HEADER_LENGTH")
    need(container[:8] == FACTOR_MAGIC, "CONTAINER_MAGIC")
    need(_get(work, container, 8, 2) == 2, "CONTAINER_VERSION")
    need(_get(work, container, 10, 2) == HEADER_BYTES, "HEADER_BYTES")
    need(_get(work, container, 12, 4) == 0, "HEADER_FLAGS")
    count = _get(work, container, 16, 4)
    need(1 <= count <= MAX_CELLS, "N_CELLS")
    need(_get(work, container, 20, 4) == RECORD_BYTES, "RECORD_BYTES")
    need(_get(work, container, 24, 4) == DIM, "HEADER_DIMENSION")
    need(_get(work, container, 28, 4) == 3, "HEADER_EDITED_ROWS")
    gen = _get(work, container, 32, 8)
    need(gen == generation, "HEADER_GENERATION")
    need(tuple(_get(work, container, 40 + 4 * r, 4) for r in range(3)) == ROWS,
         "HEADER_ROWS")
    need(_get(work, container, 52, 4) == 0, "HEADER_RESERVED")
    need(_get(work, container, 56, 8) == count * RECORD_BYTES, "PAYLOAD_BYTES")
    need(len(container) == HEADER_BYTES + count * RECORD_BYTES,
         "CONTAINER_EXACT_LENGTH")
    need(container[64:96].hex() == actual["parent_rows_sha256"], "HEADER_PARENT")
    _, context_hash = context_parse(work, context, actual["parent_rows_sha256"])
    need(context_hash == expected["common_context_sha256"] and
         container[96:128].hex() == context_hash, "HEADER_CONTEXT")
    obj = strict_json(roster, ROSTER_CAP, "ROSTER")
    exact_keys(obj, ("schema", "generation", "n_cells",
                     "common_context_sha256", "records"), "ROSTER_FIELDS")
    need(obj["schema"] == ROSTER_SCHEMA, "ROSTER_SCHEMA")
    need(decimal_u64(obj["generation"], "ROSTER_GENERATION_TEXT") == gen,
         "ROSTER_GENERATION")
    need(type(obj["n_cells"]) is int and obj["n_cells"] == count, "ROSTER_COUNT")
    need(obj["common_context_sha256"] == context_hash, "ROSTER_CONTEXT")
    records = obj["records"]
    need(type(records) is list and len(records) == count, "ROSTER_RECORD_COUNT")
    payload = container[HEADER_BYTES:]
    ids = []
    for i, record in enumerate(records):
        exact_keys(record, ("index", "cell_id", "record_sha256"), "ROSTER_RECORD_FIELDS")
        need(type(record["index"]) is int and record["index"] == i, "ROSTER_INDEX")
        ids.append(cell_id(record["cell_id"]))
        hex_digest(record["record_sha256"], "ROSTER_RECORD_DIGEST")
        need(record["record_sha256"] == work.sha(
            payload[i * RECORD_BYTES:(i + 1) * RECORD_BYTES]), "ROSTER_RECORD_IDENTITY")
    need(len(set(ids)) == count, "CELL_ID_DUPLICATE")
    roster_hash = work.sha(ROSTER_SCHEMA.encode("ascii") + b"\0" + roster)
    need(roster_hash == expected["roster_sha256"] and
         container[128:160].hex() == roster_hash, "HEADER_ROSTER")
    need(container[160:192].hex() == work.sha(payload), "HEADER_PAYLOAD")
    actual.update(common_context_sha256=context_hash, roster_sha256=roster_hash,
                  generation=str(gen))
    return payload, count, gen, obj, actual


def _decode(work, container, parent, context, roster, expected):
    payload, count, gen, obj, actual = _checked_bundle(
        work, container, parent, context, roster, expected)
    patch, centers, radii, norms = decode_records(work, payload, parent)
    return {
        "schema": "pft.cell-factor.decode.v2", "status": "completed",
        "n_cells": count, "generation": str(gen),
        "ordered_cell_ids": [r["cell_id"] for r in obj["records"]],
        "input_pins": actual,
        "absolute_patch_bytes": len(patch), "absolute_patch_sha256": work.sha(patch),
        "absolute_patches_f32_le_b64": encoded_bytes(patch),
        "centers_q16": centers, "radii_squared": radii,
        "hidden_norm_units_2pow_minus298": norms,
        "candidate_words": 384 * count, "center_words": DIM * count,
        "gcd_calls": 0,
        "scope": dict(SCOPE, exact_given_bytes=True, source_provenance_proved=False),
    }


def decode_container(container, parent, context_json, roster_json, expected, trace):
    return public_call("decode_container", trace, _decode, container, parent,
                       context_json, roster_json, expected)


def _legacy(work, container, parent, context, roster, expected):
    payload, count, _, _, pins = _checked_bundle(
        work, container, parent, context, roster, expected)
    need(count == 12, "LEGACY_REQUIRES_TWELVE")
    for i in range(count):
        radius = work.op("legacy_radius_read", lambda: int.from_bytes(
            payload[i * RECORD_BYTES + 536:i * RECORD_BYTES + 544], "little"))
        need(radius > 0, "LEGACY_REQUIRES_POSITIVE_RADIUS")
    patch, _, _, _ = decode_records(work, payload, parent)
    return {
        "schema": "pft.cell-factor.legacy12-export.v2",
        "status": "exported_under_numeric_gates",
        "legacy_payload_b64": encoded_bytes(payload),
        "legacy_payload_bytes": len(payload),
        "legacy_payload_sha256": work.sha(payload),
        "v2_decoded_patch_sha256": work.sha(patch),
        "input_pins": pins,
        "scope": dict(SCOPE, old_V1_executed=False,
                      archived_V1_patch_compared=False),
    }


def export_legacy12(container, parent, context_json, roster_json, expected, trace):
    return public_call("export_legacy12", trace, _legacy, container, parent,
                       context_json, roster_json, expected)


def _append_structure(work, container, parent, context, roster, expected,
                      new_records, new_ids):
    payload, count, gen, old_roster, old_pins = _checked_bundle(
        work, container, parent, context, roster, expected)
    byte_input(new_records, 2 * RECORD_BYTES, "NEW_RECORDS")
    added, remainder = divmod(len(new_records), RECORD_BYTES)
    need(remainder == 0 and 1 <= added <= 2, "APPEND_COUNT")
    need(count + added <= MAX_CELLS, "APPEND_CELL_CAP")
    need(gen < U64_MAX, "GENERATION_OVERFLOW")
    _check_ids(new_ids, added)
    old_ids = [row["cell_id"] for row in old_roster["records"]]
    need(not set(new_ids).intersection(old_ids), "APPEND_OLD_ID")
    new_container, new_roster_bytes, new_roster, pins, n = _build(
        work, payload + new_records, parent, context, old_ids + new_ids, str(gen + 1))
    need(new_container[HEADER_BYTES:HEADER_BYTES + len(payload)] == payload,
         "APPEND_PREFIX_BYTES")
    need(new_roster["records"][:count] == old_roster["records"],
         "APPEND_ROSTER_PREFIX")
    result = _encoded_result(new_container, new_roster_bytes, pins, n)
    result["schema"] = "pft.cell-factor.append-structure.v2"
    result["predecessor_input_pins"] = old_pins
    result["old_record_bytes_unchanged"] = True
    result["old_roster_records_unchanged"] = True
    result["added_cells"] = added
    result["scope"].update(old_field_preservation_proved=False,
                           append_geometry_performed=False,
                           new_record_numeric_validation_performed=False)
    return result


def append_container_structure(container, parent, context_json, roster_json,
                               expected, new_records, new_cell_ids, trace):
    return public_call("append_container_structure", trace, _append_structure,
                       container, parent, context_json, roster_json, expected,
                       new_records, new_cell_ids)
