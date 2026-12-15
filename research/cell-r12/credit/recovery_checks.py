"""Independent arithmetic checks of v2 recovery; all receipts are artificial."""
import copy
import json
import sys
from fractions import Fraction as F
from pathlib import Path

from accounting import additional_development_bill, audit_bill
from analyze import NAMES, costs_for
from protocol import digest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plasticity"))
from merge import merge_audit


def fails(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("inconsistent physical accounting was accepted")


def run():
    caps = dict(zip(NAMES, costs_for("CartPole-v1", "metered").caps))
    trials = [dict(episode_id=f"fixture/{i}", comparison="fixed_author",
                   coin=i % 2, seed=i+100) for i in range(8)]
    plan = dict(trials=trials)

    def artifact(identity, start, stop, reported, complete=False):
        rows = copy.deepcopy(trials[start:start+reported])
        for i, row in enumerate(rows, start):
            q = dict.fromkeys(NAMES, 0)
            q.update(env_steps=i+1, value_madds=10*(i+1))
            row.update(op_counts=q, reward_01=float(F(i+1, 10)), seconds=float(i+1))
        return dict(phase="audit", complete=complete, execution_id=identity,
            elapsed_seconds=float(reported+1), result=dict(task="CartPole-v1", replicate=0,
                n_per_comparison=512, selection_sha256="fixture", plan_sha256="fixture",
                plan_total_trials=8, trial_interval=[start, stop], episode_operation_bounds=caps, rows=rows))

    empty, old, latest = (artifact("process-a", 0, 6, k) for k in (0, 2, 4))
    retry = artifact("process-b", 2, 8, 6, True)
    for row in retry["result"]["rows"]:
        row["seconds"] += 3.0
    merged, complete = merge_audit([old, retry, empty, latest], plan)
    merged["dispatch_plan"] = {r["episode_id"]: r for r in trials}
    assert complete and len(merged["rows"]) == 8
    bill = audit_bill(merged, "metered")
    # A reported 1+2+3+4; B reported 3+4+5+6+7+8. Two A tail
    # positions might also have consumed work, although all logical rows exist.
    assert bill["physical_counts_lower"]["env_steps"] == 43
    assert bill["physical_counts_upper"]["env_steps"] == 43+2*500
    assert bill["physical_counts_lower"]["value_madds"] == 430
    assert bill["physical_counts_upper"]["value_madds"] == 430+2*caps["value_madds"]
    assert bill["physical_execution_count"] == 2 and bill["duplicate_reported_rows"] == 2
    assert bill["missing_logical_trials"] == 0 and bill["unknown_attempt_tail_trials"] == 2
    assert bill["reported_duplicate_cost"] == F(7, 10000)+F(70, 10**8)
    assert bill["logical_once_cost_lower"] == F(36, 10000)+F(360, 10**8)
    assert bill["completion_without_new_failures_upper"] == bill["physical_cost_upper"]
    absent = [dict(execution_id="process-no-artifact", trial_interval=[0, 2],
                   launch_record_sha256=digest("fixture launch record"))]
    more = audit_bill(merged, "metered", unreported_executions=absent)
    assert more["physical_counts_lower"] == bill["physical_counts_lower"]
    assert more["physical_counts_upper"]["env_steps"] == 43+4*500
    assert more["physical_execution_count"] == 3 and more["unknown_attempt_tail_trials"] == 4
    free = audit_bill(merged, "free", unreported_executions=absent)
    assert free["physical_cost_lower"] == free["physical_cost_upper"] == 0
    assert free["physical_counts_upper"] == more["physical_counts_upper"]
    single = copy.deepcopy(latest["result"])
    single["dispatch_plan"] = merged["dispatch_plan"]
    single_bill = audit_bill(single, "metered", dict(execution_id="process-a"))
    assert single_bill["physical_counts_lower"]["env_steps"] == 10
    assert single_bill["physical_counts_upper"]["env_steps"] == 1010
    assert single_bill["missing_logical_trials"] == 4
    tariff = costs_for("CartPole-v1", "metered")
    assert (single_bill["completion_without_new_failures_upper"]-single_bill["physical_cost_upper"]
            == 4*tariff.bill(tariff.caps))
    changed = copy.deepcopy(retry)
    changed["result"]["rows"][0]["reward_01"] += .01
    fails(lambda: merge_audit([latest, changed], plan))
    changed = copy.deepcopy(retry)
    changed["result"]["rows"][0]["coin"] ^= 1
    fails(lambda: merge_audit([latest, changed], plan))
    changed = copy.deepcopy(old)
    changed["result"]["rows"][0]["op_counts"]["env_steps"] += 1
    fails(lambda: merge_audit([changed, latest], plan))
    invalid = copy.deepcopy(merged)
    invalid["physical_cost_upper"]["env_steps"] -= 1
    fails(lambda: audit_bill(invalid, "metered"))
    invalid = copy.deepcopy(merged)
    invalid["physical_executions"].append(copy.deepcopy(invalid["physical_executions"][0]))
    fails(lambda: audit_bill(invalid, "metered"))
    invalid = copy.deepcopy(merged)
    invalid["episode_operation_bounds"]["env_steps"] += 1
    fails(lambda: audit_bill(invalid, "metered"))
    duplicate = [dict(absent[0], execution_id="process-a")]
    fails(lambda: audit_bill(merged, "metered", unreported_executions=duplicate))
    zeros = dict.fromkeys(NAMES, 0)
    upper = dict(zeros, env_steps=100)
    training = [dict(execution_id="failed-training", launch_record_sha256=digest("training launch"),
                     physical_cost_lower=zeros, physical_cost_upper=upper)]
    d = additional_development_bill(training, "CartPole-v1", "metered")
    assert d["physical_cost_lower"] == 0 and d["physical_cost_upper"] == F(1, 100)
    fails(lambda: additional_development_bill(training+training, "CartPole-v1", "metered"))
    return dict(fixture_not_an_experiment=True, checks_passed=True, logical_trials=8,
        known_physical_rows=10, actual_reported_env_steps=43, unique_env_steps=36,
        known_duplicate_env_steps=7, unknown_tail_cap_env_steps=1000,
        extra_unreported_process_cap_env_steps=1000, declined_inconsistencies=8)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
