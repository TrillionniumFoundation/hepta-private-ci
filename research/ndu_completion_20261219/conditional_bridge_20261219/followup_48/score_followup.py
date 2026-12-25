"""Score the externally sealed prospective cohort after complete identity admission."""
import argparse
from collections import Counter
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
import unicodedata
from zoneinfo import ZoneInfo
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import bridge
import score_bridge as scorer

SOURCE_COMMIT = "f4b6c93304b363ad555e040d57d6f641de2e856a"
SEAL_COMMIT = "22d3a822efcfbb3b5b3177a4811d4e47f6de0666"
PINNED = {
    "PLAN.json": "5ef0093bc2673c2106627f350071dd030ad57b3f36436093502de71a6725898c",
    "SOURCE_MANIFEST.json": "929dd828830cfb612d6a69abd3e5e8f9121c15c55cc3b8a062b8c9d74a9bfcc1",
    "EXCLUSIONS.json": "12a8b2d112716c1148a8b4e569197b1352520004a130df692292a45778ad8719",
    "selection": "bf2a104a450ddf3570920c61e129292a78043b3c72fdfbd19eea0869ade73aac",
    "fixed": "530245058935b037e9db75644114e910f6209c9aaf8634bc3d85809e3e534956",
    "outputs": "59c829f58a7c6422c9571e3abbc7c883eeacb0c595a9256e0a2de5a5bbec6465",
    "old_scorer": "9b01b2e8af21741d897055e9736a1fe0b5d0e59465b13f839360a89b64cbcb48",
    "independent": "ff1b807d1f0ad4bedbcecfc5d6a22bdd9eb6fd8d657cd378fb41e038af1a228c",
}
need, read, write, identity = scorer.need, scorer.read, scorer.write, scorer.identity


def pin(path, expected):
    result = identity(path)
    need(result["sha256"] == expected, "pinned identity mismatch: " + str(path))
    return result


def admit(args):
    ids = {name: pin(HERE / name, PINNED[name]) for name in ("PLAN.json", "SOURCE_MANIFEST.json", "EXCLUSIONS.json")}
    ids["selection"] = pin(args.selection / "SELECTION_MANIFEST.json", PINNED["selection"])
    ids["fixed"] = pin(args.run / "FIXED_BEFORE_SCORING.json", PINNED["fixed"])
    ids["outputs"] = pin(args.run / "OUTPUTS.json", PINNED["outputs"])
    ids["old_scorer"] = pin(HERE.parent / "score_bridge.py", PINNED["old_scorer"])
    independent_path = HERE.parent / "scores_20261219/verify_results.py"
    ids["independent"] = pin(independent_path, PINNED["independent"])
    frozen = read(HERE / "SOURCE_MANIFEST.json")
    need(frozen["new_annotations_read"] is False, "source was not frozen before new annotations")
    for artifact in frozen["artifacts"]:
        need(identity(HERE / artifact["path"]) == {k: artifact[k] for k in ("bytes", "sha256")}, "frozen source changed")
    plan, exclusions = read(HERE / "PLAN.json"), read(HERE / "EXCLUSIONS.json")
    need(plan["training"] == {"steps": 0, "risk_aversion": 2.0}, "unexpected training or risk configuration")
    need(plan["arms"] == list(plan["models"]) == ["initial", "conditional_nll", "ndu"], "model order changed")
    need(plan["evaluation"]["splits"] == ["prospective"], "unexpected split")
    need(plan["generation"]["modes"] == ["local", "bridge", "map"] and plan["generation"]["sample_seeds"] == [101, 31337, 20261219], "generation configuration changed")
    need(plan["generation"]["target_access"] is False and plan["generation"]["seed_offset"] == 30000, "generation isolation changed")
    need(len(exclusions["participants"]) == len(set(exclusions["participants"])) == 28 and len(exclusions["records"]) == 112, "historical exclusion coverage changed")
    need(plan["selection"]["historical_exclusions_sha256"] == ids["EXCLUSIONS.json"]["sha256"], "plan/exclusion mismatch")
    selection = read(args.selection / "SELECTION_MANIFEST.json")
    need(selection["source_freeze_commit"] == SOURCE_COMMIT, "selection source commit differs")
    for name, key in (("plan", "PLAN.json"), ("source_manifest", "SOURCE_MANIFEST.json"), ("exclusions", "EXCLUSIONS.json")):
        need(selection[name] == ids[key], "selection provenance mismatch: " + name)
    need(selection["rows"] == 48 and selection["model_calls"] == 0, "selection did not preserve quota/isolation")
    people = selection["participants"]["prospective"]
    need(people == ["P01", "P13", "P19", "P27", "P30", "P31"] and set(people).isdisjoint(exclusions["participants"]), "participant novelty mismatch")
    for item in plan["selection"]["source"]["files"]:
        observed = next(row for row in selection["sources"] if row["name"] == item["name"])
        need(all(observed[k] == item[k] for k in ("name", "bytes", "git_blob_sha1")), "source annotation identity changed")
    public_identity = next(row for row in selection["artifacts"] if row["path"] == "INPUTS.json")
    need(identity(args.selection / "INPUTS.json") == {k: public_identity[k] for k in ("bytes", "sha256")}, "public input identity mismatch")
    public = read(args.selection / "INPUTS.json")
    need(public["experimental_split"] == "prospective" and public["target_content_included"] is False, "public input isolation mismatch")
    packets = public["packets"]
    need([row["packet_index"] for row in packets] == list(range(48)), "packet coverage/order mismatch")
    for packet in packets:
        need(set(packet) == {"packet_index", "damaged_text", "input_bytes", "input_sha256"}, "unapproved input features")
        raw = packet["damaged_text"].encode("ascii")
        need(len(raw) == packet["input_bytes"] and hashlib.sha256(raw).hexdigest() == packet["input_sha256"], "damaged input binding mismatch")
        need(bridge.Topology(packet["damaged_text"]).holes >= 2, "too few missing positions")
    fixed = read(args.run / "FIXED_BEFORE_SCORING.json")
    names = scorer.check_artifacts(args.run, fixed["artifacts"])
    need({"OUTPUTS.json", "RUN_RECEIPT.json"} <= names and fixed["rows"] == 1008 and fixed["targets_opened"] is False, "prediction seal incomplete")
    need(fixed["plan"] == ids["PLAN.json"] and fixed["source_manifest"] == ids["SOURCE_MANIFEST.json"], "prediction seal source mismatch")
    receipt = read(args.run / "RUN_RECEIPT.json")
    need(receipt["training_steps"] == 0 and receipt["targets_opened"] is False, "inference retrained or opened targets")
    need(receipt["selection"] == ids["selection"] and receipt["models"] == plan["models"], "run provenance mismatch")
    probabilities = {}
    for arm in plan["arms"]:
        path = args.models / (arm + ".npz")
        need(identity(path) == plan["models"][arm], "checkpoint changed: " + arm)
        with np.load(path, allow_pickle=False) as checkpoint:
            logits = checkpoint["logits"]
            need(logits.shape == (9025, 94) and np.isfinite(logits).all(), "model shape/numeric mismatch")
            probabilities[arm] = bridge.probabilities(logits)
    outputs = read(args.run / "OUTPUTS.json")["rows"]
    expected = [(arm, packet["packet_index"], mode, seed) for arm in plan["arms"] for packet in packets
                for mode in plan["generation"]["modes"] for seed in ([0] if mode == "map" else plan["generation"]["sample_seeds"])]
    need(len(outputs) == len(expected) == 1008, "generation count mismatch")
    for row, wanted in zip(outputs, expected):
        need((row["arm"], row["packet_index"], row["mode"], row["base_seed"]) == wanted and row["split"] == "prospective", "generation identity/order mismatch")
        need(row["seed"] == row["base_seed"] + 30000 + 100 * row["packet_index"], "generation seed mismatch")
        need(row["input_sha256"] == packets[row["packet_index"]]["input_sha256"] and isinstance(row["text"], str), "output/input binding mismatch")
        need(all(type(row[k]) in (int, float) and math.isfinite(row[k]) and row[k] >= 0 for k in ("wall_seconds", "cpu_seconds")), "invalid recorded cost")
    spec = importlib.util.spec_from_file_location("frozen_independent_verifier", independent_path)
    independent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(independent)
    return plan, selection, exclusions, packets, outputs, receipt, probabilities, independent, ids


def targets_after_admission(args, selection, exclusions, packets):
    path = args.selection / "scoring_only/TARGETS_prospective.json"
    expected = next(row for row in selection["artifacts"] if row["path"] == "scoring_only/TARGETS_prospective.json")
    target_identity = identity(path)
    need(target_identity == {k: expected[k] for k in ("bytes", "sha256")}, "target identity mismatch")
    data = read(path)
    need(data["experimental_split"] == "prospective" and data["source_license"] == "CC BY-NC 4.0", "target split/license mismatch")
    need([row["packet_index"] for row in data["packets"]] == list(range(48)), "target order/coverage mismatch")
    targets = {row["packet_index"]: row for row in data["packets"]}
    need(Counter(row["participant_id"] for row in targets.values()) == Counter({p: 8 for p in selection["participants"]["prospective"]}), "participant quota mismatch")
    old_captions = {row["canonical_caption_sha256"] for row in exclusions["records"]}
    old_inputs = {row["damaged_input_sha256"] for row in exclusions["records"]}
    canonical_hashes, damaged_hashes = set(), set()
    for packet in packets:
        row = targets[packet["packet_index"]]
        text = row["target_text"]
        bridge.Topology(packet["damaged_text"]).target_tokens(text)
        damaged = "".join(char if i % 2 == 0 or char.isspace() else "_" for i, char in enumerate(text))
        need(damaged == packet["damaged_text"], "target/input mask mismatch")
        canonical = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
        caption_hash = hashlib.sha256(canonical.encode()).hexdigest()
        need(caption_hash not in old_captions and packet["input_sha256"] not in old_inputs, "historical caption/input leakage")
        canonical_hashes.add(caption_hash)
        damaged_hashes.add(packet["input_sha256"])
    need(len(canonical_hashes) == len(damaged_hashes) == 48, "prospective duplicate")
    return targets, target_identity


def decimal_ce(values):
    with localcontext() as context:
        context.prec = 80
        return float(-(sum(value.exp() for value in values) / len(values)).ln() / 2)


def report(out, result):
    primary = result["primary"]
    lines = ["# Prospective frozen-model follow-up: 48 contexts", "",
             f"预注册主比较：NDU − conditional NLL 的全局精确条件 CE（rho=2）= **{primary['ndu_minus_conditional_nll']:+.10f}**。所有 3 个旧 checkpoint 原样固定，新增训练步数为 0。",
             "", "选择规则和所有模型在新 annotation 选样之前冻结；1,008 条生成输出在读取本次评分目标之前外部封存。6 名新参与者各 8 个上下文，与明确记录的 28 名历史参与者不相交；同时排除历史 caption/input hashes。不把此前开发集成绩当成此次新测试，也不把这 6 人外推成总体显著性结论。",
             "", "## 完整 bridge 条件分布", "", "先平均各上下文的 Zrisk/Zvalid，再计算 −log(mean ratio)/2。以下分布值不依赖 3 次抽样的偶然性。",
             "", "| Group | Arm | Contexts | CE rho=2 | E missing accuracy | Mean exact-caption probability |",
             "|---|---|---:|---:|---:|---:|"]
    for row in result["exact_groups"]:
        lines.append(f"| {row['participant_id']} | {row['arm']} | {row['contexts']} | {row['conditional_ce_rho_2']:.10f} | {row['expected_missing_accuracy']:.10f} | {row['mean_conditional_reference_probability']:.10g} |")
    lines += ["", "## 实际生成", "", "| Arm | Mode | Draws / contexts | Valid | Exact captions | Missing accuracy | Byte edit quality |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for row in result["actual_groups"]:
        if row["participant_id"] == "all" and row["base_seed"] == "all_draws":
            lines.append(f"| {row['arm']} | {row['mode']} | {row['output_draws']} / {row['contexts']} | {row['constraint_valid_count']} | {row['exact_caption_count']} | {float(Fraction(row['mean_missing_accuracy'])):.10f} | {float(Fraction(row['mean_byte_edit_quality'])):.10f} |")
    receipt, costs = result["generation_receipt"], result["costs"]
    lines += ["", "每例、每种子、每参与者、同种子跨 arm 配对统计完整保留在 CSV/JSON。3 个 sampling seeds 是同一模型的输出抽样，不是 3 次训练；MAP 是确定性路径，单独列出。局部 mask 和 MAP 的实际结果不被当作完整条件桥的分布值。",
              "", "## 验证与成本", "",
              f"全部 144 个精确上下文由第二套全局状态 DP 复核；全部 1,008 条输出用独立编辑距离 DP 复核；经验和完整分布 CE 均用 80 位 decimal 复核。最大误差和源码身份保留在 SUMMARY.json。",
              f"生成总 wall {receipt['total_wall_seconds']:.6f} 秒、CPU {receipt['total_cpu_seconds']:.6f} 秒，包含输入核验、checkpoint 加载和生成，不含最终 receipt/seal 写入。实际生成调用分项 wall {costs['actual_generation_wall_seconds']:.6f} 秒，已包含在总量内。",
              f"选样 wall {result['selection_wall_seconds']:.6f} 秒；选样 CPU 未记录。独立评分和复核 wall {costs['scoring_wall_seconds']:.6f} 秒、CPU {costs['scoring_cpu_seconds']:.6f} 秒，是额外评估成本。没有新增训练或 GPU 调用。",
              "", f"源预注册 commit：`{SOURCE_COMMIT}`；输出封存 commit：`{SEAL_COMMIT}`。评分器及其复用函数在目标读取前记录到 SCORER_SOURCE_FREEZE.json；ADMISSION_PASSED.json 证明目标读取前完成了源、selection、输入、输出、模型和运行记录核验。",
              "", "有限二阶 ASCII 模型、48 条公开 annotation、单次既有模型初始化、6 名参与者限制仍保留。该实验检验此前固定模型对明确历史 cohort 之外样本的迁移表现，不证明全模态质量或未知总体优势。目标文件未导出到评分结果；公开来源和 CC BY-NC 4.0 归属保留。", ""]
    (out / "RESULTS_ZH.md").write_text("\n".join(lines))


def main():
    parser = argparse.ArgumentParser()
    for name in ("selection", "run", "models", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    wall, cpu, target_opened = time.perf_counter(), time.process_time(), False
    started = datetime.now(ZoneInfo("America/New_York")).isoformat()
    source_freeze = {"schema": "hepta.ndu.prospective-scorer-freeze.v1", "created_at": started,
                     "targets_opened": False, "scorer": identity(Path(__file__)),
                     "old_scorer": identity(HERE.parent / "score_bridge.py"),
                     "independent": identity(HERE.parent / "scores_20261219/verify_results.py"), "argv": sys.argv}
    write(args.out / "SCORER_SOURCE_FREEZE.json", source_freeze)
    try:
        plan, selection, exclusions, packets, outputs, receipt, probabilities, independent, ids = admit(args)
        write(args.out / "ADMISSION_PASSED.json", {"passed": True, "targets_opened": False, "identities": ids,
                                                 "source_commit": SOURCE_COMMIT, "seal_commit": SEAL_COMMIT,
                                                 "scorer": source_freeze, "admitted_at": datetime.now(ZoneInfo("America/New_York")).isoformat()})
        target_opened = True
        targets, target_identity = targets_after_admission(args, selection, exclusions, packets)
        actual, exact = [], []
        maximum = {name: 0.0 for name in ("log_z_valid", "log_risk_ratio", "expected_missing_accuracy", "conditional_reference_probability")}
        for output in outputs:
            index = output["packet_index"]
            row = {**output, "participant_id": targets[index]["participant_id"],
                   **scorer.metrics(output["text"], targets[index]["target_text"], packets[index]["damaged_text"])}
            raw, target = output["text"].encode(), targets[index]["target_text"].encode()
            need(Fraction(row["byte_edit_quality"]) == 1 - Fraction(independent.distance(raw, target), max(1, len(raw), len(target))), "independent edit DP disagreement")
            actual.append(row)
        for arm in plan["arms"]:
            for packet in packets:
                index, mask = packet["packet_index"], packet["damaged_text"]
                values = scorer.exact_context(probabilities[arm], bridge.Topology(mask), targets[index]["target_text"], 2.0)
                alternate = independent.independent_dp(probabilities[arm], mask, targets[index]["target_text"])
                for name, value in alternate.items():
                    error = abs(value - values[name])
                    need(error < 5e-12, "independent probability DP disagreement: " + name)
                    maximum[name] = max(maximum[name], error)
                exact.append({"arm": arm, "split": "prospective", "packet_index": index,
                              "participant_id": targets[index]["participant_id"], **values})
        actual_groups, exact_groups, paired = scorer.group_results(actual, exact, plan, selection)
        for group in actual_groups:
            rows = [r for r in actual if r["arm"] == group["arm"] and r["mode"] == group["mode"]
                    and (group["participant_id"] == "all" or r["participant_id"] == group["participant_id"])
                    and (group["base_seed"] == "all_draws" or r["base_seed"] == group["base_seed"])]
            rewards = [Fraction(r["missing_accuracy"]) for r in rows]
            with localcontext() as context:
                context.prec = 80
                logs = [-2 * Decimal(r.numerator) / Decimal(r.denominator) for r in rewards]
            need(abs(decimal_ce(logs) - group["empirical_ce_missing_rho_2"]) < 2e-14, "decimal actual CE disagrees")
        for group in exact_groups:
            rows = [r for r in exact if r["arm"] == group["arm"] and (group["participant_id"] == "all" or r["participant_id"] == group["participant_id"])]
            need(abs(decimal_ce([Decimal(str(r["log_risk_ratio"])) for r in rows]) - group["conditional_ce_rho_2"]) < 2e-14, "decimal exact CE disagrees")
        for name, rows in (("ACTUAL_OUTPUT_METRICS", actual), ("ACTUAL_GROUP_SUMMARIES", actual_groups),
                           ("EXACT_CONDITIONAL_CONTEXTS", exact), ("EXACT_CONDITIONAL_GROUPS", exact_groups), ("PAIRED_GROUPS", paired)):
            scorer.csv_file(args.out / (name + ".csv"), rows)
        global_values = {row["arm"]: row["conditional_ce_rho_2"] for row in exact_groups if row["participant_id"] == "all"}
        result = {"schema": "hepta.ndu.prospective-scores.v1", "passed": True, "started_at": started,
                  "finished_at": datetime.now(ZoneInfo("America/New_York")).isoformat(), "identities": ids,
                  "scorer_source_freeze": source_freeze, "target_identity": target_identity,
                  "primary": {"metric": "exact conditional global CE rho=2", **global_values,
                              "ndu_minus_conditional_nll": global_values["ndu"] - global_values["conditional_nll"]},
                  "actual_groups": actual_groups, "exact_groups": exact_groups, "paired_groups": paired,
                  "selection_wall_seconds": selection["selection_wall_seconds"], "generation_receipt": receipt,
                  "costs": {"actual_generation_wall_seconds": math.fsum(row["wall_seconds"] for row in outputs),
                            "actual_generation_cpu_seconds": math.fsum(row["cpu_seconds"] for row in outputs),
                            "scoring_wall_seconds": time.perf_counter() - wall, "scoring_cpu_seconds": time.process_time() - cpu},
                  "verification": {"independent_dp_contexts": len(exact), "maximum_absolute_dp_errors": maximum,
                                   "independent_edit_rows": len(actual), "decimal_digits": 80,
                                   "actual_groups": len(actual_groups), "exact_groups": len(exact_groups)},
                  "limitations": {"population_significance_claim": False, "sampling_seeds_are_training_seeds": False,
                                  "training_steps_new": 0, "new_annotation_read_before_output_seal_by_scorer": False,
                                  "original_checkpoints_unchanged": True, "target_text_exported": False}}
        write(args.out / "SUMMARY.json", result)
        report(args.out, result)
        print(json.dumps({"passed": True, "primary": result["primary"], "verification": result["verification"], "costs": result["costs"]}))
    except Exception as error:
        write(args.out / "SCORING_FAILURE.json", {"type": type(error).__name__, "message": str(error),
                                                 "target_opened": target_opened, "started_at": started,
                                                 "wall_seconds": time.perf_counter() - wall})
        raise


if __name__ == "__main__":
    main()
