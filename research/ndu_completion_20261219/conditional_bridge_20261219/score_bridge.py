"""Score frozen conditional generators; labels follow complete artifact admission."""
import argparse
import csv
from datetime import datetime
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import time
from zoneinfo import ZoneInfo
import numpy as np
import bridge

SELECTION_SHA256 = "0cbbb6d1f40975173b6f6e0c4ecfff1fd8f46df2075e33a483d1e9e710eaf549"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")


def check_artifacts(root, artifacts):
    names = [row["path"] for row in artifacts]
    need(len(names) == len(set(names)), "duplicate retained artifact")
    for row in artifacts:
        path = root / row["path"]
        need(not Path(row["path"]).is_absolute() and path.resolve().is_relative_to(root.resolve())
             and path.is_file(), "invalid retained path")
        need(identity(path) == {k: row[k] for k in ("bytes", "sha256")},
             "retained identity mismatch: " + row["path"])
    return set(names)


def edit_distance(first, second):
    """Independent full-matrix dynamic program, including byte sequences."""
    table = [[0] * (len(second) + 1) for _ in range(len(first) + 1)]
    for i in range(len(first) + 1):
        table[i][0] = i
    for j in range(len(second) + 1):
        table[0][j] = j
    for i in range(1, len(first) + 1):
        for j in range(1, len(second) + 1):
            table[i][j] = min(table[i - 1][j] + 1, table[i][j - 1] + 1,
                              table[i - 1][j - 1] + (first[i - 1] != second[j - 1]))
    return table[-1][-1]


def metrics(text, target, mask):
    holes = [i for i, char in enumerate(mask) if char == "_"]
    known = [i for i, char in enumerate(mask) if char != "_"]
    need(holes and len(target) == len(mask), "nonempty missing-position task required")
    present = lambda i: text[i] if i < len(text) else None
    correct = sum(present(i) == target[i] for i in holes)
    known_correct = sum(present(i) == mask[i] for i in known)
    valid = (len(text) == len(mask) and all(char in bridge.ASCII for char in text)
             and known_correct == len(known) and all(present(i) != " " for i in holes))
    raw, expected = text.encode("utf-8"), target.encode("utf-8")
    return {"constraint_valid": valid, "exact_caption": text == target,
            "missing_correct": correct, "missing_count": len(holes),
            "missing_accuracy": str(Fraction(correct, len(holes))),
            "known_accuracy": str(Fraction(known_correct, len(known))) if known else "1",
            "byte_edit_quality": str(1 - Fraction(edit_distance(raw, expected), max(1, len(raw), len(expected))))}


def expected_missing(probability, topology, target):
    """Forward mass/first-moment semiring; no reference-conditioned generation."""
    tokens = topology.target_tokens(target)
    mass, reward, flat = np.ones(1), np.zeros(1), probability.ravel()
    for position, layer in enumerate(topology.layers):
        weights = flat[layer.transition]
        correct = ((layer.token == tokens[position]) / topology.holes
                   if topology.mask[position] == "_" else np.zeros(layer.token.size))
        following = np.bincount(layer.destination, mass[layer.source] * weights,
                                minlength=layer.destination_count)
        moment = np.bincount(layer.destination,
                            (reward[layer.source] + mass[layer.source] * correct) * weights,
                            minlength=layer.destination_count)
        scale = float(following.sum())
        need(math.isfinite(scale) and scale > 0, "first-moment partition lost mass")
        mass, reward = following / scale, moment / scale
    value = float(reward.sum())
    need(-1e-9 <= value <= 1 + 1e-9, "first moment outside reward domain")
    return value


def exact_context(probability, topology, target, rho):
    normalizer = bridge.partition(probability, topology, counts=False)[0]
    tilted = bridge.partition(probability, topology, target, rho, counts=False)[0]
    ratio = tilted - normalizer
    need(-rho - 1e-8 <= ratio <= 1e-8, "conditional risk moment outside reward domain")
    log_reference = bridge.path_statistics(probability, topology, target)[0] - normalizer
    need(log_reference <= 1e-8, "conditional reference probability exceeds one")
    return {"log_z_valid": normalizer, "log_z_risk": tilted, "log_risk_ratio": ratio,
            "conditional_ce_rho_2": -ratio / rho,
            "expected_missing_accuracy": expected_missing(probability, topology, target),
            "log_conditional_reference_probability": log_reference,
            "conditional_reference_probability": math.exp(log_reference)}


def admit(run, selection_path, root):
    fixed = read(run / "FIXED_BEFORE_SCORING.json")
    need(fixed["calibration_or_test_labels_opened"] is False, "predictions not label-isolated")
    names = check_artifacts(run, fixed["artifacts"])
    plan = read(run / "source/PLAN.json")
    need(plan["arms"] == ["initial", "conditional_nll", "ndu"], "unexpected frozen arms")
    required = {"INPUTS.json", "OUTPUTS.json", "TRAINING.json", "source/bridge.py", "source/PLAN.json", "source/SOURCE_FREEZE.json"}
    required.update("models/" + arm + ".npz" for arm in plan["arms"])
    need(required <= names, "freeze misses model, source or results")
    for name in ("bridge.py", "PLAN.json", "SOURCE_FREEZE.json"):
        need(identity(root / name) == identity(run / "source" / name), "execution source changed: " + name)
    check_artifacts(root, read(run / "source/SOURCE_FREEZE.json")["artifacts"])
    need(fixed["source_freeze"] == identity(run / "source/SOURCE_FREEZE.json"), "source freeze disagreement")
    need(identity(selection_path)["sha256"] == SELECTION_SHA256, "cohort selection identity mismatch")
    selection = read(selection_path)
    inputs, outputs, training = (read(run / name) for name in ("INPUTS.json", "OUTPUTS.json", "TRAINING.json"))
    need(training["calibration_or_test_labels_opened"] is False, "training label isolation changed")
    need(set(inputs) == set(plan["evaluation"]["splits"]), "split coverage mismatch")
    expected_rows, packets = [], {}
    for split in plan["evaluation"]["splits"]:
        reference_path = selection_path.parent / "actor_inputs" / ("INPUTS_" + split + ".json")
        expected = next(row for row in selection["artifacts"] if row["name"] == "actor_inputs/INPUTS_" + split + ".json")
        need(identity(reference_path) == {k: expected[k] for k in ("bytes", "sha256")}, "frozen public input changed")
        need(inputs[split] == read(reference_path)["packets"] and len(inputs[split]) == 32, "selected public inputs differ")
        for packet in inputs[split]:
            raw = packet["damaged_text"].encode("ascii")
            need(hashlib.sha256(raw).hexdigest() == packet["input_sha256"], "mask identity mismatch")
            need(bridge.Topology(packet["damaged_text"]).holes > 0, "task has no missing characters")
            key = (split, packet["packet_index"])
            need(key not in packets, "duplicate input")
            packets[key] = packet
    for arm in plan["arms"]:
        for split_number, split in enumerate(plan["evaluation"]["splits"]):
            for packet in inputs[split]:
                for mode in plan["generation"]["modes"]:
                    for base_seed in ([0] if mode == "map" else plan["generation"]["sample_seeds"]):
                        expected_rows.append((arm, split, packet["packet_index"], mode,
                                              base_seed + 10000 * split_number + 100 * packet["packet_index"]))
    rows = outputs["rows"]
    need(fixed["output_rows"] == len(rows) == len(expected_rows), "incomplete generation count")
    need([(r["arm"], r["split"], r["packet_index"], r["mode"], r["seed"]) for r in rows] == expected_rows,
         "generation order or identity changed")
    for row in rows:
        need(row["input_sha256"] == packets[row["split"], row["packet_index"]]["input_sha256"]
             and isinstance(row["text"], str), "output/input binding mismatch")
        need(all(type(row[k]) in (float, int) and math.isfinite(row[k]) and row[k] >= 0 for k in ("wall_seconds", "cpu_seconds")),
             "invalid generation cost")
    models = {}
    for arm in plan["arms"]:
        path = run / "models" / (arm + ".npz")
        need(identity(path) == training["arms"][arm]["checkpoint"], "training checkpoint identity mismatch")
        with np.load(path, allow_pickle=False) as checkpoint:
            logits = checkpoint["logits"]
            need(logits.shape == ((len(bridge.ASCII) + 1) ** 2, len(bridge.ASCII)), "unexpected generator shape")
            need(logits.size == training["parameters"] == 848350, "parameter count mismatch")
            models[arm] = bridge.probabilities(logits)
    return plan, selection, inputs, rows, training, models


def csv_file(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize_actual(rows, rho):
    rewards = [float(Fraction(row["missing_accuracy"])) for row in rows]
    return {"output_draws": len(rows), "contexts": len({row["packet_index"] for row in rows}),
            "constraint_valid_count": sum(row["constraint_valid"] for row in rows),
            "exact_caption_count": sum(row["exact_caption"] for row in rows),
            "mean_missing_accuracy": str(sum(Fraction(row["missing_accuracy"]) for row in rows) / len(rows)),
            "mean_byte_edit_quality": str(sum(Fraction(row["byte_edit_quality"]) for row in rows) / len(rows)),
            "empirical_ce_missing_rho_2": -math.log(math.fsum(math.exp(-rho * reward) for reward in rewards) / len(rows)) / rho,
            "generation_wall_seconds": math.fsum(row["wall_seconds"] for row in rows),
            "generation_cpu_seconds": math.fsum(row["cpu_seconds"] for row in rows)}


def group_results(actual, exact, plan, selection):
    actual_groups, exact_groups, paired = [], [], []
    rho = plan["training"]["risk_aversion"]
    for split in plan["evaluation"]["splits"]:
        for participant in ["all"] + selection["participants"][split]:
            member = lambda row: row["split"] == split and (participant == "all" or row["participant_id"] == participant)
            for arm in plan["arms"]:
                common = {"arm": arm, "split": split, "participant_id": participant}
                contexts = [row for row in exact if member(row) and row["arm"] == arm]
                exact_groups.append({**common, "contexts": len(contexts),
                                     "conditional_ce_rho_2": -math.log(math.fsum(math.exp(row["log_risk_ratio"])
                                                                                for row in contexts) / len(contexts)) / rho,
                                     "expected_missing_accuracy": math.fsum(row["expected_missing_accuracy"] for row in contexts) / len(contexts),
                                     "mean_conditional_reference_probability": math.fsum(row["conditional_reference_probability"] for row in contexts) / len(contexts)})
                for mode in plan["generation"]["modes"]:
                    outputs = [row for row in actual if member(row) and row["arm"] == arm and row["mode"] == mode]
                    seeds = ["all_draws"] if mode == "map" else ["all_draws"] + plan["generation"]["sample_seeds"]
                    for seed in seeds:
                        chosen = outputs if seed == "all_draws" else [row for row in outputs if row["base_seed"] == seed]
                        actual_groups.append({**common, "mode": mode, "base_seed": seed, **summarize_actual(chosen, rho)})
            for first, second in itertools.combinations(plan["arms"], 2):
                for mode in plan["generation"]["modes"]:
                    selected = lambda arm: {(r["packet_index"], r["base_seed"]): r for r in actual
                                            if member(r) and r["arm"] == arm and r["mode"] == mode}
                    a, b = selected(first), selected(second)
                    need(a.keys() == b.keys(), "paired output coverage differs")
                    differences = [Fraction(a[k]["missing_accuracy"]) - Fraction(b[k]["missing_accuracy"]) for k in a]
                    paired.append({"first_arm": first, "second_arm": second, "split": split,
                                   "participant_id": participant, "mode": mode, "paired_draws": len(a),
                                   "unique_contexts": len({key[0] for key in a}),
                                   "same_text_count": sum(a[k]["text"] == b[k]["text"] for k in a),
                                   "first_higher_missing": sum(value > 0 for value in differences),
                                   "equal_missing": sum(value == 0 for value in differences),
                                   "first_lower_missing": sum(value < 0 for value in differences),
                                   "mean_missing_difference_first_minus_second": str(sum(differences) / len(differences)),
                                   "generation_wall_difference_first_minus_second": math.fsum(a[k]["wall_seconds"] - b[k]["wall_seconds"] for k in a)})
    return actual_groups, exact_groups, paired


def report(out, result):
    lines = ["# Conditional bridge 冻结开发实验独立评分", "",
             "本次使用已经在早期研究中查看过的同一 cohort，属于开发性方法实验，不是 fresh held-out confirmation。所有 checkpoint 与 2,016 条输出先冻结；评分期间不修改训练、步数、超参数或输出。",
             "", "模型为二阶 ASCII 自回归生成器，848,350 个 logits；initial 已经用训练集计数初始化。conditional_nll 与 ndu 从同一初值训练各 100 步。三枚采样种子只是同一 checkpoint 的输出抽样，不是三个独立训练。MAP 是确定性最优路径，单独列出。",
             "", "## 实际生成输出", "", "缺字正确率只计算原输入的缺失位置；整句正确要求逐字完全一致。约束合规与语义恢复分别记录。以下所有抽样重复均保留，不能把 96 次输出当作 96 个独立上下文。",
             "", "| Split | Arm | Mode | Outputs / contexts | Valid | Exact captions | Missing accuracy | Byte edit quality | Generation wall s |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in result["actual_groups"]:
        if row["participant_id"] == "all" and row["base_seed"] == "all_draws":
            lines.append(f"| {row['split']} | {row['arm']} | {row['mode']} | {row['output_draws']} / {row['contexts']} | {row['constraint_valid_count']} | {row['exact_caption_count']} | {float(Fraction(row['mean_missing_accuracy'])):.8f} | {float(Fraction(row['mean_byte_edit_quality'])):.8f} | {row['generation_wall_seconds']:.6f} |")
    lines += ["", "## 完整条件分布的精确有限模型值", "",
              "以下针对 bridge 条件生成分布，而不是局部 mask 分布或 MAP。先对各上下文求 Zrisk/Zvalid，再平均这些比值，最后计算 −log(mean ratio)/2。第一矩动态规划另算期望缺字正确率；全句正确的条件概率也由参考路径概率除以有效路径配分函数得到。",
              "", "| Split | Arm | Contexts | Conditional CE, rho=2 | Expected missing accuracy | Mean exact-caption probability |",
              "|---|---|---:|---:|---:|---:|"]
    for row in result["exact_groups"]:
        if row["participant_id"] == "all":
            lines.append(f"| {row['split']} | {row['arm']} | {row['contexts']} | {row['conditional_ce_rho_2']:.10f} | {row['expected_missing_accuracy']:.10f} | {row['mean_conditional_reference_probability']:.10g} |")
    training, costs = result["training"], result["costs"]
    lines += ["", "## 成本、身份与解释限制", "",
              f"原实验总流水线 wall {training['total_wall_seconds']:.6f} 秒、CPU {training['total_cpu_seconds']:.6f} 秒；该总量已经包含训练、checkpoint 保存、生成等步骤，不能再与分项相加。实际生成分项 wall {costs['generation_wall_seconds']:.6f} 秒、CPU {costs['generation_cpu_seconds']:.6f} 秒。",
              f"独立评分用 wall {costs['scoring_wall_seconds']:.6f} 秒、CPU {costs['scoring_cpu_seconds']:.6f} 秒，属于事后评估成本，不计入生成延迟。"]
    for arm, arm_result in training["arms"].items():
        lines.append(f"{arm} 的原记录拟合 wall {arm_result['wall_seconds']:.6f} 秒、CPU {arm_result['cpu_seconds']:.6f} 秒；参数改变 {arm_result['changed_parameters']} 个。")
    lines += ["", "完整逐例、每种子、每参与者统计及同种子配对差异分别保存在 ACTUAL_OUTPUT_METRICS.csv、ACTUAL_GROUP_SUMMARIES.csv、EXACT_CONDITIONAL_CONTEXTS.csv、EXACT_CONDITIONAL_GROUPS.csv 和 PAIRED_GROUPS.csv；SUMMARY.json 保留原训练记录及成本。配对采样的种子相同，但不同参数改变逆采样映射，不能视作同一个确定性输出。顺序运行的 wall 差异没有随机化时间控制。",
              "", "这里的精确指有限状态路径求和算法，不是浮点区间认证。所有计算使用 float64；没有新总体置信区间，也没有把有限文本生成器的表现外推为全模态大模型能力。局部 mask、完整 bridge 和 MAP 是不同推理策略；只有 bridge 的有限模型分布得到上述配分函数评估。",
              "", f"固定输出身份：{result['identities']['fixed']['sha256']}；评分器身份：{result['identities']['scorer']['sha256']}。ADMISSION_PASSED.json 记录在首次目标文件读取前通过的核验，TARGET_IDENTITIES.json 记录读取目标前逐一验证的原始 selection 身份。",
              "", "数据为 EPIC-KITCHENS annotation-derived text，CC BY-NC 4.0；保留 ../generative_controller/DATA_ATTRIBUTION.md。", ""]
    (out / "RESULTS_ZH.md").write_text("\n".join(lines))


def score(run, selection_path, target_dir, out):
    out.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent
    started = datetime.now(ZoneInfo("America/New_York")).isoformat()
    wall, cpu, targets_opened = time.perf_counter(), time.process_time(), False
    try:
        plan, selection, inputs, outputs, training, models = admit(run, selection_path, root)
        need(plan["training"]["risk_aversion"] == 2.0, "unexpected risk parameter")
        identities = {"fixed": identity(run / "FIXED_BEFORE_SCORING.json"), "scorer": identity(Path(__file__)),
                      "source_freeze": identity(run / "source/SOURCE_FREEZE.json"), "selection": identity(selection_path)}
        write(out / "ADMISSION_PASSED.json", {"passed": True, "identities": identities, "started_at": started,
                                            "all_retained_artifacts_checked": True, "targets_opened": False,
                                            "output_rows": len(outputs), "parameters": training["parameters"]})
        targets, public, target_identities = {}, {}, {}
        for split in plan["evaluation"]["splits"]:
            path = target_dir / ("TARGETS_" + split + ".json")
            frozen = next(row for row in selection["artifacts"] if row["name"] == "scoring_only/" + path.name)
            targets_opened = True
            target_identities[split] = identity(path)
            need(target_identities[split] == {k: frozen[k] for k in ("bytes", "sha256")}, "target identity mismatch: " + split)
            document = read(path)
            need(document["experimental_split"] == split and len(document["packets"]) == 32, "target split mismatch")
            mapping = {row["packet_index"]: row for row in document["packets"]}
            need(set(mapping) == {row["packet_index"] for row in inputs[split]}, "target context identity mismatch")
            need(sorted({row["participant_id"] for row in mapping.values()}) == sorted(selection["participants"][split]), "participant identity mismatch")
            for packet in inputs[split]:
                key = split, packet["packet_index"]
                bridge.Topology(packet["damaged_text"]).target_tokens(mapping[packet["packet_index"]]["target_text"])
                public[key], targets[key] = packet, mapping[packet["packet_index"]]
        write(out / "TARGET_IDENTITIES.json", target_identities)
        actual, exact = [], []
        for output in outputs:
            key = output["split"], output["packet_index"]
            base_seed = output["seed"] - 10000 * plan["evaluation"]["splits"].index(output["split"]) - 100 * output["packet_index"]
            actual.append({**output, "base_seed": base_seed, "participant_id": targets[key]["participant_id"],
                           **metrics(output["text"], targets[key]["target_text"], public[key]["damaged_text"])})
        for arm in plan["arms"]:
            for key, packet in public.items():
                exact.append({"arm": arm, "split": key[0], "packet_index": key[1],
                              "participant_id": targets[key]["participant_id"],
                              **exact_context(models[arm], bridge.Topology(packet["damaged_text"]), targets[key]["target_text"], 2.0)})
        actual_groups, exact_groups, paired = group_results(actual, exact, plan, selection)
        for name, rows in (("ACTUAL_OUTPUT_METRICS", actual), ("ACTUAL_GROUP_SUMMARIES", actual_groups),
                           ("EXACT_CONDITIONAL_CONTEXTS", exact), ("EXACT_CONDITIONAL_GROUPS", exact_groups),
                           ("PAIRED_GROUPS", paired)):
            csv_file(out / (name + ".csv"), rows)
        result = {"schema": "hepta.ndu.conditional-bridge-scores.v1", "passed": True,
                  "started_at": started, "finished_at": datetime.now(ZoneInfo("America/New_York")).isoformat(),
                  "identities": identities, "target_identities": target_identities,
                  "actual_groups": actual_groups, "exact_groups": exact_groups, "paired_groups": paired,
                  "training": training, "output_rows": len(actual), "exact_contexts": len(exact),
                  "costs": {"generation_wall_seconds": math.fsum(row["wall_seconds"] for row in outputs),
                            "generation_cpu_seconds": math.fsum(row["cpu_seconds"] for row in outputs),
                            "scoring_wall_seconds": time.perf_counter() - wall,
                            "scoring_cpu_seconds": time.process_time() - cpu},
                  "limitations": {"reused_development_cohort": True, "independent_training_initializations": 1,
                                  "population_inference": False, "finite_dp_float64": True,
                                  "map_is_sampling": False, "scoring_tuned_model": False,
                                  "reference_text_exported": False}}
        write(out / "SUMMARY.json", result)
        report(out, result)
        print(json.dumps({"passed": True, "output_rows": len(actual), "exact_contexts": len(exact), "costs": result["costs"]}))
    except Exception as error:
        write(out / "SCORING_FAILURE.json", {"error_type": type(error).__name__, "message": str(error),
                                            "targets_opened": targets_opened, "started_at": started,
                                            "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu})
        raise


def self_test(out):
    out.mkdir(parents=True, exist_ok=False)
    rng, checks = np.random.default_rng(1241), []
    for mask, target in (("a_b", "aab"), ("_a_", "bab"), ("__a", "bba"), ("a__b", "abab")):
        topology = bridge.Topology(mask, alphabet="ab ")
        prob = bridge.probabilities(rng.normal(size=(16, 3)))
        paths = []
        holes = [index for index, char in enumerate(mask) if char == "_"]
        for filling in itertools.product("ab", repeat=len(holes)):
            letters = list(mask)
            for index, char in zip(holes, filling):
                letters[index] = char
            text = "".join(letters)
            paths.append((math.exp(bridge.path_statistics(prob, topology, text)[0]),
                          sum(text[index] == target[index] for index in holes) / len(holes), text))
        zvalid = math.fsum(weight for weight, _, _ in paths)
        expected = math.fsum(weight * reward for weight, reward, _ in paths) / zvalid
        log_ratio = math.log(math.fsum(weight * math.exp(-2 * reward) for weight, reward, _ in paths) / zvalid)
        reference = math.fsum(weight for weight, _, text in paths if text == target) / zvalid
        observed = exact_context(prob, topology, target, 2.0)
        errors = {"log_z_valid": abs(observed["log_z_valid"] - math.log(zvalid)),
                  "log_risk_ratio": abs(observed["log_risk_ratio"] - log_ratio),
                  "expected_missing": abs(observed["expected_missing_accuracy"] - expected),
                  "reference_probability": abs(observed["conditional_reference_probability"] - reference)}
        need(max(errors.values()) < 2e-12, "enumeration disagrees with scorer")
        checks.append({"mask": mask, "enumerated_paths": len(paths), "errors": errors})
    need(metrics("abc", "abc", "a_c")["constraint_valid"], "valid output rejected")
    need(not metrics("a c", "abc", "a_c")["constraint_valid"], "space hole accepted")
    need(not metrics("abcx", "abc", "a_c")["constraint_valid"], "wrong length accepted")
    need(metrics("axc", "abc", "a_c")["missing_accuracy"] == "0", "missing reward wrong")
    need(edit_distance(b"kitten", b"sitting") == 3, "independent edit distance wrong")
    result = {"passed": True, "source": identity(Path(__file__)), "enumeration_checks": checks,
              "metric_checks": 5, "real_target_files_opened": False,
              "executed_at": datetime.now(ZoneInfo("America/New_York")).isoformat()}
    write(out / "SYNTHETIC_VERIFICATION.json", result)
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--run", type=Path)
    parser.add_argument("--selection-manifest", type=Path)
    parser.add_argument("--target-dir", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    if arguments.self_test:
        self_test(arguments.out)
    else:
        need(all((arguments.run, arguments.selection_manifest, arguments.target_dir)), "run, selection and target directory required")
        score(arguments.run, arguments.selection_manifest, arguments.target_dir, arguments.out)
