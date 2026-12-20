"""Pre-read-frozen scoring for three fixed guides; no generation or training."""
import argparse
from datetime import datetime
from fractions import Fraction
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import sys
import time
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
V3, V2 = HERE.parent, HERE.parent.parent / "constrained_generation_v2"
BRIDGE = V3.parent.parent / "conditional_bridge_20261219"
SOURCE_COMMIT = "449c5791a3d40e72d1f8233de2fe24b052ce990d"
ARMS = ("initial", "conditional_nll", "ndu")
PAIRS = (("ndu", "conditional_nll"), ("ndu", "initial"), ("conditional_nll", "initial"))
PINS = {
    "plan": "aad60ac4c8534b9c6208820e05c512d21b00737448c7ee1f427591fb97074e84",
    "bundle": "55663a78ea5e03b9958704da75a83a92d2e4ce1f4ec73a16dd58fd2dee55ed9f",
    "old_scorer": "f63bc63141a6423722991b2b9fac61512451599b19d42b41e22c23a96485b7b6",
    "metric": "9b01b2e8af21741d897055e9736a1fe0b5d0e59465b13f839360a89b64cbcb48",
    "independent": "ff1b807d1f0ad4bedbcecfc5d6a22bdd9eb6fd8d657cd378fb41e038af1a228c",
}
spec = importlib.util.spec_from_file_location("cloud96_scoring_reference", V2 / "semantic_scores/score_cloud96.py")
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)
common = reference.common
need, read, write, identity = common.need, common.read, common.write, common.identity


def source_admission():
    files = {"plan": HERE / "SCORING_PLAN.json", "bundle": V3 / "frozen_bundle/BUNDLE_MANIFEST.json",
             "old_scorer": V2 / "semantic_scores/score_cloud96.py", "metric": BRIDGE / "score_bridge.py",
             "independent": BRIDGE / "scores_20261219/verify_results.py"}
    ids = {key: identity(path) for key, path in files.items()}
    need(all(ids[key]["sha256"] == PINS[key] for key in ids), "scoring dependency identity changed")
    bundle = read(files["bundle"])
    for name, expected in bundle["files"].items():
        need(identity(V3 / "frozen_bundle" / name) == expected, "actor bundle identity changed")
    need(bundle["new_model_training"] is False and bundle["targets_read"] is False, "actor bundle isolation changed")
    plan = read(V3 / "frozen_bundle/PLAN.json")
    need(plan["guidance"]["arms"] == list(ARMS) and plan["generation"]["calls"] == 288, "actor arms/calls changed")
    need(plan["guidance"]["training"] is False and plan["guidance"]["Qwen_training"] is False, "new training not allowed")
    return plan, bundle, ids


def check_guidance(row, attempt, length):
    evidence = row["guidance"]
    guide, steps, selected = evidence["guide"], evidence["steps"], evidence["selected_token_next_log_h"]
    need(guide["absolute_log_scale"] is True and guide["per_position_normalization"] is False
         and guide["terminal_log_h"] == 0 and guide["byte_positions"] == length, "guide scale/length changed")
    need(len(steps) == len(selected) == row["output_token_count"] and steps == attempt["guidance_steps"], "guidance trace count/binding mismatch")
    need(steps[0]["byte_position"] == 0 and steps[-1]["byte_position"] == length and selected[-1] == 0, "guidance endpoint mismatch")
    for i, step in enumerate(steps):
        need(step["step"] == i and step["candidate_count"] > 0 and step["temperature_multiplier"] == .7, "guidance step configuration mismatch")
        values = [step[k] for k in ("absolute_current_log_h", "minimum_next_log_h", "maximum_next_log_h")] + [selected[i]]
        need(all(math.isfinite(x) and x <= 1e-8 for x in values), "invalid guide log probability")
        need(step["minimum_next_log_h"] - 1e-9 <= selected[i] <= step["maximum_next_log_h"] + 1e-9, "selected guidance outside candidate range")
        if i + 1 < len(steps):
            need(steps[i+1]["byte_position"] > step["byte_position"]
                 and abs(selected[i] - steps[i+1]["absolute_current_log_h"]) < 1e-9, "guidance continuation does not join")
    need(evidence["processor_wall_seconds"] == attempt["guidance_processor_wall_seconds"]
         and 0 <= evidence["processor_wall_seconds"] <= row["generation_call_wall_seconds"] + 1e-8, "processor cost binding/subset mismatch")
    need(row["lookahead_preparation_seconds"] == attempt["lookahead_preparation_seconds"]
         and 0 <= row["lookahead_preparation_seconds"] <= row["preparation_wall_seconds"] + 1e-8, "lookahead cost binding/subset mismatch")


def admit(args, out):
    plan, bundle, source_ids = source_admission()
    freeze = read(HERE / "SCORING_SOURCE_FREEZE.json")
    need(freeze["source"] == identity(Path(__file__)) and freeze["dependencies"] == source_ids, "pre-read scorer freeze changed")
    need(identity(args.originals / "ORIGINAL_ARTIFACT_MANIFEST.json")["sha256"] == args.original_manifest_sha256, "external original-manifest pin mismatch")
    need(identity(args.originals / "PREDICTIONS_FIXED_BEFORE_SCORING.json")["sha256"] == args.prediction_seal_sha256, "external prediction-seal pin mismatch")
    manifest = read(args.originals / "ORIGINAL_ARTIFACT_MANIFEST.json")
    names = [row["name"] for row in manifest["files"]]
    required = {"PLAN.json", "INPUTS.json", "OUTPUTS.json", "TOKENIZER_ADMISSION.json", "ADAPTER_TENSOR_CHECKS.json",
                "MODEL_MANIFEST.json", "GUIDE_MODELS_MANIFEST.json", "RUN_MANIFEST.json", "PREDICTIONS_FIXED_BEFORE_SCORING.json", "dependencies.log"}
    need(len(names) == len(set(names)) == 10 and set(names) == required, "original artifact coverage changed")
    for item in manifest["files"]:
        need(Path(item["name"]).name == item["name"] and identity(args.originals / item["name"]) == {k: item[k] for k in ("bytes", "sha256")}, "original artifact identity mismatch")
    for name in ("PLAN.json", "INPUTS.json"):
        need(identity(args.originals / name) == bundle["files"][name], "actor used different frozen input/plan")
    run = read(args.originals / "RUN_MANIFEST.json")
    payload = read(args.originals / "OUTPUTS.json")
    seal = read(args.originals / "PREDICTIONS_FIXED_BEFORE_SCORING.json")
    if not (run.get("passed") is True and payload.get("complete") is True and seal.get("outputs_fixed") is True
            and len(payload.get("records", [])) == 288 and len(run.get("attempts", [])) == 288):
        write(out / "INCOMPLETE_RUN.json", {"complete_comparison_admitted": False, "targets_opened": False,
                                           "retained_records": len(payload.get("records", [])), "attempted_calls": len(run.get("attempts", [])),
                                           "run_manifest": run, "missing_outputs_imputed_zero": False})
        raise ValueError("Incomplete frozen run retained; no semantic complete-case comparison")
    for field, name in (("outputs_sha256", "OUTPUTS.json"), ("input_sha256", "INPUTS.json"), ("plan_sha256", "PLAN.json"), ("tokenizer_admission_sha256", "TOKENIZER_ADMISSION.json")):
        need(seal[field] == identity(args.originals / name)["sha256"], "prediction seal binding mismatch")
    need(seal["model_calls"] == 288 and seal["model_training"] is False and seal["guide_training"] is False
         and seal["target_content_received"] is False, "prediction training/isolation changed")
    need(run["plan"] == plan and run["module_identities"] == bundle["modules"] and run["target_content_received"] is False
         and run["model_training"] is False and run["verified_outputs"] == 288, "run source/isolation mismatch")
    tokenizer = read(args.originals / "TOKENIZER_ADMISSION.json")
    tensors = read(args.originals / "ADAPTER_TENSOR_CHECKS.json")
    need(tokenizer["passed"] is True and tensors["passed"] is True and tensors["guided_boundary"]["passed"] is True, "decoder/guide boundary not admitted")
    guides = read(args.originals / "GUIDE_MODELS_MANIFEST.json")
    need(guides["complete"] is True and guides["model_training"] is False
         and guides["source_commit"] == plan["guidance"]["source_commit"], "guide provenance mismatch")
    for arm in ARMS:
        expected, actual = plan["guidance"]["models"][arm], guides["models"][arm]
        need(actual == {"npz_bytes": expected["bytes"], "npz_sha256": expected["sha256"], "logits_shape": [9025, 94],
                        "logits_dtype": "float64", "logits_float64_le_sha256": expected["logits_float64_le_sha256"],
                        "trained_in_this_actor": False}, "guide checkpoint identity mismatch")
    baseline, packets, previous_run, selection, old_ids, _, independent = reference.admit()
    need(read(args.originals / "INPUTS.json")["packets"] == packets, "v3/old cohort input mismatch")
    rows = payload["records"]
    for i, (row, attempt) in enumerate(zip(rows, run["attempts"])):
        index, arm = divmod(i, 3)
        packet, prior = packets[index], baseline[index]
        need(row["logical_call_index"] == attempt["logical_call_index"] == i and row["guide_arm"] == attempt["guide_arm"] == ARMS[arm], "guide order mismatch")
        need(row["packet_index"] == attempt["packet_index"] == index and row["experimental_split"] == packet["experimental_split"] == attempt["experimental_split"], "packet order mismatch")
        need(row["damaged_input_sha256"] == packet["input_sha256"] and row["prompt"] == prior["prompt"], "raw input/prompt binding mismatch")
        need(row["raw_text_sha256"] == hashlib.sha256(row["raw_text"].encode("ascii")).hexdigest(), "raw text SHA mismatch")
        need(row["raw_bytes_verified"] is True and row["postprocessing_applied"] is False and row["eos_observed"] is True, "raw output contract changed")
        ids = row["output_token_ids"]
        need(len(ids) == row["output_token_count"] > 0 and all(type(x) is int and x >= 0 for x in ids), "output token count invalid")
        need(ids == attempt["raw_generated_ids"] and ids[-1] in tokenizer["eos_token_ids"] and not set(ids[:-1]).intersection(tokenizer["eos_token_ids"]), "raw tokens/EOS mismatch")
        need(row["seed"] == attempt["seed"] == prior["seed"] == plan["generation"]["seed_base"] + index, "paired seed mismatch")
        need(row["input_token_count"] == prior["input_token_count"] > 0 and row["output_token_count"] <= row["maximum_new_tokens"] == len(packet["damaged_text"]) + 1, "input tokens or output bound mismatch")
        need(attempt["synchronized_completed"] is True and attempt["verified_output_retained"] is True and attempt["guide_manifest"] == guides["models"][ARMS[arm]], "attempt completion/guide mismatch")
        for key, other in (("generation_call_wall_seconds", "generation_wall_seconds"), ("preparation_wall_seconds", "preparation_seconds"), ("cuda_event_span_milliseconds", "cuda_event_span_milliseconds")):
            need(math.isfinite(row[key]) and row[key] >= 0 and row[key] == attempt[other], "attempt cost binding mismatch")
        need(all(attempt["effective_generation_config"][k] == plan["generation"][k] for k in ("do_sample", "temperature", "top_k", "top_p", "num_beams")) and attempt["use_model_defaults"] is False, "effective sampling mismatch")
        check_guidance(row, attempt, len(packet["damaged_text"]))
    need(plan["model"] == previous_run["plan"]["model"], "Qwen checkpoint differs from v2")
    return rows, baseline, packets, run, previous_run, selection, independent, {"source": source_ids, "previous": old_ids, "original_manifest": identity(args.originals / "ORIGINAL_ARTIFACT_MANIFEST.json"), "prediction_seal": identity(args.originals / "PREDICTIONS_FIXED_BEFORE_SCORING.json"), "outputs": identity(args.originals / "OUTPUTS.json"), "retention_commit": args.retention_commit}


def group_specs(selection):
    result = [("all_records", "all")]
    for split, people in selection["participants"].items():
        result.extend((split, p) for p in ["all"] + people)
    return result


def members(rows, split, person):
    return [r for r in rows if (split == "all_records" or r["split"] == split)
            and (person == "all" or r["participant_id"] == person)]


def analyze(actual, selection):
    groups, ce_rows, paired, pair_groups, ce_pairs, consistency = [], [], [], [], [], []
    arms = list(ARMS) + ["v2_mask_only"]
    by_arm = {arm: [r for r in actual if r["arm"] == arm] for arm in arms}
    for arm, rows in by_arm.items():
        for split, person in group_specs(selection):
            selected = members(rows, split, person)
            if not selected:
                continue
            groups.append({"arm": arm, "split": split, "participant_id": person, **reference.summarize(selected),
                           "lookahead_preparation_seconds": math.fsum(r["lookahead_preparation_seconds"] for r in selected),
                           "guidance_processor_wall_seconds": math.fsum(r["guidance_processor_wall_seconds"] for r in selected)})
            for quality, rho, fee, basis in itertools.product(("missing_accuracy", "byte_edit_quality"), (1, 2), reference.FEES, ("output_tokens", "input_plus_output_tokens")):
                values = [Fraction(r[quality]) - fee * (r["output_token_count"] + (r["input_token_count"] if basis == "input_plus_output_tokens" else 0)) for r in selected]
                value, precise = reference.ce(values, rho)
                ce_rows.append({"arm": arm, "split": split, "participant_id": person, "quality_metric": quality,
                                "rho": rho, "token_fee": str(fee), "cost_basis": basis, "contexts": len(selected),
                                "mean_reward": str(sum(values) / len(values)), "empirical_ce": value, "decimal80_ce": precise})
    comparisons = [("within_v3", a, b) for a, b in PAIRS] + [("descriptive_cross_run_v2", arm, "v2_mask_only") for arm in ARMS]
    for kind, first, second in comparisons:
        a = {r["packet_index"]: r for r in by_arm[first]}
        b = {r["packet_index"]: r for r in by_arm[second]}
        need(a.keys() == b.keys(), "paired context coverage differs")
        subset = []
        for index in sorted(a):
            x, y = a[index], b[index]
            record = {"comparison_kind": kind, "first_arm": first, "second_arm": second, "packet_index": index,
                      "split": x["split"], "participant_id": x["participant_id"], "raw_text_identical": x["raw_text"] == y["raw_text"],
                      "token_ids_identical": x["output_token_ids"] == y["output_token_ids"],
                      "missing_accuracy_difference": str(Fraction(x["missing_accuracy"]) - Fraction(y["missing_accuracy"])),
                      "byte_edit_difference": str(Fraction(x["byte_edit_quality"]) - Fraction(y["byte_edit_quality"])),
                      "exact_caption_difference": int(x["exact_caption"]) - int(y["exact_caption"]),
                      "input_token_difference": x["input_token_count"] - y["input_token_count"],
                      "output_token_difference": x["output_token_count"] - y["output_token_count"]}
            for key in ("generation_call_wall_seconds", "preparation_wall_seconds", "lookahead_preparation_seconds", "guidance_processor_wall_seconds"):
                record[key + "_difference"] = x[key] - y[key]
            subset.append(record)
        paired.extend(subset)
        for split, person in group_specs(selection):
            chosen = members(subset, split, person)
            if not chosen:
                continue
            diffs = [Fraction(r["missing_accuracy_difference"]) for r in chosen]
            pair_groups.append({"comparison_kind": kind, "first_arm": first, "second_arm": second, "split": split,
                                "participant_id": person, "contexts": len(chosen), "raw_text_identical": sum(r["raw_text_identical"] for r in chosen),
                                "token_ids_identical": sum(r["token_ids_identical"] for r in chosen), "first_higher_missing": sum(d > 0 for d in diffs),
                                "equal_missing": sum(d == 0 for d in diffs), "first_lower_missing": sum(d < 0 for d in diffs),
                                "mean_missing_difference": str(sum(diffs) / len(diffs)),
                                "mean_byte_edit_difference": str(sum(Fraction(r["byte_edit_difference"]) for r in chosen) / len(chosen)),
                                "exact_caption_difference": sum(r["exact_caption_difference"] for r in chosen),
                                "input_token_difference": sum(r["input_token_difference"] for r in chosen),
                                "output_token_difference": sum(r["output_token_difference"] for r in chosen)})
    ce_index = {(r["arm"], r["split"], r["participant_id"], r["quality_metric"], r["rho"], r["token_fee"], r["cost_basis"]): r for r in ce_rows}
    for kind, first, second in comparisons:
        for row in [r for r in ce_rows if r["arm"] == first]:
            key = (second, row["split"], row["participant_id"], row["quality_metric"], row["rho"], row["token_fee"], row["cost_basis"])
            other = ce_index[key]
            ce_pairs.append({"comparison_kind": kind, "first_arm": first, "second_arm": second,
                             **{k: row[k] for k in ("split", "participant_id", "quality_metric", "rho", "token_fee", "cost_basis", "contexts")},
                             "first_ce": row["empirical_ce"], "second_ce": other["empirical_ce"], "ce_difference": row["empirical_ce"] - other["empirical_ce"]})
    for index in sorted({r["packet_index"] for r in by_arm[ARMS[0]]}):
        selected = [next(r for r in by_arm[arm] if r["packet_index"] == index) for arm in ARMS]
        consistency.append({"packet_index": index, "split": selected[0]["split"], "participant_id": selected[0]["participant_id"],
                            "all_three_texts_identical": len({r["raw_text"] for r in selected}) == 1,
                            "all_three_token_sequences_identical": len({tuple(r["output_token_ids"]) for r in selected}) == 1,
                            "all_three_quality_vectors_identical": len({(r["missing_accuracy"], r["byte_edit_quality"], r["exact_caption"], r["constraint_valid"]) for r in selected}) == 1})
    return {"groups": groups, "ce": ce_rows, "paired_contexts": paired, "paired_groups": pair_groups, "ce_pairs": ce_pairs, "consistency": consistency}


def report(out, result):
    main = result["main_contrast"]
    lines = ["# V3 固定有限 guide × 冻结 Qwen：三臂独立评分", "",
             f"同次运行 sealed_test 的 NDU−NLL：平均缺字正确率差 **{float(Fraction(main['missing_accuracy_difference'])):+.10f}**；经验 CE（rho=2、fee=0）差 **{main['empirical_ce_difference']:+.10f}**。全部负向或零结果保留。",
             "", "原 actor 指标及三臂在云执行前冻结；本评分实现和细化敏感性表在 actor 已 dispatch 后、评分者读取新输出之前冻结。旧目标和 v2 结果先前已被读取，因此不是新盲测，也不把新增敏感性表称为完整预注册。",
             "", "| Arm | Split | Outputs | Valid | Exact captions | Missing accuracy | Byte edit quality |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for row in result["groups"]:
        if row["participant_id"] == "all" and row["split"] != "all_records":
            lines.append(f"| {row['arm']} | {row['split']} | {row['contexts']} | {row['constraint_valid_count']} | {row['exact_caption_count']} | {float(Fraction(row['mean_missing_accuracy'])):.10f} | {float(Fraction(row['mean_byte_edit_quality'])):.10f} |")
    lines += ["", "## 三臂一致性与配对", "",
              f"96 个上下文中，三臂 raw_text 完全相同 {sum(r['all_three_texts_identical'] for r in result['consistency'])} 个；三臂 token IDs 完全相同 {sum(r['all_three_token_sequences_identical'] for r in result['consistency'])} 个；质量向量完全相同 {sum(r['all_three_quality_vectors_identical'] for r in result['consistency'])} 个。",
              "同次运行的每个 context 使用相同输入、prompt 和 seed，按 initial/NLL/NDU 固定顺序执行。所有三种 arm 配对、逐例差、每参与者 win/tie/loss 与 CE 差完整保存。固定顺序的 wall 差不能解释为随机化的算法速度优势。v2 的三组比较都标为跨运行描述，不能混入 v3 同运行配对。",
              "", "## 成本分层", "", "| Arm | Input tokens | Output tokens | Prep wall | Lookahead subset | Generation wall | Processor subset |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for row in result["groups"]:
        if row["participant_id"] == "all" and row["split"] == "all_records":
            lines.append(f"| {row['arm']} | {row['input_tokens']} | {row['output_tokens']} | {row['preparation_wall_seconds']:.6f} | {row['lookahead_preparation_seconds']:.6f} | {row['generation_wall_seconds']:.6f} | {row['guidance_processor_wall_seconds']:.6f} |")
    lines += ["", "Lookahead 已包含在 preparation 内；processor 已包含在 generation 内；CUDA event span 与 generation wall 重叠，不能相加。每臂的全部 input tokens 按每次真实调用计数。guide 下载和模型加载是共享设置，单列在 SUMMARY.json，不重复分摊成三次执行。RUN_MANIFEST 的 actor wall 在最后 archive 刷新前截取，最终刷新若未包含在该原件内明确留作未覆盖项。未记录的 process CPU 不填零。",
              "效用敏感性表分别使用 output-only 和 input+output 两种 token 费用基准，fee=0、1/256、1/64，rho=1、2，Q 分别为缺字正确率与编辑质量。全部经验 CE 用 80 位 decimal 复核。tokenfee 是声明的效用惩罚；实际准备、引导和生成 wall 另外报告，没有把秒和 token 费用混成一种成本或美元价格。",
              "", "## 验证与结论边界", "",
              "全部 retained 原件、bundle、10个原始 artifact、guide checkpoint 身份、input/prompt/seed、rawSHA/token/EOS、guidance step continuity、采样配置和成本子集通过 admission 后才读取评分目标。逐例缺字和编辑距离经第二实现核验。原始输出、guide 和 Qwen 均未修改；评分不调用模型。",
              "有限 guide 只近似剩余合法事件概率；实际 Qwen 还使用温度及 top-k/top-p。结果不是精确 Qwen Doob 条件律，不是新的神经 NDU 训练，也不是多模态 portfolio 最优解。所有观察限于复用开发 cohort、一次既有 guide 初始化和每臂每输入一次抽样，没有总体显著性推断。", ""]
    (out / "RESULTS_ZH.md").write_text("\n".join(lines))


def execute(args):
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    started, wall, cpu, targets_opened = datetime.now(ZoneInfo("America/New_York")).isoformat(), time.perf_counter(), time.process_time(), False
    try:
        rows, baseline, packets, run, previous_run, selection, independent, ids = admit(args, out)
        write(out / "ADMISSION_PASSED.json", {"passed": True, "targets_opened": False, "identities": ids,
                                             "source_commit": SOURCE_COMMIT, "admitted_at": datetime.now(ZoneInfo("America/New_York")).isoformat()})
        targets_opened = True
        targets, target_ids = {}, {}
        for split in ("train", "calibration", "sealed_test"):
            path = args.target_dir / ("TARGETS_" + split + ".json")
            expected = next(r for r in selection["artifacts"] if r["name"] == "scoring_only/" + path.name)
            target_ids[split] = identity(path)
            need(target_ids[split] == {k: expected[k] for k in ("bytes", "sha256")}, "target identity mismatch")
            document = read(path)
            need(document["experimental_split"] == split and len(document["packets"]) == 32, "target split coverage mismatch")
            targets.update({r["packet_index"]: r for r in document["packets"]})
        actual = []
        for row in rows + baseline:
            index = row["packet_index"]
            target, mask = targets[index], packets[index]["damaged_text"]
            metrics = common.metrics(row["raw_text"], target["target_text"], mask)
            a, b = row["raw_text"].encode(), target["target_text"].encode()
            need(Fraction(metrics["byte_edit_quality"]) == 1 - Fraction(independent.distance(a, b), max(1, len(a), len(b))), "independent edit disagreement")
            holes = [i for i, c in enumerate(mask) if c == "_"]
            need(Fraction(metrics["missing_accuracy"]) == Fraction(sum(i < len(row["raw_text"]) and row["raw_text"][i] == target["target_text"][i] for i in holes), len(holes)), "independent missing disagreement")
            actual.append({"arm": row.get("guide_arm", "v2_mask_only"), "split": row["experimental_split"], "participant_id": target["participant_id"],
                           **{k: row[k] for k in ("packet_index", "seed", "raw_text", "raw_text_sha256", "damaged_input_sha256", "output_token_ids", "input_token_count", "output_token_count", "generation_call_wall_seconds", "preparation_wall_seconds", "cuda_event_span_milliseconds")},
                           "lookahead_preparation_seconds": row.get("lookahead_preparation_seconds", 0.0),
                           "guidance_processor_wall_seconds": row.get("guidance", {}).get("processor_wall_seconds", 0.0), **metrics})
        result = analyze(actual, selection)
        for name, data in (("ACTUAL_OUTPUT_METRICS", actual), ("GROUP_METRICS", result["groups"]), ("EMPIRICAL_CE", result["ce"]),
                           ("PAIRED_CONTEXTS", result["paired_contexts"]), ("PAIRED_GROUPS", result["paired_groups"]),
                           ("CE_DIFFERENCES", result["ce_pairs"]), ("THREE_ARM_CONSISTENCY", result["consistency"])):
            common.csv_file(out / (name + ".csv"), data)
        main_pair = next(r for r in result["paired_groups"] if r["first_arm"] == "ndu" and r["second_arm"] == "conditional_nll" and r["split"] == "sealed_test" and r["participant_id"] == "all")
        main_ce = next(r for r in result["ce_pairs"] if r["first_arm"] == "ndu" and r["second_arm"] == "conditional_nll" and r["split"] == "sealed_test" and r["participant_id"] == "all" and r["quality_metric"] == "missing_accuracy" and r["rho"] == 2 and r["token_fee"] == "0" and r["cost_basis"] == "output_tokens")
        result.update(schema="hepta.ndu.guided288-semantic-scores.v1", passed=True, started_at=started,
                      finished_at=datetime.now(ZoneInfo("America/New_York")).isoformat(), identities=ids, target_identities=target_ids,
                      scorer_source=identity(Path(__file__)), scoring_plan=read(HERE / "SCORING_PLAN.json"),
                      main_contrast={"missing_accuracy_difference": main_pair["mean_missing_difference"], "empirical_ce_difference": main_ce["ce_difference"]},
                      actor_shared_costs={k: run[k] for k in ("wall_seconds", "metadata_download_seconds", "weight_download_seconds", "load_seconds", "tokenizer_admission_seconds", "guide_download_and_load_seconds", "completed_archive_refresh_seconds", "final_archive_refresh_after_manifest_capture")},
                      runtime_comparison={"v3_libraries": run["libraries"], "v2_libraries": previous_run["libraries"], "v3_device": run["device"], "v2_device": previous_run["device"], "v2_actor_wall_seconds": previous_run["wall_seconds"]},
                      verification={"independent_edit_rows": len(actual), "independent_missing_rows": len(actual), "decimal80_ce_cases": len(result["ce"])},
                      scoring_cost={"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu},
                      final_archive_refresh_seconds_in_original_manifest=None, process_cpu_seconds_in_original_manifest=None,
                      new_model_calls=0, target_text_exported=False, post_score_tuning=False)
        write(out / "SUMMARY.json", result)
        report(out, result)
        print(json.dumps({"passed": True, "main_contrast": result["main_contrast"], "verification": result["verification"], "scoring_cost": result["scoring_cost"]}))
    except Exception as error:
        write(out / "SCORING_FAILURE.json", {"type": type(error).__name__, "message": str(error), "targets_opened": targets_opened,
                                             "started_at": started, "wall_seconds": time.perf_counter()-wall})
        raise


def prepare():
    _, _, ids = source_admission()
    samples = [("abcd", "a_c_", ["axcy", "abcy", "abcd"]), ("wxyz", "w_y_", ["wayq", "wxyz", "wayq"])]
    actual = []
    for index, (target, mask, outputs) in enumerate(samples):
        for arm, text in zip(list(ARMS)+["v2_mask_only"], outputs+[outputs[0]]):
            actual.append({"arm": arm, "split": "synthetic", "participant_id": "S"+str(index), "packet_index": index,
                           "raw_text": text, "output_token_ids": list(text.encode()), "input_token_count": 7, "output_token_count": 5,
                           "generation_call_wall_seconds": 2.0, "preparation_wall_seconds": 1.0, "cuda_event_span_milliseconds": 1900.,
                           "lookahead_preparation_seconds": .2 if arm != "v2_mask_only" else 0.,
                           "guidance_processor_wall_seconds": .1 if arm != "v2_mask_only" else 0., **common.metrics(text, target, mask)})
    result = analyze(actual, {"participants": {"synthetic": ["S0", "S1"]}})
    pair = next(r for r in result["paired_groups"] if r["first_arm"] == "ndu" and r["second_arm"] == "conditional_nll" and r["split"] == "all_records")
    need(Fraction(pair["mean_missing_difference"]) == Fraction(-1, 4) and pair["first_higher_missing"] == pair["first_lower_missing"] == 1, "synthetic pairing failed")
    verification = {"passed": True, "natural_targets_read": False, "new_v3_outputs_read": False,
                    "synthetic_contexts": 2, "decimal_ce_cases": len(result["ce"]), "pairing_negative_result_retained": True,
                    "source": identity(Path(__file__)), "executed_at": datetime.now(ZoneInfo("America/New_York")).isoformat()}
    need(not (HERE / "SCORING_SOURCE_FREEZE.json").exists(), "scoring source already frozen")
    write(HERE / "SYNTHETIC_VERIFICATION.json", verification)
    freeze = {"schema": "hepta.ndu.guided288-scoring-source-freeze.v1", "created_at": datetime.now(ZoneInfo("America/New_York")).isoformat(),
              "source": identity(Path(__file__)), "dependencies": ids, "new_v3_outputs_read": False,
              "actor_already_dispatched": True, "first_output_precedence_claimed": False,
              "old_targets_previously_read": True, "source_commit": SOURCE_COMMIT,
              "synthetic_verification": identity(HERE / "SYNTHETIC_VERIFICATION.json")}
    write(HERE / "SCORING_SOURCE_FREEZE.json", freeze)
    print(json.dumps(freeze))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--originals", type=Path, default=V3 / "runtime/originals")
    parser.add_argument("--target-dir", type=Path, default=BRIDGE / "reproduction/scoring_only")
    parser.add_argument("--out", type=Path, default=HERE / "results")
    parser.add_argument("--original-manifest-sha256")
    parser.add_argument("--prediction-seal-sha256")
    parser.add_argument("--retention-commit")
    args = parser.parse_args()
    need(args.prepare != args.execute, "choose prepare or execute")
    if args.prepare:
        prepare()
    else:
        for value, length in ((args.original_manifest_sha256, 64), (args.prediction_seal_sha256, 64), (args.retention_commit, 40)):
            need(isinstance(value, str) and len(value) == length and all(c in "0123456789abcdef" for c in value), "external output retention identity required")
        execute(args)
