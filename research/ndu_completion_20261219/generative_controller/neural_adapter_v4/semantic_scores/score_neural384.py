"""Four fixed adapter checkpoints: independent admission, scoring and train audit."""
import argparse
from fractions import Fraction
import itertools
import json
from pathlib import Path
import sys
import time
from score_common import (ARMS, BRIDGE, FEES, HERE, PAIRS, SPLITS, V4, ce, close,
                          csv_file, groups, identity, members, metrics, need, now,
                          read, sha, summarize, write)
from score_admission import IndependentBytes, admit_phase, admit_sources, source_dependencies
from score_training import audit_training, independently_centered, phase_cost


def analyze(actual, selection):
    group_rows, ce_rows, paired, pair_groups, ce_pairs, consistency = [], [], [], [], [], []
    by_arm = {arm: [row for row in actual if row["arm"] == arm] for arm in ARMS}
    for arm, rows in by_arm.items():
        for split, person in groups(selection):
            selected = members(rows, split, person)
            if not selected:
                continue
            group_rows.append({"arm": arm, "split": split, "participant_id": person, **summarize(selected)})
            for quality, fee, basis in itertools.product(("missing_accuracy", "byte_edit_quality"), FEES,
                                                        ("output_tokens", "input_plus_output_tokens")):
                values = [Fraction(row[quality]) - fee * (row["output_token_count"] +
                          (row["input_token_count"] if basis == "input_plus_output_tokens" else 0)) for row in selected]
                value, precise = ce(values, 2)
                ce_rows.append({"arm": arm, "split": split, "participant_id": person, "quality_metric": quality,
                                "rho": 2, "token_fee": str(fee), "cost_basis": basis, "contexts": len(selected),
                                "mean_reward": str(sum(values) / len(values)), "empirical_ce": value, "decimal80_ce": precise})
    for first, second in PAIRS:
        a = {row["packet_index"]: row for row in by_arm[first]}
        b = {row["packet_index"]: row for row in by_arm[second]}
        need(a.keys() == b.keys(), "paired coverage differs")
        subset = []
        for index in sorted(a):
            x, y = a[index], b[index]
            subset.append({"first_arm": first, "second_arm": second, "packet_index": index,
                           "split": x["split"], "participant_id": x["participant_id"],
                           "raw_text_identical": x["raw_text"] == y["raw_text"],
                           "token_ids_identical": x["output_token_ids"] == y["output_token_ids"],
                           "missing_accuracy_difference": str(Fraction(x["missing_accuracy"]) - Fraction(y["missing_accuracy"])),
                           "byte_edit_difference": str(Fraction(x["byte_edit_quality"]) - Fraction(y["byte_edit_quality"])),
                           "exact_caption_difference": int(x["exact_caption"]) - int(y["exact_caption"]),
                           "input_token_difference": x["input_token_count"] - y["input_token_count"],
                           "output_token_difference": x["output_token_count"] - y["output_token_count"],
                           "generation_wall_seconds_difference": x["generation_call_wall_seconds"] - y["generation_call_wall_seconds"]})
        paired.extend(subset)
        for split, person in groups(selection):
            chosen = members(subset, split, person)
            if not chosen:
                continue
            diffs = [Fraction(row["missing_accuracy_difference"]) for row in chosen]
            pair_groups.append({"first_arm": first, "second_arm": second, "split": split, "participant_id": person,
                                "contexts": len(chosen), "raw_text_identical": sum(row["raw_text_identical"] for row in chosen),
                                "token_ids_identical": sum(row["token_ids_identical"] for row in chosen),
                                "first_higher_missing": sum(value > 0 for value in diffs),
                                "equal_missing": sum(value == 0 for value in diffs),
                                "first_lower_missing": sum(value < 0 for value in diffs),
                                "mean_missing_difference": str(sum(diffs) / len(diffs)),
                                "mean_byte_edit_difference": str(sum(Fraction(row["byte_edit_difference"]) for row in chosen) / len(chosen)),
                                "exact_caption_difference": sum(row["exact_caption_difference"] for row in chosen),
                                "input_token_difference": sum(row["input_token_difference"] for row in chosen),
                                "output_token_difference": sum(row["output_token_difference"] for row in chosen)})
    ce_index = {(row["arm"], row["split"], row["participant_id"], row["quality_metric"], row["token_fee"], row["cost_basis"]): row
                for row in ce_rows}
    for first, second in PAIRS:
        for row in [value for value in ce_rows if value["arm"] == first]:
            other = ce_index[second, row["split"], row["participant_id"], row["quality_metric"], row["token_fee"], row["cost_basis"]]
            ce_pairs.append({"first_arm": first, "second_arm": second,
                             **{k: row[k] for k in ("split", "participant_id", "quality_metric", "rho", "token_fee", "cost_basis", "contexts")},
                             "first_ce": row["empirical_ce"], "second_ce": other["empirical_ce"],
                             "ce_difference": row["empirical_ce"] - other["empirical_ce"]})
    for index in sorted({row["packet_index"] for row in actual}):
        selected = [next(row for row in by_arm[arm] if row["packet_index"] == index) for arm in ARMS]
        consistency.append({"packet_index": index, "split": selected[0]["split"], "participant_id": selected[0]["participant_id"],
                            "all_four_texts_identical": len({row["raw_text"] for row in selected}) == 1,
                            "all_four_token_sequences_identical": len({tuple(row["output_token_ids"]) for row in selected}) == 1,
                            "all_four_quality_vectors_identical": len({(row["missing_accuracy"], row["byte_edit_quality"], row["exact_caption"], row["constraint_valid"]) for row in selected}) == 1})
    return {"groups": group_rows, "ce": ce_rows, "paired_contexts": paired, "paired_groups": pair_groups,
            "ce_pairs": ce_pairs, "consistency": consistency}


def report(out, result):
    lines = ["# V4 四个固定神经输出 adapter：独立开发集评分", "",
             "评分直接使用四臂的 384 条原始输出，每臂每输入一次。全部零结果、负向结果和参与者分解保留。warm_frozen 已经过共同 8 步监督预热；另外三臂各从同一参数状态开始，用 fresh Adam 再更新 16 步。它不是未经训练的 Qwen 对照。", "",
             "| Arm | Split | Outputs | Valid | Exact captions | Missing accuracy | Byte edit quality |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for row in result["groups"]:
        if row["participant_id"] == "all" and row["split"] != "all_records":
            lines.append(f"| {row['arm']} | {row['split']} | {row['contexts']} | {row['constraint_valid_count']} | {row['exact_caption_count']} | {float(Fraction(row['mean_missing_accuracy'])):.10f} | {float(Fraction(row['mean_byte_edit_quality'])):.10f} |")
    lines += ["", "## 两个 NDU 目标与配对", "",
              "SN 是八轨迹的有限批量有偏自归一化 CE score 估计；M 分支的裁剪前 score 对指数矩梯度无偏。两目标有相同全局最优解，但不同梯度尺度、Adam 历史和采样路径可以产生不同有限步结果。无偏结论不适用于裁剪及 Adam 后的实际更新，也不是收敛保证。", "",
              "| Comparison | Split | Mean missing difference | CE difference, rho=2, fee=0 |",
              "|---|---|---:|---:|"]
    for pair in result["main_contrasts"]:
        lines.append(f"| {pair['first_arm']} − {pair['second_arm']} | {pair['split']} | {float(Fraction(pair['mean_missing_difference'])):+.10f} | {pair['ce_difference']:+.10f} |")
    lines += ["", "六种同运行配对均按输入、prompt 和 seed 对齐；全部 12 位参与者分解和每例 win/tie/loss 在 CSV 中。固定 arm 顺序不是随机化速度比较。没有跨 v2/v3 运行的优势检验：v4 改用了温度 1、全部合法 token 的采样律。", "",
              "## 训练审计及实际成本", "",
              "32 条 train 标签是训练 actor 的授权输入；calibration/sealed_test 标签未进入训练或评估 actor。独立评分核对 256 条训练轨迹的字符奖励、32 个 NDU 更新的系数与完整路径 score 代理、56 次参数摘要链和共同预热起点。保存的完整合法 token 集由独立字节词表遍历复核。没有重新执行真实神经反传，因此不把日志一致性写成完整梯度重算。", "",
              "| Phase | Sampled calls | Input tokens | Output tokens | Teacher feature paths | Optimizer updates | Actor final wall |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for cost in result["costs"]:
        item = cost["derived_ledger"]
        lines.append(f"| {cost['phase']} | {item['sampled_generation_calls']} | {item['sampled_input_tokens']} | {item['sampled_output_tokens']} | {item['teacher_feature_paths']} | {item['optimizer_updates']} | {cost['actor_final_wall_seconds']:.6f} |")
    lines += ["", "两阶段各自加载环境和模型，均计入实际 actor wall。32 条 teacher-forced backbone 特征路径只收取一次物理前向成本；重复使用它们的 adapter 前向、反传和上下文/token 暴露另计。两种 NDU 各采样 128 条训练轨迹，相同 16 步和上下文数不等于相同计算量。", "",
              "actor 总 wall 已包含 setup、哈希、上下文准备、生成、更新、日志及归档，不能与这些子项再次相加。最终 stdout 中的 actor wall 与 RUN_MANIFEST 截取时点分别保留；最后一次归档已经包含在最终 wall。未记录的 process CPU、实际货币账单、纯 GPU kernel 时间和 release/排队时间保留为 null。checkpoint copy 的主机计时可能只覆盖提交操作，不能当完整设备传输时间。", "",
              "效用表对 Q=缺字准确率或字节编辑质量，分别以 output tokens 和 input+output tokens 计费，eta=0、1/256、1/64，rho=2。80 位 decimal 对全部 CE 复核。这个 tokenfee 是抽象效用惩罚，既不是秒也不是美元；训练阶段的固定开销另行报告，没有任意摊入每条 eval 奖励。", "",
              "## 证据与边界", "",
              "评分源与细则的冻结时间及外部 commit 见 SCORING_SOURCE_FREEZE.json 和执行收据。评分仅在两阶段全部原件、检查点、source、输出 seal、输入、token、步骤顺序和成本通过 admission 后打开评分标签。既有目标在此前开发中已见；即使评分源在新训练前冻结，也不是新的盲测或未见 cohort。每输入仅一个随机输出，经验 CE 不等于 Qwen 全部输出分布的精确 CE。", "",
              "本次只训练冻结骨干上的 rank-4 输出残差，不训练 encoder、Transformer 或原 lm_head，也不证明动态停止/模态组合的最优 portfolio。所有训练代理的下降、非零更新和开发集差异都分别报告，不据此宣称所有研究阻断已闭合。", ""]
    (out / "RESULTS_ZH.md").write_text("\n".join(lines))


def execute(args):
    args.out.mkdir(parents=True, exist_ok=False)
    start, wall, cpu, opened = now(), time.perf_counter(), time.process_time(), False
    try:
        plan, bundle, selection, packets, ids = admit_sources()
        freeze = read(HERE / "SCORING_SOURCE_FREEZE.json")
        need(freeze["dependencies"] == ids, "frozen scoring source/dependencies changed")
        decoder = IndependentBytes(args.tokenizer_json)
        train = admit_phase(args.train_originals, "train", args.train_manifest_sha256, args.train_seal_sha256,
                            plan, bundle, packets, decoder)
        evaluation = admit_phase(args.eval_originals, "eval", args.eval_manifest_sha256, args.eval_seal_sha256,
                                 plan, bundle, packets, decoder)
        need(train["run"]["frozen_parameter_identity_before"] == evaluation["run"]["frozen_parameter_identity_before"],
             "base checkpoint differs across phases")
        binding = evaluation["binding"]
        need(binding["commit"] == args.train_retention_commit and binding["arm_order"] == list(ARMS)
             and binding["phase1_checkpoint_manifest_sha256"] == identity(args.train_originals / "CHECKPOINTS.json")["sha256"]
             and binding["phase1_run_manifest_sha256"] == identity(args.train_originals / "RUN_MANIFEST.json")["sha256"]
             and binding["phase1_source_sha256"] == bundle["files"]["train_task.py"]["sha256"], "phase2 binding differs")
        source = read(args.eval_source_dir / "MATERIALIZATION.json")
        need(source["source_sha256"] == identity(args.eval_source_dir / "eval_task.py")["sha256"]
             and source["binding_sha256"] == identity(args.eval_source_dir / "CHECKPOINT_BINDING.json")["sha256"]
             and source["template_sha256"] == bundle["files"]["eval_task.template.py"]["sha256"]
             and read(args.eval_source_dir / "CHECKPOINT_BINDING.json") == binding, "final eval source differs")
        costs = [phase_cost(train, args.train_stdout, args.train_stdout_sha256),
                 phase_cost(evaluation, args.eval_stdout, args.eval_stdout_sha256)]
        for index in range(96):
            selected = evaluation["rows"][4*index:4*index+4]
            need(len({tuple(row["input_token_ids"]) for row in selected}) == 1
                 and len({row["rendered_prompt_sha256"] for row in selected}) == 1, "paired prompt differs")
        write(args.out / "ADMISSION_PASSED.json", {"passed": True, "scoring_targets_opened": False,
              "admitted_at": now(), "source_identities": ids, "train": train["identities"], "eval": evaluation["identities"],
              "tokenizer": identity(args.tokenizer_json), "independent_legal_support_states": len(decoder.cache),
              "external_commits": {k: str(v) for k,v in vars(args).items() if k.endswith("commit")}})
        opened, targets, target_ids = True, {}, {}
        for split in SPLITS:
            path = args.target_dir / ("TARGETS_" + split + ".json")
            expected = next(row for row in selection["artifacts"] if row["name"] == "scoring_only/" + path.name)
            target_ids[split] = identity(path)
            need(target_ids[split] == {k: expected[k] for k in ("bytes", "sha256")}, "scoring target identity differs")
            document = read(path)
            need(document["experimental_split"] == split and len(document["packets"]) == 32, "target split coverage differs")
            targets.update({row["packet_index"]: row for row in document["packets"]})
        training = audit_training(train, evaluation, plan, targets, packets)
        actual = []
        for row in evaluation["rows"]:
            index = row["packet_index"]
            actual.append({"arm": row["arm"], "split": row["experimental_split"],
                           "participant_id": targets[index]["participant_id"],
                           **{k: row[k] for k in ("packet_index", "seed", "raw_text", "raw_text_sha256", "damaged_input_sha256",
                                                 "output_token_ids", "input_token_count", "output_token_count", "backbone_forward_calls",
                                                 "backbone_input_tokens", "generation_call_wall_seconds", "completion_verification_wall_seconds")},
                           **metrics(row["raw_text"], targets[index]["target_text"], packets[index]["damaged_text"])})
        result = analyze(actual, selection)
        contrasts = []
        for first in ARMS[2:]:
            for split in SPLITS:
                pair = next(row for row in result["paired_groups"] if row["first_arm"] == first and row["second_arm"] == ARMS[1]
                            and row["split"] == split and row["participant_id"] == "all")
                risk = next(row for row in result["ce_pairs"] if row["first_arm"] == first and row["second_arm"] == ARMS[1]
                            and row["split"] == split and row["participant_id"] == "all" and row["quality_metric"] == "missing_accuracy"
                            and row["token_fee"] == "0" and row["cost_basis"] == "output_tokens")
                contrasts.append({**pair, "ce_difference": risk["ce_difference"]})
        for name, data in (("ACTUAL_OUTPUT_METRICS", actual), ("GROUP_METRICS", result["groups"]), ("EMPIRICAL_CE", result["ce"]),
                           ("PAIRED_CONTEXTS", result["paired_contexts"]), ("PAIRED_GROUPS", result["paired_groups"]),
                           ("CE_DIFFERENCES", result["ce_pairs"]), ("FOUR_ARM_CONSISTENCY", result["consistency"]),
                           ("TRAIN_REWARDS", training["reward_rows"]), ("TRAIN_UPDATES", training["update_rows"])):
            csv_file(args.out / (name + ".csv"), data)
        write(args.out / "TRAINING_AUDIT.json", training)
        write(args.out / "TWO_PHASE_COSTS.json", costs)
        result.update(schema="hepta.ndu.neural384-independent-score.v1", passed=True, started_at=start, finished_at=now(),
                      main_contrasts=contrasts, costs=costs, target_identities=target_ids,
                      identities={"scorer": ids, "train": train["identities"], "eval": evaluation["identities"]},
                      verification={"actual_outputs": 384, "independent_edit_rows": 384, "independent_missing_rows": 384,
                                    "independent_token_byte_paths": 640, "independent_legal_support_states": len(decoder.cache),
                                    "decimal80_ce_cases": len(result["ce"]), "train_rewards": 256, "train_updates": 56},
                      scoring_cost={"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu},
                      new_model_calls=0, target_text_exported=False, post_score_tuning=False,
                      reused_previously_scored_development_cohort=True)
        write(args.out / "SUMMARY.json", result)
        report(args.out, result)
        write(args.out / "EXECUTION_RECEIPT.json", {"started_at": start, "finished_at": now(), "argv": sys.argv,
              "passed": True, "source_freeze": identity(HERE / "SCORING_SOURCE_FREEZE.json"),
              "wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu})
        print(json.dumps({"passed": True, "main_contrasts": contrasts, "verification": result["verification"]}))
    except Exception as error:
        write(args.out / "SCORING_FAILURE.json", {"type": type(error).__name__, "message": str(error),
              "scoring_targets_opened": opened, "started_at": start, "finished_at": now(), "argv": sys.argv})
        raise


def prepare(tokenizer_path):
    _, _, _, _, ids = admit_sources()
    actual = []
    samples = [("abcd", "a_c_", ["axcy", "abcy", "abcd", "abcy"]),
               ("wxyz", "w_y_", ["wayq", "wxyz", "wayq", "wxyz"])]
    for index, (target, mask, outputs) in enumerate(samples):
        for arm, text in zip(ARMS, outputs):
            actual.append({"arm": arm, "split": "synthetic", "participant_id": "S" + str(index), "packet_index": index,
                           "raw_text": text, "output_token_ids": list(text.encode()), "input_token_count": 7,
                           "output_token_count": 5, "backbone_forward_calls": 5, "backbone_input_tokens": 11,
                           "generation_call_wall_seconds": 2., "completion_verification_wall_seconds": .1,
                           **metrics(text, target, mask)})
    result = analyze(actual, {"participants": {"synthetic": ["S0", "S1"]}})
    pair = next(row for row in result["paired_groups"] if row["first_arm"] == ARMS[2] and row["second_arm"] == ARMS[1]
                and row["split"] == "all_records")
    need(Fraction(pair["mean_missing_difference"]) == Fraction(-1, 4)
         and pair["first_higher_missing"] == pair["first_lower_missing"] == 1, "synthetic negative-pair check failed")
    for arm in ARMS[2:]:
        constant, _ = independently_centered([.37]*8, arm)
        need(constant == [0.]*8, "constant-reward score coefficient failed")
    rewards = [0., .125, .25, .375, .5, .625, .75, 1.]
    sn, weights = independently_centered(rewards, ARMS[2])
    moment, _ = independently_centered(rewards, ARMS[3])
    for x, y in zip(sn, moment):
        close(y, 2*sum(weights)/7*x, "LOO versus SN batch identity differs", tolerance=2e-15)
    need(tokenizer_path is not None, "pinned public tokenizer is required for scorer preparation")
    decoder = IndependentBytes(tokenizer_path)
    support_checks = 0
    for mask in ("a_c_", "w_y_", "a _d"):
        for position in range(len(mask)):
            expected = sorted(token for token, raw in decoder.payloads.items()
                              if len(raw) <= len(mask)-position and
                              all((33 <= value <= 126 and value != 95) if expected == "_" else value == ord(expected)
                                  for value, expected in zip(raw, mask[position:])))
            need(decoder.legal(mask, position) == expected, "independent trie versus brute-force support differs")
            support_checks += 1
    need(not (HERE / "SCORING_SOURCE_FREEZE.json").exists(), "score source already frozen")
    synthetic = {"passed": True, "natural_targets_opened": False, "new_outputs_opened": False,
                 "new_model_calls": 0, "decimal80_ce_cases": len(result["ce"]),
                 "negative_paired_result_preserved": True, "LOO_coefficients_independently_checked": True,
                 "pinned_tokenizer_identity": identity(tokenizer_path), "independent_bruteforce_support_checks": support_checks,
                 "executed_at": now(), "dependencies": ids}
    write(HERE / "SYNTHETIC_VERIFICATION.json", synthetic)
    freeze = {"schema": "hepta.ndu.neural384-scoring-source-freeze.v1", "created_at": now(),
              "dependencies": ids, "synthetic_verification": identity(HERE / "SYNTHETIC_VERIFICATION.json"),
              "training_or_eval_outputs_opened": False, "actor_dispatch_not_performed_by_scorer": True,
              "old_cohort_and_targets_previously_read": True,
              "chronology": "Use external source-retention commit and actor dispatch receipt to establish precedence; this local timestamp alone is not proof."}
    write(HERE / "SCORING_SOURCE_FREEZE.json", freeze)
    print(json.dumps(freeze))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true"); mode.add_argument("--execute", action="store_true")
    parser.add_argument("--train-originals", type=Path, default=V4 / "runtime_train/originals")
    parser.add_argument("--eval-originals", type=Path, default=V4 / "runtime_eval/originals")
    parser.add_argument("--eval-source-dir", type=Path, default=V4 / "frozen_eval_bundle")
    parser.add_argument("--train-stdout", type=Path, default=V4 / "runtime_train/stdout.log")
    parser.add_argument("--eval-stdout", type=Path, default=V4 / "runtime_eval/stdout.log")
    parser.add_argument("--target-dir", type=Path, default=BRIDGE / "reproduction/scoring_only")
    parser.add_argument("--tokenizer-json", type=Path)
    parser.add_argument("--out", type=Path, default=HERE / "results")
    for prefix in ("train-manifest", "train-seal", "eval-manifest", "eval-seal", "train-stdout", "eval-stdout"):
        parser.add_argument("--" + prefix + "-sha256")
    for prefix in ("actor-source", "scoring-retention", "train-retention", "eval-source-retention", "eval-retention"):
        parser.add_argument("--" + prefix + "-commit")
    args = parser.parse_args()
    if args.prepare:
        prepare(args.tokenizer_json)
    else:
        for key, value in vars(args).items():
            if key.endswith(("sha256", "commit")):
                size = 64 if key.endswith("sha256") else 40
                need(isinstance(value, str) and len(value) == size and all(c in "0123456789abcdef" for c in value),
                     "external source/output retention required: " + key)
        need(args.tokenizer_json is not None, "exact tokenizer JSON required")
        execute(args)
