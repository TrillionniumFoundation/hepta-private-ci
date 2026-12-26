"""Strict consumption of one completed conditioned fit, without fitting or exporting.

The caller supplies the full original H records in its Root-approved authority and
reads every produced byte. The fit's H0, final summary, manifest, result and typed
artifacts must agree; a count of eight HEAD files alone is never admission.
"""
import json
import math
import struct
from english_pair_math import Q24, canonical, need, pin, quantize

FIT_ROOT = "/dev/shm/ndu-english384-conditioned-critic-282018167c22-v1/run_v1"
FIT_FREEZE_PIN = {"bytes": 3448, "sha256": "dfa6e998ed966e26091705a9dd35058ca39a4ba9e7c08caf805250573e3c7211"}
ACTIONS = ("emit", "left", "right", "abstain")
SIDES = ("left", "right")
TRIPLES = tuple("CRITIC_" + a + "_" + s + "_" + kind + ".json"
                for a in ACTIONS for s in SIDES for kind in ("MASTER", "HEAD", "EXPORT"))
FIT_NAMES = ("EPOCH_BEFORE.json", "OPERATOR_CHECKS.json", "TRAIN_CRITIC.json") + TRIPLES + (
    "CRITIC_Q24.json", "CRITIC_QUANTIZATION_CERTIFICATE.json", "TEACHER_F64_ROUNDING.json",
    "SCIENCE_STATE.json", "EPOCH_OBSERVATIONS.json", "RESULT.json", "OUTPUT_MANIFEST.json")
ACTUAL_FIELDS = ("accepted_by_Root", "publication", "source_publication", "job_id",
                 "request_digest", "authority_pin", "manifest_pin", "result_pin",
                 "H_STATUS", "H_READ", "ROOT_REVIEW")


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate diagnostic JSON key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def hex_value(value, length):
    return (type(value) is str and len(value) == length and value != "0" * length
            and all(c in "0123456789abcdef" for c in value))


def full_pin(value, cap):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 < value["bytes"] <= cap
         and hex_value(value["sha256"], 64), "complete bounded whole-file pin")


def admit_actual(actual):
    need(type(actual) is dict and set(actual) == set(ACTUAL_FIELDS)
         and actual["accepted_by_Root"] is True
         and hex_value(actual["publication"], 40)
         and hex_value(actual["source_publication"], 40)
         and type(actual["job_id"]) is str and 0 < len(actual["job_id"]) <= 96
         and hex_value(actual["request_digest"], 64), "Root-bound actual conditioned fit, never a template")
    for name, cap in (("authority_pin", 65536), ("manifest_pin", 2 << 20), ("result_pin", 16 << 20)):
        full_pin(actual[name], cap)
    records = {}
    for name in ("H_STATUS", "H_READ", "ROOT_REVIEW"):
        row = actual[name]
        need(type(row) is dict and set(row) == {"pin", "utf8"}
             and type(row["utf8"]) is str, "complete embedded original H/review record:" + name)
        full_pin(row["pin"], 32768)
        raw = row["utf8"].encode("utf-8")
        need(pin(raw) == row["pin"], "exact embedded original record:" + name)
        records[name] = decode(raw)
        need(type(records[name]) is dict, "original record object:" + name)
    status, read = records["H_STATUS"], records["H_READ"]
    need(status["job_id"] == read["job_id"] == actual["job_id"]
         and status["state"] == "succeeded" and status["exit_code"] == 0
         and all(status[k] is True for k in
                 ("output_complete", "output_durable", "terminal_publication_confirmed"))
         and all(status[k] is False for k in ("timed_out", "cancelled", "automatic_retry")),
         "one complete original fit H0 without replay")
    streams = {}
    for name in ("stdout", "stderr"):
        row = read[name]
        raw = bytes.fromhex(row["bytes_hex"])
        need(row["offset"] == 0 and row["eof"] is True
             and row["size"] == row["next_offset"] == len(raw)
             and row["text"].encode("utf-8") == raw
             and status["log_bytes"][name]["seen"] == status["log_bytes"][name]["stored"] == len(raw)
             and status["log_errors"][name] is None and status["log_synced"][name] is True
             and status["log_truncated"][name] is False, "whole fit stream:" + name)
        streams[name] = raw
    need(not streams["stderr"] and 0 < len(streams["stdout"]) <= 16384, "fit full terminal streams")
    summary = decode(streams["stdout"])
    need(summary["schema"] == "hepta.english384.conditioned-summary.v1"
         and summary["passed"] is summary["reference_complete"] is True
         and summary["first_error"] is summary["late_output_error"] is None
         and summary["cleanup_errors"] == [] and summary["output"] == FIT_ROOT
         and summary["complete_outputs"] == 34 and summary["operator_checks_passed"] == 60
         and summary["critic_fit_attempts"] == summary["critic_fit_returns"] == 1
         and summary["critic_completed_updates"] == 200 and summary["typed_heads_complete"] == 8
         and all(summary[k] == 0 for k in ("actual_forward_attempts", "actual_forward_returns",
             "constructor_returns", "task_fits", "preference_fits",
             "calibration_rows_consumed", "test_rows_consumed"))
         and summary["Rust_or_Cell_executed"] is summary["qualification13_executed"] is
             summary["production_adopted"] is False, "full fit terminal acceptance, not RESULT alone")
    return {"job_id": actual["job_id"], "request_digest": actual["request_digest"],
            "publication": actual["publication"], "source_publication": actual["source_publication"],
            "manifest_pin": actual["manifest_pin"], "result_pin": actual["result_pin"],
            "Root_review_pin": actual["ROOT_REVIEW"]["pin"], "summary": summary,
            "Root_review_scope": "raw provenance retained; mechanical acceptance also checks full H and fit artifacts"}


def admit_manifest(manifest, actual):
    need(type(manifest) is dict
         and manifest["schema"] == "hepta.english384.conditioned-outputs.v1"
         and manifest["incomplete_names"] == manifest["unobserved_names"] == []
         and manifest["result_requires_terminal_H0_and_stdout"] is True
         and set(manifest["members"]) == set(FIT_NAMES) - {"OUTPUT_MANIFEST.json"},
         "exact33 completed fit outputs and separate original manifest")
    for value in manifest["members"].values():
        full_pin(value, 16 << 20)
    need(sum(x["bytes"] for x in manifest["members"].values()) <= 256 << 20
         and manifest["members"]["RESULT.json"] == actual["result_pin"], "bounded complete fit bytes")
    return dict(manifest["members"], **{"OUTPUT_MANIFEST.json": actual["manifest_pin"]})


def admit_artifacts(records, raw_pins, actual, expected_freeze, old_records, state):
    result, science, trace = (records["RESULT.json"], records["SCIENCE_STATE.json"],
                             records["TRAIN_CRITIC.json"])
    need(expected_freeze["schema"] == "hepta.english384.conditioned-source-freeze.v1"
         and expected_freeze["source"] == FIT_ROOT.rsplit("/", 1)[0] + "/source_v1",
         "fixed actual fitter source contract")
    source_pins = dict(expected_freeze["files"], **{"SOURCE_FREEZE.json": FIT_FREEZE_PIN})
    need(result["schema"] == "hepta.english384.conditioned-fit-run.v1"
         and result["passed"] is True and result["first_error"] is result["late_output_error"] is None
         and result["errors"] == result["cleanup_errors"] == []
         and result["source_publication"] == actual["source_publication"]
         and result["source_before"] == result["source_after"]
         and set(result["source_before"]) == set(source_pins)
         and all(result["source_before"][name]["pin"] == value for name, value in source_pins.items())
         and result["authority_before"] == result["authority_after"]
         and result["authority_before"]["pin"] == actual["authority_pin"],
         "full actual fit result/source/authority identity")
    need(result["science"] == science and science["complete"] is True
         and science["first_error"] is None and science["cleanup_errors"] == []
         and science["critic_fit_attempts"] == science["critic_fit_returns"] == 1
         and all(science[k] == 0 for k in ("actual_encoder_forwards", "task_fits", "preference_fits",
                                         "teacher_rebuilds", "calibration_rows_read", "test_rows_read"))
         and len(result["saved_inputs_before"]) == 268
         and result["saved_inputs_before"] == result["saved_inputs_after"]
         and science["source_reads_before"] == science["source_reads_after"]
         and len(science["source_reads_before"]) == 268
         and result["original_evidence_before"] == result["original_evidence_after"]
         and result["phases"] == {"operator": "completed", "fit": "completed", "typed_export": "completed"},
         "one actual saved fit with complete prefix and retained original input")
    checks = records["OPERATOR_CHECKS.json"]
    need(result["operator_checks"] == checks and checks["passed"] is True
         and checks["completed_cases"] == 12 and len(checks["checks"]) == 60
         and all(c["passed"] is True for c in checks["checks"]), "producer12/60 completed")
    need(result["runtime"] == records["EPOCH_OBSERVATIONS.json"]
         and result["runtime"]["snapshots"]["before"]["complete"] is True
         and result["runtime"]["snapshots"]["after"]["complete"] is True,
         "producer fresh complete numerical epoch, not inherited qualification")
    prefix = result["output_prefix"]
    need(set(prefix) == set(FIT_NAMES) - {"RESULT.json", "OUTPUT_MANIFEST.json"}
         and all(row["complete"] is True and row["intended"] == raw_pins[name]
                 and (row.get("final_observation") or row.get("actual"))["pin"] == raw_pins[name]
                 for name, row in prefix.items()), "all32 original result-prefix members complete")
    need(trace == science["fits"]["critic"] and trace["schema"] == "hepta.english384.conditioned-critic-fit.v1"
         and trace["complete"] is True and trace["first_error"] is None
         and trace["attempted_updates"] == trace["completed_updates"] == 200
         and trace["matrix_multiply_attempts"] == trace["matrix_multiply_returns"] == 400
         and trace["logical_multiply_terms_attempted"] == trace["logical_multiply_terms_returned"] == 409600000
         and len(trace["iterations"]) == 200
         and all(x["iteration"] == i and x["complete"] is True and x["descent_passed"] == [True] * 4
                 for i, x in enumerate(trace["iterations"])), "fixed200 actual stable fit, not old oscillating fit")
    model = records["CRITIC_Q24.json"]
    need(model["schema"] == "hepta.english-pair.critic-q24.v1"
         and model["utility_scale"] == 64
         and model["normalized_value_clip_q24"] == [-Q24 // 16, Q24 // 16]
         and model["training_result"] == dict(raw_pins["TRAIN_CRITIC.json"], name="TRAIN_CRITIC.json")
         and model["preference"] == old_records["TRAINED_BUNDLE.json"]["artifacts"]["PREFERENCE_Q32.json"]
         and model["teacher"] == old_records["TRAINED_BUNDLE.json"]["teacher_learned_P"],
         "new critic/control with unchanged task/P/teacher provenance")
    columns, bias = trace["weights_f64_le_columns"], trace["bias_f64_le"]
    need(len(columns) == len(bias) == 4 and all(len(c) == 800 for c in columns),
         "all800 weights and bias for each action")
    identity = old_records["TRAINED_BUNDLE.json"]["identity"]
    state["coefficient_words_checked"] = 0
    state["typed_HEAD_checks"] = 0
    for action, label in enumerate(ACTIONS):
        values = []
        for word in columns[action] + [bias[action]]:
            need(type(word) is str and len(word) == 16
                 and all(c in "0123456789abcdef" for c in word), "full actual coefficient word")
            value = struct.unpack("<d", bytes.fromhex(word))[0]
            need(math.isfinite(value), "finite actual fitted coefficient")
            values.append(quantize(value, 24))
            state["coefficient_words_checked"] += 1
        need(model["heads_q24"][action] == [values[:384], values[384:768]]
             and model["control"][action] == {"weights_q24": values[768:800], "bias_q24": values[800]}
             and sum(map(abs, values[768:800])) <= Q24 // 2 and abs(values[800]) <= Q24 // 8,
             "full current800/bias exact RNE and unchanged control bounds")
        for side, side_label in enumerate(SIDES):
            stem = "CRITIC_" + label + "_" + side_label
            master, typed, export = (records[stem + "_" + k + ".json"] for k in ("MASTER", "HEAD", "EXPORT"))
            provenance = master["provenance"]
            need(master["schema"] == "hepta.english384.linear-master.v1"
                 and master["role"] == "critic-" + label + "-" + side_label
                 and master["weights_f64_le"] == columns[action][side * 384:(side + 1) * 384]
                 and master["bias_f64_le"] == "0000000000000000"
                 and provenance["training_source_sha256"] == FIT_FREEZE_PIN["sha256"]
                 and provenance["training_result_sha256"] == raw_pins["TRAIN_CRITIC.json"]["sha256"]
                 and provenance["numeric_epoch_sha256"] == raw_pins["EPOCH_BEFORE.json"]["sha256"]
                 and all(provenance[k] == old_records["TRAINED_BUNDLE.json"]["provenance"][k]
                         for k in ("dataset_manifest_sha256", "objective_sha256", "normalization_sha256")),
                 "actual typed master provenance")
            weights = values[side * 384:(side + 1) * 384]
            expected_head = {"schema": "hepta.sequence-reader.head.v1",
                "cell_id": "english-" + label + "-" + side_label, **identity,
                "modality": "text", "attention": "causal", "query_q24": [0] * 384,
                "key_q24": [0] * 384, "value_q24": weights, "local_q24": weights, "bias_q24": 0}
            need(typed == expected_head and sum(map(abs, weights)) <= 3 * Q24
                 and all(abs(w) <= Q24 for w in weights), "actual original typed HEAD equals executing critic")
            need(export["schema"] == "hepta.english384.head-export.v1"
                 and export["master"] == pin(canonical(master))
                 and export["head"] == raw_pins[stem + "_HEAD.json"]
                 and export["provenance"] == provenance and export["identity"] == identity
                 and export["cell_id"] == typed["cell_id"] and export["dimension"] == 384
                 and export["weights_f64_le"] == master["weights_f64_le"]
                 and export["bias_f64_le"] == master["bias_f64_le"]
                 and export["quantized_words"] == 385 and export["execution_authority"] is False,
                 "complete actual MASTER/HEAD/EXPORT linkage")
            state["typed_HEAD_checks"] += 1
    certificate = records["CRITIC_QUANTIZATION_CERTIFICATE.json"]
    need(certificate["schema"] == "hepta.english384.critic-quantization-certificate.v1"
         and certificate["universal_utility_error_upper"] == ["201", "131072"]
         and certificate["new_clip_or_tie_rule"] is False
         and certificate["teacher_or_generalization_error_proved"] is False
         and len(certificate["actions"]) == 4, "retained finite quantization bound only")
    need(science["quantization_certificate"] == dict(raw_pins["CRITIC_QUANTIZATION_CERTIFICATE.json"],
                                                    name="CRITIC_QUANTIZATION_CERTIFICATE.json")
         and science["target_rounding_certificate"] == dict(raw_pins["TEACHER_F64_ROUNDING.json"],
                                                            name="TEACHER_F64_ROUNDING.json")
         and records["TEACHER_F64_ROUNDING.json"]["legal_values"] == 896,
         "whole actual quantization and fit-target certificates retained")
    state["fit_source_freeze"] = FIT_FREEZE_PIN
    state["fit_quantization_certificate"] = raw_pins["CRITIC_QUANTIZATION_CERTIFICATE.json"]
    state["fit_target_rounding_certificate"] = raw_pins["TEACHER_F64_ROUNDING.json"]
    state["diagnostic_generalization_error_bound"] = None
    return model
