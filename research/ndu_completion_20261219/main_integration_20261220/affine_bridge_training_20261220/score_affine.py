"""Independent admission for one frozen affine arm and three immutable controls.

Importing this module never trains, generates, or reads task labels. Existing
score_bridge.admit is not reused: it belongs to the old three-arm protocol. Its
pure metric functions and independent dense-state DP follow new-run admission.
"""
import argparse
import csv
from fractions import Fraction
import json
import math
from pathlib import Path
import time
import numpy as np
import run_affine as protocol

CONTROL_ARMS = ["initial", "conditional_nll", "ndu"]


def json_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def artifact_admission(run, fixed):
    names = [row["path"] for row in fixed["artifacts"]]
    protocol.need(len(names) == len(set(names)), "duplicate frozen artifact")
    for row in fixed["artifacts"]:
        path = run / row["path"]
        protocol.need(not Path(row["path"]).is_absolute()
                      and path.resolve().is_relative_to(run) and path.is_file(), "frozen artifact path")
        protocol.need(protocol.identity(path) == {key: row[key] for key in ("bytes", "sha256")},
                      "frozen artifact changed: " + row["path"])
    present = {path.relative_to(run).as_posix() for path in run.rglob("*") if path.is_file()}
    protocol.need(present == set(names) | {"FIXED_BEFORE_SCORING.json"}, "run files differ from freeze")
    protocol.need("FAILURE.json" not in names, "a failed run cannot be admitted")
    return set(names)


def expected_outputs(inputs, plan, arms):
    expected = []
    for arm in arms:
        for split_index, split in enumerate(plan["evaluation"]["splits"]):
            for packet in inputs[split]:
                for mode in plan["generation"]["modes"]:
                    bases = [0] if mode == "map" else plan["generation"]["sample_seeds"]
                    for base in bases:
                        seed = base + 10000 * split_index + 100 * packet["packet_index"]
                        expected.append((arm, split, packet["packet_index"], mode, seed))
    return expected


def output_admission(rows, inputs, plan, arms):
    observed = [(row["arm"], row["split"], row["packet_index"], row["mode"], row["seed"])
                for row in rows]
    protocol.need(observed == expected_outputs(inputs, plan, arms), "output coverage/order mismatch")
    public = {(split, row["packet_index"]): row for split, packets in inputs.items() for row in packets}
    for row in rows:
        packet = public[(row["split"], row["packet_index"])]
        protocol.need(row["input_sha256"] == packet["input_sha256"], "output input binding")
        protocol.need(isinstance(row["text"], str), "output text type")
        for key in ("wall_seconds", "cpu_seconds"):
            protocol.need(finite_number(row[key]) and row[key] >= 0, "invalid generation timing")


def admit(repo, run, plan, freeze):
    base, originals = protocol.original_admission(repo, plan)
    fixed = protocol.read_json(run / "FIXED_BEFORE_SCORING.json")
    protocol.need(fixed["schema"] == "hepta.ndu.affine-predictions-fixed.v1", "new run freeze schema")
    protocol.need(fixed["steps"] == plan["training"]["steps"] == 100
                  and fixed["output_rows"] == plan["generation"]["expected_new_outputs"] == 384,
                  "incomplete new run")
    protocol.need(fixed["evaluation_labels_opened_by_training"] is False, "label boundary missing")
    names = artifact_admission(run, fixed)
    required = {"INPUTS.json", "OUTPUTS.json", "TRAINING.json", "UPDATES.jsonl", "GENERATION.jsonl",
                "CHECKPOINT.json", "ATTEMPT_CLAIM.json", "TRAINING_INTENT.json", "QUALIFICATION.json",
                "EXECUTION.json", "source/SOURCE_FREEZE.json", "source/original_bridge.py"}
    required.update("source/" + row["path"] for row in freeze["artifacts"])
    checkpoint = protocol.read_json(run / "CHECKPOINT.json")
    required.update(row["path"] for row in checkpoint["chunks"])
    protocol.need(required == names, "new run artifact coverage")
    protocol.committed_source(repo, fixed["source_commit"], freeze)
    for name in [row["path"] for row in freeze["artifacts"]] + ["SOURCE_FREEZE.json"]:
        protocol.need(protocol.identity(run / "source" / name) == protocol.identity(protocol.BUNDLE / name),
                      "run source differs from frozen scorer: " + name)
    protocol.need(protocol.identity(run / "source/original_bridge.py") == protocol.identity(base / "bridge.py"),
                  "original bridge copy changed")
    protocol.need(protocol.identity(run / "INPUTS.json") == protocol.identity(base / "run/INPUTS.json"),
                  "new run public inputs differ")
    inputs = protocol.public_inputs(base, plan)
    bridge = protocol.import_file("bridge", base / "bridge.py")
    models = {arm: protocol.original_logits(base, plan, arm) for arm in CONTROL_ARMS}
    models[plan["arm"]] = protocol.read_checkpoint(run, plan)
    training = protocol.read_json(run / "TRAINING.json")
    protocol.need(training["schema"] == "hepta.ndu.affine-training-result.v1"
                  and training["arm"] == plan["arm"] and training["steps"] == 100,
                  "training result identity")
    protocol.need(training["parameters"] == plan["model"]["parameters"]
                  and training["final_checkpoint"] == checkpoint, "training checkpoint binding")
    initial, final = models["initial"], models[plan["arm"]]
    protocol.need(training["initial_array"] == protocol.array_identity(initial)
                  and training["final_array"] == protocol.array_identity(final), "initial/final array identity")
    protocol.need(training["evaluation_labels_opened_by_training"] is False
                  and training["intermediate_weight_snapshots_saved"] is False, "training scope metadata")
    probabilities = {arm: bridge.probabilities(theta) for arm, theta in models.items()}
    changed = int(np.count_nonzero(final - initial))
    probability_change = float(np.max(np.abs(probabilities[plan["arm"]] - probabilities["initial"])))
    protocol.need(changed == training["changed_parameters"] and changed > 0, "no verified weight update")
    protocol.need(probability_change == training["probability_max_abs_change"] and probability_change > 0,
                  "no verified generator probability change")
    updates = json_lines(run / "UPDATES.jsonl")
    protocol.need([row["step"] for row in updates] == list(range(1, 101)), "update journal coverage")
    protocol.need(updates[-1]["post_update_array"] == training["final_array"], "last update array identity")
    protocol.need(updates[0]["pre_update_loss"] == training["initial_loss"], "initial loss binding")
    for row in updates:
        for key in ("pre_update_loss", "pre_update_mean_missing_accuracy", "gradient_l2",
                    "actual_update_l2", "actual_update_max_abs"):
            protocol.need(finite_number(row[key]), "nonfinite update record")
        protocol.need(0 <= row["actual_changed_parameters"] <= plan["model"]["parameters"], "update count")
    claim = protocol.read_json(run / "ATTEMPT_CLAIM.json")
    intent = protocol.read_json(run / "TRAINING_INTENT.json")
    execution = protocol.read_json(run / "EXECUTION.json")
    protocol.need(claim["attempt_id"] == plan["training"]["attempt_id"]
                  and claim["automatic_retry_or_resume"] is False, "single attempt identity")
    protocol.need(intent["training_attempt"] == intent["maximum_training_attempts"] == 1
                  and intent["automatic_retry_or_resume"] is False, "single attempt protocol")
    for document in (claim, intent, execution):
        protocol.need(document["source_commit"] == fixed["source_commit"], "source commit receipt binding")
    protocol.need(intent["evaluation_labels_opened_by_training"] is False
                  and execution["evaluation_labels_opened_by_training"] is False, "pre-scoring target boundary")
    protocol.need(intent["plan"] == protocol.identity(protocol.BUNDLE / "PLAN.json")
                  and intent["source_freeze"] == protocol.identity(protocol.BUNDLE / "SOURCE_FREEZE.json")
                  and claim["source_freeze"] == intent["source_freeze"], "plan/freeze binding")
    protocol.need(intent["attempt_claim"] == protocol.identity(run / "ATTEMPT_CLAIM.json")
                  and intent["qualification"] == protocol.identity(run / "QUALIFICATION.json"), "receipt binding")
    protocol.need(intent["original_artifacts_checked"] == originals, "original admission receipt")
    qualification = protocol.read_json(run / "QUALIFICATION.json")
    protocol.need(protocol.identity(run / "QUALIFICATION.json") == plan["qualification"]["receipt_identity"],
                  "qualification differs from the published artificial check")
    protocol.need(qualification["schema"] == "hepta.ndu.affine-objective-qualification.v1"
                  and qualification["passed"] is True, "qualification result")
    for name, path in [("affine_objective.py", protocol.BUNDLE / "affine_objective.py"),
                       ("test_affine_objective.py", protocol.BUNDLE / "test_affine_objective.py"),
                       ("bridge.py", base / "bridge.py")]:
        protocol.need(qualification["source_identities"][name] == protocol.identity(path), "qualification source")
    output_document = protocol.read_json(run / "OUTPUTS.json")
    protocol.need(output_document["schema"] == "hepta.ndu.affine-outputs.v1", "new outputs schema")
    new_outputs = output_document["rows"]
    protocol.need(json_lines(run / "GENERATION.jsonl") == new_outputs, "generation journal/output mismatch")
    output_admission(new_outputs, inputs, plan, [plan["arm"]])
    old_document = protocol.read_json(base / "run/OUTPUTS.json")
    protocol.need(old_document["schema"] == "hepta.ndu.bridge-outputs.v1", "old outputs schema")
    old_outputs = [row for row in old_document["rows"] if row["mode"] in plan["generation"]["modes"]]
    output_admission(old_outputs, inputs, plan, CONTROL_ARMS)
    protocol.need(len(old_outputs) == 1152 and len(new_outputs) == 384, "four-arm draw coverage")
    selection = protocol.read_json(repo / plan["selection_relative"])
    return base, inputs, selection, old_outputs + new_outputs, probabilities, training, execution, bridge


def log_mean_exp(values):
    protocol.need(values and all(math.isfinite(value) for value in values), "invalid log moments")
    maximum = max(values)
    return maximum + math.log(math.fsum(math.exp(value - maximum) for value in values) / len(values))


def write_csv(path, rows):
    protocol.need(bool(rows), "empty scoring table")
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def aggregate_exact(rows, rho):
    count = len(rows)
    protocol.need(count > 0, "empty exact group")
    return {
        "contexts": count,
        "mean_expected_missing_accuracy": math.fsum(row["expected_missing_accuracy"] for row in rows) / count,
        "mean_expected_affine_return": math.fsum(row["expected_affine_return"] for row in rows) / count,
        "mean_fixed_character_fee": math.fsum(row["fixed_character_fee"] for row in rows) / count,
        "conditional_quality_ce_rho2": -log_mean_exp([row["log_risk_ratio"] for row in rows]) / rho,
        "conditional_net_return_ce_rho2": -log_mean_exp([row["net_log_risk_ratio"] for row in rows]) / rho,
        "mean_conditional_reference_probability": math.fsum(row["conditional_reference_probability"] for row in rows) / count,
    }


def aggregate_actual(rows, rho):
    count = len(rows)
    protocol.need(count > 0, "empty actual group")
    quality = [Fraction(row["missing_accuracy"]) for row in rows]
    net = [value - Fraction(row["fixed_character_fee_fraction"]) for value, row in zip(quality, rows)]
    return {
        "output_draws": count, "contexts": len({row["packet_index"] for row in rows}),
        "constraint_valid_count": sum(row["constraint_valid"] for row in rows),
        "exact_caption_count": sum(row["exact_caption"] for row in rows),
        "mean_missing_accuracy_fraction": str(sum(quality) / count),
        "mean_missing_accuracy": float(sum(quality) / count),
        "mean_affine_return_fraction": str(sum(net) / count),
        "mean_affine_return": float(sum(net) / count),
        "mean_byte_edit_quality_fraction": str(sum(Fraction(row["byte_edit_quality"]) for row in rows) / count),
        "empirical_quality_ce_rho2": -log_mean_exp([-rho * float(value) for value in quality]) / rho,
        "empirical_net_return_ce_rho2": -log_mean_exp([-rho * float(value) for value in net]) / rho,
        "historical_or_new_generation_call_wall_seconds_sum": math.fsum(row["wall_seconds"] for row in rows),
        "historical_or_new_generation_call_cpu_seconds_sum": math.fsum(row["cpu_seconds"] for row in rows),
    }


def groups_and_pairs(actual, exact, plan, selection):
    exact_groups, actual_groups, pairs = [], [], []
    rho, new_arm = plan["evaluation"]["entropic_secondary_rho"], plan["arm"]
    arms = CONTROL_ARMS + [new_arm]
    for split in plan["evaluation"]["splits"]:
        for participant in ["all"] + selection["participants"][split]:
            def member(row):
                return row["split"] == split and (participant == "all" or row["participant_id"] == participant)
            for arm in arms:
                common = {"arm": arm, "split": split, "participant_id": participant}
                contexts = [row for row in exact if member(row) and row["arm"] == arm]
                exact_groups.append({**common, **aggregate_exact(contexts, rho)})
                for mode in plan["generation"]["modes"]:
                    outputs = [row for row in actual if member(row) and row["arm"] == arm and row["mode"] == mode]
                    seeds = ["all_draws"] if mode == "map" else ["all_draws"] + plan["generation"]["sample_seeds"]
                    for seed in seeds:
                        chosen = outputs if seed == "all_draws" else [row for row in outputs if row["base_seed"] == seed]
                        actual_groups.append({**common, "mode": mode, "base_seed": seed, **aggregate_actual(chosen, rho)})
            for control in CONTROL_ARMS:
                new_contexts = {row["packet_index"]: row for row in exact if member(row) and row["arm"] == new_arm}
                old_contexts = {row["packet_index"]: row for row in exact if member(row) and row["arm"] == control}
                protocol.need(new_contexts.keys() == old_contexts.keys(), "paired exact coverage")
                expected_difference = math.fsum(new_contexts[key]["expected_affine_return"] - old_contexts[key]["expected_affine_return"]
                                                for key in new_contexts) / len(new_contexts)
                for mode in plan["generation"]["modes"]:
                    def selected(arm):
                        return {(row["packet_index"], row["base_seed"]): row for row in actual
                                if member(row) and row["arm"] == arm and row["mode"] == mode}
                    new, old = selected(new_arm), selected(control)
                    protocol.need(new.keys() == old.keys(), "paired actual coverage")
                    differences = [Fraction(new[key]["missing_accuracy"]) - Fraction(old[key]["missing_accuracy"]) for key in new]
                    pairs.append({
                        "new_arm": new_arm, "control": control, "split": split, "participant_id": participant,
                        "mode": mode, "paired_output_draws": len(new), "unique_contexts": len(new_contexts),
                        "mean_exact_affine_difference_new_minus_control": expected_difference,
                        "mean_actual_missing_difference_new_minus_control_fraction": str(sum(differences) / len(differences)),
                        "mean_actual_affine_difference_new_minus_control_fraction": str(sum(differences) / len(differences)),
                        "new_higher_missing": sum(value > 0 for value in differences),
                        "equal_missing": sum(value == 0 for value in differences),
                        "new_lower_missing": sum(value < 0 for value in differences),
                        "same_text_count": sum(new[key]["text"] == old[key]["text"] for key in new),
                    })
    return exact_groups, actual_groups, pairs


def report(out, result):
    primary = result["primary"]
    lines = [
        "# 单次 affine 条件生成训练：独立评分", "",
        "本报告只描述一个有限二阶文本生成器的固定偏好、δ=0 仿射期望收益训练。",
        "原 sealed_test 是已有多轮评分的开发数据；这里没有新的前瞻测试、总体推断或多次独立训练。", "",
        "## 预定主指标", "",
        f"在 reused sealed_test 上，新分支相对 conditional_nll 的平均精确条件仿射收益差为 {primary['difference_new_minus_conditional_nll']:.12g}。",
        "正负结果均保留；该指标没有用于选择步数、模型或重试。", "",
        "## 同一费用口径下的四分支", "",
        "下表按每个 context 等权混合完整条件分布。质量 CE 使用 accuracy，净收益 CE 使用 accuracy−len(mask)/256；ρ 均为 2。",
        "CE 对混合后的指数矩取对数，并非先算 context CE 再求平均。", "",
        "| 切分 | 分支 | 期望缺字正确率 | 期望仿射收益 | 质量 CE | 净收益 CE |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in result["exact_groups"]:
        if row["participant_id"] == "all":
            lines.append(f"| {row['split']} | {row['arm']} | {row['mean_expected_missing_accuracy']:.10f} | {row['mean_expected_affine_return']:.10f} | {row['conditional_quality_ce_rho2']:.10f} | {row['conditional_net_return_ce_rho2']:.10f} |")
    lines.extend([
        "", "## 证据范围", "",
        "- 只有 affine_expected_return 新增 100 次 Adam 参数更新；三个对照的 checkpoint 和输出均为旧冻结字节，没有重训或重采样。",
        "- 新分支 384 条真实输出、旧对照 1152 条既有输出。bridge 三个随机种子和确定性 MAP 分列；种子不是独立训练重复。",
        "- 384 个四分支×96 context 的完整分布值由原 sparse DP 和独立 dense-state DP 对照；这是 float64 数值验证，不是区间证明。",
        "- 固定长度费用只改变值，对训练梯度为零；这项实验不能证明学会停止、资源分配、偏好形成、encoder 或四模态模型。",
        "- 新 checkpoint、输出和完整 trace 先冻结，scorer admission 通过后才解析 calibration/sealed_test 标签。历史评分已知，因此仍为开发比较。",
        "- 参数更新/分布变化、各 step 日志与最终 checkpoint 可核验；未保存中间完整 checkpoint，也未证明神经参数全局最优。", "",
        "## 文件", "",
        "- SUMMARY.json：主指标、四分支与 participant 汇总、独立 DP 误差和实际耗时。",
        "- EXACT_CONDITIONAL_CONTEXTS.csv：各 context 的期望收益、两种 CE、整句条件概率。",
        "- ACTUAL_OUTPUT_METRICS.csv / ACTUAL_GROUP_SUMMARIES.csv：原始输出的逐条与分组指标。",
        "- PAIRED_GROUPS.csv：新分支对每个固定对照的成对差异。",
        "- ADMISSION_PASSED.json / TARGET_IDENTITIES.json：新冻结 admission 与之后读取的目标身份。", "",
        "源数据沿用原 reproduction/DATA_ATTRIBUTION.md 的 CC BY-NC 4.0 归属。", "",
    ])
    with (out / "README_ZH.md").open("x") as stream:
        stream.write("\n".join(lines))


def score(args):
    repo, run, out = args.repo_root.resolve(), args.run.resolve(), args.out.resolve()
    protocol.need(not out.exists(), "fresh score output directory required")
    protocol.need(not out.is_relative_to(run), "score output must be outside immutable run")
    out.mkdir(parents=True, exist_ok=False)
    started, wall, cpu = protocol.now(), time.perf_counter(), time.process_time()
    evaluation_labels_opened = False
    try:
        plan, freeze = protocol.bundle_plan()
        protocol.need(plan["evaluation"]["entropic_secondary_rho"] == 2.0, "frozen secondary rho")
        base, inputs, selection, outputs, models, training, execution, bridge = admit(repo, run, plan, freeze)
        identities = {"run_fixed": protocol.identity(run / "FIXED_BEFORE_SCORING.json"),
                      "scorer": protocol.identity(Path(__file__)),
                      "source_freeze": protocol.identity(protocol.BUNDLE / "SOURCE_FREEZE.json"),
                      "selection": protocol.identity(repo / plan["selection_relative"])}
        protocol.write_new(out / "ADMISSION_PASSED.json", {
            "schema": "hepta.ndu.affine-score-admission.v1", "passed": True, "at": protocol.now(),
            "identities": identities, "all_retained_artifacts_checked": True,
            "scoring_labels_parsed": False, "calibration_or_test_label_bytes_opened": False,
            "training_label_bytes_hashed_only": True, "output_rows": len(outputs),
            "old_output_rows": 1152, "new_output_rows": 384,
            "source_commit": protocol.read_json(run / "FIXED_BEFORE_SCORING.json")["source_commit"],
        })
        targets, public, target_identities = {}, {}, {}
        for split in plan["evaluation"]["splits"]:
            relative = "reproduction/scoring_only/TARGETS_" + split + ".json"
            path = base / relative
            expected = next(row for row in plan["original_files"] if row["path"] == relative)
            if split != "train":
                evaluation_labels_opened = True
            target_identities[split] = protocol.identity(path)
            protocol.need(target_identities[split] == {key: expected[key] for key in ("bytes", "sha256")},
                          "target identity changed: " + split)
            document = protocol.read_json(path)
            protocol.need(document["experimental_split"] == split and len(document["packets"]) == 32,
                          "target split count")
            mapping = {row["packet_index"]: row for row in document["packets"]}
            protocol.need(len(mapping) == 32 and set(mapping) == {row["packet_index"] for row in inputs[split]},
                          "target context coverage")
            protocol.need(sorted({row["participant_id"] for row in mapping.values()})
                          == sorted(selection["participants"][split]), "participant coverage")
            for packet in inputs[split]:
                key = split, packet["packet_index"]
                reference = mapping[packet["packet_index"]]
                bridge.Topology(packet["damaged_text"]).target_tokens(reference["target_text"])
                public[key], targets[key] = packet, reference
        protocol.write_new(out / "TARGET_IDENTITIES.json", target_identities)
        old_scorer = protocol.import_file("affine_reused_metrics", base / "score_bridge.py")
        independent = protocol.import_file("affine_independent_dense_dp", base / "reproduction/verify_frozen_results.py")
        actual, exact = [], []
        rho = plan["evaluation"]["entropic_secondary_rho"]
        fee_per_character = Fraction(plan["objective"]["character_fee_numerator"],
                                     plan["objective"]["character_fee_denominator"])
        for output in outputs:
            protocol.time_bound(wall, plan["evaluation"]["wall_limit_seconds"], "scoring")
            key = output["split"], output["packet_index"]
            packet, reference = public[key], targets[key]
            fee = len(packet["damaged_text"]) * fee_per_character
            base_seed = output["seed"] - 10000 * plan["evaluation"]["splits"].index(output["split"]) - 100 * output["packet_index"]
            actual.append({**output, "base_seed": base_seed, "participant_id": reference["participant_id"],
                           "fixed_character_fee_fraction": str(fee),
                           **old_scorer.metrics(output["text"], reference["target_text"], packet["damaged_text"])})
        checked_fields = ("log_z_valid", "log_risk_ratio", "expected_missing_accuracy", "conditional_reference_probability")
        max_errors = {key: 0.0 for key in checked_fields}
        for arm in CONTROL_ARMS + [plan["arm"]]:
            for key, packet in public.items():
                protocol.time_bound(wall, plan["evaluation"]["wall_limit_seconds"], "scoring")
                reference = targets[key]
                topology = bridge.Topology(packet["damaged_text"])
                observed = old_scorer.exact_context(models[arm], topology, reference["target_text"], rho)
                checked = independent.independent_dp(models[arm], packet["damaged_text"], reference["target_text"])
                for field in checked_fields:
                    difference = abs(observed[field] - checked[field])
                    protocol.need(math.isfinite(difference)
                                  and difference <= plan["evaluation"]["exact_dp_absolute_tolerance"],
                                  "independent DP mismatch: " + field)
                    max_errors[field] = max(max_errors[field], difference)
                fee = float(len(packet["damaged_text"]) * fee_per_character)
                quality_ce = observed.pop("conditional_ce_rho_2")
                exact.append({"arm": arm, "split": key[0], "packet_index": key[1],
                              "participant_id": reference["participant_id"], **observed,
                              "fixed_character_fee": fee,
                              "expected_affine_return": observed["expected_missing_accuracy"] - fee,
                              "net_log_risk_ratio": observed["log_risk_ratio"] + rho * fee,
                              "conditional_quality_ce_rho2": quality_ce,
                              "conditional_net_return_ce_rho2": quality_ce - fee})
        exact_groups, actual_groups, pairs = groups_and_pairs(actual, exact, plan, selection)

        def exact_group(arm, split):
            return next(row for row in exact_groups if row["arm"] == arm
                        and row["split"] == split and row["participant_id"] == "all")

        initial_loss = -exact_group("initial", "train")["mean_expected_affine_return"]
        final_loss = -exact_group(plan["arm"], "train")["mean_expected_affine_return"]
        tolerance = plan["evaluation"]["exact_dp_absolute_tolerance"]
        protocol.need(abs(initial_loss - training["initial_loss"]) <= tolerance
                      and abs(final_loss - training["final_loss"]) <= tolerance,
                      "independent value scoring disagrees with training objective")
        primary_split = plan["evaluation"]["primary_split"]
        new_primary, old_primary = exact_group(plan["arm"], primary_split), exact_group("conditional_nll", primary_split)
        primary = {
            "split": primary_split, "metric": "mean exact conditional affine expected return",
            "new_arm": plan["arm"], "control": "conditional_nll",
            "new_value": new_primary["mean_expected_affine_return"],
            "control_value": old_primary["mean_expected_affine_return"],
            "difference_new_minus_conditional_nll": new_primary["mean_expected_affine_return"] - old_primary["mean_expected_affine_return"],
            "reused_development_cohort": True, "fresh_prospective_test": False,
            "result_sign_is_not_an_admission_criterion": True,
        }
        protocol.original_admission(repo, plan, include_score_labels=True)
        artifact_admission(run, protocol.read_json(run / "FIXED_BEFORE_SCORING.json"))
        for name, rows in (("ACTUAL_OUTPUT_METRICS", actual), ("ACTUAL_GROUP_SUMMARIES", actual_groups),
                           ("EXACT_CONDITIONAL_CONTEXTS", exact), ("EXACT_CONDITIONAL_GROUPS", exact_groups),
                           ("PAIRED_GROUPS", pairs)):
            write_csv(out / (name + ".csv"), rows)
        protocol.time_bound(wall, plan["evaluation"]["wall_limit_seconds"], "scoring")
        result = {
            "schema": "hepta.ndu.affine-bridge-scores.v1", "passed": True,
            "started_at": started, "finished_at": protocol.now(), "identities": identities,
            "target_identities": target_identities, "primary": primary,
            "exact_groups": exact_groups, "actual_groups": actual_groups, "paired_groups": pairs,
            "training": training, "execution": execution,
            "new_output_rows": 384, "reused_old_output_rows": 1152, "total_output_rows": len(actual),
            "exact_contexts": len(exact),
            "independent_dp": {"contexts": len(exact), "maximum_absolute_errors": max_errors,
                               "absolute_tolerance": tolerance,
                               "initial_loss_absolute_error": abs(initial_loss - training["initial_loss"]),
                               "final_loss_absolute_error": abs(final_loss - training["final_loss"])},
            "costs": {"scoring_wall_seconds": time.perf_counter() - wall,
                      "scoring_cpu_seconds": time.process_time() - cpu,
                      "timing_scope": "Scoring includes admission, target reads, metrics, both DP implementations and CSV writes; excludes final SUMMARY/README writes. Reused generation timings are historical, not new compute. Runner pipeline/stages overlap and must not be summed."},
            "limitations": {
                "reused_development_cohort": True, "independent_training_initializations": 1,
                "new_training_arms": 1, "old_checkpoints_retrained": False, "old_outputs_resampled": False,
                "population_inference": False, "finite_dp_float64": True, "interval_proof": False,
                "fixed_cost_has_zero_parameter_gradient": True, "dynamic_allocation_learned": False,
                "preference_formation_learned": False, "learned_encoder": False, "four_modality_model": False,
                "global_neural_parameter_optimality": False, "map_is_sampling": False,
                "scoring_tuned_model": False, "reference_text_exported": False,
                "three_seeds_are_independent_training_repeats": False,
            },
        }
        protocol.write_new(out / "SUMMARY.json", result)
        report(out, result)
        print(json.dumps({"passed": True, "primary": primary, "costs": result["costs"]}), flush=True)
    except Exception as error:
        try:
            protocol.write_new(out / "SCORING_FAILURE.json", {
                "schema": "hepta.ndu.affine-score-failure.v1", "error_type": type(error).__name__,
                "message": str(error), "calibration_or_test_label_bytes_opened": evaluation_labels_opened,
                "started_at": started, "wall_seconds": time.perf_counter() - wall,
                "automatic_training_retry_or_tuning": False,
            })
        except Exception:
            pass
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    score(parser.parse_args())


if __name__ == "__main__":
    main()
