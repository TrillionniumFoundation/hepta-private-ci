"""Paired reused-development comparisons: virtual versus physical feature and fixed static."""
import numpy as np

from virtual_control import (BUDGETS, DYNAMIC, FEES, POLICIES, PRIMARY_FEE, ROUTES, SEEDS,
                             actor_cost, complete_menu_budget, cost_of_route, feasible)
from common_virtual import (STAGE_HASHES, arguments, manifest, read_json, read_npz, sha,
                            verify_freeze, verify_manifest, write_json, write_npz)
from score_laws import cell_key
from analyze import distribution, envelope


def analyze(args, freeze):
    verify_manifest(args.scores, "law_scores", freeze)
    sampled = verify_manifest(args.paths, "path_scores", freeze)
    if sampled["law_scores_manifest_sha256"] != sha(args.scores / "manifest.json"):
        raise ValueError("Sampled/exact source binding")
    selection = read_json(args.baseline / "law_scores/selection.json")
    if sha(args.scores / "selection.json") != sha(args.baseline / "law_scores/selection.json"):
        raise ValueError("The retained static selection changed")
    rows = read_json(args.scores / "summary.json")["rows"]
    args.output.mkdir(parents=True, exist_ok=False)
    comparisons, pooled, transitions, differences = [], [], [], {}
    full_menu_cells, same_menu_transitions = 0, 0
    for split in ("train", "validation"):
        current = {seed: read_npz(args.scores / f"{split}_{seed}.npz") for seed in SEEDS}
        previous = {seed: read_npz(args.baseline / "law_scores" / f"{split}_{seed}.npz") for seed in SEEDS}
        ids = current[SEEDS[0]]["id"]
        if any(not np.array_equal(table[seed]["id"], ids) for table in (current, previous) for seed in SEEDS):
            raise ValueError("Paired fixed input identity/order")
        differences[split + "::id"] = ids
        for budget in BUDGETS:
            for policy in DYNAMIC:
                for fee in FEES:
                    collected = {"original_coordinate": [], "selected_static": []}
                    for seed in SEEDS:
                        choice = selection["choices"][str(budget)][str(seed)][str(fee)]
                        for comparator in collected:
                            row = dict(split=split, seed=seed, budget=budget, policy=policy, fee=fee,
                                comparator=comparator, status="no_complete_path", delta_G=None, delta_macs=None, delta_J=None)
                            if feasible(policy, budget):
                                other = policy if comparator == "original_coordinate" else choice["policy"]
                                source = previous[seed]
                                dg = current[seed][cell_key(budget, policy, "G")] - source[cell_key(budget, other, "G")]
                                dc = current[seed][cell_key(budget, policy, "macs")] - source[cell_key(budget, other, "macs")]
                                dj = dg - fee * dc
                                row.update(status="complete", reference_policy=other,
                                    delta_G=distribution(dg), delta_macs=distribution(dc), delta_J=distribution(dj))
                                collected[comparator].append(dj)
                            comparisons.append(row)
                    for comparator, values in collected.items():
                        if values:
                            if len(values) != len(SEEDS):
                                raise AssertionError("Feasibility changed across seeds")
                            mean = np.mean(values, axis=0)
                            pooled.append(dict(split=split, budget=budget, policy=policy, fee=fee,
                                comparator=comparator, aggregation="same-input mean of three fixed seeds", delta_J=distribution(mean)))
                            if fee == PRIMARY_FEE:
                                differences[f"{split}::{budget}::{policy}::{comparator}"] = mean
        for seed in SEEDS:
            for policy in DYNAMIC:
                for budget in BUDGETS:
                    if budget >= complete_menu_budget(policy):
                        for field in ("G", "macs", "accuracy", "weighted_mse", "routes"):
                            if not np.array_equal(current[seed][cell_key(budget, policy, field)],
                                                  previous[seed][cell_key(18000, policy, field)]):
                                raise AssertionError("Complete-menu expected metrics differ from old 18k")
                        full_menu_cells += 1
                for left, right in zip(BUDGETS[:-1], BUDGETS[1:]):
                    if not (feasible(policy, left) and feasible(policy, right)):
                        continue
                    menus = [[route for route in ROUTES if cost_of_route(route, actor_cost(policy)) <= b]
                             for b in (left, right)]
                    dg = current[seed][cell_key(right, policy, "G")] - current[seed][cell_key(left, policy, "G")]
                    dc = current[seed][cell_key(right, policy, "macs")] - current[seed][cell_key(left, policy, "macs")]
                    if menus[0] == menus[1]:
                        for field in ("G", "macs", "accuracy", "weighted_mse", "routes"):
                            if not np.array_equal(current[seed][cell_key(left, policy, field)],
                                                  current[seed][cell_key(right, policy, field)]):
                                raise AssertionError("Equal physical dynamic menus changed a virtual-coordinate law metric")
                        same_menu_transitions += 1
                    transitions.append(dict(split=split, seed=seed, policy=policy, from_budget=left, to_budget=right,
                        dynamic_menu_changed=menus[0] != menus[1], delta_G=distribution(dg), delta_macs=distribution(dc),
                        delta_J_primary=distribution(dg - PRIMARY_FEE * dc),
                        reference_is_own_absolute_value=True, static_comparator_can_change_separately=True))
    frontiers = []
    for budget in BUDGETS:
        for seed in SEEDS:
            candidates = [row for policy in POLICIES for row in rows if row["split"] == "validation"
                and row["seed"] == seed and row["budget"] == budget and row["policy"] == policy and row["status"] == "complete"]
            frontiers.append(dict(seed=seed, budget=budget, **envelope(candidates)))
    write_json(args.output / "comparisons.json", dict(per_seed=comparisons, input_mean_over_seeds=pooled))
    write_json(args.output / "budget_transitions.json", dict(rows=transitions, negative_outcomes_retained=True,
        exact_same_menu_metric_equalities=same_menu_transitions, complete_menu_18k_metric_equalities=full_menu_cells))
    write_json(args.output / "price_envelopes.json", dict(rows=frontiers, price_is_rescoring_only=True,
        fixed_budget_fixed_candidate_mean_lines_only=True, reused_validation_selection=True, new_generalization=False))
    write_npz(args.output / "primary_delta_J.npz", **differences)
    sample_summary = read_json(args.paths / "summary.json")
    dynamic_rows = [row for row in rows if row["policy"] in DYNAMIC]
    completed = [row for row in dynamic_rows if row["status"] == "complete"]
    input_laws = sum(row["n"] for row in completed)
    if (len(dynamic_rows), len(completed), input_laws, sample_summary["new_actual_dynamic_paths"]) != (588, 498, 357813, 37695):
        raise AssertionError("The retained diagnostic schedule is incomplete")
    summary = dict(source_freeze_sha256=freeze, training_updates=0, new_samples=0, raw_targets_read=False,
        reused_inputs=dict(train=1078, validation=359), feature_coordinate="(18000 - spent) / 18000",
        physical_budget_controls_admission_mask_and_stop=True, exact_terminal_leaves=320,
        dynamic_law_cells=len(dynamic_rows), complete_dynamic_law_cells=len(completed),
        unavailable_dynamic_law_cells=len(dynamic_rows) - len(completed),
        new_dynamic_policy_input_laws=input_laws, new_terminal_mass_entries=input_laws * 320,
        actual_new_dynamic_paths=sample_summary["new_actual_dynamic_paths"], original_static_paths_reused=14001,
        new_static_paths=0, complete_menu_18k_metric_equalities=full_menu_cells,
        same_menu_transition_metric_equalities=same_menu_transitions,
        uncertainty_interval=None, latency_or_full_execution_cost_claim=False)
    write_json(args.output / "summary.json", summary)
    lines = ["# 虚拟预算坐标诊断：固定模型，真实预算屏蔽", "",
        "只复用旧 train/validation；所有参数冻结。下表为三 seed 同输入均值再对输入取均值的精确期望 ΔJ。",
        "价格 5e-6/MAC；比较 old-coordinate 与旧验证集固定选择的 static，不是新的泛化估计。", "",
        "| B | train: pre − old | validation: pre − old | validation: pre − static |",
        "|---:|---:|---:|---:|"]
    for budget in BUDGETS:
        cells = []
        for split, comparator in (("train", "original_coordinate"), ("validation", "original_coordinate"),
                                  ("validation", "selected_static")):
            key = f"{split}::{budget}::pre_confidence::{comparator}"
            cells.append(f"{differences[key].mean():+.12f}" if key in differences else "动态请求不可完成")
        lines.append(f"| {budget} | {' | '.join(cells)} |")
    lines += ["", "完整菜单域与旧18k的共同科学字段逐项核验；物理预算和新增注记不要求相同。",
              "同动态菜单内自身绝对值不变不代表相对static差不变；static可在其它预算阈值升级。",
              "菜单扩大不保证固定贪心策略的质量或效用增加；全部负值与拒绝保留。",
              "37,695条新动态采样路径不替代320叶精确期望；14,001条static仅引用旧原件。",
              "Linear MAC不含新增Python分派/验证等非Linear工作；本实验不转移或新增延迟结论。", ""]
    with (args.output / "SUMMARY_ZH.md").open("x") as handle:
        handle.write("\n".join(lines))
    manifest(args.output, "analysis", freeze, law_scores_manifest_sha256=sha(args.scores / "manifest.json"),
        path_scores_manifest_sha256=sha(args.paths / "manifest.json"),
        original_law_scores_manifest_sha256=STAGE_HASHES["law_scores"], raw_targets_read=False, raw_targets_hashed=False)


if __name__ == "__main__":
    args = arguments(__doc__)
    freeze = verify_freeze(args)
    analyze(args, freeze)
    if verify_freeze(args) != freeze:
        raise ValueError("Frozen identities changed during analysis")
