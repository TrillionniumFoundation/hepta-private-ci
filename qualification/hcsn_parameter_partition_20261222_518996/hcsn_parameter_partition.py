"""Exact parameter partition of the existing fixed HCSNPD01 byte format.

This research codec returns ordinary bytes and metadata. It does not register
Cell owners, authorize a model, sample a policy, or implement network transport.
The caller retains independent model/manifest pins and bounds each actual read.
The original native HCSN decoder remains responsible for model validity.
"""

import hashlib
import json
import re
from collections.abc import Callable

MODEL_BYTES = 10664
SHARED_BYTES = 8264
CELL_BYTES = 100
CELL_COUNT = 24
MAX_MANIFEST_BYTES = 8192
SCHEMA = "hepta.hcsn-pen-phase.parameter-partition.v1"
MAGIC = b"HCSNPD01"
SHARED_SPANS = ((0, 8224), (10624, 10664))


class PartitionError(ValueError):
    """An incomplete or inconsistent ordinary parameter byte set."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _digest(value: object) -> str:
    if type(value) is not str or re.fullmatch("[0-9a-f]{64}", value) is None:
        raise PartitionError("digest_format")
    return value


def _cell_spans(index: int) -> tuple[tuple[int, int], ...]:
    # Original field order: embedding, bias, gain[0], gain[1], then the ten
    # mean-feature and ten terminal-feature readout coefficients for this cell.
    starts = [8416 + 4 * index, 8512 + 4 * index, 8608 + 4 * index]
    starts += [8704 + 4 * (48 * output + index) for output in range(10)]
    starts += [8704 + 4 * (48 * output + 24 + index) for output in range(10)]
    return ((8224 + 8 * index, 8232 + 8 * index),) + tuple(
        (offset, offset + 4) for offset in starts
    )


CELL_SPANS = tuple(_cell_spans(index) for index in range(CELL_COUNT))


def _canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        allow_nan=False,
    ).encode("ascii")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise PartitionError("duplicate_manifest_key")
        result[key] = value
    return result


def _reject_json_constant(_value: str) -> None:
    raise PartitionError("nonfinite_manifest_number")


def _keys(value: object, expected: set[str]) -> dict:
    if type(value) is not dict or set(value) != expected:
        raise PartitionError("manifest_shape")
    return value


def _exact_int(value: object, expected: int) -> None:
    if type(value) is not int or value != expected:
        raise PartitionError("manifest_integer")


def partition_model(payload: bytes, expected_model_sha256: str) -> tuple[bytes, dict[str, bytes]]:
    """Partition the actual image, preserving every stored byte exactly once.

    The returned dict is a local content store, not a network-availability claim.
    A mutable caller may alter it; assembly rechecks every returned byte string.
    """
    expected_model_sha256 = _digest(expected_model_sha256)
    if type(payload) is not bytes or len(payload) != MODEL_BYTES:
        raise PartitionError("model_size")
    if _sha(payload) != expected_model_sha256:
        raise PartitionError("model_identity")
    if payload[:8] != MAGIC:
        raise PartitionError("model_format")
    components: dict[str, bytes] = {}
    references = []
    for role, spans in [("shared", SHARED_SPANS)] + [
        (index, spans) for index, spans in enumerate(CELL_SPANS)
    ]:
        data = b"".join(payload[start:end] for start, end in spans)
        size = SHARED_BYTES if role == "shared" else CELL_BYTES
        if len(data) != size:
            raise PartitionError("internal_layout_size")
        digest = _sha(data)
        if digest in components and components[digest] != data:
            raise PartitionError("content_key_conflict")
        components[digest] = data
        reference = {"bytes": size, "sha256": digest}
        if role != "shared":
            reference["index"] = role
        references.append(reference)
    manifest = _canonical({
        "schema": SCHEMA,
        "model_bytes": MODEL_BYTES,
        "model_sha256": expected_model_sha256,
        "shared": references[0],
        "cells": references[1:],
    })
    if len(manifest) > MAX_MANIFEST_BYTES:
        raise PartitionError("internal_manifest_size")
    return manifest, components


def _manifest(
    encoded: bytes, expected_manifest_sha256: str, expected_model_sha256: str,
    maximum_total_payload_bytes: int,
) -> dict:
    _digest(expected_manifest_sha256)
    _digest(expected_model_sha256)
    if type(encoded) is not bytes or not 1 <= len(encoded) <= MAX_MANIFEST_BYTES:
        raise PartitionError("manifest_size")
    if _sha(encoded) != expected_manifest_sha256:
        raise PartitionError("manifest_identity")
    if type(maximum_total_payload_bytes) is not int or maximum_total_payload_bytes < MODEL_BYTES:
        raise PartitionError("payload_budget")
    try:
        value = json.loads(encoded, object_pairs_hook=_unique_object, parse_constant=_reject_json_constant)
    except (ValueError, RecursionError, UnicodeError) as error:
        if isinstance(error, PartitionError):
            raise
        raise PartitionError("manifest_json") from error
    value = _keys(value, {"schema", "model_bytes", "model_sha256", "shared", "cells"})
    if value["schema"] != SCHEMA or type(value["schema"]) is not str:
        raise PartitionError("manifest_schema")
    _exact_int(value["model_bytes"], MODEL_BYTES)
    if _digest(value["model_sha256"]) != expected_model_sha256:
        raise PartitionError("model_identity")
    shared = _keys(value["shared"], {"bytes", "sha256"})
    _exact_int(shared["bytes"], SHARED_BYTES)
    _digest(shared["sha256"])
    if type(value["cells"]) is not list or len(value["cells"]) != CELL_COUNT:
        raise PartitionError("manifest_cell_count")
    for index, item in enumerate(value["cells"]):
        item = _keys(item, {"index", "bytes", "sha256"})
        _exact_int(item["index"], index)
        _exact_int(item["bytes"], CELL_BYTES)
        _digest(item["sha256"])
    if _canonical(value) != encoded:
        raise PartitionError("manifest_not_canonical")
    return value


def assemble_model(
    encoded_manifest: bytes, expected_manifest_sha256: str,
    expected_model_sha256: str, fetch_component: Callable[[str, int], bytes],
    maximum_total_payload_bytes: int,
) -> bytes:
    """Return one exact complete image, or fail without returning partial bytes.

    All metadata and the fixed logical payload budget are checked before fetch.
    Each unique component is requested at most once with its exact expected
    length. The callback must enforce its own transport/read limits; returning
    an oversized already-allocated object cannot retrospectively bound its RSS.
    Existing callback side effects or cache entries are not rolled back on error.
    Pins identify bytes. Their authorized origin is an external owner concern.
    """
    manifest = _manifest(
        encoded_manifest, expected_manifest_sha256, expected_model_sha256,
        maximum_total_payload_bytes,
    )
    if not callable(fetch_component):
        raise PartitionError("fetch_callback")
    image = bytearray(MODEL_BYTES)
    fetched: dict[str, bytes] = {}
    references = [manifest["shared"], *manifest["cells"]]
    for reference, spans in zip(references, (SHARED_SPANS, *CELL_SPANS), strict=True):
        digest, size = reference["sha256"], reference["bytes"]
        if digest not in fetched:
            try:
                data = fetch_component(digest, size)
            except KeyError as error:
                raise PartitionError("missing_component") from error
            if type(data) is not bytes or len(data) != size:
                raise PartitionError("component_size")
            if _sha(data) != digest:
                raise PartitionError("component_identity")
            fetched[digest] = data
        data = fetched[digest]
        if len(data) != size:
            raise PartitionError("component_size")
        position = 0
        for start, end in spans:
            width = end - start
            image[start:end] = data[position:position + width]
            position += width
        if position != size:
            raise PartitionError("internal_layout_size")
    complete = bytes(image)
    if complete[:8] != MAGIC or _sha(complete) != expected_model_sha256:
        raise PartitionError("assembled_model_identity")
    return complete
