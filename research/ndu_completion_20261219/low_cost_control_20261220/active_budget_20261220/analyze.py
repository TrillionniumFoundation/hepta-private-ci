"""Descriptive budget response and finite-policy price envelopes; no model updates."""
import numpy as np

from budget_control import (BUDGETS, FEES, PRIMARY_FEE, SEEDS, POLICIES, DYNAMIC,
                            ROUTES, actor_cost, cost_of_route, feasible)
from common import (arguments, manifest, read_json, read_npz, sha, verify_freeze,
                    verify_manifest, write_json, write_npz)
from score_laws import cell_key


def distribution(values):
    return dict(mean=float(values.mean()), minimum=float(values.min()), maximum=float(values.max()),
                negative=int(np.count_nonzero(values < 0)), zero=int(np.count_nonzero(values == 0)),
                positive=int(np.count_nonzero(values > 0)), n=len(values),
                quantiles={str(q): float(np.quantile(values, q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)})


def envelope(candidates):
    """Upper envelope of retained validation-mean affine score lines only."""
    if not candidates:
        return dict(status="no_complete_path", segments=[], grid=[])
    crossings = {FEES[0], FEES[-1]}
    for i, left in enumerate(candidates):
        for right in candidates[i + 1:]:
            difference = left["macs"] - right["macs"]
            if difference:
                fee = (left["G"] - right["G"]) / difference
                if FEES[0] < fee < FEES[-1]:
                    crossings.add(float(fee))
    points = sorted(crossings)
    segments = []
    for left, right in zip(points[:-1], points[1:]):
        fee = (left + right) / 2
        winner = max(candidates, key=lambda row: row["G"] - fee * row["macs"])
        if segments and segments[-1]["policy"] == winner["policy"]:
            segments[-1]["right_fee"] = right
        else:
            segments.append(dict(left_fee=left, right_fee=right, policy=winner["policy"],
                                 G=winner["G"], macs=winner["macs"]))
    grid = []
    for fee in FEES:
        winner = max(candidates, key=lambda row: row["G"] - fee * row["macs"])
        grid.append(dict(fee=fee, policy=winner["policy"], G=winner["G"], macs=winner["macs"],
                         utility=winner["G"] - fee * winner["macs"]))
    if any(a["macs"] + 1e-8 < b["macs"] for a, b in zip(grid[:-1], grid[1:])):
        raise AssertionError("A fixed finite upper envelope increased cost as price increased")
    return dict(status="complete", segments=segments, grid=grid, candidate_pair_crossings=points,
                ties_follow=list(POLICIES), global_control_optimum=False)


def analyze(args, freeze):
    verify_manifest(args.scores, "law_scores", freeze)
    sampled = verify_manifest(args.paths, "path_scores", freeze)
    if sampled["law_scores_manifest_sha256"] != sha(args.scores / "manifest.json"):
        raise ValueError("Sampled and exact-law identity mismatch")
    rows = read_json(args.scores / "summary.json")["rows"]
    selection = read_json(args.scores / "selection.json")
    args.output.mkdir(parents=True, exist_ok=False)
    comparisons, pooled, transitions, deltas = [], [], [], {}
    for split in ("train", "validation"):
        data = {seed: read_npz(args.scores / f"{split}_{seed}.npz") for seed in SEEDS}
        ids = data[SEEDS[0]]["id"]
        if any(not np.array_equal(data[seed]["id"], ids) for seed in SEEDS):
            raise ValueError("Seed outputs differ in input identity/order")
        deltas[split + "::id"] = ids
        for budget in BUDGETS:
            for policy in DYNAMIC:
                for fee in FEES:
                    mean_seeds = []
                    for seed in SEEDS:
                        selected = selection["choices"][str(budget)][str(seed)][str(fee)]
                        record = dict(split=split, seed=seed, budget=budget, policy=policy, fee=fee,
                                      status="no_complete_path", selected_static=None, delta_J=None,
                                      delta_G=None, delta_macs=None)
                        if feasible(policy, budget) and selected is not None:
                            reference = selected["policy"]
                            dg = data[seed][cell_key(budget, policy, "G")] - data[seed][cell_key(budget, reference, "G")]
                            dc = data[seed][cell_key(budget, policy, "macs")] - data[seed][cell_key(budget, reference, "macs")]
                            dj = dg - fee * dc
                            record.update(status="complete", selected_static=reference,
                                          delta_J=distribution(dj), delta_G=distribution(dg), delta_macs=distribution(dc))
                            mean_seeds.append(dj)
                        comparisons.append(record)
                    if mean_seeds:
                        if len(mean_seeds) != len(SEEDS):
                            raise AssertionError("Budget feasibility changed across seeds")
                        values = np.mean(mean_seeds, axis=0)
                        pooled.append(dict(split=split, budget=budget, policy=policy, fee=fee,
                                           seed_aggregation="mean of the same input over three fixed seeds",
                                           delta_J=distribution(values)))
                        if fee == PRIMARY_FEE:
                            deltas[f"{split}::{budget}::{policy}"] = values
        for seed in SEEDS:
            for policy in DYNAMIC:
                for left, right in zip(BUDGETS[:-1], BUDGETS[1:]):
                    if not (feasible(policy, left) and feasible(policy, right)):
                        continue
                    dg = data[seed][cell_key(right, policy, "G")] - data[seed][cell_key(left, policy, "G")]
                    dc = data[seed][cell_key(right, policy, "macs")] - data[seed][cell_key(left, policy, "macs")]
                    route_change = np.any(data[seed][cell_key(left, policy, "routes")] !=
                                          data[seed][cell_key(right, policy, "routes")], axis=1)
                    routes_left = [route for route in ROUTES if cost_of_route(route, actor_cost(policy)) <= left]
                    routes_right = [route for route in ROUTES if cost_of_route(route, actor_cost(policy)) <= right]
                    transitions.append(dict(split=split, seed=seed, policy=policy, from_budget=left,
                        to_budget=right, feasible_route_menu_changed=routes_left != routes_right,
                        route_law_changed_inputs=int(route_change.sum()), delta_G=distribution(dg),
                        delta_J_primary=distribution(dg - PRIMARY_FEE * dc), delta_macs=distribution(dc)))
    frontiers = []
    for budget in BUDGETS:
        for seed in SEEDS:
            candidates = [row for policy in POLICIES for row in rows if row["split"] == "validation"
                          and row["seed"] == seed and row["budget"] == budget and row["policy"] == policy
                          and row["status"] == "complete"]
            frontiers.append(dict(seed=seed, budget=budget, **envelope(candidates)))
    write_json(args.output / "comparisons.json", dict(per_seed=comparisons, input_mean_over_seeds=pooled))
    write_json(args.output / "budget_transitions.json", dict(rows=transitions, primary_fee=PRIMARY_FEE,
        learned_policy_need_not_be_monotone=True, negative_outcomes_retained=True))
    write_json(args.output / "price_envelopes.json", dict(rows=frontiers, price_is_rescoring_only=True,
        selection_on_reused_validation=True, no_claim_of_new_generalization=True))
    write_npz(args.output / "primary_delta_J.npz", **deltas)
    sample_summary = read_json(args.paths / "summary.json")
    summary = dict(source_freeze_sha256=freeze, training_updates=0, external_or_test_inputs_read=False,
        unique_preexisting_inputs=dict(train=1078, validation=359), seeds=list(SEEDS), budgets=list(BUDGETS),
        exact_law_leaves=320, law_cells=len(rows), unavailable_law_cells=sum(row["status"] != "complete" for row in rows),
        actual_sampled_paths=sample_summary["records"], sampled_and_expected_results_separate=True,
        primary_fee=PRIMARY_FEE, uncertainty_interval=None, output_coordinate="(B - spent) / 18000",
        dynamic_rejected_static_complete={policy: [b for b in BUDGETS if b >= 5792 and not feasible(policy, b)]
                                          for policy in DYNAMIC},
        scientific_claim="Frozen-policy mechanism diagnostic on reused development data")
    write_json(args.output / "summary.json", summary)
    lines = ["# 活动预算与价格诊断：冻结模型、零训练", "",
             "仅重复使用 1,078 个训练输入和 359 个验证输入；没有新增未见样本。",
             "下表为 320 叶期望值；静态路线按每个 seed、预算、价格在既有验证集可行集合内选择。",
             "ΔJ 是 pre_confidence 相对该静态比较者的三 seed 均值，费用为每 Linear MAC 5e-6。",
             "不同预算未重新训练；remaining 特征固定使用 (B−spent)/18000。", "",
             "Dynamic admission 必须容纳初始生成与首个 actor，不能在拒绝后假装免费 STOP。", "",
             "| B | 训练 ΔJ | 验证 ΔJ |", "|---:|---:|---:|"]
    for budget in BUDGETS:
        cells = []
        for split in ("train", "validation"):
            found = next((item for item in pooled if item["split"] == split and item["budget"] == budget
                          and item["policy"] == "pre_confidence" and item["fee"] == PRIMARY_FEE), None)
            cells.append(("所有配置不可完成" if budget < 5792 else "actor 拒绝；静态可完成")
                         if found is None else f"{found['delta_J']['mean']:+.12f}")
        lines.append(f"| {budget} | {cells[0]} | {cells[1]} |")
    lines.extend(["", f"真实单路径另执行 {sample_summary['records']:,} 条；抽样结果不替代完整期望分布。",
                  "所有不可完成预算、负收益、同一合法菜单内的行为变化均保留在 JSON 原件。",
                  "价格前沿仅是固定有限策略库的验证集描述性上包络，不是全局最优性证明，也不是新泛化证据。",
                  "Linear MAC 不包含激活、特征、抽样、验证、I/O 或硬件延迟；本诊断不声称速度提升。", ""])
    with (args.output / "SUMMARY_ZH.md").open("x") as handle:
        handle.write("\n".join(lines))
    manifest(args.output, "analysis", freeze, law_scores_manifest_sha256=sha(args.scores / "manifest.json"),
             path_scores_manifest_sha256=sha(args.paths / "manifest.json"), raw_targets_read=False)


if __name__ == "__main__":
    args = arguments(__doc__, ())
    freeze = verify_freeze(args)
    analyze(args, freeze)
    if verify_freeze(args) != freeze:
        raise ValueError("Source identity changed")
