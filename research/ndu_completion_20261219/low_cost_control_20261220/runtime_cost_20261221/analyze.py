"""Retain all repetitions and compare the frozen cost profiles descriptively."""
import argparse
from pathlib import Path
from collections import defaultdict

import numpy as np

from benchmark_common import (SEEDS, POLICIES, ROUNDS, COUNT, digest, read_json,
                              read_npz, write_json, require, moment)


def analyze(run, destination):
    execution = read_json(run / "RUN.json")
    require(execution["complete"] and execution["completed_workers"] == 48,
            "A partial run cannot become a completed benchmark")
    rows, arrays, grouped, identities = {}, {}, defaultdict(list), defaultdict(set)
    fields = ("wall_ns", "cpu_ns", "macs")
    for job in execution["observed_jobs"]:
        folder = run / job["directory"] / "result"
        require(digest(folder / "summary.json") == job["summary_sha256"], "Summary changed")
        summary = read_json(folder / "summary.json")
        require(summary["passed"] and summary["native_f32_failures"] == 0
                and summary["unexplained_payload_mismatches"] == 0
                and summary["source_freeze_sha256"] == execution["source_freeze_sha256"],
                "Worker did not complete the frozen contract")
        require(digest(folder / "requests.npz") == summary["requests_npz_sha256"], "Requests changed")
        data = read_npz(folder / "requests.npz")
        require(np.array_equal(data["id"], np.arange(1000000, 1000000 + COUNT)), "Wrong row order")
        require(all(data[k].shape == (COUNT,) for k in fields) and (data["wall_ns"] > 0).all()
                and (data["cpu_ns"] >= 0).all(), "Invalid timing arrays")
        require(moment(data["wall_ns"]) == summary["measured_wall_ns"] and
                moment(data["cpu_ns"]) == summary["measured_cpu_ns"], "Timing summary mismatch")
        policy, seed, repeat = summary["policy"], summary["seed"], summary["round"]
        key = seed, repeat, policy
        require(key not in rows, "Repeated worker identity")
        actor = 0 if policy == "static" else (1536 if policy == "original" else 288)
        text = np.isin(data["route"], ("T", "TI", "IT"))
        image = np.isin(data["route"], ("I", "TI", "IT"))
        decisions = 1 + (data["route"] != "")
        expected = 5792 + text * 3200 + image * 4928 + actor * decisions
        require(np.array_equal(data["macs"], expected) and int(expected.sum()) == summary["actual_macs"]
                and int(expected.max()) == summary["maximum_path_macs"] <= 18000,
                "Independent route ledger mismatch")
        if policy == "hia_confidence":
            require(int(decisions.sum()) == summary["measured_native_calls"], "Native call count differs")
            divergent_ids = {r["id"] for r in summary["f32_f64_selection_differences"]}
            require(all(r["id"] in divergent_ids and r["explained_by_observed_action_divergence"]
                        for r in summary["f64_payload_mismatch_rows"]), "Unexplained HIA payload difference")
        else:
            require(not summary["f64_payload_mismatch_rows"], "F64 payload mismatch")
        rows[key], arrays[key] = summary, data
        grouped[policy].append((key, summary, data))
        identities[(seed, policy)].add(summary["payload_sha256"])
    expected_keys = {(seed, repeat, policy) for seed in SEEDS for repeat in range(ROUNDS) for policy in POLICIES}
    require(set(rows) == expected_keys and all(len(values) == 1 for values in identities.values()),
            "Worker coverage or repeated payload identity differs")
    policies = {}
    for policy in POLICIES:
        entries = grouped[policy]
        values = {name: moment(np.concatenate([data[name] for _, _, data in entries])) for name in fields}
        rounds = []
        for repeat in range(ROUNDS):
            selected = [data for (_, r, _), _, data in entries if r == repeat]
            rounds.append(dict(round=repeat, **{name: moment(np.concatenate([d[name] for d in selected]))
                                               for name in fields}))
        policies[policy] = dict(pooled_requests=values, rounds=rounds,
            first_wall_ns=moment([r["first_request"]["wall_ns"] for _, r, _ in entries]),
            first_cpu_ns=moment([r["first_request"]["cpu_ns"] for _, r, _ in entries]),
            worker_maxrss_kib=moment([r["ru_maxrss_final_kib"] for _, r, _ in entries]),
            phase_ns={name: moment([r["phases_ns"][name] for _, r, _ in entries])
                      for name in entries[0][1]["phases_ns"]},
            payload_mismatch_rows=sum(len(r["f64_payload_mismatch_rows"]) for _, r, _ in entries),
            f32_f64_action_difference_events=sum(len(r["f32_f64_selection_differences"]) for _, r, _ in entries),
            f32_f64_action_difference_requests=sum(len({e["id"] for e in r["f32_f64_selection_differences"]})
                                                  for _, r, _ in entries),
            measured_native_calls=sum(r["measured_native_calls"] for _, r, _ in entries))
    comparisons = []
    for candidate, baseline in (("confidence", "static"), ("confidence", "original"),
                                ("hia_confidence", "confidence"), ("hia_confidence", "static")):
        paired = []
        for seed in SEEDS:
            for repeat in range(ROUNDS):
                a, b = arrays[(seed, repeat, candidate)], arrays[(seed, repeat, baseline)]
                pair = dict(seed=seed, round=repeat)
                for field in fields:
                    pair[field + "_mean_ratio"] = float(a[field].mean() / b[field].mean())
                    pair[field + "_median_ratio"] = float(np.median(a[field]) / np.median(b[field]))
                    pair[field + "_p95_ratio"] = float(np.quantile(a[field], .95) / np.quantile(b[field], .95))
                paired.append(pair)
        comparisons.append(dict(candidate=candidate, baseline=baseline, paired=paired,
            same_payload_observed=all(rows[(s, r, candidate)]["media_payload_sha256"] ==
                                      rows[(s, r, baseline)]["media_payload_sha256"]
                                      for s in SEEDS for r in range(ROUNDS)),
            same_route_and_ledger_observed=all(rows[(s, r, candidate)]["payload_sha256"] ==
                                      rows[(s, r, baseline)]["payload_sha256"]
                                      for s in SEEDS for r in range(ROUNDS)),
            pooled_mean_ratio={f: policies[candidate]["pooled_requests"][f]["mean"] /
                                 policies[baseline]["pooled_requests"][f]["mean"] for f in fields}))
    report = dict(schema="hepta.ndu.runtime-cost.analysis.v1", complete=True,
        run_sha256=digest(run / "RUN.json"), source_freeze_sha256=execution["source_freeze_sha256"],
        observed_workers=48, measured_paths=48 * COUNT, first_request_paths=48, warmup_paths=48 * 32,
        policies=policies, comparisons=comparisons, descriptive_only=True,
        repeated_inputs_are_not_independent_hardware_samples=True, parameter_updates=0,
        labels_read=False, product_transport_and_durable_commit_not_measured=True)
    write_json(destination / "RESULTS.json", report)
    lines = ["# 冻结策略的同机实际执行费用", "", "完整执行48个fresh worker，三个model seed、四轮固定顺序、四配置。",
             "全部逐请求时间保留；重复输入用于计时，不增加独立泛化样本。", "",
             "| 配置 | 平均wall ms/请求 | wall P95 ms | 平均CPU ms/请求 | 平均Linear MAC | worker峰值MiB范围 |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, value in policies.items():
        t, m = value["pooled_requests"], value["worker_maxrss_kib"]
        lines.append(f"| {name} | {t['wall_ns']['mean']/1e6:.6f} | {t['wall_ns']['p95']/1e6:.6f} | "
                     f"{t['cpu_ns']['mean']/1e6:.6f} | {t['macs']['mean']:.3f} | "
                     f"{m['minimum']/1024:.2f}–{m['maximum']/1024:.2f} |")
    lines += ["", "| 比较（候选/基线） | wall均值比 | CPU均值比 | MAC均值比 |", "|---|---:|---:|---:|"]
    for row in comparisons:
        ratio = row["pooled_mean_ratio"]
        lines.append(f"| {row['candidate']} / {row['baseline']} | {ratio['wall_ns']:.6f} | "
                     f"{ratio['cpu_ns']:.6f} | {ratio['macs']:.6f} |")
    lines += ["", "比值小于1表示此窗口更低，大于1表示更高。时间窗口包含现有checked执行器的检查与trace构造；",
              "HIA还包含现有F32适配及诊断，不能把差异归因于裸机器码。载荷差异、首请求、分轮/分seed结果和",
              "完整非重叠阶段见RESULTS.json及原worker。加载/离线比较/导出在请求窗外，传输、持久提交和能耗未测。",
              "没有性能总体置信区间；内存是整个worker高水位，包含NumPy、输入、参考和结果数组。", ""]
    (destination / "RESULTS_ZH.md").write_text("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    analyze(args.run, args.output)
