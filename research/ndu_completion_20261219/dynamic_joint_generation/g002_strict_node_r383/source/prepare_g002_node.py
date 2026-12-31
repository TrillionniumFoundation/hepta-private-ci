"""SOURCE_ONLY: prepare one exact saved-word g002 node, no H or sqrt calls.

Consumes only three SHA-fixed scientific metadata streams. Does not read PT,
load a model, re-evaluate MSE, use cotangent weights as p, or choose a new trial.
"""
from fractions import Fraction
import hashlib
import json
import struct
import sys

META_PIN = (418086, "d0e7fccde07db2cf059440f21fd4272ffe1850cd37454e826701bdeddbe86d25")
EVENT_PIN = (875583, "4bfdc14bffa036e35fbdf0a1dac5d6f2f835fbdeea8739c4f12de20a17712632")
RISK_PIN = (868567, "e3aa1bd2a87d7509b3b34d8c8741a6919018828cecf6ddb354de5de92d972cbb")
ARM = "stratified_global_only"
LABEL = ARM + ".g001.trial.1"
CURRENT = "science/CURRENT." + ARM + ".g002.json"
RESULT_PIN = (291941, "618949f7b70e0e5527ed3c8e37b2c69218f6833e3b63293d3ec6975a83d7a87d")
CURRENT_PIN = (7802, "1f474e4aa7292ef01805a585200f5089a39a5ed94bd000c99c560164defa23fb")
PROFILE_WORDS = {
    "delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
    "lam": "3f747ae147ae147b", "beta": "3fb999999999999a",
    "bound": "4010000000000000", "rate_bound": "3f947ae147ae147b",
}
EXPECTED_SOURCES = {
    "source/quality/stratified_evidence.py": (9187, "c2f5bfa63f22cbcdc6d0245d148112b4416eab8b48b1fc2dd92ec125aa49aacc"),
    "source/quality/quality_gate_exact.py": (7007, "638ac786671329643dd2b0de340b578f4235711ab5268a07759f5cc721c420ab"),
    "source/quality/stratified_risk.py": (8359, "5d73930b0632bbe59289d17dfd1c40049a158efa9bb20bab4cce22a530a54987"),
    "source/quality/stratified_update.py": (7652, "da241b31c8f074bec1db0858a389cf77e5f31df97a2a69c79c909a10fb96df07"),
    "source/quality/stratified_runner.py": (9886, "cf2fcf2f928e2d9ae1b4e0c3f1a52707ff45ea474f3d64fbd7f94c4f5389ab54"),
    "source/repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_models.py":
        (8586, "815c5c6cbb34422069b2c81c035b26d57b80ba40ae96cebd6a987dac181b85a8"),
    "source/repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_passes.py":
        (5611, "230a6336dbb26fe6f57ab97108d7c2b5c53cc77ea8815de5ec22b6374b6738de"),
    "source/repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_law.py":
        (5339, "ee7afe662a652da78a572a2f752867a5b3e1c7cf82e86c9a978aa596baefe45f"),
    "source/repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_implicit_ndu.py":
        (6473, "b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f"),
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def parse(raw):
    def invalid(value):
        raise ValueError("nonfinite JSON constant")
    def unique(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, parse_constant=invalid, object_pairs_hook=unique)


def word(value):
    need(type(value) is float, "original JSON float required")
    need(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
         and sys.float_info.max_exp == 1024, "binary64 JSON runtime")
    raw = struct.pack(">d", value)
    need(((int.from_bytes(raw, "big") >> 52) & 2047) != 2047, "finite JSON word")
    return raw.hex()


def lift_word(value):
    raw = int(value, 16)
    exponent, part = (raw >> 52) & 2047, raw & ((1 << 52) - 1)
    need(exponent != 2047, "finite word lift")
    significand, shift = ((part, -1074) if exponent == 0
                          else ((1 << 52) + part, exponent - 1075))
    signed = -significand if raw >> 63 else significand
    return (Fraction(signed << shift) if shift >= 0
            else Fraction(signed, 1 << (-shift)))


def pair(value):
    need(type(value) is list and len(value) == 2, "saved rational pair")
    for item in value:
        need(type(item) is str and item.isascii() and len(item) <= 1300
             and item.lstrip("-").isdigit(), "bounded rational digits")
    result = Fraction(int(value[0]), int(value[1]))
    need([str(result.numerator), str(result.denominator)] == value,
         "canonical saved rational")
    need(max(abs(result.numerator).bit_length(), result.denominator.bit_length()) <= 4096,
         "saved rational bit limit")
    return result


def words(values):
    need(type(values) is list and len(values) == 128, "complete128 saved atoms")
    return tuple(word(v) for v in values)


def prepare_g002_node(metadata_raw, events_raw, risk_raw):
    need(type(metadata_raw) is bytes and identity(metadata_raw) == META_PIN, "fixed metadata packet")
    need(type(events_raw) is bytes and identity(events_raw) == EVENT_PIN, "fixed event stream")
    need(type(risk_raw) is bytes and identity(risk_raw) == RISK_PIN, "fixed risk stream")
    metadata = parse(metadata_raw)
    retained = {}
    for item in metadata["files"]:
        need(item["name"] not in retained, "unique metadata member")
        raw = item["text"].encode("utf-8")
        need(identity(raw) == (item["bytes"], item["sha256"]), "complete metadata member")
        retained[item["name"]] = raw
    need(len(retained) == 8, "fixed eight metadata members")
    need(identity(retained["science/RESULT.json"]) == RESULT_PIN, "exact original RESULT")
    need(identity(retained[CURRENT]) == CURRENT_PIN, "exact original CURRENT.g002")
    result, current = parse(retained["science/RESULT.json"]), parse(retained[CURRENT])
    index = parse(retained["ARCHIVE_INDEX.json"])
    by_name = {item["name"]: item for item in index["members"]}
    need(len(by_name) == len(index["members"]) == 133, "complete fixed original index")
    for name, pin in EXPECTED_SOURCES.items():
        need((by_name[name]["bytes"], by_name[name]["sha256"]) == pin, "same actual source")
    for name, pin in (("science/EVENTS.000.jsonl", EVENT_PIN),
                      ("science/RISK_CERTIFICATES.jsonl", RISK_PIN)):
        need((by_name[name]["bytes"], by_name[name]["sha256"]) == pin, "same actual log")
    arm_rows = [a for a in result["arms"] if a["arm"] == ARM]
    need(len(arm_rows) == 1, "one preselected arm")
    arm = arm_rows[0]
    need(result["passed"] is True and result["execution_complete"] is True
         and result["simultaneous_multimodal_joint_law"] is False
         and result["original_signed_F_and_old_H"] is True
         and result["new_barF_or_new_H_used"] is False, "original task-mixture scope")
    trial = arm["update"]["trials"][1]
    need(arm["update"]["accepted"] is True and arm["update"]["chosen_trial"] == 1
         and trial["trial"] == 1 and trial["accepted"] is True, "original acceptance, no new choice")
    need(current["role"] == "CURRENT" and current["arm"] == ARM
         and current["logical_generation"] == 2, "g002 role")
    need(arm["update"]["current_binding"] ==
         {"file": CURRENT.removeprefix("science/"), "bytes": CURRENT_PIN[0], "sha256": CURRENT_PIN[1]},
         "record ref is this exact CURRENT document")
    need(current["full_state"] == trial["candidate_full_state"]
         and current["actual_fence_generation"] == trial["generation"] == arm["update"]["final_generation"]
         and current["parameter_buffer_identities"] == arm["final_parameter_identities"]
         and current["value_identity_sha256"] == trial["candidate_value_identity_sha256"],
         "g002 is the original complete g001.trial.1 state")
    ref = current["full_state"]
    indexed = by_name["science/" + ref["file"]]
    need((indexed["bytes"], indexed["sha256"]) == (ref["bytes"], ref["sha256"]), "checkpoint envelope reference")
    need(arm["final_train"]["new_forward_for_summary"] is False
         and arm["final_train"]["reused_same_actual_parameter_values"] is True, "summary reuses chosen output")
    objective = arm["final_train"]["objective"]
    need(objective == arm["update"]["final_value"] == trial["actual_trial_value"], "same saved scalar summary")
    need(objective["atoms"] == 128 and word(objective["beta"]) == PROFILE_WORDS["beta"]
         and objective["fixed_task_probability_image"] == .5
         and objective["fixed_task_probability_speech"] == .5,
         "same original fixed task-mixture summary")
    payoff_words = words(arm["final_train"]["content"]["continuation"])
    expected_keys = (["image.train.row." + str(i) for i in range(64)] +
        ["speech.train.row." + str(i) for start in (0, 64, 128, 192)
         for i in range(start, start + 16)])
    need(result["strata"]["ordered_keys"] == expected_keys, "exact original ordered task keys")

    def rows(raw, expected, cap):
        need(raw.endswith(b"\n"), "complete final JSONL newline")
        lines = raw.splitlines()
        need(len(lines) == expected, "complete original row count")
        parsed = []
        for i, line in enumerate(lines):
            need(0 < len(line) + 1 <= cap, "bounded original JSONL row")
            row = parse(line)
            need(type(row) is dict and type(row["index"]) is int
                 and row["index"] == i, "continuous original row index")
            parsed.append(row)
        return parsed

    events = rows(events_raw, result["evidence"]["event_rows"], 16384)
    risk_rows = rows(risk_raw, result["evidence"]["risk_rows"], 131072)
    need(len(events) == 741 and len(risk_rows) == 21, "fixed complete stream lengths")

    def event(phase):
        selected = [r for r in events if r["phase"] == phase
                    and r["payload"].get("label") == LABEL]
        need(len(selected) == 1, "unique selected original phase: " + phase)
        return selected[0]

    forward = event("full_distribution.forward_complete")
    scalar = event("scalar.value")
    gates = event("stratified.trial_gates")
    content = forward["payload"]
    need(content["split"] == "train" and content["atoms"] == 128
         and content["chunks"] == 16 and content["generation"] == current["actual_fence_generation"],
         "original complete chosen forward")
    need(words(content["continuation"]) == payoff_words, "RESULT equals retained forward words")
    need(all(content[k] == arm["final_train"]["content"][k] for k in ("image", "speech")),
         "same retained quality summaries, no new MSE")
    need({k: v for k, v in scalar["payload"].items() if k != "label"} == objective,
         "summary belongs to this original scalar call")
    need({k: v for k, v in gates["payload"].items() if k != "label"} == trial,
         "complete selected trial gates")
    need(forward["index"] < scalar["index"] < gates["index"], "original chosen prefix order")

    selected_risks = [r for r in risk_rows if r["label"] == LABEL]
    need(len(selected_risks) == 1, "one original risk row for chosen call")
    cert = selected_risks[0]
    need(cert["schema"] == "hepta.old-F-node-density-probability.v1"
         and cert["barF_or_new_H_used"] is False
         and cert["claim_scope"] == "real lift of this node's machine continuation",
         "old signed F source scope")
    need(words(cert["machine_continuation"]) == payoff_words, "same certificate payoff words")
    need({key: word(val) for key, val in cert["original_profile"].items()} == PROFILE_WORDS,
         "same complete original profile words")
    raw_tensor = b"".join(bytes.fromhex(w)[::-1] for w in payoff_words)
    need(cert["continuation_identity"] == {
        "shape": [128], "dtype": "torch.float64", "device": "cpu",
        "sha256": hashlib.sha256(raw_tensor).hexdigest()},
        "same complete little-endian CPU continuation bytes")
    need(cert["primary_scalar_error"] is None
         and cert["trace_stop_index"] == cert["trace_first_index"] + 1
         and len(cert["trace_records"]) == 1, "one completed original scalar call")
    trace = cert["trace_records"][0]
    need(trace["phase"] == "forward" and trace["status"] == "SUCCEEDED"
         and trace["atoms"] == 128 and trace["scalar_iterations"] == 80,
         "old diagnostic root is retained, not declared outward")

    p = Fraction(1, 128)
    ys = tuple(lift_word(w) for w in payoff_words)
    beta = lift_word(PROFILE_WORDS["beta"])
    need(pair(cert["probability_per_atom"]) == p
         and tuple(map(pair, cert["support_box"])) == (Fraction(-9, 4), Fraction(-1, 4)),
         "nominal p is fixed uniform, not a saved cotangent")
    need(all(Fraction(-9, 4) <= y <= Fraction(-1, 4) for y in ys), "complete original box")
    mu = sum(ys, Fraction(0)) * p
    variance = sum(((y - mu) ** 2 for y in ys), Fraction(0)) * p
    need(mu == pair(cert["exact_mean"]) and variance == pair(cert["exact_variance"]),
         "exact moments of these same 128 words")
    sqrt_lo, sqrt_hi = map(pair, cert["sqrt_interval"])
    need(1 <= sqrt_lo <= sqrt_hi and sqrt_lo ** 2 <= 1 + variance <= sqrt_hi ** 2
         and sqrt_hi - sqrt_lo <= Fraction(1, 1 << 128),
         "verify saved sqrt enclosure by squares; no new isqrt")
    need(cert["zero_beta_density_exact_without_sqrt"] is False, "fixed positive beta")
    fband = (mu - beta * (sqrt_hi - 1), mu - beta * (sqrt_lo - 1))
    need(tuple(map(pair, cert["original_F_interval"])) == fband, "same exact signed F interval")
    need(len(cert["density_intervals"]) == len(cert["probability_intervals"]) == 128,
         "complete saved density/probability arrays")
    qlo = qhi = Fraction(0)
    for y, drow, qrow in zip(ys, cert["density_intervals"], cert["probability_intervals"]):
        a = beta * (y - mu)
        wanted = ((1 - a / sqrt_lo, 1 - a / sqrt_hi) if a >= 0
                  else (1 - a / sqrt_hi, 1 - a / sqrt_lo))
        actual = tuple(map(pair, drow))
        need(actual == wanted and 0 <= actual[0] <= actual[1], "each original density enclosure")
        q = tuple(map(pair, qrow))
        need(q == tuple(p * w for w in actual), "each nominal probability times density")
        qlo, qhi = qlo + q[0], qhi + q[1]
    norm = cert["normalization"]
    need(pair(norm["sum_p"]) == pair(norm["exact_sum_q"]) == 1
         and pair(norm["sum_p_centered"]) == 0
         and tuple(map(pair, norm["sum_q_enclosure"])) == (qlo, qhi)
         and qlo <= 1 <= qhi, "complete normalized density identity")
    need(cert["every_density_lower_nonnegative"] is True
         and pair(cert["box_uniform_density_lower"]) == 1 - 2 * beta > 0,
         "whole shared payoff box, not endpoints only")
    a_source = lift_word("3ff051eb851eb852")
    b_source = lift_word(PROFILE_WORDS["lam"])
    need(cert["H"]["formula"] == "lift(1.02)*u+lift(.005)*logcosh(u)"
         and pair(cert["H"]["increasing_lower"]) == a_source - b_source
         and cert["H"]["original_80_step_residual_diagnostic_is_not_outward_root_interval"] is True,
         "explicit H target and old diagnostic limitation")
    rhs_word = word(objective["rhs"])
    rhs_machine = lift_word(rhs_word)
    old_u_word = word(objective["value"])
    need(-4 <= fband[0] <= fband[1] <= 0 and -4 <= rhs_machine <= 0, "bounded one-node RHS")
    need(all(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 2048
             for x in fband + (rhs_machine,)), "v2 external rational contract")

    def packed(x):
        return [str(x.numerator), str(x.denominator)]

    return {
        "schema": "hepta.g002.saved-original-node.strict-H-input.v1",
        "status": "INPUT_JOINED_NO_NEW_RISK_OR_H",
        "source_only_candidate_when_authored": True,
        "arm": ARM, "selected_original_label": LABEL,
        "logical_generation": 2,
        "actual_fence_generation": current["actual_fence_generation"],
        "full_state_reference_only": current["full_state"],
        "checkpoint_payload_read": False,
        "current_document_pin": list(CURRENT_PIN),
        "metadata_pin": list(META_PIN), "events_pin": list(EVENT_PIN), "risk_pin": list(RISK_PIN),
        "ordered_task_keys": expected_keys,
        "nominal_probability_per_atom": packed(p),
        "nominal_probability_source": "frozen exact uniform128 task-mixture",
        "continuation_binary64_words": list(payoff_words),
        "exact_mean": packed(mu), "exact_variance": packed(variance),
        "saved_sqrt_enclosure": [packed(sqrt_lo), packed(sqrt_hi)],
        "exact_word_law_F_interval": [packed(x) for x in fband],
        "machine_summary_rhs_word": rhs_word, "machine_summary_rhs_lift": packed(rhs_machine),
        "old_machine_value_word": old_u_word,
        "same_node_machine_vs_exact_rhs_abs_upper":
            packed(max(abs(rhs_machine - fband[0]), abs(rhs_machine - fband[1]))),
        "H_target": "SOURCE_COEFFICIENT_REAL_LIFT",
        "H_a": packed(a_source), "H_b": packed(b_source), "H_slope_lower": packed(a_source - b_source),
        "frozen_followup_inverse_inputs": [
            {"role": "machine_summary_rhs", "rhs": packed(rhs_machine), "output_bits": 80},
            {"role": "exact_word_law_F_lower_endpoint", "rhs": packed(fband[0]), "output_bits": 80},
            {"role": "exact_word_law_F_upper_endpoint", "rhs": packed(fband[1]), "output_bits": 80},
        ],
        "followup_new_inverse_calls": 3, "followup_new_isqrt_calls": 0,
        "new_inverse_calls_in_this_preparer": 0, "new_isqrt_calls_in_this_preparer": 0,
        "original_selected_rows": {"forward": forward, "scalar": scalar, "gates": gates, "risk": cert},
        "machine_internal_rhs_directly_observed": False,
        "unrounded_waveform_MSE_error_qualified": False,
        "simultaneous_multimodal_joint_law": False,
        "cotangent_weights_used_as_nominal_p": False,
        "new_model_forward_backward_or_parameter_update": False,
    }
