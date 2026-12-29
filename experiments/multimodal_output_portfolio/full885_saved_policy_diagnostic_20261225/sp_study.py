"""Complete finite tables with a shared two-context menu, no fitting or LP."""
import importlib
from sp_contract import EXPECTED, MAX_EVENT_BYTES
from sp_consistency import baseline_check, comparisons
from sp_evaluate import aggregate, ce, evaluate, fresh_coefficients
from sp_tables import corner_tables, deterministic_tables, collision_groups, conflicts, current_conflicts, select

def diagnose(snapshots, baseline, journal):
    kernel = importlib.import_module("weighted_bernoulli")
    baseline_comparison = baseline_check(baseline, journal)
    summaries, total_contexts = [], 0
    for snapshot in snapshots:
        label, contexts = snapshot["label"], snapshot["contexts"]
        groups = collision_groups(contexts)
        original_conflicts = current_conflicts(contexts, groups)
        journal.event("information_constraints", {"snapshot": label, "groups": groups,
            "current_policy_conflicts": original_conflicts,
            "full400_only_is_not_complete_actor_information": True})
        if original_conflicts:
            raise ValueError("Original identical visible actor information has different policies")
        coefficients = fresh_coefficients(snapshot, kernel, journal)
        evaluations = {"current": [], "deterministic19": [[], []], "floor243": [[], []]}
        for index, context in enumerate(contexts):
            current = evaluate(context, coefficients[index], "current", None, kernel, journal, label, 0)
            evaluations["current"].append(current)
            total_contexts += 1
        check = comparisons(snapshot, evaluations["current"], journal)
        for mode, tables in (("deterministic19", deterministic_tables()), ("floor243", corner_tables())):
            for ordinal, table in enumerate(tables):
                for index, context in enumerate(contexts):
                    result = evaluate(context, coefficients[index], mode, table, kernel, journal, label, ordinal)
                    evaluations[mode][index].append(result)
                    total_contexts += 1
        journal.check(4 * MAX_EVENT_BYTES)
        current_values = aggregate(evaluations["current"])
        menu = [{"index": 0, "kind": "fixed_emit3", "ndu": baseline["ndu"], "ce": baseline["ce"],
                 "mean_work": 3., "information_valid": True, "conflicts": [],
                 "parameter_id": baseline["parameter_id"]},
                dict(current_values, index=1, kind="saved_current", information_valid=True, conflicts=[],
                     parameter_id=snapshot["parameter_id"])]
        for ordinal, table in enumerate(corner_tables()):
            combined = aggregate([evaluations["floor243"][i][ordinal] for i in range(2)])
            rejected = conflicts(table, groups)
            menu.append(dict(combined, index=ordinal + 2, kind="shared_floor_corner",
                table=table, information_valid=not rejected, conflicts=rejected,
                parameter_id=snapshot["parameter_id"], shared_NN_realizability_proved=False))
        for item in menu:
            item["ce_eligible"] = item["information_valid"] and item["ce"] >= baseline["ce"]
        journal.event("complete_shared_menu_before_selection", {"snapshot": label, "menu": menu,
            "baseline": baseline["ce"], "rule": "CE eligibility, then maximum NDU and lower fixed ordinal"})
        selected = select(menu, baseline["ce"])
        upper = {}
        for mode in ("deterministic19", "floor243"):
            best = [min(rows, key=lambda x: (-x["ndu"], x["ordinal"])) for rows in evaluations[mode]]
            upper[mode] = {"contexts": [{"context": i, "ordinal": x["ordinal"], "table": x["table"],
                "ndu": x["ndu"], "ce": x["ce"], "mean_work": x["mean_work"]} for i, x in enumerate(best)],
                "pooled": aggregate(best), "collision_constraints_relaxed": True,
                "meaning": "F64 numerical reference to an exact-real nodewise relaxation upper theorem",
                "certified_machine_upper_bound": False, "shared_NN_realizability_proved": False}
        result = {"snapshot": label, "parameter_id": snapshot["parameter_id"],
            "consistency": {k: v for k, v in check.items() if k != "comparisons"},
            "information_groups": groups, "menu": menu, "selected": selected,
            "independent_node_relaxations": upper,
            "filtered_corner_count": sum(not x["information_valid"] for x in menu[2:]),
            "filtered_menu_is_continuous_policy_upper_bound": False,
            "t0_lottery_or_LP_evaluated": False}
        journal.event("snapshot_completed", result)
        summaries.append(result)
    expected_calls = {k: EXPECTED[k] for k in ("coefficient_map", "implicit_bernoulli")}
    if (total_contexts != EXPECTED["context_policy_returns"]
            or any(journal.calls[name] != {"attempted": count, "returned": count, "retained": count}
                   for name, count in expected_calls.items())):
        raise AssertionError("Complete predeclared numerical matrix differs")
    return {"passed": True, "schema": "hepta.full885.saved-policy-diagnostic.v1",
        "snapshots": summaries, "baseline_consistency": baseline_comparison,
        "baseline_fixed": baseline, "context_policy_returns": total_contexts,
        "expected_calls": expected_calls, "actual_calls": journal.calls,
        "new_physical_calls": 0, "new_encoder_calls": 0, "new_head_calls": 0,
        "new_codec_calls": 0, "new_gradient_calls": 0, "new_training_updates": 0,
        "new_C0_calls_are_not_historical_recovery": True, "confirmation517_reads": 0,
        "data_scope": "same two already exposed synthetic development contexts",
        "heldout_or_generalization_claim": False,
        "source_preference_map_unchanged": True, "inference_cost_is_not_offline_enumeration_cost": True}
