"""Original values are a mandatory fixed-tolerance consistency gate."""
import math
from sp_contract import INTERNAL, TOLERANCE, MAX_EVENT_BYTES
from sp_evaluate import aggregate, ce
from sp_words import history, row, scalar

def comparisons(snapshot, current, journal):
    journal.check(MAX_EVENT_BYTES)
    saved, pairs = snapshot["saved"], []
    def add(name, actual, expected):
        pairs.append({"name": name, "actual": actual, "expected": expected,
                      "absolute_error": abs(actual - expected),
                      "equal_f64_hex": actual.hex() == expected.hex()})
    combined = aggregate(current)
    add("global_ndu", combined["ndu"], -scalar(saved["original_ndu_loss"]))
    add("global_ndu_metric", combined["ndu"], saved["original_ndu_metrics"]["root_recursive_utility"])
    add("global_external_ce", combined["ce"], scalar(saved["original_external_ce"]))
    add("global_independent_ce", combined["ce"], scalar(saved["original_independent_ce"]))
    originals = {(x["context"], history(x["path"])): x for x in saved["original_physical_path_law"]}
    if len(originals) != 42:
        raise ValueError("Original path law has duplicate rows")
    for context, result in zip(snapshot["contexts"], current):
        for node in result["nodes"]:
            path = node["history"]
            expected = context["nodes"][path]
            add(f'context{context["context"]}/{path}/value', node["value"], expected["original_value"])
            for action in range(3 if path in INTERNAL else 1):
                add(f'context{context["context"]}/{path}/Q{action}',
                    node["actions"][action], expected["original_actions"][action])
        for leaf in result["terminal_paths"]:
            original = originals[context["context"], leaf["history"]]
            for new_name, old_name in (("log_mass", "log_mass"), ("mass", "mass"),
                                      ("gross", "original_terminal_ce"), ("net", "external_net_terminal_ce")):
                add(f'context{context["context"]}/{leaf["history"]}/{new_name}',
                    leaf[new_name], float(original[old_name]))
            if leaf["work"] != original["work_units"]:
                raise ValueError("Original full path cost differs")
        old_paths = [history(x) for x in saved["original_external_paths"]]
        old_logs = row(saved["original_external_log_path_mass_rows"][context["context"]], (21,), context["context"])
        old_net = row(saved["original_external_net_value_rows"][context["context"]], (21,), context["context"])
        by_path = {x["history"]: x for x in result["terminal_paths"]}
        for path, old_log, old_value in zip(old_paths, old_logs, old_net):
            add(f'context{context["context"]}/{path}/external_log', by_path[path]["log_mass"], old_log)
            add(f'context{context["context"]}/{path}/external_net', by_path[path]["net"], old_value)
    summary = {"snapshot": snapshot["label"], "absolute_tolerance": TOLERANCE,
        "comparisons": pairs, "maximum_absolute_error": max(x["absolute_error"] for x in pairs),
        "equal_word_count": sum(x["equal_f64_hex"] for x in pairs),
        "new_calculation_not_original_output_words": True}
    journal.event("original_policy_comparisons", summary)
    if any(not math.isfinite(x["absolute_error"]) or x["absolute_error"] > TOLERANCE for x in pairs):
        raise AssertionError("Original policy consistency failed at the fixed 1e-12 gate")
    return summary

def baseline_check(baseline, journal):
    journal.check(MAX_EVENT_BYTES)
    actual = ce((-math.log(2),) * 2, baseline["context_values"])
    result = {"actual": actual, "saved_baseline": baseline["ce"],
              "absolute_error": abs(actual - baseline["ce"]), "tolerance": TOLERANCE,
              "selection_uses_original_baseline_word": True}
    journal.event("baseline_consistency", result)
    if result["absolute_error"] > TOLERANCE:
        raise AssertionError("Frozen independent Emit3 context integration differs")
    return result
