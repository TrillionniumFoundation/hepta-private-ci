"""Only report already returned values; no objective, codec or solver replay."""
from fractions import Fraction
import hashlib
import struct
import hl_contract as C


def static_payloads(endpoint):
    answer = []
    for i, row in enumerate(endpoint["rows"]):
        for mask in range(16):
            item = row["emitted"][("static", mask)]
            for m, raw in enumerate(item["emitted"]["payloads"]):
                answer.append({"row": i, "mask": mask, "mode": m, "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest()})
    return answer


def lower_comparison(tape, hard, *, arm, retain):
    checks = []
    if arm == "joint":
        terminals = tape.terminals
    else:
        terminals = tuple({("static", 15): item} for item in tape["terminals"])
    for i, items in enumerate(terminals):
        for key, value in items.items():
            target = hard["scores"][i]["scores"][key]
            if type(value["value"]) is not Fraction or type(target["joint"]) is not Fraction:
                raise TypeError("Exact returned terminal and original integer hard reward")
            checks.append({"row": i, "key": key, "lower": value["value"], "hard": target["joint"],
                "modal_lower": value["qualities"], "modal_hard": target["per_modality"],
                "ordinary_derivative": value["ordinary_derivative"],
                "same_output": value["output_identity"] == hard["rows"][i]["frames"][key].output.identity,
                "terminal_lower_observed": value["value"] <= target["joint"],
                "each_modal_lower_observed": all(a <= b for a, b in zip(value["qualities"], target["per_modality"], strict=True))})
    report = {"schema": "ndu.mm4.hard-lower.actual-terminal-hard-comparison.v1", "arm": arm,
        "checks": tuple(checks), "same_candidate_same_outputs": True,
        "new_target_or_hard_score_recomputation": False, "whole_IEEE_global_bound_claimed": False}
    retain("paired.complete_terminal_hard_comparison", report)
    if len(checks) != (18 if arm == "joint" else 2) or not all(
            x["same_output"] and x["terminal_lower_observed"] and x["each_modal_lower_observed"] for x in checks):
        raise ValueError("Actual pointwise lower bound must agree with the retained original codec score")
    return report


def hard_and_lower_preferences(hard, lower_tape, *, retain):
    checks = []
    word = lambda x: struct.pack(">d", float(x)).hex()
    for i, row in enumerate(hard["objectives"]):
        for m, original in enumerate(row["native_records"]):
            a = original["scalar_steps"][0]; b = lower_tape.native_steps[i][m].steps[0]
            fields = {name: {"hard": tuple(word(v) for v in a[name]),
                            "lower": tuple(word(v) for v in getattr(b, name))}
                      for name in ("coefficients", "weights", "increments")}
            checks.append({"row": i, "action": m, "fields": fields,
                "same": all(v["hard"] == v["lower"] for v in fields.values()),
                "original_hard_whole_box": row["whole_box_checks"][m]})
    result = {"checks": tuple(checks), "same_actual_preference_and_law_words": all(x["same"] for x in checks),
        "all_original_common_box_gates_passed": all(x["original_hard_whole_box"]["passed"] for x in checks),
        "fixed_old_weights_alone_not_the_test": True,
        "native_values_differ_because_terminal_changed": True}
    retain("paired.complete_hard_lower_preference_comparison", result)
    if not result["same_actual_preference_and_law_words"] or not result["all_original_common_box_gates_passed"]:
        raise ValueError("Same law/preferences and the original common monotonic box are required")
    return result


def counts(store, *, arm):
    out = store.counts()
    phases = ("inputs", "checkpoint") + C.RELEASE_PHASES[arm]
    checks = {phase: out["recorder_by_phase"].get(phase) == {
        "request": C.EXPECTED_RECORDER_CALLS[phase], "return": C.EXPECTED_RECORDER_CALLS[phase]}
        for phase in phases}
    checks["native"] = out["native_commands"] == out["native_returns"] == C.EXPECTED_NATIVE[arm]
    checks["terminal_matrix"] = out["terminal_returns"] == C.EXPECTED_TERMINALS[arm]
    checks["lower_matrix"] = out["lower_inner"] == {"request": C.EXPECTED_LOWER_CALLS[arm],
        "return": C.EXPECTED_LOWER_CALLS[arm], "failure": 0}
    checks["hard_payloads"] = len(out["generation_seals"]) == 2 and sum(x["payloads"] for x in out["generation_seals"]) == C.EXPECTED_PAYLOADS[arm]
    if arm == "joint":
        checks["native_complete_session"] = out["native_terminal"] is not None
        checks["native_nonstderr_callbacks"] = {k: v for k, v in out["native_operations"].items() if k != "native_stderr"} == {
            "native_worker_start": 2, "native_numeric": 84, "native_c0_scalar": 64,
            "native_c0_reverse": 16, "native_worker_terminal": 1}
    else:
        checks["no_native_process"] = not out["native_operations"] and out["native_terminal"] is None
    report = {"returned": out, "checks": checks, "fixed_successful_path": True}
    store.snapshot("paired.complete_successful_path_counts", report)
    if not all(checks.values()): raise ValueError("Actual successful-path matrix differs from the fixed source")
    return report
