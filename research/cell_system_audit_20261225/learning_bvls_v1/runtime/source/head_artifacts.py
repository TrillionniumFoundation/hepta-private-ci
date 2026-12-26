"""Immutable full-head producer; no learning, PRNG draw, or decoder substitute."""
import pathlib
from bindings import Q, SEEDS, PROTOCOL, require, integer, pinned, decode, put, put_json, json_bytes, numeric_sha, sha, unit

ENCODINGS = ("encoder", "tokenizer", "normalizer", "quantization", "preprocessing", "adapter")
HEAD_KEYS = {"schema", "cell_id", "modality", "attention", "bias_q24",
             "query_q24", "key_q24", "value_q24", "local_q24"} | {name + "_digest" for name in ENCODINGS}

def checked_profile(profile_pin):
    p = decode(pinned(profile_pin, 65536))
    require(p["schema"] == "hepta.research.har.shared-profile.v1" and p["source_kind"] == "har_science"
            and p["protocol_sha256"] == PROTOCOL and p["seeds"] == list(SEEDS)
            and p["normalizer_fit_split"] == "T1" and p["shared_across_all_arms_and_seeds"] is True,
            "one globally frozen scientific profile")
    require(set(p["encodings"]) == set(ENCODINGS), "exact six actual source artifacts")
    for pin in p["encodings"].values():
        pinned(pin, 1048576)
    pinned(p["parameter_producer_source"], 8 * 1048576)
    pinned(p["normalizer_fit_receipt"], 1048576)
    return p

def validate_document(document, profile):
    require(type(document) is dict and set(document) == HEAD_KEYS, "original head schema only; no seed/scope/generation")
    require(document["schema"] == "hepta.sequence-reader.head.v1"
            and document["cell_id"] == profile["logical_cell_id"]
            and document["modality"] == "multimodal" and document["attention"] == "causal",
            "fixed actual head metadata")
    for name in ENCODINGS:
        require(document[name + "_digest"] == profile["encodings"][name]["sha256"], "globally shared encoding")
    for name in ("query_q24", "key_q24", "value_q24", "local_q24"):
        values = document[name]
        require(type(values) is list and len(values) == 12, "twelve coefficients")
        for value in values:
            integer(value, -Q, Q, "head coefficient")
        if name in ("query_q24", "key_q24"):
            require(all(abs(v) == Q // 2 for v in values), "original fixed Q/K magnitudes")
    integer(document["bias_q24"], Q // 4, 3 * Q // 4, "original bias domain")
    return document

def initial_from_frozen_schedule(path, profile_pin, schedule_pin, seed):
    """Consume the already fixed schedule artifact; never generate replacement seeds."""
    require(type(seed) is int and seed in SEEDS, "fixed seed")
    profile = checked_profile(profile_pin)
    schedule = decode(pinned(schedule_pin, 65536))
    require(schedule["schema"] == "hepta.learn.har.schedule.v1" and schedule["seed"] == seed
            and schedule["numpy_version"] == "2.3.5" and schedule["bit_generator"] == "PCG64"
            and schedule["initialization_is_label_independent"] is True
            and schedule["task_data_reads"] == schedule["model_forwards"] == 0,
            "actual frozen data-independent schedule")
    initial = schedule["initial"]
    require(set(initial) == {"query_q24", "key_q24", "theta_q24"}, "original schedule head fields")
    theta = initial["theta_q24"]
    require(type(theta) is list and len(theta) == 25, "original twenty-five plastic parameters")
    require(all(type(v) is int and abs(v) == Q // 64 for v in theta[:24])
            and theta[24] == Q // 2, "original initial plastic domain")
    document = {"schema": "hepta.sequence-reader.head.v1", "cell_id": profile["logical_cell_id"],
                "modality": "multimodal", "attention": "causal",
                **{name + "_digest": profile["encodings"][name]["sha256"] for name in ENCODINGS},
                "query_q24": initial["query_q24"], "key_q24": initial["key_q24"],
                "value_q24": theta[:12], "local_q24": theta[12:24], "bias_q24": theta[24]}
    validate_document(document, profile)
    return put(path, json_bytes(document), 65536)

def project_actual_head(original_head_bytes, actual_identity, profile_pin):
    profile = checked_profile(profile_pin)
    document = validate_document(decode(original_head_bytes), profile)
    numeric = sum((document[k] for k in ("query_q24", "key_q24", "value_q24", "local_q24")), []) + [document["bias_q24"]]
    require(actual_identity["json_sha256"] == sha(original_head_bytes)
            and actual_identity["json_bytes"] == len(original_head_bytes)
            and actual_identity["numeric_49_i64_le_sha256"] == numeric_sha(numeric)
            and actual_identity["qk24_sha256"] == numeric_sha(numeric[:24])
            and actual_identity["logical_cell_id"] == profile["logical_cell_id"]
            and actual_identity["source_encoding_digests"] == [profile["encodings"][n]["sha256"] for n in ENCODINGS],
            "actual original decoder output and separately checked projections")
    # The semantic digest is consumed from A2's real decoder, never calculated here.
    return {"json_sha256": actual_identity["json_sha256"],
            "semantic_sha256": actual_identity["sequence_head_digest"],
            "numeric49_sha256": actual_identity["numeric_49_i64_le_sha256"],
            "qk24_sha256": actual_identity["qk24_sha256"],
            "fixed_profile_sha256": profile_pin["sha256"]}

def copy_original_readback(path, original_readback_pin, selected_bytes_pin, expected_full_head_sha):
    original = decode(pinned(original_readback_pin, 65536))
    raw = pinned(selected_bytes_pin, 65536)
    require(original["reader_calls"] == original["native_calls"] == 0
            and original["before"] == original["after"]
            and original["head_json_sha256"] == sha(raw) == expected_full_head_sha
            and original["bytes"] == len(raw), "actual original owner reload, exact retained full head")
    return put(path, raw, 65536)  # Never reserialize gen2 parent bytes.
