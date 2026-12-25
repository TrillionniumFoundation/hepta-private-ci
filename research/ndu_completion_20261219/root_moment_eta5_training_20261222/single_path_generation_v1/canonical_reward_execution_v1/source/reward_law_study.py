"""Six pre-fixed saved-output folds and two same-context comparisons; no network."""
import json
import time
import interval_math as im
from canonical_reward_math import (PROFILE, CAPS, EXP_COUNTS, need, new_work)
from canonical_reward_fold import score_group
from canonical_reward_compare import compare_contexts, new_compare_work
from reward_law_inputs import ORDER, CONTEXTS, LAW_NAMES


def new_record():
    return dict(schema="hepta.canonical-reward.study.v1", profile=PROFILE,
        completed=False, passed=False, first_error=None, groups=[], comparisons=[],
        decode=dict(archives=[], members=0, reserved_bytes=0, returned_bytes=0),
        data_join=None, targets=[], archive_binding_hash_bytes=0,
        target_copy_bytes_reserved=0, target_copy_bytes_returned=0,
        target_hash_bytes_reserved=0, target_hash_bytes_returned=0,
        target_float_hex_exports_reserved=0, target_float_hex_exports_returned=0,
        interval_delta={}, totals=None,
        new_network_forwards=0, new_reverse_calls=0, new_training_updates=0, new_LP=0,
        new_random_draws=0, new_CE_log=0, new_host_exp_log=0,
        reward_moment_exp_expected=1920, inherited_network_nonlinear_operations_are_not_zero=True,
        original_30_strict_verdict=dict(passed=8, cases=30, changed=False),
        original_3234_gate_transfer=None, full_P1078_C512_certificate=None,
        complete_physical_prices=None, decoder_equivalence=None,
        scope="Two previously observed training rows, exact-formula saved-word reward and linear MAC only.")


def totals(record):
    work = [g["work"] for g in record["groups"] if g["work"] is not None]
    result = {phase: {key: sum(w[phase][key] for w in work) for key in CAPS}
              for phase in ("attempted", "returned")}
    result["score_instances"] = len(work)
    result["score_completed"] = sum(w["completed"] for w in work)
    result["reward_moment_exp_started"] = sum(w["reward_moment_exp_started"] for w in work)
    result["reward_moment_exp_returned"] = sum(w["reward_moment_exp_returned"] for w in work)
    result["positive_leaves"] = sum(w["positive_leaves"] for w in work)
    result["comparison_expression_units_reserved"] = sum(
        r["work"]["integer_expression_units_reserved"] for r in record["comparisons"]
        if r["work"] is not None)
    need(len(work) <= 6 and all(result["attempted"][k] <= 6 * CAPS[k] for k in CAPS)
         and result["comparison_expression_units_reserved"] <= 57344,
         "whole_fixed_six_fold_work")
    return result


def run(raw, targets, plan, record, deadline):
    need(type(targets) is list and len(targets) == 2 and record["targets"] == targets,
         "prepared_original_two_targets")
    record["groups"] = [dict(name=name, status="not_run", result=None, work=None, error=None)
                        for name in LAW_NAMES]
    record["comparisons"] = [dict(candidate=name, status="not_run", result=None, work=None, error=None)
                             for name in ORDER[1:]]
    before = dict(im.COUNTS)
    try:
        for position, row in enumerate(record["groups"]):
            need(time.monotonic() < deadline, "fixed_fold_deadline")
            row["status"], row["work"] = "started", new_work()
            target = targets[position % 2]
            try:
                group = json.loads(raw[row["name"]])
                need((group["policy"], group["index"], group["identity"]) ==
                     (ORDER[position // 2], target["index"], target["identity"]),
                     "actual_law_name_policy_and_target_join")
                binding = dict(law_sha256=plan["canonical"]["artifacts"][row["name"]]["sha256"],
                    canonical_freeze_sha256=plan["canonical"]["source_freeze"]["sha256"],
                    input_archive_sha256=plan["data_files"]["train"]["sha256"],
                    public_sha256=target["public"]["sha256"], target_sha256=target["target_f64"]["sha256"],
                    label_sha256=target["label_pin"]["sha256"], index=target["index"], identity=target["identity"])
                row["result"] = score_group(group, target["target_hex"], target["label"],
                    binding, work=row["work"], deadline=deadline)
                need(row["result"]["positive_leaves"] == 320
                     and row["work"]["attempted"] == row["work"]["returned"] == plan["per_law_normal"],
                     "all_320_actual_outputs_and_exact_work")
                row["status"] = "complete"
            except BaseException as error:
                row["status"] = "failed"
                row["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
                raise
        baseline = [r["result"] for r in record["groups"][:2]]
        for position, row in enumerate(record["comparisons"]):
            row["status"], row["work"] = "started", new_compare_work()
            try:
                candidate = [r["result"] for r in record["groups"][2+2*position:4+2*position]]
                row["result"] = compare_contexts(baseline, candidate, [identity for _, identity in CONTEXTS],
                                                work=row["work"], deadline=deadline)
                row["status"] = "complete"
            except BaseException as error:
                row["status"] = "failed"
                row["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
                raise
        record["totals"] = totals(record)
        need(record["totals"]["score_completed"] == 6
             and record["totals"]["reward_moment_exp_started"]
                 == record["totals"]["reward_moment_exp_returned"] == 1920
             and record["totals"]["comparison_expression_units_reserved"] == 57344,
             "complete_six_actual_fold_and_two_fixed_comparisons")
        record["completed"] = True
    except BaseException as error:
        if record["first_error"] is None:
            record["first_error"] = dict(type=type(error).__name__, message=str(error)[:2000])
        raise
    finally:
        keys = set(before) | set(im.COUNTS)
        record["interval_delta"] = {k: im.COUNTS.get(k, 0) - before.get(k, 0) for k in keys
            if im.COUNTS.get(k, 0) != before.get(k, 0)}
        record["totals"] = totals(record)
    need(record["interval_delta"] == {k: 1920*v for k, v in EXP_COUNTS.items()},
         "all_actual_interval_operations_counted")
    record["passed"] = True
    return record


def summary(record):
    result = {k: v for k, v in record.items() if k not in ("groups", "comparisons")}
    result["groups"] = []
    for row in record["groups"]:
        item = {k: v for k, v in row.items() if k != "result"}
        item["result"] = None if row["result"] is None else {
            k: v for k, v in row["result"].items() if k != "leaves"}
        result["groups"].append(item)
    result["comparisons"] = record["comparisons"]
    result["mathematical_measurement_complete"] = record["passed"]
    result["favorable_outcome_required_for_execution_success"] = False
    return result
