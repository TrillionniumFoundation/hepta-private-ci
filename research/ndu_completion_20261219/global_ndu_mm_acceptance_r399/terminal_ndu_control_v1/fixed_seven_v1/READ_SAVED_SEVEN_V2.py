"""Read saved original finite-control results; never call or import the solver."""
import hashlib
import json
import sys
import types
from fractions import Fraction as F
from pathlib import Path

ROOT = Path("/home/agent/ndu-terminal-precommitment7-282018-r399-v1")
SOURCE = Path("/home/agent/ndu-finite-terminal-control-source-v1")
checks = []


def require(label, value):
    checks.append({"id": label, "passed": bool(value)})
    if not value:
        raise AssertionError(label)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


decoder_bytes = (SOURCE / "DECODE_RESULT.py").read_bytes()
require("decoder_identity", pin(decoder_bytes) == {
    "bytes": 5147, "sha256": "1d4ea9ad181fdde4b81e5fa738000f31a60c1a4703b0042b5b1e25c48ef02c3f"})
decoder = types.ModuleType("saved_original_data_decoder")
exec(compile(decoder_bytes, str(SOURCE / "DECODE_RESULT.py"), "exec"), decoder.__dict__)
require("no_solver_import", "finite_terminal_control" not in sys.modules)
outer = json.loads((ROOT / "OUTER_ORIGINAL_RECORDS.json").read_bytes())
reads = outer["actual_reads"]
require("original_terminal_exit", reads[-1].get("exit_code") == 0)
require("one_original_session", reads[0].get("session_id") == 15687 and len(reads) == 2)
stdout = json.loads("".join(x.get("output", "") for x in reads))
require("owner_acceptance", stdout["accepted"] is True and stdout["first_error"] is None)
for name, expected in stdout["outputs"].items():
    data = (ROOT / name).read_bytes()
    require(name + ".pin", pin(data) == {k: expected[k] for k in ("bytes", "sha256")})
    require(name + ".durable", expected["status"] == "DURABLE_COMPLETE")
result = decoder.load_exact(ROOT / "RESULT.json", stdout["outputs"]["RESULT.json"]["sha256"])
finish = decoder.load_exact(ROOT / "FINISH.json", stdout["outputs"]["FINISH.json"]["sha256"])
require("both_PASS", result["status"] == finish["status"] == "PASS")
require("no_original_errors", result["first_error"] is None and not result["secondary_errors"]
        and not result["signals"] and finish["first_error"] is None and not finish["secondary_errors"])
require("real_module_and_task_counts", (result["project_modules_entered"],
        result["project_modules_returned"], result["task_entered"], result["task_returned"]) == (3, 3, 1, 1))
require("all_before_after_roles", set(result["before"]) == set(result["after"]))
for name, before in result["before"].items():
    after = result["after"][name]
    require(name + ".full_original_read", before["status"] == after["status"] == "READ_RETURNED")
    require(name + ".same_bytes", before["actual"] == after["actual"])
    require(name + ".same_identity", before["before"] == before["after_fd"] == before["after_path"]
            == after["before"] == after["after_fd"] == after["after_path"])
require("seven_roles", len(result["before"]) == 7)
for name, row in result["use"].items():
    label = "input" if name == "input" else "source:" + name + ".py"
    require(name + ".actual_use", row["status"] == "READ_RETURNED"
            and row["actual"] == result["before"][label]["actual"])
require("four_use_roles", len(result["use"]) == 4)
work = result["work"]
expected = {"solve_entered": 7, "solve_returned": 5, "expected_refusals": 2,
            "completed_grid": 323, "entered_grid": 324, "solver_isqrt_returned": 5,
            "reference_isqrt_returned": 2, "total_isqrt_returned": 7}
require("all_counts", all(work[k] == v for k, v in expected.items()))
require("original_checks", len(work["checks"]) == work["checks_attempted"] == work["checks_passed"] == 1781
        and all(x["passed"] is True for x in work["checks"]))
require("radicands", work["unique_radicands"] == [F(1), F(17, 16), F(29, 25), F(31, 25)])
require("no_physical_provider_calls", all(work[k] == 0 for k in
        ("model_calls", "provider_calls", "h_calls", "hia_calls", "old_qualification_replays")))
summaries = []
for row in work["calls"]:
    label = row["id"]
    if row["status"] == "EXPECTED_REFUSAL":
        require(label + ".no_return", "result" not in row and "returned_result" not in row["journal"])
        require(label + ".original_error", row["exception"]["type"] == "ValueError")
        summaries.append({"id": label, "status": row["status"], "exception": row["exception"],
                          "completed_grid": len(row["journal"].get("grid_points", []))})
        continue
    r = row["result"]
    require(label + ".independent_point_count",
            len(r["grid_points"]) == len(row["independent_reference"]["grid"]))
    for i, (candidate, reference) in enumerate(zip(r["grid_points"], row["independent_reference"]["grid"])):
        require(label + ".saved_grid." + str(i), candidate["G"] == reference["G"]
                and (candidate["eta"], candidate["lambda"]) == (reference["eta"], reference["lambda"]))
    for k, rr in enumerate(row["journal"]["root_calls"]):
        n, d, integer = rr["scaled_numerator"], rr["denominator"], rr["returned_isqrt"]
        require(label + ".root." + str(k), integer * integer * d <= n < (integer + 1) ** 2 * d)
    lo, hi = r["J_band"]
    require(label + ".objective_order", r["global_lower"] <= r["global_upper"]
            and r["global_lower"] >= lo and r["selected"]["G"] <= hi)
    summaries.append({"id": label, "status": r["status"],
        "selected_policy": row["independent_reference"]["selected"]["selected_policy"],
        "grid_points": len(r["grid_points"]), "max_G": str(r["selected"]["G"]),
        "mesh": str(r["mesh_error"]), "J_lower": str(lo), "J_upper": str(hi),
        "global_lower": str(r["global_lower"]), "global_upper": str(r["global_upper"]),
        "regret_upper": str(r["selected_global_gap_upper"]),
        "checked_arithmetic_operations": r["arithmetic_operations"],
        "maximum_fraction_bits": r["maximum_fraction_bits"]})
for i, rr in enumerate(work["independent_roots"]):
    n, d, integer = rr["scaled_numerator"], rr["denominator"], rr["returned_isqrt"]
    require("independent_root." + str(i), integer * integer * d <= n < (integer + 1) ** 2 * d)
late = work["calls"][-1]["journal"]
require("late_refusal_prefix", len(late["grid_points"]) == 1
        and late["grid_points"][0]["G"] == 0 and late["active_point"]["lambda_index"] == 1
        and late["maximum_fraction_bits"] == 267)
rel = work["closed_relations"]
require("root_precommitment_diff", rel["root_R_minus_S"][0] > F(1, 250))
require("conditional_reversal_diff", rel["conditional_R_minus_S"][1] < -F(1, 50))
require("fixed_rho_consistency", rel["root_fixed_rho_difference"] == F(13, 1080)
        and rel["conditional_fixed_rho_difference"] == F(13, 540))
require("no_solver_import_after", "finite_terminal_control" not in sys.modules)
summary = {"schema": "hepta.fixed-seven.saved-original-review.v1", "status": "PASS",
    "actual_key": result["key"], "result_pin": pin((ROOT / "RESULT.json").read_bytes()),
    "elapsed_owner_ns": stdout["elapsed_ns"], "actual_counts": expected,
    "actual_qualification_checks": 1781, "actual_unique_radicands": 4,
    "reader_checks": len(checks), "cases": summaries,
    "saved_root_R_minus_S": [str(x) for x in rel["root_R_minus_S"]],
    "saved_conditional_R_minus_S": [str(x) for x in rel["conditional_R_minus_S"]],
    "candidate_imports": 0, "candidate_replays": 0,
    "outer_stream_scope": "Original complete combined exec tool stream; no separately recorded stdout/stderr file.",
    "claim_scope": "Declared finite history trees; no physical multimodal law or neural training admission."}
with (ROOT / "SAVED_ORIGINAL_REVIEW.json").open("x", encoding="utf-8") as fp:
    json.dump({"summary": summary, "checks": checks}, fp, sort_keys=True, indent=2)
    fp.write("\n")
print(json.dumps(summary, sort_keys=True))
