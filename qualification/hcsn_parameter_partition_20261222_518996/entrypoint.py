"""Prospective finite experiment; runs only through the normal admitted cloud request."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import time

EXPECTED = {
    "hcsn-pen-phase-v1.bin": {"bytes": 10664, "sha256": "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"},
    "hcsn-pen-phase-v1-rows.bin": {"bytes": 500, "sha256": "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10"},
}

SOURCE_IDENTITIES = {'layout_diagnostic_v1': {'bytes': 10094, 'sha256': 'cc4c4007f8c6b94cce0ef72c654713b25fd27f62bbfdc411c8c0cde374166c47'}, 'partition_codec_v1': {'bytes': 8467, 'sha256': '6346f6c0178b1064d116b4f64a43d4b981490789ffd9539524c964f5d3dd4899'}, 'finite_experiment_v1': {'bytes': 12737, 'sha256': '5d790f2be9f341b8f4f76db4b261679a00e63c2db9770bd4500fc7c10022e3db'}, 'partition_proof_v1': {'bytes': 9078, 'sha256': 'cd8b3deccd3d28c90363086e3dd66308ac0fede6fbb8bdab21d88a0cc2947209'}}
REUSED_V1_BLOCKS = {'imports_and_input_pins': {'bytes': 392, 'sha256': '678ed97a85e8e222d922ece406c4241ce38e38cc126f82f3916ec7b14429b7be'}, 'helpers': {'bytes': 3320, 'sha256': '958a2e6fb7b474eab88f0ae352945f57b86ae960348a5e5ee158701269e81d44'}, 'layout_and_diagnostic_core': {'bytes': 4135, 'sha256': 'c1a1ff3a6c9ab554cb604be8421ae16d3c086a9962778f78f5085a92b1353585'}}
EXPECTED_CASE_COUNTS = {'coverage': 1, 'component_oracle': 25, 'positive_assembly': 2, 'missing_component': 25, 'changed_component': 25, 'invalid_component_return': 75, 'synthetic_mixed_component': 25, 'adjacent_cell_swap': 24, 'invalid_metadata': 25, 'invalid_budget': 4, 'invalid_manifest_pin': 1, 'invalid_callback': 1, 'callback_failure': 1, 'invalid_producer_input': 6, 'immutability': 1}
CODEC_SOURCE = '"""Exact parameter partition of the existing fixed HCSNPD01 byte format.\n\nThis research codec returns ordinary bytes and metadata. It does not register\nCell owners, authorize a model, sample a policy, or implement network transport.\nThe caller retains independent model/manifest pins and bounds each actual read.\nThe original native HCSN decoder remains responsible for model validity.\n"""\n\nimport hashlib\nimport json\nimport re\nfrom collections.abc import Callable\n\nMODEL_BYTES = 10664\nSHARED_BYTES = 8264\nCELL_BYTES = 100\nCELL_COUNT = 24\nMAX_MANIFEST_BYTES = 8192\nSCHEMA = "hepta.hcsn-pen-phase.parameter-partition.v1"\nMAGIC = b"HCSNPD01"\nSHARED_SPANS = ((0, 8224), (10624, 10664))\n\n\nclass PartitionError(ValueError):\n    """An incomplete or inconsistent ordinary parameter byte set."""\n\n\ndef _sha(data: bytes) -> str:\n    return hashlib.sha256(data).hexdigest()\n\n\ndef _digest(value: object) -> str:\n    if type(value) is not str or re.fullmatch("[0-9a-f]{64}", value) is None:\n        raise PartitionError("digest_format")\n    return value\n\n\ndef _cell_spans(index: int) -> tuple[tuple[int, int], ...]:\n    # Original field order: embedding, bias, gain[0], gain[1], then the ten\n    # mean-feature and ten terminal-feature readout coefficients for this cell.\n    starts = [8416 + 4 * index, 8512 + 4 * index, 8608 + 4 * index]\n    starts += [8704 + 4 * (48 * output + index) for output in range(10)]\n    starts += [8704 + 4 * (48 * output + 24 + index) for output in range(10)]\n    return ((8224 + 8 * index, 8232 + 8 * index),) + tuple(\n        (offset, offset + 4) for offset in starts\n    )\n\n\nCELL_SPANS = tuple(_cell_spans(index) for index in range(CELL_COUNT))\n\n\ndef _canonical(value: object) -> bytes:\n    return json.dumps(\n        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,\n        allow_nan=False,\n    ).encode("ascii")\n\n\ndef _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:\n    result = {}\n    for key, value in pairs:\n        if key in result:\n            raise PartitionError("duplicate_manifest_key")\n        result[key] = value\n    return result\n\n\ndef _reject_json_constant(_value: str) -> None:\n    raise PartitionError("nonfinite_manifest_number")\n\n\ndef _keys(value: object, expected: set[str]) -> dict:\n    if type(value) is not dict or set(value) != expected:\n        raise PartitionError("manifest_shape")\n    return value\n\n\ndef _exact_int(value: object, expected: int) -> None:\n    if type(value) is not int or value != expected:\n        raise PartitionError("manifest_integer")\n\n\ndef partition_model(payload: bytes, expected_model_sha256: str) -> tuple[bytes, dict[str, bytes]]:\n    """Partition the actual image, preserving every stored byte exactly once.\n\n    The returned dict is a local content store, not a network-availability claim.\n    A mutable caller may alter it; assembly rechecks every returned byte string.\n    """\n    expected_model_sha256 = _digest(expected_model_sha256)\n    if type(payload) is not bytes or len(payload) != MODEL_BYTES:\n        raise PartitionError("model_size")\n    if _sha(payload) != expected_model_sha256:\n        raise PartitionError("model_identity")\n    if payload[:8] != MAGIC:\n        raise PartitionError("model_format")\n    components: dict[str, bytes] = {}\n    references = []\n    for role, spans in [("shared", SHARED_SPANS)] + [\n        (index, spans) for index, spans in enumerate(CELL_SPANS)\n    ]:\n        data = b"".join(payload[start:end] for start, end in spans)\n        size = SHARED_BYTES if role == "shared" else CELL_BYTES\n        if len(data) != size:\n            raise PartitionError("internal_layout_size")\n        digest = _sha(data)\n        if digest in components and components[digest] != data:\n            raise PartitionError("content_key_conflict")\n        components[digest] = data\n        reference = {"bytes": size, "sha256": digest}\n        if role != "shared":\n            reference["index"] = role\n        references.append(reference)\n    manifest = _canonical({\n        "schema": SCHEMA,\n        "model_bytes": MODEL_BYTES,\n        "model_sha256": expected_model_sha256,\n        "shared": references[0],\n        "cells": references[1:],\n    })\n    if len(manifest) > MAX_MANIFEST_BYTES:\n        raise PartitionError("internal_manifest_size")\n    return manifest, components\n\n\ndef _manifest(\n    encoded: bytes, expected_manifest_sha256: str, expected_model_sha256: str,\n    maximum_total_payload_bytes: int,\n) -> dict:\n    _digest(expected_manifest_sha256)\n    _digest(expected_model_sha256)\n    if type(encoded) is not bytes or not 1 <= len(encoded) <= MAX_MANIFEST_BYTES:\n        raise PartitionError("manifest_size")\n    if _sha(encoded) != expected_manifest_sha256:\n        raise PartitionError("manifest_identity")\n    if type(maximum_total_payload_bytes) is not int or maximum_total_payload_bytes < MODEL_BYTES:\n        raise PartitionError("payload_budget")\n    try:\n        value = json.loads(encoded, object_pairs_hook=_unique_object, parse_constant=_reject_json_constant)\n    except (ValueError, RecursionError, UnicodeError) as error:\n        if isinstance(error, PartitionError):\n            raise\n        raise PartitionError("manifest_json") from error\n    value = _keys(value, {"schema", "model_bytes", "model_sha256", "shared", "cells"})\n    if value["schema"] != SCHEMA or type(value["schema"]) is not str:\n        raise PartitionError("manifest_schema")\n    _exact_int(value["model_bytes"], MODEL_BYTES)\n    if _digest(value["model_sha256"]) != expected_model_sha256:\n        raise PartitionError("model_identity")\n    shared = _keys(value["shared"], {"bytes", "sha256"})\n    _exact_int(shared["bytes"], SHARED_BYTES)\n    _digest(shared["sha256"])\n    if type(value["cells"]) is not list or len(value["cells"]) != CELL_COUNT:\n        raise PartitionError("manifest_cell_count")\n    for index, item in enumerate(value["cells"]):\n        item = _keys(item, {"index", "bytes", "sha256"})\n        _exact_int(item["index"], index)\n        _exact_int(item["bytes"], CELL_BYTES)\n        _digest(item["sha256"])\n    if _canonical(value) != encoded:\n        raise PartitionError("manifest_not_canonical")\n    return value\n\n\ndef assemble_model(\n    encoded_manifest: bytes, expected_manifest_sha256: str,\n    expected_model_sha256: str, fetch_component: Callable[[str, int], bytes],\n    maximum_total_payload_bytes: int,\n) -> bytes:\n    """Return one exact complete image, or fail without returning partial bytes.\n\n    All metadata and the fixed logical payload budget are checked before fetch.\n    Each unique component is requested at most once with its exact expected\n    length. The callback must enforce its own transport/read limits; returning\n    an oversized already-allocated object cannot retrospectively bound its RSS.\n    Existing callback side effects or cache entries are not rolled back on error.\n    Pins identify bytes. Their authorized origin is an external owner concern.\n    """\n    manifest = _manifest(\n        encoded_manifest, expected_manifest_sha256, expected_model_sha256,\n        maximum_total_payload_bytes,\n    )\n    if not callable(fetch_component):\n        raise PartitionError("fetch_callback")\n    image = bytearray(MODEL_BYTES)\n    fetched: dict[str, bytes] = {}\n    references = [manifest["shared"], *manifest["cells"]]\n    for reference, spans in zip(references, (SHARED_SPANS, *CELL_SPANS), strict=True):\n        digest, size = reference["sha256"], reference["bytes"]\n        if digest not in fetched:\n            try:\n                data = fetch_component(digest, size)\n            except KeyError as error:\n                raise PartitionError("missing_component") from error\n            if type(data) is not bytes or len(data) != size:\n                raise PartitionError("component_size")\n            if _sha(data) != digest:\n                raise PartitionError("component_identity")\n            fetched[digest] = data\n        data = fetched[digest]\n        if len(data) != size:\n            raise PartitionError("component_size")\n        position = 0\n        for start, end in spans:\n            width = end - start\n            image[start:end] = data[position:position + width]\n            position += width\n        if position != size:\n            raise PartitionError("internal_layout_size")\n    complete = bytes(image)\n    if complete[:8] != MAGIC or _sha(complete) != expected_model_sha256:\n        raise PartitionError("assembled_model_identity")\n    return complete\n'
EXPERIMENT_SOURCE = '"""Finite, prospective functional experiment for the exact HCSN byte partition.\n\nImport defines functions only. The cloud entrypoint supplies the pinned real\nmodel and invokes run once; this module does not open files, owners or sockets.\n"""\n\nimport hashlib\nimport json\n\n\ndef _sha(value):\n    return hashlib.sha256(value).hexdigest()\n\n\ndef _json(value):\n    return json.dumps(value, sort_keys=True, separators=(",", ":"),\n                      ensure_ascii=True, allow_nan=False).encode("ascii")\n\n\ndef run(codec, model, model_pin, progress):\n    counters = {}\n    cases = []\n\n    def case(group, name):\n        progress(group, name)\n        counters[group] = counters.get(group, 0) + 1\n        cases.append([group, name])\n\n    def require(condition, message):\n        if not condition:\n            raise AssertionError(message)\n\n    def refuse(operation, expected, no_fetch=None):\n        try:\n            operation()\n        except codec.PartitionError as error:\n            require(str(error) == expected,\n                    "unexpected refusal: " + repr((str(error), expected)))\n        else:\n            raise AssertionError("operation unexpectedly returned")\n        if no_fetch is not None:\n            require(not no_fetch, "invalid metadata invoked fetch")\n\n    case("coverage", "independent_field_word_oracle")\n    require(type(model) is bytes and len(model) == 10664 and _sha(model) == model_pin,\n            "original model pin/length")\n    words = [model[i:i + 4] for i in range(8, len(model), 4)]\n    fields = {}\n    field_counts = [("normalization", 4), ("table", 2050), ("embedding", 48),\n                    ("bias", 24), ("gain0", 24), ("gain1", 24),\n                    ("readout", 480), ("intercept", 10)]\n    offset = 0\n    oracle_owner = [-1] * 8\n    for name, count in field_counts:\n        fields[name] = words[offset:offset + count]\n        for position in range(count):\n            if name in {"normalization", "table", "intercept"}:\n                owner = -1\n            elif name == "embedding":\n                owner = position // 2\n            else:\n                owner = position % 24\n            oracle_owner.extend([owner] * 4)\n        offset += count\n    require(offset == len(words) == 2664, "oracle did not consume all words")\n    expected = [model[:8] + b"".join(fields["normalization"] + fields["table"]\n                                      + fields["intercept"])]\n    for cell in range(24):\n        selected = fields["embedding"][2 * cell:2 * cell + 2]\n        selected += [fields[name][cell] for name in ("bias", "gain0", "gain1")]\n        selected += [fields["readout"][output * 48 + cell] for output in range(10)]\n        selected += [fields["readout"][output * 48 + 24 + cell] for output in range(10)]\n        expected.append(b"".join(selected))\n    require([len(item) for item in expected] == [8264] + [100] * 24,\n            "independent component sizes")\n    coverage = [0] * len(model)\n    observed_owner = [None] * len(model)\n    for owner, spans in [(-1, codec.SHARED_SPANS)] + list(enumerate(codec.CELL_SPANS)):\n        for begin, end in spans:\n            require(type(begin) is int and type(end) is int\n                    and 0 <= begin < end <= len(model), "span bounds")\n            for position in range(begin, end):\n                coverage[position] += 1\n                observed_owner[position] = owner\n    require(coverage == [1] * len(model), "bytes missing or duplicated")\n    require(observed_owner == oracle_owner, "field ownership differs from oracle")\n\n    manifest, store = codec.partition_model(model, model_pin)\n    manifest_pin = _sha(manifest)\n    document = json.loads(manifest)\n    refs = [document["shared"], *document["cells"]]\n    require(len(refs) == 25, "logical component count")\n    for index, (reference, wanted) in enumerate(zip(refs, expected, strict=True)):\n        case("component_oracle", str(index))\n        require(reference["sha256"] == _sha(wanted)\n                and store[reference["sha256"]] == wanted, "component differs from field oracle")\n    original_store_identity = sorted((key, len(value), _sha(value)) for key, value in store.items())\n\n    def assemble(local_store=store, encoded=manifest, pin=None, budget=10664, calls=None):\n        def fetch(digest, length):\n            if calls is not None:\n                calls.append([digest, length])\n            return local_store[digest]\n        return codec.assemble_model(encoded, _sha(encoded) if pin is None else pin,\n                                    model_pin, fetch, budget)\n\n    case("positive_assembly", "exact_original_and_unique_fetches")\n    calls = []\n    require(assemble(calls=calls) == model, "full original image differs")\n    require(len(calls) == len(store) and len({key for key, _ in calls}) == len(calls),\n            "component requested more than once")\n    require(sum(length for _, length in calls) <= 10664, "logical fetch payload exceeded")\n    case("positive_assembly", "reverse_local_store_insertion")\n    require(assemble(dict(reversed(list(store.items())))) == model, "store order changed bytes")\n\n    for index, reference in enumerate(refs):\n        digest = reference["sha256"]\n        original = store[digest]\n        case("missing_component", str(index))\n        changed = dict(store)\n        del changed[digest]\n        refuse(lambda: assemble(changed), "missing_component")\n        case("changed_component", str(index))\n        changed = dict(store)\n        changed[digest] = bytes([original[0] ^ 1]) + original[1:]\n        refuse(lambda: assemble(changed), "component_identity")\n        for name, replacement in [("short", original[:-1]), ("trailing", original + b"x"),\n                                   ("mutable", bytearray(original))]:\n            case("invalid_component_return", name + ":" + str(index))\n            changed = dict(store)\n            changed[digest] = replacement\n            refuse(lambda: assemble(changed), "component_size")\n\n        case("synthetic_mixed_component", str(index))\n        # Explicit negative fixture: update component/manifest pins solely to\n        # reach the unchanged independent full-model check. No trained version.\n        modified = bytes([original[0] ^ 1]) + original[1:]\n        new_digest = _sha(modified)\n        altered = json.loads(manifest)\n        target = altered["shared"] if index == 0 else altered["cells"][index - 1]\n        target["sha256"] = new_digest\n        changed = dict(store)\n        changed[new_digest] = modified\n        encoded = _json(altered)\n        refuse(lambda: assemble(changed, encoded), "assembled_model_identity")\n\n    equivalent_swaps = 0\n    for cell in range(24):\n        case("adjacent_cell_swap", str(cell))\n        first = refs[1 + cell]["sha256"]\n        second = refs[1 + ((cell + 1) % 24)]["sha256"]\n        changed = dict(store)\n        changed[first], changed[second] = store[second], store[first]\n        if store[first] == store[second]:\n            require(assemble(changed) == model, "identical components lost equivalence")\n            equivalent_swaps += 1\n        else:\n            refuse(lambda: assemble(changed), "component_identity")\n\n    metadata_cases = []\n\n    def altered(name, edit, expected):\n        value = json.loads(manifest)\n        edit(value)\n        metadata_cases.append((name, _json(value), expected))\n\n    altered("extra_top_key", lambda value: value.update(extra=0), "manifest_shape")\n    altered("missing_top_key", lambda value: value.pop("schema"), "manifest_shape")\n    altered("wrong_schema", lambda value: value.update(schema="unknown"), "manifest_schema")\n    altered("float_model_size", lambda value: value.update(model_bytes=10664.0), "manifest_integer")\n    altered("bool_model_size", lambda value: value.update(model_bytes=True), "manifest_integer")\n    altered("wrong_model_pin", lambda value: value.update(model_sha256="0" * 64), "model_identity")\n    altered("shared_size", lambda value: value["shared"].update(bytes=8263), "manifest_integer")\n    altered("shared_extra_key", lambda value: value["shared"].update(extra=0), "manifest_shape")\n    altered("shared_digest_format", lambda value: value["shared"].update(sha256="Z" * 64), "digest_format")\n    altered("missing_cell", lambda value: value["cells"].pop(), "manifest_cell_count")\n    altered("reversed_cells", lambda value: value["cells"].reverse(), "manifest_integer")\n    altered("bool_cell_index", lambda value: value["cells"][0].update(index=False), "manifest_integer")\n    altered("duplicate_cell_index", lambda value: value["cells"][1].update(index=0), "manifest_integer")\n    altered("cell_size", lambda value: value["cells"][0].update(bytes=101), "manifest_integer")\n    altered("cell_digest_format", lambda value: value["cells"][0].update(sha256="z" * 64), "digest_format")\n    altered("cell_extra_key", lambda value: value["cells"][0].update(extra=0), "manifest_shape")\n    metadata_cases += [\n        ("empty", b"", "manifest_size"),\n        ("oversized", b"x" * 8193, "manifest_size"),\n        ("invalid_utf8", b"\\xff", "manifest_json"),\n        ("malformed", b"{", "manifest_json"),\n        ("trailing_json", manifest + b"x", "manifest_json"),\n        ("top_list", b"[]", "manifest_shape"),\n        ("noncanonical_whitespace", b" " + manifest, "manifest_not_canonical"),\n        ("duplicate_schema", manifest[:-1] + b\',"schema":"duplicate"}\', "duplicate_manifest_key"),\n        ("nonfinite", manifest.replace(b\'"model_bytes":10664\', b\'"model_bytes":NaN\'),\n         "nonfinite_manifest_number"),\n    ]\n    for name, encoded, expected_error in metadata_cases:\n        case("invalid_metadata", name)\n        calls = []\n        refuse(lambda: assemble(encoded=encoded, calls=calls), expected_error, calls)\n    for name, budget in [("short", 10663), ("negative", -1), ("bool", True), ("float", 10664.0)]:\n        case("invalid_budget", name)\n        calls = []\n        refuse(lambda: assemble(budget=budget, calls=calls), "payload_budget", calls)\n    case("invalid_manifest_pin", "wrong_external_pin")\n    calls = []\n    refuse(lambda: assemble(pin="0" * 64, calls=calls), "manifest_identity", calls)\n    case("invalid_callback", "not_callable")\n    refuse(lambda: codec.assemble_model(manifest, manifest_pin, model_pin, None, 10664),\n           "fetch_callback")\n    case("callback_failure", "original_io_error_propagates")\n    original_error = OSError("finite original callback I/O fixture")\n\n    def broken_fetch(_digest, _length):\n        raise original_error\n\n    try:\n        codec.assemble_model(manifest, manifest_pin, model_pin, broken_fetch, 10664)\n    except OSError as error:\n        require(error is original_error, "callback failure identity replaced")\n    else:\n        raise AssertionError("callback failure returned")\n\n    producer_cases = [\n        ("short", model[:-1], model_pin, "model_size"),\n        ("trailing", model + b"x", model_pin, "model_size"),\n        ("mutable", bytearray(model), model_pin, "model_size"),\n        ("wrong_pin", model, "0" * 64, "model_identity"),\n        ("bad_pin_format", model, "z" * 64, "digest_format"),\n        ("wrong_magic", b"X" + model[1:], _sha(b"X" + model[1:]), "model_format"),\n    ]\n    for name, value, pin, expected_error in producer_cases:\n        case("invalid_producer_input", name)\n        refuse(lambda: codec.partition_model(value, pin), expected_error)\n\n    case("immutability", "original_model_manifest_store_unchanged")\n    require(_sha(model) == model_pin and _sha(manifest) == manifest_pin,\n            "source image or manifest changed")\n    require(sorted((key, len(value), _sha(value)) for key, value in store.items())\n            == original_store_identity, "original local store changed")\n    require(assemble() == model, "final original assembly differs")\n    return {\n        "schema": "hepta.hcsn-parameter-partition-experiment.v1",\n        "status": "PASS_EXACT_FIXED_PARTITION",\n        "original_model_sha256": model_pin,\n        "model_bytes": len(model), "manifest_bytes": len(manifest),\n        "manifest_sha256": manifest_pin, "logical_components": 25,\n        "unique_components": len(store), "component_bytes": [len(item) for item in expected],\n        "all_byte_positions_checked": len(coverage), "coverage_multiplicity_min": min(coverage),\n        "coverage_multiplicity_max": max(coverage), "exact_original_reassembly": True,\n        "field_oracle_independent_of_codec_spans": True,\n        "counts": counters, "cases_checked": len(cases), "cases": cases,\n        "identical_byte_swaps": equivalent_swaps,\n        "synthetic_changed_components_are_trained_versions": False,\n        "native_inference_executed": False, "network_availability_measured": False,\n        "owner_or_model_adoption": False, "throughput_improvement_claimed": False,\n    }\n'

import traceback
import types

SCHEMA = "hepta.hcsn-fixed-export-closure.v1"
COMBINED_SCHEMA = "hepta.hcsn-fixed-export-partition.v2"
OUTPUT_BUDGET = 65536
PROGRESS_BUDGET = 24576
EXPECTED_CASES = 241
started_ns = time.monotonic_ns()
phase = "initialization"
last_case = None
announced_cases = []
progress_stream = None
progress_bytes = 0
failure_active = False
layout_outcome = None
partition_outcome = None
private = None
original_data = None

def require(value, message):
    if not value:
        raise ValueError(message)


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def pinned_bytes(root, name):
    expected = EXPECTED[name]
    path = root / name
    metadata = path.lstat()
    require(stat.S_ISREG(metadata.st_mode) and metadata.st_size == expected["bytes"],
            "private input regular-file/length mismatch: " + name)
    with path.open("rb") as stream:
        require(os.fstat(stream.fileno()).st_size == expected["bytes"],
                "opened input length changed: " + name)
        data = stream.read(expected["bytes"] + 1)
    require(len(data) == expected["bytes"], "bounded read length mismatch: " + name)
    require(hashlib.sha256(data).hexdigest() == expected["sha256"],
            "independent input pin mismatch: " + name)
    return data


def sigmoid(value):
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    e = math.exp(value)
    return e / (1.0 + e)


def softplus(value):
    return value if value > 20.0 else math.log1p(math.exp(value))


def observe_float64(points, fields):
    """Same declared mathematics, ordinary Python float64; never asserted native-f32 equal."""
    mean, sd = fields["mean"], fields["sd"]
    table = fields["table"]
    embedding, bias, gains = fields["embedding"], fields["bias"], fields["gains"]
    readout, intercept = fields["readout"], fields["intercept"]
    voltage = [0.0] * 24
    filtered = [0.0] * 24
    sums = [0.0] * 24
    output = [0.0] * 24
    spikes = 0
    decay = math.exp(-0.2)
    for step in range(8):
        x = (points[2 * step] - mean[0]) / sd[0]
        y = (points[2 * step + 1] - mean[1]) / sd[1]
        for cell in range(24):
            p = embedding[2 * cell] * x + embedding[2 * cell + 1] * y + bias[cell]
            location = sigmoid(p) * 1024.0
            ix = min(int(location), 1023)
            t = location - ix
            left = table[2 * ix:2 * ix + 2]
            right = table[2 * ix + 2:2 * ix + 4]
            interpolated = [left[k] + t * (right[k] - left[k]) for k in range(2)]
            signal = softplus(gains[24 + cell]) * interpolated[1] - softplus(gains[cell]) * interpolated[0]
            drive = 0.15 + 1.7 * sigmoid(signal)
            free = drive + (voltage[cell] - drive) * decay
            filtered[cell] *= decay
            if free >= 0.5:
                remainder = 0.2 - math.log((drive - voltage[cell]) / (drive - 0.5))
                voltage[cell] = -drive * math.expm1(-remainder)
                filtered[cell] += math.exp(-remainder)
                spikes += 1
            else:
                voltage[cell] = free
            angle = min(max(2.0 * voltage[cell], 0.0), 1.0)
            shape = math.exp(4.0 - 1.0 / max(angle * (1.0 - angle), 1e-7))
            output[cell] = filtered[cell] + angle + 0.2 * shape
            sums[cell] += output[cell]
    features = [value / 8.0 for value in sums] + output
    logits = [intercept[k] + sum(readout[k * 48 + j] * features[j] for j in range(48))
              for k in range(10)]
    require(all(math.isfinite(value) for value in logits), "nonfinite float64 observation")
    return {"class": max(range(10), key=lambda k: logits[k]), "spikes": spikes, "logits": logits}

def layout_and_diagnostic():
    # Body copied verbatim from the pinned, never-executed v1 try block.
    # Only the enclosing function and explicit return are new.
    global phase
    require(__debug__, "enabled validation required")
    private = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    data = {name: pinned_bytes(private, name) for name in EXPECTED}
    model = data["hcsn-pen-phase-v1.bin"]
    rows_blob = data["hcsn-pen-phase-v1-rows.bin"]
    phase = "exact_declared_layout"
    require(model[:8] == b"HCSNPD01", "model format mismatch")
    values = struct.unpack("<2664f", model[8:])
    require(all(math.isfinite(value) for value in values), "nonfinite exported parameter")
    counts = [("mean", 2), ("sd", 2), ("table", 2050), ("embedding", 48),
              ("bias", 24), ("gains", 48), ("readout", 480), ("intercept", 10)]
    fields = {}
    spans = []
    offset = 0
    for name, count in counts:
        fields[name] = values[offset:offset + count]
        begin, end = 8 + offset * 4, 8 + (offset + count) * 4
        spans.append({"field": name, "value_count": count, "byte_start": begin, "byte_end_exclusive": end,
                      "bytes_sha256": hashlib.sha256(model[begin:end]).hexdigest()})
        offset += count
    require(offset == 2664 and spans[-1]["byte_end_exclusive"] == len(model),
            "model image not completely consumed")
    require(all(0.0 <= value <= 100.0 for value in fields["mean"])
            and all(0.0 < value <= 100.0 for value in fields["sd"]), "normalization contract")
    table = list(zip(fields["table"][::2], fields["table"][1::2]))
    require(table[0] == (0.0, 1.0) and table[-1] == (1.0, 0.0), "table endpoints")
    require(all(b[0] >= a[0] and b[1] <= a[1] for a, b in zip(table, table[1:])), "table monotonicity")
    phase = "original_rows_and_float64_observations"
    require(rows_blob[:8] == b"HCPRAW01" and struct.unpack("<I", rows_blob[8:12])[0] == 8,
            "row packet header/count")
    require(len(rows_blob) == 12 + 61 * 8, "row packet exact closure")
    expected_indices = [0, 1, 24, 512, 1313, 1790, 2048, 3497]
    observations = []
    for row_number, expected_index in enumerate(expected_indices):
        raw = rows_blob[12 + row_number * 61:12 + (row_number + 1) * 61]
        index = struct.unpack("<H", raw[:2])[0]
        points, reference_class = raw[2:18], raw[18]
        reference_spikes = struct.unpack("<H", raw[19:21])[0]
        reference_logits = struct.unpack("<10f", raw[21:])
        require(index == expected_index and all(value <= 100 for value in points)
                and reference_class < 10 and reference_spikes <= 192
                and all(math.isfinite(value) for value in reference_logits), "original row schema")
        observed = observe_float64(points, fields)
        maximum = max(reference_logits)
        observations.append({
            "source_index": index, "raw_points": list(points), "original_scalar_class": reference_class,
            "original_scalar_tied_winners": [k for k, value in enumerate(reference_logits) if value == maximum],
            "original_scalar_spikes": reference_spikes, "float64_observation": observed,
            "max_logit_absolute_difference": max(abs(a - b) for a, b in zip(observed["logits"], reference_logits)),
            "spike_difference": observed["spikes"] - reference_spikes,
        })
    phase = "unchanged_inputs"
    for name in EXPECTED:
        require(pinned_bytes(private, name) == data[name], "private input changed")
    outcome = {
        "schema": SCHEMA, "status": "PASS_FIXED_FORMAT_CLOSURE",
        "scope": "one retained 24-cell / ten-class HCSNPD01 numerical backend",
        "complete_image_bytes": len(model), "declared_float32_values": len(values),
        "all_declared_parameter_bytes_consumed": True, "no_unparsed_trailing_bytes": True,
        "spans": spans, "original_regression_rows": len(observations),
        "float64_diagnostic": observations,
        "float64_comparison_gate": "descriptive only; preserve every difference without changing native scalar tolerances",
        "elapsed_monotonic_ns": time.monotonic_ns() - started_ns,
        "training_reconstructed": False, "native_rust_executed": False,
        "network_probe_or_owner_open": False, "model_adoption_claimed": False,
    }
    return outcome, data, model, private


def compact_json(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def verify_module_source(name, body):
    expected = SOURCE_IDENTITIES[name]
    encoded = body.encode("utf-8")
    require(len(encoded) == expected["bytes"]
            and hashlib.sha256(encoded).hexdigest() == expected["sha256"],
            "embedded source identity: " + name)


def reviewed_module(name, body):
    verify_module_source(name, body)
    module = types.ModuleType(name)
    module.__file__ = "<reviewed-" + name + ">"
    exec(compile(body, module.__file__, "exec"), module.__dict__)
    return module


def record_event(value):
    global progress_bytes
    encoded = compact_json(value)
    require(progress_bytes + len(encoded) <= PROGRESS_BUDGET, "progress byte budget")
    written = progress_stream.write(encoded)
    require(written == len(encoded), "partial progress write")
    progress_stream.flush()
    progress_bytes += written


def progress(group, name):
    global last_case
    require(type(group) is str and type(name) is str, "case label type")
    require(group in EXPECTED_CASE_COUNTS and len(name) <= 80, "case label shape")
    require(len(announced_cases) < EXPECTED_CASES, "case announcement count")
    last_case = {"ordinal": len(announced_cases) + 1, "group": group, "name": name}
    announced_cases.append([group, name])
    # Flushed before the case body; an announcement is not a success record.
    record_event({"event": "case", **last_case})


def audit_inputs():
    report = {}
    if private is None:
        return {"status": "NOT_AVAILABLE", "reason": "private root was not established"}
    for name in EXPECTED:
        try:
            body = pinned_bytes(private, name)
            equal = None if original_data is None else body == original_data[name]
            report[name] = {"pins_and_length_match": True, "equals_initial_bytes": equal}
        except BaseException as error:
            report[name] = {"pins_and_length_match": False, "error_type": type(error).__name__,
                            "error_message": str(error), "traceback": traceback.format_exc()}
    return {"status": "CHECKED", "files": report}


def publish(outcome, status, input_audit):
    # Prepare complete final bodies and total budget before creating either file.
    outcome_body = compact_json(outcome)
    progress_stream.flush()
    progress_path = Path.cwd() / "hcsn_partition_progress.jsonl"
    with progress_path.open("rb") as stream:
        progress_body = stream.read(PROGRESS_BUDGET + 1)
    require(len(progress_body) <= PROGRESS_BUDGET, "actual progress byte budget")
    artifacts = {
        "hcsn_partition_outcome.json": {"bytes": len(outcome_body), "sha256": hashlib.sha256(outcome_body).hexdigest()},
        "hcsn_partition_progress.jsonl": {"bytes": len(progress_body), "sha256": hashlib.sha256(progress_body).hexdigest()},
    }
    envelope = {
        "schema": COMBINED_SCHEMA, "status": status, "inputs": EXPECTED,
        "source_identities": SOURCE_IDENTITIES, "reused_v1_blocks": REUSED_V1_BLOCKS,
        "input_audit": input_audit, "artifacts": artifacts,
        "artifact_total_max_bytes": OUTPUT_BUDGET, "expected_named_cases": EXPECTED_CASES,
        "native_rust_executed": False, "native_f32_equivalence_asserted": False,
        "new_training": False, "network_availability_measured": False,
        "current_owner_or_adoption": False, "complete_hepta_or_llm_claimed": False,
        "synthetic_re_pinned_fixtures_are_trained_versions": False,
        "original_v1_request_staged_or_executed": False,
    }
    envelope_body = compact_json(envelope)
    require(len(progress_body) + len(outcome_body) + len(envelope_body) <= OUTPUT_BUDGET,
            "total artifact byte budget")
    for name, body in [("hcsn_partition_outcome.json", outcome_body),
                       ("hcsn_partition_execution.json", envelope_body)]:
        with (Path.cwd() / name).open("xb") as stream:
            require(stream.write(body) == len(body), "partial artifact write")
    print("HCSN_PARTITION_RESULT=" + json.dumps(envelope, sort_keys=True), flush=True)


def failure_diagnostic(prefix, value):
    # Formatting, writing and flushing a diagnostic must not replace its cause.
    try:
        rendered = json.dumps(value, sort_keys=True) if isinstance(value, dict) else repr(value)
        print(prefix + rendered, file=sys.stderr, flush=True)
    except BaseException:
        pass


try:
    require(__debug__, "enabled validation required")
    progress_stream = (Path.cwd() / "hcsn_partition_progress.jsonl").open("xb")
    record_event({"event": "started", "schema": COMBINED_SCHEMA, "process_id": os.getpid(),
                  "source_identities": SOURCE_IDENTITIES, "expected_cases": EXPECTED_CASES,
                  "assertions_enabled": __debug__, "scientific_execution": "one finite invocation"})
    phase = "source_identity"
    verify_module_source("partition_codec_v1", CODEC_SOURCE)
    verify_module_source("finite_experiment_v1", EXPERIMENT_SOURCE)
    private = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    phase = "layout_and_original_eight_rows"
    layout_outcome, original_data, model, private = layout_and_diagnostic()
    record_event({"event": "layout_complete", "rows": 8, "comparison": "float64 descriptive only"})
    phase = "reviewed_module_loading"
    codec = reviewed_module("partition_codec_v1", CODEC_SOURCE)
    experiment = reviewed_module("finite_experiment_v1", EXPERIMENT_SOURCE)
    phase = "finite_partition_cases"
    partition_outcome = experiment.run(codec, model, EXPECTED["hcsn-pen-phase-v1.bin"]["sha256"], progress)
    phase = "declared_case_coverage"
    require(partition_outcome["cases_checked"] == EXPECTED_CASES, "named case total")
    require(partition_outcome["counts"] == EXPECTED_CASE_COUNTS, "named group counts")
    require(partition_outcome["cases"] == announced_cases, "case announcement trace")
    require(len(set(map(tuple, announced_cases))) == EXPECTED_CASES, "duplicate named case")
    phase = "final_input_and_source_identity"
    input_audit = audit_inputs()
    require(input_audit["status"] == "CHECKED"
            and all(row["pins_and_length_match"] and row["equals_initial_bytes"]
                    for row in input_audit["files"].values()), "final unchanged input bytes")
    verify_module_source("partition_codec_v1", CODEC_SOURCE)
    verify_module_source("finite_experiment_v1", EXPERIMENT_SOURCE)
    outcome = {
        "schema": COMBINED_SCHEMA, "status": "PASS_FIXED_FORMAT_AND_EXACT_PARTITION",
        "scope": "one retained fixed 24-cell / ten-class HCSNPD01 numerical backend",
        "layout_and_float64_diagnostic": layout_outcome, "partition": partition_outcome,
        "input_audit": input_audit, "source_identities": SOURCE_IDENTITIES,
        "float64_gate": "descriptive only; every difference retained, no native-f32 claim",
        "elapsed_monotonic_ns": time.monotonic_ns() - started_ns,
        "network_availability_measured": False, "owner_or_adoption": False,
    }
    record_event({"event": "completed", "cases": EXPECTED_CASES, "status": outcome["status"]})
    phase = "artifact_publication"
    publish(outcome, "SUCCEEDED", input_audit)
except BaseException as error:
    failure_active = True
    # Every reporting operation, including failure-record construction, is
    # secondary to the original exception re-raised after this protected block.
    try:
        original_traceback = traceback.format_exc()
        original_failure = {
            "schema": COMBINED_SCHEMA, "status": "FAILED", "phase": phase,
            "type": type(error).__name__, "message": str(error), "traceback": original_traceback,
            "last_announced_case": last_case,
            "case_announcement_is_not_case_success": True,
            "announced_case_count": len(announced_cases),
            "elapsed_monotonic_ns": time.monotonic_ns() - started_ns,
            "layout_and_float64_diagnostic": layout_outcome,
            "partition_returned_complete_result": partition_outcome is not None,
            "native_rust_executed": False, "owner_or_adoption": False,
        }
        failure_diagnostic("HCSN_PARTITION_ORIGINAL_FAILURE=", original_failure)
        input_audit = audit_inputs()
        original_failure["input_audit_after_failure"] = input_audit
        if progress_stream is not None:
            record_event({"event": "failed", "phase": phase, "last_announced_case": last_case,
                          "type": type(error).__name__})
            publish(original_failure, "FAILED", input_audit)
    except BaseException as publication_error:
        failure_diagnostic("HCSN_PARTITION_FAILURE_REPORT_ERROR=", publication_error)
    raise
finally:
    if progress_stream is not None:
        try:
            progress_stream.close()
        except BaseException as close_error:
            failure_diagnostic("HCSN_PARTITION_PROGRESS_CLOSE_ERROR=", close_error)
            if not failure_active:
                raise
