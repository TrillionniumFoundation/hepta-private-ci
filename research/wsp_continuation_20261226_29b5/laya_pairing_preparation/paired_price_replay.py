#!/usr/bin/env python3
"""Freeze identity-only PRICE pairs, then score bound saved receipts.

This module never imports a model, opens a database, trains, or calls a network.
The historical-source extractor and its completeness audit are prerequisites,
not supplied or silently inferred here. See PROTOCOL_ZH.md for the trust scope.
"""
import argparse
import base64
import collections
import hashlib
import json
import math
import pathlib
import re
import struct
import time
from fractions import Fraction

SHA = re.compile(r"[0-9a-f]{64}\Z")
PROBABILITY_SUM_TOLERANCE = Fraction(1, 1 << 20)
TASK = "PRICE7"
ROLES = ("parent", "candidate")
CHANNELS = ("raw", "frozen_output")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def strict_load(data):
    def bad_constant(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(data, object_pairs_hook=unique_object,
                      parse_constant=bad_constant)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def check_sha(value):
    require(isinstance(value, str) and SHA.fullmatch(value) is not None,
            "invalid SHA256 identity")
    return value


def integer(value):
    require(type(value) is int and value >= 0, "invalid nonnegative integer")
    return value


def exact_keys(value, names):
    require(isinstance(value, dict) and set(value) == set(names),
            "unexpected or missing fields; do not pass predictions to freeze")


def byte_binding(binding):
    exact_keys(binding, ("sha256", "bytes_base64"))
    require(isinstance(binding["bytes_base64"], str), "invalid input bytes")
    data = base64.b64decode(binding["bytes_base64"], validate=True)
    require(bool(data), "empty input is not a complete model input")
    require(hashlib.sha256(data).hexdigest() == check_sha(binding["sha256"]),
            "input bytes differ from commitment")
    return binding["sha256"]


def validate_protocol(protocol):
    exact_keys(protocol, ("schema", "task", "max_rows", "asof_ms", "fit_end_ms",
                          "fit_end_evidence_sha256", "extractor_sha256",
                          "coverage_audit_sha256", "target_definition_sha256",
                          "horizon_ms", "instruments", "model_bindings", "channels",
                          "selection", "statistical_claim"))
    require(protocol["schema"] == "hepta.wsp.price-pair-protocol.v1", "schema")
    require(protocol["task"] == TASK, "ACT requires a separate causal target contract")
    require(protocol["channels"] == list(CHANNELS), "both frozen channels required")
    require(protocol["selection"] == "FIRST_BY_ANCHOR_INSTRUMENT_ROW_KEY", "selection")
    require(protocol["statistical_claim"] == "DESCRIPTIVE_ONLY", "no IID assertion")
    require(1 <= integer(protocol["max_rows"]) <= 4096, "row budget")
    require(integer(protocol["fit_end_ms"]) < integer(protocol["asof_ms"]), "cutoff")
    for field in ("fit_end_evidence_sha256", "extractor_sha256", "coverage_audit_sha256",
                  "target_definition_sha256"):
        check_sha(protocol[field])
    require(integer(protocol["horizon_ms"]) > 0, "positive fixed horizon")
    require(isinstance(protocol["instruments"], list) and protocol["instruments"]
            and all(isinstance(x, str) and x for x in protocol["instruments"])
            and len(set(protocol["instruments"])) == len(protocol["instruments"]),
            "fixed instrument set")
    exact_keys(protocol["model_bindings"], ROLES)
    for role in ROLES:
        model = protocol["model_bindings"][role]
        exact_keys(model, ("candidate_id", "manifest_sha256", "adapter_sha256",
                           "base_sha256", "source_bundle_sha256", "input_profile",
                           "calibration_sha256", "all_task_parameter_bytes_bound"))
        for key, value in model.items():
            if key.endswith("sha256"):
                check_sha(value)
        require(model["all_task_parameter_bytes_bound"] is True,
                "missing model parameters cannot be replaced by assumed equivalence")
        require(isinstance(model["candidate_id"], str) and model["candidate_id"], "model id")
        require(isinstance(model["input_profile"], str) and model["input_profile"], "profile")


def exposure_index(exposures, protocol):
    exact_keys(exposures, ("schema", "coverage_audit_sha256", "coverage", "rows"))
    require(exposures["schema"] == "hepta.wsp.exposure-ledger.v1", "exposure schema")
    require(exposures["coverage_audit_sha256"] == protocol["coverage_audit_sha256"],
            "unbound coverage audit")
    scopes = ("all_ancestor_fit_presentations", "calibration_and_measurement_rows",
              "rolled_back_or_rejected_fit_rows", "previous_quality_or_selection_reads",
              "all_source_events_and_target_intervals")
    exact_keys(exposures["coverage"], scopes)
    require(all(exposures["coverage"][key] is True for key in scopes),
            "incomplete exposure ledger; identity freeze refused")
    index = {key: set() for key in ("row_keys", "raw", "views", "events")}
    index["intervals"] = collections.defaultdict(list)
    require(isinstance(exposures["rows"], list), "exposure rows")
    for row in exposures["rows"]:
        exact_keys(row, ("row_key", "instrument", "raw_observation_sha256",
                         "model_input_sha256s", "source_event_sha256s",
                         "support_start_ms", "support_end_ms", "provenance_sha256"))
        require(isinstance(row["row_key"], str) and row["row_key"], "exposure row key")
        require(isinstance(row["instrument"], str) and row["instrument"], "instrument")
        index["row_keys"].add(row["row_key"])
        index["raw"].add(check_sha(row["raw_observation_sha256"]))
        require(isinstance(row["model_input_sha256s"], list), "exposure view list")
        require(isinstance(row["source_event_sha256s"], list), "exposure event list")
        index["views"].update(check_sha(x) for x in row["model_input_sha256s"])
        index["events"].update(check_sha(x) for x in row["source_event_sha256s"])
        start, end = integer(row["support_start_ms"]), integer(row["support_end_ms"])
        require(start <= end, "exposure time order")
        check_sha(row["provenance_sha256"])
        index["intervals"][row["instrument"]].append((start, end))
    return index


def row_identity(row, protocol):
    fields = ("row_key", "task", "instrument", "anchor_ms", "input_start_ms",
              "input_end_ms", "input_known_at_ms", "target_end_ms",
              "label_available_ms", "label_commitment_sha256", "raw_observation",
              "model_inputs", "source_event_sha256s", "provenance_sha256")
    exact_keys(row, fields)
    require(row["task"] == TASK, "wrong task")
    require(isinstance(row["row_key"], str) and row["row_key"], "row key")
    require(isinstance(row["instrument"], str) and row["instrument"], "instrument")
    require(row["instrument"] in protocol["instruments"], "unfrozen instrument")
    for key in ("anchor_ms", "input_start_ms", "input_end_ms", "input_known_at_ms",
                "target_end_ms", "label_available_ms"):
        integer(row[key])
    require(row["input_start_ms"] <= row["input_end_ms"] <= row["anchor_ms"],
            "input contains future timestamps")
    require(row["input_end_ms"] <= row["input_known_at_ms"] <= row["anchor_ms"],
            "input was not known causally")
    require(row["anchor_ms"] < row["target_end_ms"] <= row["label_available_ms"],
            "label causal order")
    require(row["target_end_ms"] - row["anchor_ms"] == protocol["horizon_ms"],
            "unfrozen target horizon")
    raw_sha = byte_binding(row["raw_observation"])
    check_sha(row["label_commitment_sha256"])
    check_sha(row["provenance_sha256"])
    require(isinstance(row["source_event_sha256s"], list)
            and row["source_event_sha256s"], "source event coverage required")
    events = [check_sha(x) for x in row["source_event_sha256s"]]
    require(len(events) == len(set(events)), "duplicate source identities")
    exact_keys(row["model_inputs"], ROLES)
    views = {}
    for role in ROLES:
        view = row["model_inputs"][role]
        exact_keys(view, ("profile", "bytes"))
        require(view["profile"] == protocol["model_bindings"][role]["input_profile"],
                "input preprocessing profile differs")
        views[role] = byte_binding(view["bytes"])
    return {"row_key": row["row_key"], "record_sha256": digest(row),
            "instrument": row["instrument"], "anchor_ms": row["anchor_ms"],
            "support_start_ms": row["input_start_ms"], "support_end_ms": row["target_end_ms"],
            "label_available_ms": row["label_available_ms"],
            "label_commitment_sha256": row["label_commitment_sha256"],
            "raw_observation_sha256": raw_sha, "model_input_sha256s": views,
            "source_event_sha256s": events}


def temporal_components(rows):
    # Connected intervals/event sharing are dependence warnings, never IID certificates.
    parent = list(range(len(rows)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    def union(i, j):
        parent[find(i)] = find(j)
    for i, left in enumerate(rows):
        for j, right in enumerate(rows[:i]):
            shared = set(left["source_event_sha256s"]) & set(right["source_event_sha256s"])
            overlap = (left["instrument"] == right["instrument"] and
                       max(left["support_start_ms"], right["support_start_ms"]) <=
                       min(left["support_end_ms"], right["support_end_ms"]))
            if shared or overlap:
                union(i, j)
    groups = collections.defaultdict(list)
    for i, row in enumerate(rows):
        groups[find(i)].append(row["row_key"])
    return sorted((sorted(x) for x in groups.values()), key=lambda x: x[0])


def freeze(protocol, corpus, exposures):
    validate_protocol(protocol)
    exact_keys(corpus, ("schema", "extractor_sha256", "coverage_audit_sha256", "rows"))
    require(corpus["schema"] == "hepta.wsp.identity-only-price-corpus.v1", "corpus schema")
    require(corpus["extractor_sha256"] == protocol["extractor_sha256"], "extractor binding")
    require(corpus["coverage_audit_sha256"] == protocol["coverage_audit_sha256"], "coverage")
    require(isinstance(corpus["rows"], list), "corpus rows")
    index = exposure_index(exposures, protocol)
    identities = [row_identity(row, protocol) for row in corpus["rows"]]
    require(len({r["row_key"] for r in identities}) == len(identities), "duplicate corpus row key")
    eligible, rejected = [], []
    seen_raw, seen_views = set(), set()
    for row in sorted(identities, key=lambda r: (r["anchor_ms"], r["instrument"], r["row_key"])):
        reasons = []
        if row["anchor_ms"] <= protocol["fit_end_ms"]:
            reasons.append("not_after_fit_completion")
        if row["label_available_ms"] > protocol["asof_ms"]:
            reasons.append("label_not_mature_at_inventory_cutoff")
        if row["row_key"] in index["row_keys"]:
            reasons.append("exposed_row_identity")
        if row["raw_observation_sha256"] in index["raw"]:
            reasons.append("exposed_raw_input")
        if set(row["model_input_sha256s"].values()) & index["views"]:
            reasons.append("exposed_complete_model_input")
        if set(row["source_event_sha256s"]) & index["events"]:
            reasons.append("exposed_source_event")
        if any(max(row["support_start_ms"], a) <= min(row["support_end_ms"], b)
               for a, b in index["intervals"][row["instrument"]]):
            reasons.append("overlap_with_exposed_support")
        views = set(row["model_input_sha256s"].values())
        if row["raw_observation_sha256"] in seen_raw or views & seen_views:
            reasons.append("duplicate_complete_input_in_corpus")
        # Even rejected earlier copies remain excluded from later duplicate relabeling.
        seen_raw.add(row["raw_observation_sha256"])
        seen_views.update(views)
        if reasons:
            rejected.append({"row_key": row["row_key"], "reasons": reasons})
        else:
            eligible.append(row)
    selected = eligible[:protocol["max_rows"]]
    result = {"schema": "hepta.wsp.frozen-price-pairs.v1",
              "protocol_sha256": digest(protocol), "corpus_sha256": digest(corpus),
              "exposures_sha256": digest(exposures), "rows": selected,
              "eligible_count": len(eligible), "capped_count": len(eligible) - len(selected),
              "rejected": rejected, "dependence_components": temporal_components(selected),
              "population_inference_authorized": False, "model_calls": 0, "GPU_calls": 0}
    result["freeze_sha256"] = digest(result)
    return result


def words_to_probabilities(words):
    require(isinstance(words, list) and len(words) == 7, "seven PRICE probabilities required")
    values = []
    for word in words:
        require(isinstance(word, str) and re.fullmatch(r"[0-9a-f]{16}", word), "F64 word")
        value = struct.unpack("<d", bytes.fromhex(word))[0]
        require(math.isfinite(value) and 0.0 <= value <= 1.0, "invalid probability")
        values.append(Fraction.from_float(value))
    require(abs(sum(values) - 1) <= PROBABILITY_SUM_TOLERANCE, "invalid probability mass")
    return values


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "float": float(value)}


def score(protocol, frozen, labels, receipts):
    validate_protocol(protocol)
    copy = dict(frozen)
    freeze_sha = copy.pop("freeze_sha256")
    require(digest(copy) == freeze_sha and digest(protocol) == frozen["protocol_sha256"],
            "freeze changed")
    require(frozen["schema"] == "hepta.wsp.frozen-price-pairs.v1", "freeze schema")
    require(bool(frozen["rows"]), "no eligible pairs; no model quality conclusion")
    exact_keys(labels, ("schema", "freeze_sha256", "rows"))
    exact_keys(receipts, ("schema", "freeze_sha256", "rows"))
    require(labels["schema"] == "hepta.wsp.frozen-price-labels.v1", "label schema")
    require(receipts["schema"] == "hepta.wsp.saved-paired-price-receipts.v1", "receipt schema")
    require(labels["freeze_sha256"] == receipts["freeze_sha256"] == freeze_sha, "wrong freeze")
    label_map, receipt_map = {}, {}
    for label in labels["rows"]:
        exact_keys(label, ("row_key", "class_index", "target_definition_sha256",
                           "label_source_sha256", "label_available_ms"))
        require(label["row_key"] not in label_map, "duplicate label")
        require(type(label["class_index"]) is int and 0 <= label["class_index"] < 7, "label class")
        check_sha(label["target_definition_sha256"])
        check_sha(label["label_source_sha256"])
        integer(label["label_available_ms"])
        label_map[label["row_key"]] = label
    for receipt in receipts["rows"]:
        exact_keys(receipt, ("row_key", "role", "model_binding_sha256", "model_input_sha256",
                             "source_receipt_sha256", "channels", "status"))
        key = (receipt["row_key"], receipt["role"])
        require(key not in receipt_map, "duplicate prediction receipt")
        receipt_map[key] = receipt
    keys = {row["row_key"] for row in frozen["rows"]}
    require(set(label_map) == keys, "missing or extra frozen label")
    require(set(receipt_map) == {(key, role) for key in keys for role in ROLES},
            "incomplete or surplus paired receipts; no complete-case selection")
    deltas = {channel: [] for channel in CHANNELS}
    records = []
    max_mass_residual = Fraction(0)
    target_definitions = set()
    for row in frozen["rows"]:
        label = label_map[row["row_key"]]
        require(digest(label) == row["label_commitment_sha256"], "label changed after freeze")
        require(label["label_available_ms"] == row["label_available_ms"], "label timestamp changed")
        target_definitions.add(label["target_definition_sha256"])
        require(label["target_definition_sha256"] == protocol["target_definition_sha256"],
                "unfrozen target definition")
        losses, channels = {}, {}
        for role in ROLES:
            receipt = receipt_map[(row["row_key"], role)]
            require(receipt["status"] == "complete", "failed forward retained; cohort scoring refused")
            require(receipt["model_binding_sha256"] == digest(protocol["model_bindings"][role]),
                    "prediction belongs to another model or calibration")
            require(receipt["model_input_sha256"] == row["model_input_sha256s"][role], "wrong input")
            check_sha(receipt["source_receipt_sha256"])
            exact_keys(receipt["channels"], CHANNELS)
            losses[role] = {}
            for channel in CHANNELS:
                probs = words_to_probabilities(receipt["channels"][channel])
                max_mass_residual = max(max_mass_residual, abs(sum(probs) - 1))
                losses[role][channel] = sum((p - int(i == label["class_index"])) ** 2
                                             for i, p in enumerate(probs))
        for channel in CHANNELS:
            gain = losses["parent"][channel] - losses["candidate"][channel]
            deltas[channel].append(gain)
            channels[channel] = {"parent_brier": rational(losses["parent"][channel]),
                                 "candidate_brier": rational(losses["candidate"][channel]),
                                 "candidate_brier_gain": rational(gain)}
        records.append({"row_key": row["row_key"], "channels": channels})
    require(len(target_definitions) == 1, "mixed target definitions")
    summaries = {channel: {"mean_candidate_brier_gain": rational(sum(values) / len(values)),
                           "better": sum(x > 0 for x in values), "equal": sum(x == 0 for x in values),
                           "worse": sum(x < 0 for x in values)} for channel, values in deltas.items()}
    p, c = (protocol["model_bindings"][role] for role in ROLES)
    return {"schema": "hepta.wsp.saved-paired-price-replay.v1", "freeze_sha256": freeze_sha,
            "pairs": len(keys), "summaries": summaries, "per_pair": records,
            "maximum_probability_mass_residual": rational(max_mass_residual),
            "probabilities_renormalized": False, "calibration_refitted": False,
            "same_input_profile": p["input_profile"] == c["input_profile"],
            "same_calibration": p["calibration_sha256"] == c["calibration_sha256"],
            "effect_scope": "complete frozen pipelines; weight-only attribution requires additional matched arms",
            "dependence_components": frozen["dependence_components"],
            "independence_proved": False, "population_inference_authorized": False,
            "confidence_interval": None, "promotion_authorized": False,
            "new_model_calls": 0, "new_GPU_calls": 0, "new_training_steps": 0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("freeze", "score"))
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--corpus")
    parser.add_argument("--exposures")
    parser.add_argument("--frozen")
    parser.add_argument("--labels")
    parser.add_argument("--receipts")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    start_cpu, start_wall = time.process_time(), time.monotonic()
    def read(path):
        require(path is not None, "missing input path")
        return strict_load(pathlib.Path(path).read_bytes())
    protocol = read(args.protocol)
    if args.mode == "freeze":
        require(args.frozen is args.labels is args.receipts is None, "freeze cannot open quality inputs")
        result = freeze(protocol, read(args.corpus), read(args.exposures))
    else:
        require(args.corpus is args.exposures is None, "scoring cannot reselect a cohort")
        packet = read(args.frozen)
        exact_keys(packet, ("result", "CPU_seconds", "wall_seconds", "source_sha256"))
        require(packet["source_sha256"] == hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
                "frozen cohort came from a different evaluator source")
        result = score(protocol, packet["result"], read(args.labels), read(args.receipts))
    # Timing is outside the semantic freeze object so it never changes cohort identity.
    payload = {"result": result, "CPU_seconds": time.process_time() - start_cpu,
               "wall_seconds": time.monotonic() - start_wall,
               "source_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()}
    with pathlib.Path(args.out).open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
