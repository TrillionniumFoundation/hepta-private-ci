"""Independent semantic scoring of sealed raw constrained Qwen generations."""
import argparse
from datetime import datetime
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
V2 = HERE.parent
BRIDGE = V2.parent.parent / "conditional_bridge_20261219"
SELECTION = V2.parent / "new_cohort/runtime_v2/selection"
sys.path.insert(0, str(BRIDGE))
import score_bridge as common

need, identity, read, write = common.need, common.identity, common.read, common.write
SOURCE_COMMIT = "ae4b632140444c8a02ca4961d26c43f1e2003511"
PINS = {
    "frozen_bundle/BUNDLE_MANIFEST.json": "ac86164899340b9a6b5842eeb5abcfc29c1d2ed0ca4f1ab7eb8fb0741e760d96",
    "runtime/originals/ORIGINAL_ARTIFACT_MANIFEST.json": "65965891f936a031d52d84ac1c3169014f72d15958dc63226c49dc254afeb0f2",
    "runtime/originals/OUTPUTS.json": "67b7d35a1b7ea1b5719b89a1bb0d8f07c68ed3774be43b140fc5e475cfad302b",
    "runtime/originals/PREDICTIONS_FIXED_BEFORE_SCORING.json": "b29eec1508e0b3aa86894f166c8bc9b4a68a28bad437a34b290ba59557aa13a3",
    "runtime/ORIGINAL_VERIFICATION.json": "348a2e8ec9a9c565b3acb883adc8404d3c6adbe6f1fa542c927c43c4f1eb4d42",
    "runtime/EXTERNAL_SOURCE_RETENTION.json": "805739a86680eca050da543da2290a67950cf7178ebeb42c8b30f0f79f572ba7",
}
FEES = (Fraction(0), Fraction(1, 256), Fraction(1, 64))
RHOS = (1, 2)


def admit():
    ids = {}
    for name, expected in PINS.items():
        ids[name] = identity(V2 / name)
        need(ids[name]["sha256"] == expected, "pinned identity changed: " + name)
    need(identity(BRIDGE / "score_bridge.py")["sha256"] == "9b01b2e8af21741d897055e9736a1fe0b5d0e59465b13f839360a89b64cbcb48", "metric source changed")
    independent_path = BRIDGE / "scores_20261219/verify_results.py"
    need(identity(independent_path)["sha256"] == "ff1b807d1f0ad4bedbcecfc5d6a22bdd9eb6fd8d657cd378fb41e038af1a228c", "independent edit source changed")
    original = V2 / "runtime/originals"
    artifacts = read(original / "ORIGINAL_ARTIFACT_MANIFEST.json")["files"]
    need(len(artifacts) == 9 and len({r["name"] for r in artifacts}) == 9, "original artifact count mismatch")
    for artifact in artifacts:
        need(Path(artifact["name"]).name == artifact["name"], "invalid artifact path")
        need(identity(original / artifact["name"]) == {k: artifact[k] for k in ("bytes", "sha256")}, "original artifact mismatch: " + artifact["name"])
    bundle = read(V2 / "frozen_bundle/BUNDLE_MANIFEST.json")
    need(bundle["frozen_before_new_model_outputs"] is True and bundle["targets_read"] is False, "bundle chronology mismatch")
    for name, expected in bundle["files"].items():
        need(identity(V2 / "frozen_bundle" / name) == expected, "bundle content mismatch")
    for name in ("PLAN.json", "INPUTS.json"):
        need(identity(original / name) == bundle["files"][name], "actor did not use frozen " + name)
    retention = read(V2 / "runtime/EXTERNAL_SOURCE_RETENTION.json")
    need(retention["commit"] == SOURCE_COMMIT and retention["retained_before_execution"] is True, "external freeze chronology mismatch")
    need(retention["source_sha256"] == bundle["files"]["cloud_task.py"]["sha256"] and retention["plan_sha256"] == bundle["files"]["PLAN.json"]["sha256"], "external source binding mismatch")
    fixed = read(original / "PREDICTIONS_FIXED_BEFORE_SCORING.json")
    for field, filename in (("input_sha256", "INPUTS.json"), ("outputs_sha256", "OUTPUTS.json"), ("plan_sha256", "PLAN.json"), ("tokenizer_admission_sha256", "TOKENIZER_ADMISSION.json")):
        need(fixed[field] == identity(original / filename)["sha256"], "prediction freeze mismatch: " + field)
    need(fixed["outputs_fixed"] is True and fixed["model_calls"] == 96 and fixed["model_training"] is False
         and fixed["target_content_received"] is False and fixed["reused_previously_scored_cohort"] is True, "prediction declaration mismatch")
    verification = read(V2 / "runtime/ORIGINAL_VERIFICATION.json")
    need(verification["passed"] is True and verification["artifact_files_verified"] == 9
         and verification["independent_token_byte_reconstruction"] is True and verification["semantic_targets_read"] is False, "raw verification incomplete")
    tokenizer = read(original / "TOKENIZER_ADMISSION.json")
    need(tokenizer["passed"] is True and tokenizer["model_calls"] == 0, "tokenizer admission failed")
    need(read(original / "ADAPTER_TENSOR_CHECKS.json")["passed"] is True, "tensor adapter checks failed")
    plan, run = read(original / "PLAN.json"), read(original / "RUN_MANIFEST.json")
    need(run["passed"] is True and run["verified_outputs"] == 96 and run["plan"] == plan, "run completion/plan mismatch")
    need(run["module_identities"] == bundle["modules"] and run["model_training"] is False and run["target_content_received"] is False, "run isolation/source mismatch")
    need(identity(SELECTION / "SELECTION_MANIFEST.json")["sha256"] == "0cbbb6d1f40975173b6f6e0c4ecfff1fd8f46df2075e33a483d1e9e710eaf549", "historical cohort changed")
    selection = read(SELECTION / "SELECTION_MANIFEST.json")
    packets = []
    for split in ("train", "calibration", "sealed_test"):
        filename = "INPUTS_" + split + ".json"
        expected = next(row for row in selection["artifacts"] if row["name"] == "actor_inputs/" + filename)
        path = SELECTION / "actor_inputs" / filename
        need(identity(path) == {k: expected[k] for k in ("bytes", "sha256")}, "original input identity mismatch")
        declared = next(row for row in plan["cohort"]["inputs"] if row["name"] == filename)
        need(identity(path) == {k: declared[k] for k in ("bytes", "sha256")}, "plan input identity mismatch")
        packets.extend({**row, "experimental_split": split} for row in read(path)["packets"])
    input_document = read(original / "INPUTS.json")
    need(input_document["target_content_included"] is False and input_document["packets"] == packets, "actor input content mismatch")
    payload = read(original / "OUTPUTS.json")
    need(payload["complete"] is True and payload["target_content_received"] is False, "payload incomplete or leaked")
    rows, attempts = payload["records"], run["attempts"]
    need(len(rows) == len(attempts) == len(packets) == 96, "input/output/attempt coverage mismatch")
    need(len({(row["experimental_split"], row["packet_index"]) for row in rows}) == 96, "duplicate outputs")
    for row, packet, attempt in zip(rows, packets, attempts):
        need((row["experimental_split"], row["packet_index"]) == (packet["experimental_split"], packet["packet_index"])
             == (attempt["experimental_split"], attempt["packet_index"]), "output ordering changed")
        need(row["damaged_input_sha256"] == packet["input_sha256"] == hashlib.sha256(packet["damaged_text"].encode("ascii")).hexdigest(), "raw input binding mismatch")
        need(row["postprocessing_applied"] is False and row["raw_bytes_verified"] is True and row["eos_observed"] is True, "raw generation contract mismatch")
        need(hashlib.sha256(row["raw_text"].encode("utf-8")).hexdigest() == row["raw_text_sha256"], "raw text identity mismatch")
        need(packet["damaged_text"] in row["prompt"], "prompt/input mismatch")
        need(type(row["input_token_count"]) is int and row["input_token_count"] > 0, "input token count invalid")
        tokens = row["output_token_ids"]
        need(len(tokens) == row["output_token_count"] > 0 and all(type(i) is int and i >= 0 for i in tokens), "output token count invalid")
        need(tokens[-1] in tokenizer["eos_token_ids"] and not set(tokens[:-1]).intersection(tokenizer["eos_token_ids"]), "terminal EOS mismatch")
        need(tokens == attempt["raw_generated_ids"] and row["seed"] == attempt["seed"] == plan["generation"]["seed_base"] + packet["packet_index"], "attempt token/seed binding mismatch")
        need(row["output_token_count"] <= row["maximum_new_tokens"] == len(packet["damaged_text"]) + 1, "token limit mismatch")
        need(attempt["synchronized_completed"] is True and attempt["verified_output_retained"] is True, "attempt completion mismatch")
        for key, other in (("generation_call_wall_seconds", "generation_wall_seconds"), ("preparation_wall_seconds", "preparation_seconds"), ("cuda_event_span_milliseconds", "cuda_event_span_milliseconds")):
            need(math.isfinite(row[key]) and row[key] >= 0 and row[key] == attempt[other], "attempt cost binding mismatch")
        config = attempt["effective_generation_config"]
        need(all(config[k] == plan["generation"][k] for k in ("do_sample", "temperature", "top_k", "top_p", "num_beams"))
             and attempt["use_model_defaults"] is False, "effective sampling changed")
    need(sum(row["input_token_count"] for row in rows) == verification["input_tokens"] == 6693, "input total mismatch")
    need(sum(row["output_token_count"] for row in rows) == verification["output_tokens"] == 1058, "output total mismatch")
    spec = importlib.util.spec_from_file_location("independent_cloud_edit", independent_path)
    independent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(independent)
    return rows, packets, run, selection, ids, verification, independent


def ce(values, rho):
    low_precision = -math.log(math.fsum(math.exp(-rho * float(x)) for x in values) / len(values)) / rho
    with localcontext() as context:
        context.prec = 80
        moment = sum((-rho * Decimal(x.numerator) / Decimal(x.denominator)).exp() for x in values) / len(values)
        precise = -moment.ln() / rho
    need(abs(float(precise) - low_precision) < 2e-14, "independent decimal CE mismatch")
    return float(precise), str(precise)


def summarize(rows):
    return {"contexts": len(rows), "constraint_valid_count": sum(row["constraint_valid"] for row in rows),
            "exact_caption_count": sum(row["exact_caption"] for row in rows),
            "mean_missing_accuracy": str(sum(Fraction(row["missing_accuracy"]) for row in rows) / len(rows)),
            "mean_byte_edit_quality": str(sum(Fraction(row["byte_edit_quality"]) for row in rows) / len(rows)),
            "mean_known_accuracy": str(sum(Fraction(row["known_accuracy"]) for row in rows) / len(rows)),
            "input_tokens": sum(row["input_token_count"] for row in rows),
            "output_tokens": sum(row["output_token_count"] for row in rows),
            "generation_wall_seconds": math.fsum(row["generation_call_wall_seconds"] for row in rows),
            "preparation_wall_seconds": math.fsum(row["preparation_wall_seconds"] for row in rows),
            "cuda_event_span_seconds": math.fsum(row["cuda_event_span_milliseconds"] for row in rows) / 1000}


def report(out, result):
    lines = ["# 云端 96 条冻结原始生成：独立语义评分", "",
             "本次评分对象是冻结 Qwen3-0.6B 在已使用开发 cohort 上的一次约束生成，每个输入只调用一次。没有模型权重训练，也不是动态 initial+refinement 的 192 次调用流程。直接评分 raw_text，没有投影、补写或后处理。",
             "", "## 原始输出质量", "", "| Split | Contexts | Valid | Exact captions | Missing accuracy | Byte edit quality | Known accuracy |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for group in result["groups"]:
        if group["participant_id"] == "all":
            lines.append(f"| {group['split']} | {group['contexts']} | {group['constraint_valid_count']} | {group['exact_caption_count']} | {float(Fraction(group['mean_missing_accuracy'])):.10f} | {float(Fraction(group['mean_byte_edit_quality'])):.10f} | {float(Fraction(group['mean_known_accuracy'])):.10f} |")
    lines += ["", "全部 split 与 12 名参与者分别记录在 GROUP_METRICS.csv。每例原文、输入绑定、token 数、耗时和四类质量指标记录在 ACTUAL_OUTPUT_METRICS.csv；没有输出参考目标文本。",
              "", "## 经验 CE 与 token 费用", "",
              "对已发生的每个 raw output，分别以缺字正确率和 byte edit quality 为 Q，计算 R = Q − eta × output_token_count。eta 为 0、1/256、1/64；rho 为 1、2。output token 数包括实际 EOS；input token 数另行报告。eta 是声明的抽象 token 惩罚，不是美元费用，也不代表准备耗时为零。经验 CE 为 −log(mean exp(−rho R))/rho。",
              "", "这是跨上下文各一次样本的经验量，不是神经模型全部输出分布的精确 CE。使用两种 Q 避免把编辑相似度与缺字恢复混为一个指标；全部 192 个 group/metric/rho/fee 值保存在 EMPIRICAL_CE.csv，并经 80 位 decimal 独立验证。",
              "", "| Split | Q | rho | eta | Empirical CE |", "|---|---|---:|---:|---:|"]
    for row in result["ce"]:
        if row["participant_id"] == "all" and row["split"] == "sealed_test":
            lines.append(f"| {row['split']} | {row['quality_metric']} | {row['rho']} | {row['token_fee']} | {row['empirical_ce']:.10f} |")
    costs = result["costs"]
    lines += ["", "## 实际执行成本", "",
              f"96 次调用共 {costs['input_tokens']} input tokens、{costs['output_tokens']} output tokens。generation call wall 合计 {costs['generation_wall_seconds']:.6f} 秒；逐输入 FSA/CPU 准备 wall 合计 {costs['preparation_wall_seconds']:.6f} 秒。后者是墙钟计时，不是 process CPU seconds；原始运行未提供该项 CPU 用量。",
              f"actor 全流程 wall {costs['actor_total_wall_seconds']:.6f} 秒已经包含这些分项，不能再相加。另有 metadata 下载 {costs['metadata_download_seconds']:.6f} 秒、权重下载 {costs['weight_download_seconds']:.6f} 秒、模型加载 {costs['load_seconds']:.6f} 秒、tokenizer admission {costs['tokenizer_admission_seconds']:.6f} 秒，均属于同一 actor 的已有成本记录。CUDA event span 与 generation wall 是不同嵌套口径。",
              f"事后评分 wall {costs['scoring_wall_seconds']:.6f} 秒、CPU {costs['scoring_cpu_seconds']:.6f} 秒，是额外本地评估成本。v1 的 normalizer admission 失败与其 0 次模型调用保留在原工程记录中，不改写成成功执行或零实际准备费用。",
              "", "## 身份与解释边界", "",
              f"云源码在 commit `{SOURCE_COMMIT}` 外部冻结。评分在读取目标前验证全部 9 个原始 artifacts、bundle/source/prediction freeze、原始 actor-input bindings、96 条唯一顺序、raw SHA、原始 token IDs/计数、EOS 与实际 attempt 配置及成本。原始独立 token→bytes 复核结果同时核验；本次没有重新下载 tokenizer 或重新执行神经生成。",
              "", "本轮使用先前已评分的公开 annotation cohort，历史结果参与了方法开发。它验证冻结 decoder 的直接约束生成质量，不能称为新的独立 held-out 证明、完整条件分布采样、NDU 模型训练或全局输出 portfolio 最优。有限字符生成器和本模型在参数、训练数据、推理机制与资源上不同，不作跨模型优越性结论。评分后没有重采样、调参或训练。公开 annotation 来源与 CC BY-NC 4.0 归属沿用 reproduction/DATA_ATTRIBUTION.md。", ""]
    (out / "RESULTS_ZH.md").write_text("\n".join(lines))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-dir", type=Path, default=BRIDGE / "reproduction/scoring_only")
    args = parser.parse_args()
    need(not any((HERE / name).exists() for name in ("SUMMARY.json", "ADMISSION_PASSED.json", "SCORING_FAILURE.json")), "new score directory required")
    wall, cpu, target_opened = time.perf_counter(), time.process_time(), False
    started = datetime.now(ZoneInfo("America/New_York")).isoformat()
    source_freeze = {"schema": "hepta.ndu.cloud96-semantic-scorer-freeze.v1", "created_at": started,
                     "targets_opened": False, "source": identity(Path(__file__)),
                     "metrics_source": identity(BRIDGE / "score_bridge.py"),
                     "independent_edit_source": identity(BRIDGE / "scores_20261219/verify_results.py"),
                     "fees": [str(x) for x in FEES], "rhos": RHOS, "quality_metrics": ["missing_accuracy", "byte_edit_quality"], "argv": sys.argv}
    write(HERE / "SCORER_SOURCE_FREEZE.json", source_freeze)
    try:
        rows, packets, run, selection, ids, verification, independent = admit()
        write(HERE / "ADMISSION_PASSED.json", {"passed": True, "targets_opened": False, "identities": ids,
                                              "original_files_verified": 9, "source_freeze": source_freeze,
                                              "admitted_at": datetime.now(ZoneInfo("America/New_York")).isoformat()})
        target_opened = True
        targets, target_ids = {}, {}
        for split in ("train", "calibration", "sealed_test"):
            path = args.target_dir / ("TARGETS_" + split + ".json")
            expected = next(row for row in selection["artifacts"] if row["name"] == "scoring_only/" + path.name)
            target_ids[split] = identity(path)
            need(target_ids[split] == {k: expected[k] for k in ("bytes", "sha256")}, "target identity mismatch")
            document = read(path)
            need(document["experimental_split"] == split and len(document["packets"]) == 32, "target coverage mismatch")
            for target in document["packets"]:
                targets[split, target["packet_index"]] = target
        actual = []
        for row, packet in zip(rows, packets):
            target = targets[row["experimental_split"], row["packet_index"]]
            mask, reference, text = packet["damaged_text"], target["target_text"], row["raw_text"]
            metric = common.metrics(text, reference, mask)
            a, b = text.encode(), reference.encode()
            need(Fraction(metric["byte_edit_quality"]) == 1 - Fraction(independent.distance(a, b), max(1, len(a), len(b))), "independent edit disagreement")
            holes = [i for i, char in enumerate(mask) if char == "_"]
            need(Fraction(metric["missing_accuracy"]) == Fraction(sum(i < len(text) and text[i] == reference[i] for i in holes), len(holes)), "independent missing accuracy disagreement")
            actual.append({"split": row["experimental_split"], "participant_id": target["participant_id"],
                           "packet_index": row["packet_index"], "raw_text": text, "raw_text_sha256": row["raw_text_sha256"],
                           "damaged_input_sha256": row["damaged_input_sha256"], "seed": row["seed"],
                           **{k: row[k] for k in ("input_token_count", "output_token_count", "generation_call_wall_seconds", "preparation_wall_seconds", "cuda_event_span_milliseconds")}, **metric})
        groups, ces = [], []
        selections = [("all_records", "all", actual)]
        for split in ("train", "calibration", "sealed_test"):
            selections.append((split, "all", [row for row in actual if row["split"] == split]))
            for person in selection["participants"][split]:
                selected = [row for row in actual if row["split"] == split and row["participant_id"] == person]
                need(len(selected) == 8, "participant coverage mismatch")
                selections.append((split, person, selected))
        for split, person, selected in selections:
            groups.append({"split": split, "participant_id": person, **summarize(selected)})
            for quality in ("missing_accuracy", "byte_edit_quality"):
                for rho in RHOS:
                    for fee in FEES:
                        rewards = [Fraction(row[quality]) - fee * row["output_token_count"] for row in selected]
                        value, precise = ce(rewards, rho)
                        ces.append({"split": split, "participant_id": person, "contexts": len(selected),
                                    "quality_metric": quality, "rho": rho, "token_fee": str(fee),
                                    "mean_reward": str(sum(rewards) / len(rewards)), "empirical_ce": value, "decimal80_ce": precise})
        for name, values in (("ACTUAL_OUTPUT_METRICS", actual), ("GROUP_METRICS", groups), ("EMPIRICAL_CE", ces)):
            common.csv_file(HERE / (name + ".csv"), values)
        totals = summarize(actual)
        costs = {**{k: totals[k] for k in ("input_tokens", "output_tokens", "generation_wall_seconds", "preparation_wall_seconds", "cuda_event_span_seconds")},
                 **{k: run[k] for k in ("metadata_download_seconds", "weight_download_seconds", "load_seconds", "tokenizer_admission_seconds")},
                 "actor_total_wall_seconds": run["wall_seconds"], "preparation_process_cpu_seconds": None,
                 "scoring_wall_seconds": time.perf_counter() - wall, "scoring_cpu_seconds": time.process_time() - cpu}
        result = {"schema": "hepta.ndu.cloud96-semantic-scores.v1", "passed": True, "started_at": started,
                  "finished_at": datetime.now(ZoneInfo("America/New_York")).isoformat(), "source_freeze": source_freeze,
                  "identities": ids, "target_identities": target_ids, "groups": groups, "ce": ces, "costs": costs,
                  "verification": {"independent_edit_rows": len(actual), "independent_missing_rows": len(actual),
                                   "decimal80_ce_cases": len(ces), "raw_admission_receipt": verification},
                  "claim_scope": {"model_training": False, "model_calls": 96, "cohort_previously_scored": True,
                                  "dynamic_initial_plus_refinement": False, "exact_neural_output_distribution_ce": False,
                                  "cross_model_superiority_claim": False, "postprocessing_applied": False,
                                  "reference_target_text_exported": False, "post_score_tuning": False}}
        write(HERE / "SUMMARY.json", result)
        report(HERE, result)
        print(json.dumps({"passed": True, "groups": [r for r in groups if r["participant_id"] == "all"], "costs": costs, "verified_ce_cases": len(ces)}))
    except Exception as error:
        write(HERE / "SCORING_FAILURE.json", {"type": type(error).__name__, "message": str(error), "target_opened": target_opened,
                                              "started_at": started, "wall_seconds": time.perf_counter() - wall})
        raise


if __name__ == "__main__":
    main()
