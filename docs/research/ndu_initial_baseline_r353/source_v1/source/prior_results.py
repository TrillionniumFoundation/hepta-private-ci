"""Read the complete R350 outcome; no old NN or saved-forward calls."""
from protocol import (SEEDS, ARMS, CONTEXTS, RADIUS_POWERS, R350_RESULT,
                      INPUT_ARCHIVE, decode, pin, pair)
from radial_binding import canonical, parse_saved


def _same_pin(row, expected):
    if type(row) is not dict or {k: row.get(k) for k in ("bytes", "sha256")} != expected:
        raise ValueError("parent result original pin")


def admit_result(prior, inputs, menu, receipt):
    receipt.update({"complete": False, "case_records_reused": [], "first_error": None,
                    "old_NN_replays": 0, "old_saved_forward_replays": 0})
    raw = prior.read("output/RESULT.json")
    if pin(raw) != R350_RESULT:
        raise ValueError("exact original R350 RESULT")
    result = decode(raw)
    if (result.get("schema") != "hepta.real-radius.r350.v1"
            or result.get("complete") is not True
            or result.get("scientific_menu_complete") is not True
            or result.get("source_unchanged") is not True
            or result.get("first_error") is not None or result.get("late_errors") != []
            or result.get("adoption_performed") is not False
            or result["source_before"] != result["source_after"]):
        raise ValueError("complete unchanged-source R350 result required")
    for row in result["source_before"]:
        _same_pin(row, prior.expected[row["name"]])
    saved = result["saved_inputs"]
    for phase in ("archive_before", "archive_after"):
        _same_pin(saved[phase], INPUT_ARCHIVE)
    if saved.get("archive_unchanged") is not True or saved.get("members_unchanged") is not True:
        raise ValueError("R350 original input identities")
    previous = result["progress"]
    expected = {"radial_attempts": 16, "radial_returns": 16,
                "interval_nn_attempts": 64, "interval_nn_returns": 64,
                "saved_forward_attempts": 64, "saved_forward_returns": 64,
                "completed_root_enclosures": 320, "context_comparisons": 32,
                "split_comparisons": 16, "new_control_solves": 0,
                "new_root_searches": 0, "torch_forward_backward": 0, "sampling_training": 0}
    if (previous["actual_calls"] != expected or previous["completed_seeds"] != list(SEEDS)
            or previous["scientific_menu_complete"] is not True or previous["current"] is not None
            or result["work"]["first_error"] is not None
            or [r["seed"] for r in result["work"]["blocks"]] != list(SEEDS)
            or any(r["complete"] is not True for r in result["work"]["blocks"])):
        raise ValueError("R350 full fixed-menu completion")
    files = {r["name"]: r for r in result["evidence_snapshot"]["files"]}
    if len(files) != len(result["evidence_snapshot"]["files"]):
        raise ValueError("unique R350 evidence file inventory")
    for name, row in files.items():
        if row["complete"] is not True:
            raise ValueError("incomplete old evidence file")
        _same_pin(row, prior.expected["output/" + name])
    cases = {r["id"]: r for r in menu["cases"]}
    if ([r["id"] for r in previous["completed_cases"]] != list(cases)
            or len(cases) != 64):
        raise ValueError("R350 complete original case order")
    summary = {}
    if [r["seed"] for r in previous["comparisons"]] != list(SEEDS):
        raise ValueError("R350 seed comparison order")
    for block in previous["comparisons"]:
        if len(block["contexts"]) != 16 or len(block["splits"]) != 8:
            raise ValueError("R350 comparison inventory")
        for row in block["contexts"]:
            for arm in ARMS:
                item = row[arm]
                name = item["case_id"]
                case = cases[name]
                if (case["seed"] != block["seed"] or case["arm"] != arm
                        or case["radius_power"] != row["radius_power"]
                        or case["context_id"] != row["context_id"] or name in summary):
                    raise ValueError("R350 original interval summary identity")
                if item["record"] != files[case["result_file"]]:
                    raise ValueError("R350 summary/evidence record join")
                pair(item["optimal_value_interval"])
                summary[name] = item
    if set(summary) != set(cases):
        raise ValueError("all 64 old interval summaries required")
    for row in previous["completed_cases"]:
        if row["record"] != summary[row["id"]]["record"]:
            raise ValueError("completed R350 case record join")
    receipt.update({"result": pin(raw), "original_actual_calls": expected,
                    "original_work": result["work"], "complete": True,
                    "old_context_count": len(summary), "source_count": len(result["source_before"]),
                    "all_64_summary_records_bound": True})
    return summary


def read_seed(prior, inputs, menu, seed, summaries, work, receipt, progress):
    """Recheck full old case records and return their retained interval endpoints."""
    selected = {}
    for row in (r for r in menu["cases"] if r["seed"] == seed):
        audit = {}
        progress["current"] = {"stage": "prior_case_read", "case": row, "read_audit": audit}
        raw = prior.read("output/" + row["result_file"])
        case, observed_pin = parse_saved(raw, work, audit, row["id"], 131072)
        summary = summaries[row["id"]]
        _same_pin(summary["record"], observed_pin)
        if (case.get("schema") != "hepta.real-radius.r350.v1.case"
                or case.get("case") != row or case.get("complete") is not True
                or case.get("first_error") is not None):
            raise ValueError("full R350 case identity/completion")
        control, nn = case["control"], case["nn"]
        if (control.get("complete") is not True or nn.get("complete") is not True
                or control.get("first_error") is not None or nn.get("first_error") is not None
                or control["encoding_binding"] != nn["encoding_binding"]
                or control["interval_encoder_result_consumed"] != nn["encoding_binding"]
                or control["parameter_binding"] != nn["parameter_binding"]
                or control["parameter_binding"] != summary["parameter_binding"]
                or control["comparison_binding"] != summary["comparison_binding"]):
            raise ValueError("R350 same-forward binding")
        original_pins = {"case": inputs.expected["output/" + row["result_file"]],
                         "solve": inputs.expected["output/" + row["solve_file"]]}
        if case["input_pins"] != original_pins:
            raise ValueError("R350 case/solve origin changed")
        _same_pin(control["input_files"]["saved_solution"], original_pins["solve"])
        _same_pin(control["input_files"]["original_case"], original_pins["case"])
        forward = control["forward"]
        if (len(forward["root_records"]) != 5 or control["new_root_enclosures"] != 5
                or control["new_interval_saved_forward_calls"] != 1
                or control["new_torch_or_original_solver_calls"] != 0
                or summary["feasible_value_interval"] != forward["value"]
                or summary["full_support_gap"] != forward["full_support_gap"]
                or summary["optimal_value_interval"] != control["optimal_value_interval"]):
            raise ValueError("R350 saved interval summary mismatch")
        lower, upper = pair(forward["value"])
        gl, gu = pair(forward["full_support_gap"])
        ol, ou = pair(control["optimal_value_interval"])
        work.hit("initial_parent_optimum_identity", lower, upper, gl, gu, ol, ou)
        if gl < 0 or ol != lower or ou != upper + gu:
            raise ValueError("original optimum interval must use its full support gap")
        selected[row["id"]] = summary
        receipt["case_records_reused"].append(
            {"id": row["id"], "record": observed_pin, "input_pins": original_pins,
             "old_forward_not_replayed": True, "saved_text_checks": audit})
        progress["actual_calls"]["prior_cases_read"] += 1
    if len(selected) != 32:
        raise ValueError("all 32 old cases for this seed required")
    progress["current"] = None
    return selected
