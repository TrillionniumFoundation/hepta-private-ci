"""One fixed readback audit after successful export and scoring; no inference."""
import argparse
import datetime
import json
from pathlib import Path
import sys
import time
import traceback
import numpy as np
from audit_common import (ARMS, EVAL_COMMIT, EVAL_FREEZE, FIXED, INPUT_SHA, METRICS, POLICIES, SEEDS,
    STATE, TARGET_SHA, TRAIN_COMMIT, TRAIN_FREEZE, closed, identity, members, need,
    own_sources, policy_modes, read_json, receipt, write_json)
from audit_laws import actual_values, arrays, check_law, compare_values
from audit_tables import check_tables
from audit_traces import journal


def gates(args):
    files, results, receipts = {}, {}, {}
    for kind in ("training", "export", "score"):
        folder, fixed = getattr(args, kind), FIXED[kind]
        receipts[kind] = receipt(getattr(args, kind + "_receipt"), fixed["receipt"], kind,
            TRAIN_FREEZE if kind == "training" else EVAL_FREEZE, TRAIN_COMMIT if kind == "training" else EVAL_COMMIT)
        need(receipts[kind][kind + "_manifest_sha256"] == fixed["manifest"]
             and receipts[kind][kind + "_result_sha256"] == fixed["result"], "Receipt fixed artifact identity")
        files[kind] = closed(folder, fixed["manifest"])
        need(len(files[kind]) == fixed["members"] and identity(folder / "RESULT.json")["sha256"] == fixed["result"], "Fixed result identity/inventory")
        results[kind] = read_json(folder / "RESULT.json")
        need(results[kind]["passed"] is True and results[kind]["exit_code"] == 0, "Saved successful result")
    source = args.evaluation_source / "SOURCE_FREEZE.json"
    need(identity(source)["sha256"] == EVAL_FREEZE, "Evaluation source freeze")
    frozen = read_json(source)
    names = {"eval_common.py", "checkpoint_gate.py", "laws.py", "paths.py", "export.py", "score.py", "score_stats.py", "PROTOCOL_ZH.md"}
    need(frozen["schema"] == "hepta.joint-low-cost-evaluation.freeze.v1" and set(frozen["sources"]) == names, "Evaluated source inventory")
    sources = {name: identity(args.evaluation_source / name) for name in names}
    need(sources == frozen["sources"], "Evaluated source bytes")
    export, score, training = results["export"], results["score"], results["training"]
    sequence = [f"{seed}_{policy}" for seed in SEEDS for policy in POLICIES]
    for kind in ("export", "score"):
        result = results[kind]
        need(result["schema"] == f"hepta.joint-low-cost-evaluation.{kind}.v1"
             and result["publication"] == EVAL_COMMIT and result["source_freeze_sha256"] == EVAL_FREEZE
             and result["plan"] == frozen["plan"] and result["completed"] == sequence
             and result["source_before"] == result["source_after"], "Evaluation result/source contract")
        need(all(result["source_before"][name] == value for name, value in sources.items()), "Source at execution")
    need(set(export["policies"]) == set(sequence) and export["targets_opened"] is False
         and export["test_or_external_opened"] is False and export["training_artifacts_unchanged"] is True
         and export["input_before"] == export["input_after"] and export["input_before"]["sha256"] == INPUT_SHA,
         "Target-blind complete export")
    need(score["export_execution"] == receipts["export"] and score["export_unchanged"] is True
         and score["target_gate_preceded_by_complete_export"] is True and score["target_before"] == score["target_after"]
         and score["target_before"]["sha256"] == TARGET_SHA and score["law_batches_scored"] == 108
         and score["actual_paths_scored"] == 6462 and score["per_input_groups"] == 48, "Scoring result contract")
    train_sequence = [[seed, arm] for seed in SEEDS for arm in ARMS]
    need(training["schema"] == "hepta.joint-low-cost-training.training.v1"
         and training["publication"] == TRAIN_COMMIT and training["completed"] == train_sequence
         and training["attempted"] == train_sequence and training["not_started"] == []
         and training["completed_optimizer_updates"] == 7200 and training["automatic_retry"] is False
         and training["identity_before"] == training["identity_after"]
         and training["identity_before"]["source_freeze_sha256"] == TRAIN_FREEZE, "Training reference and 7200 updates")
    fits = {}
    fields = ("completed_updates", "changed_parameters", "initial_training", "final_training", "wall_seconds", "cpu_seconds", "trainable_parameters")
    for seed, arm in train_sequence:
        key = f"{seed}_{arm}"
        folder = args.training / key
        closed(folder, files["training"][key + "/MANIFEST.json"]["sha256"])
        info = read_json(folder / "RESULT.json")
        need(info == training["runs"][key] and info["completed_updates"] == 600
             and info["seed"] == seed and info["arm"] == arm
             and info["fixed_parameters_unchanged"] is True and info["buffers_unchanged"] is True, "Closed fit")
        updates = [json.loads(line) for line in (folder / "updates.jsonl").read_text().splitlines()]
        events = [json.loads(line) for line in (folder / "attempts.jsonl").read_text().splitlines()]
        need(len(updates) == 600 and len(events) == 1800, "Update and attempt inventory")
        for step, row in enumerate(updates, 1):
            need((row["seed"], row["arm"], row["step"]) == (seed, arm, step), "Update journal ordering")
            for j, event in enumerate(("update_started", "optimizer_entered", "update_completed_and_logged")):
                need(events[3*(step-1)+j] == dict(event=event, seed=seed, arm=arm, step=step), "Optimizer event ordering")
        need(updates[-1]["parameter_after"] == info["parameter_after"], "Final recorded parameter identity")
        fits[key] = {name: info[name] for name in fields}
    need(export["training_gate"]["receipt"] == receipts["training"] and export["training_gate"]["completed_updates"] == 7200
         and export["training_gate"]["fits"] == fits, "Export reference to all twelve fits")
    return dict(files=files, results=results, receipts=receipts, sources=sources, fits=fits)


def policies(args, gate, ids, labels, target):
    scores, trace_counts, batches_count = {}, {}, 0
    for seed in SEEDS:
        for policy in POLICIES:
            key = f"{seed}_{policy}"
            STATE["scope"] = key
            folder = args.export / key
            info = gate["results"]["export"]["policies"][key]
            closed(folder, gate["files"]["export"][key + "/MANIFEST.json"]["sha256"])
            need(info == read_json(folder / "RESULT.json") and info["seed"] == seed and info["policy"] == policy
                 and info["static"] is (policy in ("static_T", "initial_static_T")) and len(info["law_batches"]) == 6, "Policy contract")
            modes = policy_modes(policy)
            collected = {mode: {name: [] for name in (*METRICS, "route_probability")} for mode in modes if mode != "actual"}
            packed_batches = {}
            for batch, offset in zip(info["law_batches"], range(0, 359, 64)):
                name, stop = f"law_{offset:04d}.npz", min(359, offset+64)
                need(batch == dict(file=name, offset=offset, rows=stop-offset,
                     identity=gate["files"]["export"][key + "/" + name]), "Batch identity/order")
                packed = arrays(folder / name)
                packed_batches[offset] = packed
                values = check_law(packed, target[offset:stop], labels[offset:stop], ids[offset:stop], info["static"])
                for mode, row in values.items():
                    for name, value in row.items():
                        collected[mode][name].append(value)
                batches_count += 1
            calculated = {mode: {name: np.concatenate(parts) for name, parts in rows.items()} for mode, rows in collected.items()}
            samples = arrays(folder / "samples.npz")
            calculated["actual"] = actual_values(samples, target, labels, ids, info["static"])
            trace_counts[key] = journal(folder / "paths.jsonl.gz", samples, packed_batches, seed, policy, info)
            for mode in modes:
                saved = arrays(args.score / "per_input" / f"{seed}_{policy}_{mode}.npz")
                saved_ids, saved_labels = saved.pop("id"), saved.pop("label")
                need(saved_ids.dtype == np.int64 and saved_labels.dtype == np.int64
                     and np.array_equal(saved_ids, ids) and np.array_equal(saved_labels, labels), "Score IDs/labels order")
                compare_values(calculated[mode], saved)
                scores[(seed, policy, mode)] = saved
            print(json.dumps(dict(audited_policy=key, law_batches=6, actual_paths=359)), flush=True)
    need(batches_count == 108 and len(scores) == 48 and sum(v["paths"] for v in trace_counts.values()) == 6462, "Full audit inventory")
    return scores, trace_counts


def main():
    parser = argparse.ArgumentParser(__doc__)
    for name in ("evaluation-source", "training", "training-receipt", "export", "export-receipt", "score", "score-receipt", "targets", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--audit-freeze-sha256", required=True)
    args = parser.parse_args()
    for protected in (args.evaluation_source, args.training, args.export, args.score, Path(__file__).resolve().parent):
        need(not args.output.resolve().is_relative_to(protected.resolve()), "Audit output must be separate")
    args.output.mkdir(parents=True, exist_ok=False)
    start, code, gate = time.monotonic(), 1, None
    record = dict(schema="hepta.joint-low-cost-evaluation.saved-audit.v1", passed=False,
        same_author_as_score=True, implementation_independent=True, author_independent=False,
        model_executed=False, scorer_imported=False, native_executed=False, training_performed=False,
        audit_source_exposure="Parent supplied selected aggregate results during drafting; no output files or targets opened before source freeze",
        target_opened=False, full_manifests_before_target=False, automatic_retry=False,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), numpy=np.__version__, python=sys.version)
    try:
        need(sys.version_info[:3] == (3, 12, 16) and np.__version__ == "2.3.5", "Fixed audit runtime")
        record["source_before"] = own_sources(args.audit_freeze_sha256)
        STATE["scope"] = "closed evidence gates"
        gate = gates(args)
        record.update(full_manifests_before_target=True,
            execution_receipts=gate["receipts"], artifact_identities=FIXED,
            training_optimizer_updates=7200, training_fit_count=12,
            evaluation_source_identities=gate["sources"])
        write_json(args.output / "START.json", record)
        exported_ids = arrays(args.export / "input_ids.npz")
        need(set(exported_ids) == {"id"}, "Export ID fields")
        ids = exported_ids["id"]
        need(ids.shape == (359,) and ids.dtype == np.int64 and len(np.unique(ids)) == 359, "359 unique ordered inputs")
        record["target_opened"] = True
        record["target_before"] = identity(args.targets)
        need(record["target_before"]["sha256"] == TARGET_SHA, "Fixed target hash")
        target = arrays(args.targets)
        need(set(target) == {"target", "label", "id"} and target["target"].shape == (359, 64)
             and target["target"].dtype == np.float32 and np.isfinite(target["target"]).all()
             and ((target["target"] >= 0) & (target["target"] <= 1)).all()
             and target["label"].dtype == np.int64 and target["label"].shape == (359,)
             and ((target["label"] >= 0) & (target["label"] < 10)).all()
             and target["id"].dtype == np.int64 and np.array_equal(target["id"], ids), "Fixed target layout/order")
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            scores, trace_counts = policies(args, gate, ids, target["label"], target["target"].astype(np.float64))
            STATE["scope"] = "all descriptive tables"
            record["tables"] = check_tables(args.score, scores, ids, target["label"], gate["fits"])
        record.update(paths=trace_counts, policy_count=18, law_batches=108, actual_paths=6462,
            per_input_score_groups=48, metric_recomputation="Route/token loops and pixel-order sums",
            sign_counts_scope="Strict saved F64 paired signs; numerical tolerances only for independently organized sums",
            bootstrap_performed=False, policy_selected=False, validation_previously_used=True)
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    try:
        STATE["scope"] = "final identity checks"
        record["source_after"] = own_sources(args.audit_freeze_sha256)
        need(record.get("source_before") == record["source_after"], "Audit source changed")
        for kind, fixed in FIXED.items():
            current = closed(getattr(args, kind), fixed["manifest"])
            need(identity(getattr(args, kind + "_receipt"))["sha256"] == fixed["receipt"], "Receipt changed during audit")
            if gate is not None:
                need(current == gate["files"][kind], "Artifact changed during audit")
        need(identity(args.evaluation_source / "SOURCE_FREEZE.json")["sha256"] == EVAL_FREEZE, "Evaluation freeze changed")
        if gate is not None:
            need({name: identity(args.evaluation_source / name) for name in gate["sources"]} == gate["sources"], "Evaluation source changed")
        if record["target_opened"]:
            record["target_after"] = identity(args.targets)
            need(record.get("target_before") == record["target_after"], "Target changed during audit")
        record["originals_unchanged"] = True
    except BaseException:
        code = 1
        record["identity_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, checks=dict(STATE),
        elapsed_seconds=time.monotonic()-start, ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    write_json(args.output / "AUDIT.json", record)
    outcome = "通过本实现规定的保存工件核对" if code == 0 else "未通过；失败原件和具体检查保留在 AUDIT.json"
    prose = f"""# 联合训练评估保存工件复核\n\n结果：{outcome}。\n\n本脚本由评分器作者另行实现，数值按路线/token 与像素循环组织。它不是作者身份独立的审计，仍需 root 交叉审读。草拟期间 root 传来若干汇总数值；源文件和容差未按这些数值调整。\n\n仅读取保存工件及固定目标，不执行模型、原评分器、原生核或训练，不选择策略、模式或 seed。完整输出/训练清单与真实退出收据先于目标读取。\n\n数值复算使用预定绝对容差；正负零计数严格来自已保存 F64 配对数组，零容差为 0。三 seed 对同一输入先平均后相减。实际样本比较静态实际样本，期望比较静态固定概率律。\n\n全部 12 个 pooled 主比较及各自十类诊断保留在 AUDIT.json；负值不作删选。原始 RNG 状态链、概率及所选 token 只做保存记录一致性检查，没有再次抽样或独立重建 SeedSequence。\n\n这是重复使用的 359 条开发验证输入，不能据此声称新总体泛化、所有输入改善或新推理性能。外层真实退出由调用方另存；这里的 elapsed_seconds 是审计 main 内计时。\n"""
    if code != 0:
        prose = prose.replace("全部 12 个 pooled 主比较及各自十类诊断保留在 AUDIT.json；负值不作删选。",
                              "本次失败；AUDIT.json 仅保留实际到达的检查范围，未完成部分不得视为通过。")
    (args.output / "REPORT_ZH.md").write_text(prose, encoding="utf-8")
    write_json(args.output / "MANIFEST.json", members(args.output))
    print(json.dumps(dict(passed=code == 0, exit_code=code, assertions=record["checks"]["assertions"])), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
