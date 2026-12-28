"""Finite, prospective functional experiment for the exact HCSN byte partition.

Import defines functions only. The cloud entrypoint supplies the pinned real
model and invokes run once; this module does not open files, owners or sockets.
"""

import hashlib
import json


def _sha(value):
    return hashlib.sha256(value).hexdigest()


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def run(codec, model, model_pin, progress):
    counters = {}
    cases = []

    def case(group, name):
        progress(group, name)
        counters[group] = counters.get(group, 0) + 1
        cases.append([group, name])

    def require(condition, message):
        if not condition:
            raise AssertionError(message)

    def refuse(operation, expected, no_fetch=None):
        try:
            operation()
        except codec.PartitionError as error:
            require(str(error) == expected,
                    "unexpected refusal: " + repr((str(error), expected)))
        else:
            raise AssertionError("operation unexpectedly returned")
        if no_fetch is not None:
            require(not no_fetch, "invalid metadata invoked fetch")

    case("coverage", "independent_field_word_oracle")
    require(type(model) is bytes and len(model) == 10664 and _sha(model) == model_pin,
            "original model pin/length")
    words = [model[i:i + 4] for i in range(8, len(model), 4)]
    fields = {}
    field_counts = [("normalization", 4), ("table", 2050), ("embedding", 48),
                    ("bias", 24), ("gain0", 24), ("gain1", 24),
                    ("readout", 480), ("intercept", 10)]
    offset = 0
    oracle_owner = [-1] * 8
    for name, count in field_counts:
        fields[name] = words[offset:offset + count]
        for position in range(count):
            if name in {"normalization", "table", "intercept"}:
                owner = -1
            elif name == "embedding":
                owner = position // 2
            else:
                owner = position % 24
            oracle_owner.extend([owner] * 4)
        offset += count
    require(offset == len(words) == 2664, "oracle did not consume all words")
    expected = [model[:8] + b"".join(fields["normalization"] + fields["table"]
                                      + fields["intercept"])]
    for cell in range(24):
        selected = fields["embedding"][2 * cell:2 * cell + 2]
        selected += [fields[name][cell] for name in ("bias", "gain0", "gain1")]
        selected += [fields["readout"][output * 48 + cell] for output in range(10)]
        selected += [fields["readout"][output * 48 + 24 + cell] for output in range(10)]
        expected.append(b"".join(selected))
    require([len(item) for item in expected] == [8264] + [100] * 24,
            "independent component sizes")
    coverage = [0] * len(model)
    observed_owner = [None] * len(model)
    for owner, spans in [(-1, codec.SHARED_SPANS)] + list(enumerate(codec.CELL_SPANS)):
        for begin, end in spans:
            require(type(begin) is int and type(end) is int
                    and 0 <= begin < end <= len(model), "span bounds")
            for position in range(begin, end):
                coverage[position] += 1
                observed_owner[position] = owner
    require(coverage == [1] * len(model), "bytes missing or duplicated")
    require(observed_owner == oracle_owner, "field ownership differs from oracle")

    manifest, store = codec.partition_model(model, model_pin)
    manifest_pin = _sha(manifest)
    document = json.loads(manifest)
    refs = [document["shared"], *document["cells"]]
    require(len(refs) == 25, "logical component count")
    for index, (reference, wanted) in enumerate(zip(refs, expected, strict=True)):
        case("component_oracle", str(index))
        require(reference["sha256"] == _sha(wanted)
                and store[reference["sha256"]] == wanted, "component differs from field oracle")
    original_store_identity = sorted((key, len(value), _sha(value)) for key, value in store.items())

    def assemble(local_store=store, encoded=manifest, pin=None, budget=10664, calls=None):
        def fetch(digest, length):
            if calls is not None:
                calls.append([digest, length])
            return local_store[digest]
        return codec.assemble_model(encoded, _sha(encoded) if pin is None else pin,
                                    model_pin, fetch, budget)

    case("positive_assembly", "exact_original_and_unique_fetches")
    calls = []
    require(assemble(calls=calls) == model, "full original image differs")
    require(len(calls) == len(store) and len({key for key, _ in calls}) == len(calls),
            "component requested more than once")
    require(sum(length for _, length in calls) <= 10664, "logical fetch payload exceeded")
    case("positive_assembly", "reverse_local_store_insertion")
    require(assemble(dict(reversed(list(store.items())))) == model, "store order changed bytes")

    for index, reference in enumerate(refs):
        digest = reference["sha256"]
        original = store[digest]
        case("missing_component", str(index))
        changed = dict(store)
        del changed[digest]
        refuse(lambda: assemble(changed), "missing_component")
        case("changed_component", str(index))
        changed = dict(store)
        changed[digest] = bytes([original[0] ^ 1]) + original[1:]
        refuse(lambda: assemble(changed), "component_identity")
        for name, replacement in [("short", original[:-1]), ("trailing", original + b"x"),
                                   ("mutable", bytearray(original))]:
            case("invalid_component_return", name + ":" + str(index))
            changed = dict(store)
            changed[digest] = replacement
            refuse(lambda: assemble(changed), "component_size")

        case("synthetic_mixed_component", str(index))
        # Explicit negative fixture: update component/manifest pins solely to
        # reach the unchanged independent full-model check. No trained version.
        modified = bytes([original[0] ^ 1]) + original[1:]
        new_digest = _sha(modified)
        altered = json.loads(manifest)
        target = altered["shared"] if index == 0 else altered["cells"][index - 1]
        target["sha256"] = new_digest
        changed = dict(store)
        changed[new_digest] = modified
        encoded = _json(altered)
        refuse(lambda: assemble(changed, encoded), "assembled_model_identity")

    equivalent_swaps = 0
    for cell in range(24):
        case("adjacent_cell_swap", str(cell))
        first = refs[1 + cell]["sha256"]
        second = refs[1 + ((cell + 1) % 24)]["sha256"]
        changed = dict(store)
        changed[first], changed[second] = store[second], store[first]
        if store[first] == store[second]:
            require(assemble(changed) == model, "identical components lost equivalence")
            equivalent_swaps += 1
        else:
            refuse(lambda: assemble(changed), "component_identity")

    metadata_cases = []

    def altered(name, edit, expected):
        value = json.loads(manifest)
        edit(value)
        metadata_cases.append((name, _json(value), expected))

    altered("extra_top_key", lambda value: value.update(extra=0), "manifest_shape")
    altered("missing_top_key", lambda value: value.pop("schema"), "manifest_shape")
    altered("wrong_schema", lambda value: value.update(schema="unknown"), "manifest_schema")
    altered("float_model_size", lambda value: value.update(model_bytes=10664.0), "manifest_integer")
    altered("bool_model_size", lambda value: value.update(model_bytes=True), "manifest_integer")
    altered("wrong_model_pin", lambda value: value.update(model_sha256="0" * 64), "model_identity")
    altered("shared_size", lambda value: value["shared"].update(bytes=8263), "manifest_integer")
    altered("shared_extra_key", lambda value: value["shared"].update(extra=0), "manifest_shape")
    altered("shared_digest_format", lambda value: value["shared"].update(sha256="Z" * 64), "digest_format")
    altered("missing_cell", lambda value: value["cells"].pop(), "manifest_cell_count")
    altered("reversed_cells", lambda value: value["cells"].reverse(), "manifest_integer")
    altered("bool_cell_index", lambda value: value["cells"][0].update(index=False), "manifest_integer")
    altered("duplicate_cell_index", lambda value: value["cells"][1].update(index=0), "manifest_integer")
    altered("cell_size", lambda value: value["cells"][0].update(bytes=101), "manifest_integer")
    altered("cell_digest_format", lambda value: value["cells"][0].update(sha256="z" * 64), "digest_format")
    altered("cell_extra_key", lambda value: value["cells"][0].update(extra=0), "manifest_shape")
    metadata_cases += [
        ("empty", b"", "manifest_size"),
        ("oversized", b"x" * 8193, "manifest_size"),
        ("invalid_utf8", b"\xff", "manifest_json"),
        ("malformed", b"{", "manifest_json"),
        ("trailing_json", manifest + b"x", "manifest_json"),
        ("top_list", b"[]", "manifest_shape"),
        ("noncanonical_whitespace", b" " + manifest, "manifest_not_canonical"),
        ("duplicate_schema", manifest[:-1] + b',"schema":"duplicate"}', "duplicate_manifest_key"),
        ("nonfinite", manifest.replace(b'"model_bytes":10664', b'"model_bytes":NaN'),
         "nonfinite_manifest_number"),
    ]
    for name, encoded, expected_error in metadata_cases:
        case("invalid_metadata", name)
        calls = []
        refuse(lambda: assemble(encoded=encoded, calls=calls), expected_error, calls)
    for name, budget in [("short", 10663), ("negative", -1), ("bool", True), ("float", 10664.0)]:
        case("invalid_budget", name)
        calls = []
        refuse(lambda: assemble(budget=budget, calls=calls), "payload_budget", calls)
    case("invalid_manifest_pin", "wrong_external_pin")
    calls = []
    refuse(lambda: assemble(pin="0" * 64, calls=calls), "manifest_identity", calls)
    case("invalid_callback", "not_callable")
    refuse(lambda: codec.assemble_model(manifest, manifest_pin, model_pin, None, 10664),
           "fetch_callback")
    case("callback_failure", "original_io_error_propagates")
    original_error = OSError("finite original callback I/O fixture")

    def broken_fetch(_digest, _length):
        raise original_error

    try:
        codec.assemble_model(manifest, manifest_pin, model_pin, broken_fetch, 10664)
    except OSError as error:
        require(error is original_error, "callback failure identity replaced")
    else:
        raise AssertionError("callback failure returned")

    producer_cases = [
        ("short", model[:-1], model_pin, "model_size"),
        ("trailing", model + b"x", model_pin, "model_size"),
        ("mutable", bytearray(model), model_pin, "model_size"),
        ("wrong_pin", model, "0" * 64, "model_identity"),
        ("bad_pin_format", model, "z" * 64, "digest_format"),
        ("wrong_magic", b"X" + model[1:], _sha(b"X" + model[1:]), "model_format"),
    ]
    for name, value, pin, expected_error in producer_cases:
        case("invalid_producer_input", name)
        refuse(lambda: codec.partition_model(value, pin), expected_error)

    case("immutability", "original_model_manifest_store_unchanged")
    require(_sha(model) == model_pin and _sha(manifest) == manifest_pin,
            "source image or manifest changed")
    require(sorted((key, len(value), _sha(value)) for key, value in store.items())
            == original_store_identity, "original local store changed")
    require(assemble() == model, "final original assembly differs")
    return {
        "schema": "hepta.hcsn-parameter-partition-experiment.v1",
        "status": "PASS_EXACT_FIXED_PARTITION",
        "original_model_sha256": model_pin,
        "model_bytes": len(model), "manifest_bytes": len(manifest),
        "manifest_sha256": manifest_pin, "logical_components": 25,
        "unique_components": len(store), "component_bytes": [len(item) for item in expected],
        "all_byte_positions_checked": len(coverage), "coverage_multiplicity_min": min(coverage),
        "coverage_multiplicity_max": max(coverage), "exact_original_reassembly": True,
        "field_oracle_independent_of_codec_spans": True,
        "counts": counters, "cases_checked": len(cases), "cases": cases,
        "identical_byte_swaps": equivalent_swaps,
        "synthetic_changed_components_are_trained_versions": False,
        "native_inference_executed": False, "network_availability_measured": False,
        "owner_or_model_adoption": False, "throughput_improvement_claimed": False,
    }
