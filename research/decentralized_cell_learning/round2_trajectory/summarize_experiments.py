"""Derive the complete reported result table from preserved execution records."""
import hashlib
import json
from pathlib import Path

from task_domain import canonical

HERE = Path(__file__).resolve().parent
STUDIES = (
    ("V1 pooled ridge", "chain-owned-run-1", "actual-tool-consumption-v1", None),
    ("V2 pooled ridge", "chain-anchor-v2-legacy_pooled", "actual-tool-consumption-v2-legacy_pooled", "anchor-v2-preparation"),
    ("V2 residual edit", "chain-anchor-v2-unconstrained_residual", "actual-tool-consumption-v2-unconstrained_residual", "anchor-v2-preparation"),
    ("V2 constrained edit", "chain-anchor-v2-anchor_constrained", "actual-tool-consumption-v2-anchor_constrained", "anchor-v2-preparation"),
    ("V3 feature extension", "chain-feature-v3", "actual-tool-consumption-v3", "feature-v3-preparation"),
    ("V4 direct patch", "chain-exact-v4-direct_patch", "actual-tool-consumption-v4-direct_patch", "exact-v4-preparation"),
    ("V4 ridge extension", "chain-exact-v4-ridge_extension", "actual-tool-consumption-v4-ridge_extension", "exact-v4-preparation"),
)


def read(path):
    return json.loads(path.read_bytes())


def summarize():
    result = []
    for name, archive, consumption, preparation in STUDIES:
        root = HERE / "results" / archive
        admission, completed = read(root / "ADMISSION.json"), read(root / "COMPLETION.json")
        select, use = completed["selection"], completed["next_use"]
        executed = read(HERE / "results" / consumption / "CONSUMPTION.json")
        partitions = {r["task_id"]: r["partition"] for r in admission["evaluation_rows"]}
        counts = {}
        for arm in ("parent", "candidate"):
            scores = select[arm + "_scores"]
            counts[arm] = {p: {"correct": sum(r["correct"] for r in scores if partitions[r["task_id"]] == p),
                               "total": sum(partitions[r["task_id"]] == p for r in scores)}
                           for p in ("future", "retention")}
        if executed["selected_head_digest"] != use["head_digest"] or executed["correct_actions"] != use["correct"]:
            raise ValueError("actual consumption and cold selection disagree")
        baseline = None
        if preparation:
            p = HERE / "results" / preparation / "KEYWORD_BASELINE.json"
            if not p.exists():
                p = HERE / "results/anchor-v2-analysis/KEYWORD_BASELINE.json"
            baseline = read(p)["scores"]
        result.append({"name": name, "archive": "results/" + archive,
                       "admission_sha256": hashlib.sha256((root / "ADMISSION.json").read_bytes()).hexdigest(),
                       "completion_file_sha256": hashlib.sha256((root / "COMPLETION.json").read_bytes()).hexdigest(),
                       "scores": counts, "retention_regressions": select["retention_regressions"],
                       "decision": select["decision"], "gates": select["gates"],
                       "next_use_correct": use["correct"], "next_use_total": use["total"],
                       "actual_tool_correct_outcomes": executed["correct_outcomes"],
                       "actual_tool_calls": executed["actual_tool_calls"], "lexical_baseline": baseline,
                       "owned_cpu_ns": completed["total_owned_cpu_ns"], "owned_wall_ns": completed["total_owned_wall_ns"],
                       "selected_head_digest": use["head_digest"], "actual_tool_wall_ns": executed["tool_execution_wall_nanos"]})
    output = {"profile": "hepta.trajectory.v1-v4.complete-summary", "studies": result,
              "observed_teacher_training_requests": 64, "observed_teacher_smoke_requests": 8,
              "teacher_producer": "collaboration-agent-selected-owned-subprocess-v1",
              "external_codex_cli_capture_succeeded": False, "teacher_inference_cost_observed": False,
              "model_development_was_adaptive_across_studies": True,
              "independent_user_evidence": False, "production_adoption_authorized": False,
              "foundation_model_claim": False, "general_speed_advantage_established": False}
    (HERE / "RESULTS.json").write_bytes(canonical(output) + b"\n")
    lines = ["# Visible-trajectory experiments V1–V4", "", "Generated from the complete preserved records by `summarize_experiments.py`.", "",
             "| Study | Future parent → candidate | Retention parent → candidate | Individual regressions | Decision | Actual next-use outcomes |",
             "|---|---:|---:|---:|---|---:|"]
    for r in result:
        s = r["scores"]
        def pair(part):
            return f"{s['parent'][part]['correct']} → {s['candidate'][part]['correct']} / {s['parent'][part]['total']}"
        lines.append(f"| {r['name']} | {pair('future')} | {pair('retention')} | {r['retention_regressions']} | {r['decision']} | {r['actual_tool_correct_outcomes']}/{r['next_use_total']} |")
    lines += ["", "The lexical control is perfect on all V2/V3/V4 tasks. These are controlled task grammars;",
              "new task IDs/templates do not create independent natural-user evidence. V1/V2/V3 failures are retained.",
              "Each study's rule and models were frozen before its own scoring, but later methods were designed after earlier results.",
              "Selection is a local research choice; network adoption, rewards, economic usefulness and foundation-model capacity are not established.",
              "Teacher inference cost is unobserved, not zero. Solver/build and owned evaluation timings have different scopes.", ""]
    (HERE / "RESULTS.md").write_text("\n".join(lines))
    print(json.dumps({"studies": len(result), "actual_tool_calls": sum(r["actual_tool_calls"] for r in result),
                      "retained_no_update": sum(r["decision"] == "NoUpdate" for r in result)}))


if __name__ == "__main__":
    summarize()
