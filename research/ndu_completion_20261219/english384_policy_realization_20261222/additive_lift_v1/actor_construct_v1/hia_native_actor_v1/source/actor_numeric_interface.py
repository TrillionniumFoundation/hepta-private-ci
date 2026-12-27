"""Data-only registration and original-reader comparison for the HIA actor.
No module-level model, fit, subprocess, compiler, or target execution.
The approved outer must supply the real isolated HIA native-call adapter.
"""
from __future__ import annotations
import hashlib
import json
import struct

Q = 1 << 24
ACTIONS = ("emit", "left", "right", "abstain")
SIDES = ("left", "right")
IDENTITIES = ("encoder_digest", "tokenizer_digest", "normalizer_digest",
              "quantization_digest", "preprocessing_digest", "adapter_digest")
ENTRY = "ndu_actor_q24_row_v1"
INPUT_BYTES, PARAMETER_BYTES, OUTPUT_BYTES = 6432, 25632, 40


def need(ok, message):
    if not ok:
        raise ValueError(message)


def whole_pin(raw):
    need(type(raw) is bytes, "whole byte input")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def check_pin(raw, expected):
    actual = whole_pin(raw)
    need(type(expected) is dict and actual["bytes"] == expected["bytes"]
         and actual["sha256"] == expected["sha256"], "whole original pin")
    return actual


def signed_words(values, length, maximum):
    need(type(values) is list and len(values) == length
         and all(type(v) is int and abs(v) <= maximum for v in values),
         "exact signed integer vector domain")
    return values


def register_parameters(model_raw, model_pin, head_raws, head_pins, identity):
    """All pins/identity come from the accepted original manifest.
    This does not authorize a Cell or infer master provenance from integer norms.
    """
    check_pin(model_raw, model_pin)
    model = json.loads(model_raw)
    need(type(model["utility_scale"]) is int and model["utility_scale"] == 64
         and model["normalized_value_clip_q24"] == [-Q // 16, Q // 16],
         "original utility scale and clip")
    need(type(identity) is dict and set(identity) == set(IDENTITIES),
         "six original typed identities")
    for value in identity.values():
        need(type(value) is str and len(value) == 64
             and set(value) <= set("0123456789abcdef") and value != "0" * 64,
             "nonzero whole identity digest")
    need(type(head_raws) is list and len(head_raws) == 4
         and type(head_pins) is list and len(head_pins) == 4,
         "four ordered typed head pairs")
    need(type(model["heads_q24"]) is list and len(model["heads_q24"]) == 4
         and type(model["control"]) is list and len(model["control"]) == 4,
         "four original parameter columns")
    flat, heads = [], []
    required_fields = set(IDENTITIES) | {
        "schema", "cell_id", "modality", "attention", "query_q24", "key_q24",
        "value_q24", "local_q24", "bias_q24"}
    for action in range(4):
        need(type(head_raws[action]) is list and len(head_raws[action]) == 2
             and type(head_pins[action]) is list and len(head_pins[action]) == 2
             and type(model["heads_q24"][action]) is list
             and len(model["heads_q24"][action]) == 2, "two original sides")
        for side in range(2):
            raw = head_raws[action][side]
            pin = check_pin(raw, head_pins[action][side])
            need(len(raw) <= 65536, "original HEAD byte cap")
            head = json.loads(raw)
            need(type(head) is dict and set(head) == required_fields
                 and head["schema"] == "hepta.sequence-reader.head.v1"
                 and head["cell_id"] == "english-" + ACTIONS[action] + "-" + SIDES[side]
                 and head["modality"] == "text" and head["attention"] == "causal",
                 "original typed single-row specialization")
            need(all(head[name] == identity[name] for name in IDENTITIES),
                 "original identity join")
            weights = signed_words(head["value_q24"], 384, Q)
            signed_words(model["heads_q24"][action][side], 384, Q)
            signed_words(head["local_q24"], 384, Q)
            signed_words(head["query_q24"], 384, Q)
            signed_words(head["key_q24"], 384, Q)
            need(head["query_q24"] == head["key_q24"] == [0] * 384
                 and head["local_q24"] == weights
                 and type(head["bias_q24"]) is int and head["bias_q24"] == 0
                 and weights == model["heads_q24"][action][side]
                 and sum(map(abs, weights)) <= 3 * Q,
                 "all special HEAD equality and bounded integer gates")
            flat.extend(weights)
            heads.append({"action": action, "side": side, "pin": pin})
        control = model["control"][action]
        need(type(control) is dict
             and set(control) == {"weights_q24", "bias_q24"},
             "original control fields")
        weights = signed_words(control["weights_q24"], 32, Q)
        bias = control["bias_q24"]
        need(sum(map(abs, weights)) <= Q // 2
             and type(bias) is int and abs(bias) <= Q // 8,
             "control L1 and bias bound")
        flat.extend(weights)
        flat.append(bias)
    packed = struct.pack("<3204q", *flat)
    need(len(packed) == PARAMETER_BYTES, "exact four-by-801 layout")
    return {"model": model, "parameter_bytes": packed,
            "registration": {"schema": "hepta.hia.actor-numeric-registration.v1",
                "model": whole_pin(model_raw), "heads": heads,
                "parameters": whole_pin(packed), "identity": dict(identity),
                "single_row_attention_specialization": True,
                "ranking_logits_not_calibrated_NDU": True,
                "master_constraints_require_original_export_evidence": True,
                "cell_execution_authorized_here": False}}


def pack_row(x, legal):
    signed_words(x, 800, Q)
    need(type(legal) is list and len(legal) == 4
         and all(type(v) is bool for v in legal) and legal[3],
         "four physical legal bits with legal slot 3")
    packed = struct.pack("<800q4Q", *x, *map(int, legal))
    need(len(packed) == INPUT_BYTES, "exact input extent")
    return packed


def selector(scores, legal):
    """The original rule does not require slot3 to belong to a top tie."""
    maximum = max(scores[a] for a in range(4) if legal[a])
    top = [a for a in range(4) if legal[a] and scores[a] == maximum]
    return top[0] if len(top) == 1 else 3


def decode_output(raw):
    need(type(raw) is bytes and len(raw) == OUTPUT_BYTES, "complete native output")
    values = struct.unpack("<4qQ", raw)
    scores, selected = list(values[:4]), values[4]
    need(all(abs(v) <= 1 << 34 and v % 16384 == 0 for v in scores)
         and selected <= 3, "native output representation")
    return scores, selected


def register_public240(public_raw, public_pin, canonical):
    """Only the Root-bound public capsule; no reconstructed owner/P state.
    canonical is the unchanged english_pair_math.canonical from the admitted
    original source. Targets/expected values are validation data, never input.
    """
    actual_pin = check_pin(public_raw, public_pin)
    value = json.loads(public_raw)
    need(type(value) is dict
         and value["schema"] == "hepta.actor-native.public240.v1"
         and value["only_public_inputs"] is True
         and type(value["rows"]) is list and len(value["rows"]) == 240,
         "Root's exact public-only capsule")
    rows, packed, seen = [], [], set()
    fields = {"index", "x_q24", "legal", "target", "expected_scores_q32",
              "expected_projection_q24", "public_key_sha256"}
    for index, original in enumerate(value["rows"]):
        need(type(original) is dict and set(original) == fields
             and type(original["index"]) is int and original["index"] == index,
             "fixed original public row fields/order")
        x, legal = original["x_q24"], original["legal"]
        data = pack_row(x, legal)
        target = original["target"]
        need(type(target) is int and 0 <= target < 4 and legal[target],
             "Root-joined original legal selected slot")
        key = canonical([x, legal])
        need(type(key) is bytes and key not in seen
             and whole_pin(key)["sha256"] == original["public_key_sha256"],
             "whole canonical public vector plus mask identity")
        seen.add(key)
        scores = signed_words(original["expected_scores_q32"], 4, 1 << 34)
        need(all(v % 16384 == 0 for v in scores) and selector(scores, legal) == target,
             "retained original scores and selected slot")
        projections = original["expected_projection_q24"]
        need(type(projections) is list and len(projections) == 4,
             "four retained projection pairs")
        for pair in projections:
            signed_words(pair, 2, 3 * Q)
        rows.append(original)
        packed.append(data)
    data = b"".join(packed)
    need(len(data) == 240 * INPUT_BYTES, "whole exact input matrix")
    return {"rows": rows, "packed_rows": data,
            "registration": {"schema": "hepta.hia.public240-registration.v1",
                "source": actual_pin, "rows": 240, "packed": whole_pin(data),
                "original_policy_pin": value["original_policy_pin"],
                "retained_readout_pin": value["retained_readout_pin"],
                "root_independent_verifier_commit": value["root_independent_verifier_commit"],
                "owner_state_reconstructed": False,
                "private_P_table_read": False}}


def compare_fixed240(registered, public, native_capture, critic_projections,
                     critic_scores, tick, out):
    """Validate actual captured HIA records against original Reader and scores.
    Original H/process identity, H0/full/durable/dual EOF, full source/runtime and
    stdout/stderr pins must first be admitted by the outer. This function never
    executes a target or invents owner state to invoke a stateful selector.
    """
    rows = public["rows"]
    need(type(rows) is list and len(rows) == 240, "frozen public 240 rows")
    need(native_capture["summary"]["complete"] is True
         and native_capture["summary"]["native_attempts"] == 240
         and native_capture["summary"]["native_returns"] == 240
         and len(native_capture["returns"]) == 240, "complete actual child record")
    model, parameters = registered["model"], registered["parameter_bytes"]
    parameter_pin = whole_pin(parameters)
    need(native_capture["start"]["rows"] == whole_pin(public["packed_rows"]),
         "whole frozen ordered native row matrix")
    need(native_capture["start"]["parameters"] == parameter_pin,
         "actual child registered parameter input")
    work = {}
    out.update(complete=False, native_records_validated=0,
               matched_rows=0, rows=[], original_reader_work=work,
               reference_mask_selector_evaluations=0,
               original_stateful_selector_calls=0,
               fits=0, teacher_calls=0, encoder_forwards=0, flow_calls=0,
               runtime_origin_requires_outer_receipt=True,
               public_registration=public["registration"])
    for index, row in enumerate(rows):
        tick()
        x, legal = row["x_q24"], row["legal"]
        data = pack_row(x, legal)
        projected = critic_projections(model, [x[:384], x[384:768]], work)
        expected_scores = critic_scores(model, projected, x[768:], work)
        expected_selected = selector(expected_scores, legal)
        out["reference_mask_selector_evaluations"] += 1
        need(row["index"] == index
             and projected == row["expected_projection_q24"]
             and expected_scores == row["expected_scores_q32"]
             and expected_selected == row["target"],
             "original Reader, mask selector and retained actual row")
        actual = native_capture["returns"][index]
        need(actual["index"] == index and actual["input"] == whole_pin(data)
             and actual["parameters"] == parameter_pin, "exact native row join")
        need(type(actual["status_word"]) is str and actual["status_word"].isdigit(),
             "packed native status decimal")
        status = int(actual["status_word"])
        need(0 <= status < 1 << 64, "packed ABI/core status")
        need(type(actual["output_hex"]) is str and len(actual["output_hex"]) == 80
             and set(actual["output_hex"]) <= set("0123456789abcdef"),
             "whole original 40 native output bytes")
        raw = bytes.fromhex(actual["output_hex"])
        need(actual["output_guards_unchanged"] is True, "native output guard bytes")
        evidence = {"index": index, "input": whole_pin(data),
                    "public_key_sha256": row["public_key_sha256"],
                    "status_word": str(status), "output": whole_pin(raw),
                    "input_unchanged": actual["input_unchanged"] is True,
                    "parameters_unchanged": actual["parameters_unchanged"] is True,
                    "matched": False}
        out["native_records_validated"] += 1
        out["rows"].append(evidence)
        need(status == 0, "ABI and Core both succeeded")
        scores, selected = decode_output(raw)
        evidence.update(scores_q32=scores, selected=selected,
                        original_projection_q24=projected,
                        original_scores_q32=expected_scores,
                        original_selected=expected_selected)
        need(evidence["input_unchanged"] and evidence["parameters_unchanged"],
             "read-only input and parameter allocations unchanged")
        need(scores == expected_scores and selected == expected_selected,
             "all four scores and selected slot exactly match original Reader")
        evidence["matched"] = True
        out["matched_rows"] += 1
    expected_work = {"head_attempts": 1920, "head_returns": 1920,
                     "projection_multiplies": 2949120, "attention_pairs": 1920,
                     "control_multiplies": 30720, "control_returns": 960,
                     "critic_value_clips": 0}
    need(all(work.get(key, 0) == value for key, value in expected_work.items()),
         "exact original reference work")
    need(out["native_records_validated"] == out["matched_rows"] == 240
         and out["reference_mask_selector_evaluations"] == 240,
         "complete 240 original native finite results and pure selectors")
    tick()
    out["complete"] = True
    out["claim"] = "finite original numeric readout agreement only"
    out["universal_backend_refinement_proved"] = False
    out["old_181_proof_applies"] = False
    out["Rust_Cell_or_production_adoption"] = False
    return out


def parse_complete_native_stdout(raw):
    """Parse only a complete original owned-child stream; retain failures raw.
    H exit/durability/EOF, source admission and stderr checks belong to the outer.
    A parse failure never erases raw stdout or turns a partial prefix into success.
    """
    need(type(raw) is bytes and len(raw) <= 1048576 and raw.endswith(b"\n"),
         "whole bounded native stdout")
    lines = raw.splitlines()
    need(len(lines) == 483 and all(0 < len(line) <= 16384 for line in lines),
         "start, load, 240 attempt/return pairs, summary")
    values = [json.loads(line) for line in lines]
    need(all(type(v) is dict for v in values), "native stream objects")
    start, loaded, summary = values[0], values[1], values[-1]
    need(start["kind"] == "start"
         and start["schema"] == "hepta.hia.actor-native-stream.v1"
         and start["entry"] == ENTRY and start["fixed_count"] == 240
         and start["target_load_attempts"] == 1,
         "original native stream header")
    need(loaded == {"kind": "loaded", "entry": ENTRY, "target_load_returns": 1},
         "one returned actual target load")
    returns = []
    for index in range(240):
        attempted, returned = values[2 + 2 * index:4 + 2 * index]
        need(attempted["kind"] == "attempt" and returned["kind"] == "return"
             and attempted["index"] == returned["index"] == index
             and attempted["input"] == returned["input"]
             and attempted["parameters"] == returned["parameters"] == start["parameters"],
             "ordered original attempt and return")
        returns.append(returned)
    need(summary["kind"] == "summary"
         and summary["schema"] == "hepta.hia.actor-native-summary.v1"
         and summary["complete"] is True and summary["fixed_count"] == 240
         and summary["native_attempts"] == summary["native_returns"] == 240
         and summary["target_load_attempts"] == summary["target_load_returns"] == 1
         and summary["all_input_files_unchanged"] is True,
         "complete original native summary")
    return {"start": start, "returns": returns, "summary": summary,
            "stdout": whole_pin(raw)}
