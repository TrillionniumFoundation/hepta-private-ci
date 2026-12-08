"""Post hoc arithmetic on immutable observations; never import or run a candidate."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time


ROOT = Path(__file__).resolve().parent
RAW = ROOT / "execution-v1"
ARMS = ("adaptive_memory", "frozen_memory", "no_history", "public_analysis")


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def analyze():
    index_bytes = (ROOT / "READONLY-INDEX.json").read_bytes()
    assert sha(index_bytes) == "9619fef33c58ea2b1594f4d1d922e57d9325348b5762ee5e0425c6a38449cf2c"
    index = json.loads(index_bytes)
    original = {}
    for name, expected in index["originals"].items():
        data = (RAW / name).read_bytes()
        assert len(data) == expected["bytes"] and sha(data) == expected["sha256"]
        original[name] = json.loads(data)
    assert len(original) == 320
    total = original["RESULT.json"]
    assert total["comparison"]["predeclared_primary"] == "NULL_IN_THIS_DEV_COHORT"
    assert total["actual_solve_invocations"] == 320 and total["unknown_declared_stage_results"] == 0
    policy = ROOT.parents[2] / "experiments/verification_cell_verify1/continual_software_policy.py"
    assert sha(policy.read_bytes()) == original["PLAN.json"]["sources"]["continual_software_policy.py"]
    tasks, rows = [], []
    for number in range(16):
        task_id = f"task_{number:02d}"
        choices = original[task_id + "-CHOICES.json"]["choices"]
        result = original[task_id + "-RESULT.json"]
        current = {r["candidate_id"]: r for r in choices["adaptive_memory"]["candidates"]}
        outcomes = {}
        for stage in ("probe", "full"):
            admission = original[f"{task_id}-{stage}-ADMISSION.json"]
            assert admission["admitted_complete_child"] and admission["unknown_reason"] is None
            for candidate_index, observed in enumerate(admission["observations"]):
                receipt, candidate_id = observed["receipt"], observed["candidate_id"]
                assert sha(encoded(receipt)) == observed["receipt_content_sha256"]
                assert sha(encoded(receipt["public"])) == candidate_id
                expected_operation = index["originals"][f"{task_id}-{stage}-C{candidate_index}-ATTEMPT.json"]["sha256"]
                assert receipt["operation_id"] == receipt["origin"]["attempt_sha256"] == expected_operation
                assert receipt["origin"]["execution_receipt_sha256"] == index["originals"][f"{task_id}-{stage}-EXECUTION.json"]["sha256"]
                checks = receipt["checks"]
                assert len(checks) == (2 if stage == "probe" else 8)
                assert all(c["kind"] == "returned" for c in checks)
                failure = any(c["actual"] != c["expected"] for c in checks)
                if stage == "probe":
                    assert current[candidate_id]["probe_failure"] == failure
                    assert current[candidate_id]["probe_unknown"] is False
                else:
                    outcomes[candidate_id] = dict(failure=failure, wrong_points=sum(c["actual"] != c["expected"] for c in checks))
                    rows.append(dict(task=number, task_id=task_id, operation_id=receipt["operation_id"],
                        feature=current[candidate_id]["feature_sha256"], failure=failure, candidate_id=candidate_id,
                        event_sha256=sha(encoded(receipt["event"])), receipt_sha256=sha(encoded(receipt))))
        for arm in ARMS:
            assert [(r["candidate_id"], r["feature_sha256"], r["probe_failure"]) for r in choices[arm]["candidates"]] == [
                (r["candidate_id"], r["feature_sha256"], r["probe_failure"]) for r in current.values()]
            selected = choices[arm]["candidate_id"]
            assert result["selected"][arm]["result"] == ("failure" if outcomes[selected]["failure"] else "pass")
            eligible = rows if arm == "adaptive_memory" else [r for r in rows if r["task"] < 4] if arm == "frozen_memory" else []
            assert result["trained_operations_after"][arm] == [r["operation_id"] for r in eligible]
        tasks.append(dict(task_id=task_id, phase=result["phase"], candidates=list(current.values()),
            actual=choices, outcomes=outcomes))
    assert len(rows) == len({r["operation_id"] for r in rows}) == 32

    def replay(allowed, compare_arm=None):
        decisions = []
        for number, task in enumerate(tasks):
            past = [r for r in rows if r["task"] < number and r["operation_id"] in allowed]
            scores = []
            for candidate in task["candidates"]:
                support = [r for r in past if r["feature"] == candidate["feature_sha256"]]
                count, errors = len(support), sum(r["failure"] for r in support)
                score = Fraction(errors + 1, count + 2)
                scores.append((candidate["probe_failure"], score, candidate["candidate_id"]))
                if compare_arm:
                    logged = next(r for r in task["actual"][compare_arm]["candidates"] if r["candidate_id"] == candidate["candidate_id"])
                    assert logged["training_support"] == dict(count=count, errors=errors)
                    assert logged["score"] == float(score)
            selected = min(scores)[2]
            if compare_arm:
                assert selected == task["actual"][compare_arm]["candidate_id"]
                expected_support = [{k: r[k] for k in ("operation_id", "event_sha256", "receipt_sha256")} for r in past]
                assert task["actual"][compare_arm]["source_event_support"] == expected_support
            decisions.append(dict(task_id=task["task_id"], selected=selected, **task["outcomes"][selected]))
        return decisions

    all_operations = {r["operation_id"] for r in rows}
    actual = replay(all_operations, "adaptive_memory")
    frozen = replay({r["operation_id"] for r in rows if r["task"] < 4}, "frozen_memory")
    no_history = replay(set(), "no_history")

    def comparison(decisions):
        changed = []
        for baseline, alternative in zip(actual, decisions, strict=True):
            if baseline["selected"] != alternative["selected"]:
                changed.append(dict(task_id=baseline["task_id"], actual=baseline, alternative=alternative))
        return dict(changed_decisions=changed, changed_count=len(changed),
            failures=sum(r["failure"] for r in decisions), counterfactual_inference_cpu_ns=None,
            counterfactual_environment_executions=0)

    omissions = []
    for row in rows:
        omissions.append(dict(operation=row, **comparison(replay(all_operations - {row["operation_id"]}))))
    frozen_after_first_new = comparison(replay({r["operation_id"] for r in rows if r["task"] <= 4}))
    omit_first_new = comparison(replay({r["operation_id"] for r in rows if r["task"] != 4}))
    all_postseed_removed = comparison(frozen)
    actual_difference = comparison(no_history)
    same_selected = [task["task_id"] for task in tasks if task["actual"]["adaptive_memory"]["candidate_id"] == task["actual"]["frozen_memory"]["candidate_id"]]
    new_family = [dict(task_id=t["task_id"], phase=t["phase"],
        all_probes_no_observed_failure=all(not c["probe_failure"] for c in t["candidates"]),
        no_history_public_sha_winner=t["actual"]["no_history"]["candidate_id"],
        no_history_full_event=t["outcomes"][t["actual"]["no_history"]["candidate_id"]])
        for t in tasks if t["phase"] in ("adapt_new", "transfer_new")]
    own_cost = total["arm_costs"]
    return dict(schema="hepta.continual-software-posthoc-readonly-attribution.v1",
        evidence_commit="7c262db082b8bbb374c442847f3c6137cdd152fb", readonly_index_sha256=sha(index_bytes),
        original_result_sha256=index["result_sha256"], audited_original_files=320,
        method="rational recomputation of logged feature-count ranking on actual pre-choice information; no candidate parsing or execution",
        eligibility="both candidate full-event outputs were actually acquired regardless of choice; only prior tasks supply count rows",
        limitations=["post hoc algorithmic ablation, not randomized prospective causal credit", "no future-task or population claim", "alternative timing unmeasured"],
        exact_actual_reproduction=dict(arms=3, tasks_each=16, counts_scores_choices_original_event_lineage=True),
        actual_adaptive_vs_frozen_same_selection_tasks=same_selected,
        postseed_updates_removed=all_postseed_removed, no_history_comparison=actual_difference,
        frozen_after_first_new_task=frozen_after_first_new, first_new_task_pair_removed=omit_first_new,
        leave_one_training_record_out=omissions,
        individually_necessary_records_for_any_observed_selection=sum(r["changed_count"] > 0 for r in omissions),
        adaptive_full_event_training_records=32, actual_new_family_probe_and_tie_diagnosis=new_family,
        static_control=dict(candidate_domain_interpretations=256, scalar_node_visits=1280,
            total_inference_cpu_ns=own_cost["public_analysis"]["inference_cpu_ns"],
            static_interpreter_only_cpu_ns=None,
            observed_difference_from_no_history_cpu_ns=own_cost["public_analysis"]["inference_cpu_ns"]-own_cost["no_history"]["inference_cpu_ns"],
            difference_is_not_isolated_causal_timing=True),
        predeclared_primary_unchanged=total["comparison"]["predeclared_primary"],
        additional_candidate_executions=0, additional_candidate_static_interpretations=0,
        additional_state_workers=0, additional_learning_updates=0, independent_science_n=0,
        qualified_risk=None, native_authority=False, adoption_status="NO_ADOPTION")


if __name__ == "__main__":
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = analyze()
    result["analysis_cost_before_serialization"] = dict(wall_ns=time.perf_counter_ns()-wall, cpu_ns=time.process_time_ns()-cpu)
    result["analysis_source_sha256"] = sha(Path(__file__).read_bytes())
    data = encoded(result) + b"\n"
    with (ROOT / "READONLY-ATTRIBUTION.json").open("xb") as stream:
        stream.write(data)
    print(json.dumps({k: result[k] for k in ("exact_actual_reproduction", "individually_necessary_records_for_any_observed_selection", "frozen_after_first_new_task", "first_new_task_pair_removed", "postseed_updates_removed", "analysis_cost_before_serialization")}))
