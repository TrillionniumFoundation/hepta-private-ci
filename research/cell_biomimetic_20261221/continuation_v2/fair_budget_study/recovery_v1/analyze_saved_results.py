"""Postprocess complete saved evidence; never train, generate data, or call native."""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def dump_csv(path, records):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.evidence
    cfg = json.loads((source / "PROTOCOL_USED.json").read_text())
    result = json.loads((source / "RESULT.json").read_text())
    independent = json.loads((source / "INDEPENDENT_CHECK.json").read_text())
    decisions = json.loads((source / "PREDECLARED_DECISIONS.json").read_text())
    invariants = json.loads((source / "MEM_INVARIANTS.json").read_text())
    if result["status"] not in ("COMPLETED", "RECOVERED_POSTPROCESSING") or independent["status"] != "PASS":
        raise RuntimeError("Require complete run and independent audit")
    if independent["source_freeze_sha256"] != result["source_freeze_sha256"]:
        raise RuntimeError("Source identity mismatch")
    summary, paired = rows(source / "summary.csv"), rows(source / "paired_contrasts.csv")
    costs, fits, auxiliary, metrics = [], [], [], []
    for seed in cfg["seeds"]:
        base = source / ("seed_" + str(seed))
        costs.extend(rows(base / "deployment_costs.csv"))
        auxiliary.extend(rows(base / "auxiliary_readout_costs.csv"))
        metrics.extend(rows(base / "metrics.csv"))
        fits.extend(json.loads((base / "fit_costs.json").read_text()))
    max_events = max(cfg["test_events"])
    end_costs = [r for r in costs if int(r["events"]) == max_events]
    totals = {
        "scope": "actual instrumented study algorithm counters, not hardware FLOPs",
        "test_state_prefix_rule": "each seed/model/family maximum-horizon row exactly once",
        "test_readout_rule": "all recorded query rows plus all extra intervention/routed rows",
        "train_fit_count": sum(int(r["fit_calls"]) for r in fits),
        "train_observed_sequence_events": sum(int(r["observed_events_total"]) for r in fits),
        "test_observed_sequence_events": sum(int(r["observed_events_total"]) for r in end_costs),
        "train_state_mul_add": sum(int(r["state_mul"]) + int(r["state_add"]) for r in fits),
        "test_state_mul_add": sum(int(r["state_mul"]) + int(r["state_add"]) for r in end_costs),
        "train_state_numeric_writes": sum(int(r["state_numeric_writes"]) for r in fits),
        "test_state_numeric_writes": sum(int(r["state_numeric_writes"]) for r in end_costs),
        "base_test_readout_dot_products": sum(int(r["readout_dot_products"]) for r in costs),
        "auxiliary_test_readout_dot_products": sum(int(r["readout_dot_products"]) for r in auxiliary),
        "fit_dot_products": sum(int(r["dot_products"]) for r in fits),
        "fit_dot_scalar_multiplications": sum(int(r["dot_scalar_multiplications"]) for r in fits),
        "actual_native_calls": 0,
        "excluded_from_scalar_counters": "allocation, coefficient setup, metrics, verification and IO; timed process includes run overhead",
        "unmeasured_solver_flops": True,
        "references": ["seed_*/fit_costs.json", "seed_*/deployment_costs.csv", "seed_*/auxiliary_readout_costs.csv"]
    }
    ledger = []
    for candidate in cfg["candidates"]:
        name = candidate["name"]
        chosen = [r for r in end_costs if r["model"] == name]
        training = [r for r in fits if r["model"] == name]
        count = int(chosen[0]["batch_sequences"])
        ledger.append({"model": name, "numeric_slots": int(chosen[0]["numeric_slots"]),
            "logical_reference_state_bytes": int(chosen[0]["state_total_bytes_per_sequence"]),
            "head_parameters": int(chosen[0]["learned_affine_parameters"]),
            "state_mul_add_per_sequence_n128": mean((int(r["state_mul"]) + int(r["state_add"])) / count for r in chosen),
            "one_final_readout_mul_add_per_sequence": mean((int(r["readout_scalar_multiplications"]) + int(r["readout_scalar_additions"])) / count for r in chosen),
            "state_writes_per_sequence_n128": mean(int(r["state_numeric_writes"]) / count for r in chosen),
            "projected_hia_memory_commands_with_five_reads": mean(int(r["projected_hia_memory_commands_total"]) / count for r in chosen),
            "projected_hia_memory_checkpoint_pair_bytes": int(chosen[0]["projected_hia_mem_checkpoints_bytes_pair"]),
            "training_gram_rhs_bias_dot_products": int(training[0]["dot_products"]),
            "training_dot_scalar_multiplications": int(training[0]["dot_scalar_multiplications"]),
            "train_replay_input_bytes": int(training[0]["raw_training_replay_bytes"]),
            "train_feature_label_bytes": int(training[0]["fit_retained_features_bytes"]) + int(training[0]["fit_labels_bytes"]),
            "mean_batch_feature_wall_ms_cumulative": mean(int(r["feature_wall_ns_cumulative"]) / 1e6 for r in chosen),
            "mean_fit_wall_ms": mean(int(r["fit_wall_ns"]) / 1e6 for r in training)})
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "ACTUAL_OPERATION_TOTALS.json").write_text(json.dumps(totals, indent=2) + "\n")
    dump_csv(args.output / "BUDGET_SUMMARY.csv", ledger)
    value = {(r["scope"], r["model"], r["target"]): float(r["mean_nmse"]) for r in summary}
    names = [r["name"] for r in cfg["candidates"]]
    names += ["pred8_mem2__routed"] + [r["name"] + "__erase_mem" for r in cfg["candidates"] if r["memory"]]
    report = ["# 显式持久 MEM 与 PRED：冻结公平预算实验结果", "",
        "本报告由已保存的完整结果生成，没有新数据、重新拟合、权重选择或 native 调用。", "",
        "## 1. 执行与资格", "",
        f"运行标记为 `{result['execution_location_operator_label']}`；具体执行环境的外部回执由主任务保留。科学实现是 CPU NumPy float64 PRED/diag 与精确整数 cue 寄存。实际 native 调用为 0，学习门控为 false。", "",
        f"源码冻结 SHA256：`{result['source_freeze_sha256']}`。", "",
        ("原 capsule 在全部数据、80 次拟合和全部逐条件指标写出后，因主候选描述串被当作精确 ID，在尾部摘要失败。原进程仍记 FAILED；这里是独立恢复和校验 PASS，没有重新训练或生成数据。原主进程 wall/CPU/RSS 未写出，保持 unknown；主任务记录的 2.6335 秒只属于原失败 outer capsule 墙钟，不能代替科学主程序 CPU 或恢复耗时。" if result["status"] == "RECOVERED_POSTPROCESSING" else
         f"主程序 {result['wall_ns']/1e9:.3f} 秒 wall、{result['cpu_ns']/1e9:.3f} 秒 CPU，进程峰值 RSS {result['process_peak_rss_bytes']/2**20:.2f} MiB；包含批次、快照和 IO，不是裸 cell 开销。"), "",
        f"实际 {result['fits']} 次拟合、{result['metric_rows']} 行指标；独立校验核对 {independent['feature_scalars_checked']} 个特征标量、{independent['label_scalars_checked']} 个标签、{independent['metric_rows_checked']} 行指标和 {independent['cost_integer_fields_checked']} 个计数字段，最大独立特征差 {independent['largest_feature_difference']:.3g}。", "",
        "## 2. 首 cue 修复与动态代价", "",
        f"预定主候选 pred6_mem2 的严格 cue 门槛结果为 **{decisions['all_seed_long_condition_cue_threshold_pass']}**：逐 seed、逐长时程条件的首/最新 cue NMSE 均须小于 1e-4，实际最大为 **{decisions['largest_primary_cue_nmse']:.8g}**。没有以其它候选替换主候选。", "",
        f"显式寄存的直接值在 {invariants['finite_checked_prefixes']} 个保存检查点全部匹配独立事件选择，pred8_mem2 前八 fast 坐标与 pred8 的最大差为 {invariants['pred8_vs_pred8_mem2_fast_state_max_error']:.3g}。这验证可观测门控下的存储机制，不表示门控被学会，也不保证联合读出不损害动态目标。", "",
        "| 动态目标 | pred6_mem2 − pred8 的 paired 平均 NMSE | seed SD | 改善 seed 数 |", "| --- | ---: | ---: | ---: |"]
    for row in decisions["dynamic_paired_differences"]:
        report.append(f"| {row['target']} | {row['paired_mean_difference']:.8g} | {row['paired_difference_seed_sd']:.8g} | {row['seeds_strictly_better']}/8 |")
    report += ["", "0.01 的动态增加线只是冻结的描述性容差，不是总体非劣效证明。下面全部基线和负面结果均保留。", "",
               "## 3. 所有预定候选与干预", "",
               "表内为 all_long：每 seed 先平均四类门控×四个长时程，再跨八 seed 平均。短窗已监督所有五个目标；持出的是输入、时长和两类门控模式，不是未见任务。", "",
               "| 模型 | 低通 | 振荡 | 延迟 | 首 cue | 最新 cue |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for name in names:
        report.append("| " + name + " | " + " | ".join(f"{value['all_long', name, target]:.8g}" for target in cfg["targets"]) + " |")
    report += ["", "完整逐 seed/家族/时长结果保留在 evidence_v1。routed 直接使用原 pred8 动态头并读出精确寄存，属于已知语义的固定路由控制；erase_mem 是固定 W 下擦除两个寄存坐标，不是重新训练。", "",
               "## 4. 实际成本与原生接口投影", "",
               "下表列 128 事件时每序列 fast-state 算术、一次末端读出。状态缓存保留了五个查询点；完整实验的全部读出另在 ACTUAL_OPERATION_TOTALS.json 计入。", "",
               "| 模型 | 数值槽 | 参考逻辑状态 B | 头参数 | state 乘加 | 单次头乘加 | 原生 MEM checkpoint 投影 B |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for row in ledger:
        report.append(f"| {row['model']} | {row['numeric_slots']} | {row['logical_reference_state_bytes']} | {row['head_parameters']} | {row['state_mul_add_per_sequence_n128']:.0f} | {row['one_final_readout_mul_add_per_sequence']:.0f} | {row['projected_hia_memory_checkpoint_pair_bytes']} |")
    report += ["", "同槽不等于同字节，同样本/同 fit 不等于同计算。history 的状态算术列为零只代表无乘加递推，其 ring 写入、cursor、转换、MEM 门控和读出都在原账本中。两个 width1 HIA 实例的 metadata 合计 128B；136B checkpoint 和 RESET/WRITE/READ 命令量是未来 ABI 投影，实际 native 调用仍为零。双实例原子性与 owner 成本未获本实验资格。", "",
        f"本轮所有 base/auxiliary 测试读出共 {totals['base_test_readout_dot_products'] + totals['auxiliary_test_readout_dot_products']:,} 个逻辑 dot products；训练 Gram/rhs/bias 共 {totals['fit_dot_products']:,} 个。累计状态行只在每家族最大前缀计一次，避免五个相关前缀重复收费。LAPACK solve FLOPs 未实测；初始化、系数设置、证据输出与校验不包含于逻辑 scalar 账本，进程时间覆盖主运行开销。", "",
        "## 5. 结论范围", "",
        "这是一轮冻结的短训长测、显式存储与动态读出机制比较。正结果只在预定合成分布上成立；任何动态退化和更强 history/diag 结果都保留。统计独立单位为 seed，门控家族共用输入、时长共用前缀，不把条件数量当独立样本。没有学得写入门控、跨真实任务学习或递归改进器，不能据此宣布 RSI。", ""]
    (args.output / "RESULT_ZH.md").write_text("\n".join(report))
    print(json.dumps({"status": "saved-data analysis complete", "output": str(args.output),
                      "training_fits": 0, "native_calls": 0, "scientific_data_generated": False}))


if __name__ == "__main__":
    main()
