"""Audit completed frozen confirmation; emit public tables and plots.

No download, fitting, reselection or sample filtering. Numeric reconstruction
is separated from use of the same hash-verified neural generation core.
"""

import argparse
import csv
import json
import platform
from pathlib import Path

import numpy as np

from check_confirmation_data import (COUNT, MASTER_SEED, METRICS, MODES,
                                     PROTOCOL_SHA256, ROUTES, SEEDS, V2_ZIP_SHA256,
                                     compare, digest, read_json, require,
                                     safe_extract, verify_dataset, verify_provenance)
from check_confirmation_paths import (independent_metric_checks, independent_trace_checks,
                                      load_frozen_core, load_outputs, replay_all_paths,
                                      verify_all_exact)


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def verify_seed_summary(record, exact, actual, choice, si):
    require(record["static_route"] == (choice["static_route"] or "STOP")
            and record["old_validation_fallback_dynamic"] == choice["fallback_dynamic"], "Summary selection mismatch")
    for source_name, arrays in (("exact", exact), ("actual", actual)):
        for mode, mode_name in enumerate(MODES):
            observed = record[source_name][mode_name]
            for metric in METRICS:
                compare(observed[metric], arrays[metric][si, mode].mean(), "Reported metric mean", 1e-12)
            for route_index, route in enumerate(ROUTES):
                value = (exact["route_probabilities"][si, mode, :, route_index].mean()
                         if source_name == "exact" else np.count_nonzero(actual["route_code"][si, mode] == route_index))
                compare(observed["routes"][route or "STOP"], value, "Reported route frequency", 1e-12)
            if source_name == "actual":
                compare(observed["total_wall_seconds"], actual["wall_seconds"][si, mode].sum(), "Recorded wall-time sum", 1e-10)
        for metric in METRICS:
            expected = (arrays[metric][si, 0] - arrays[metric][si, 1]).mean()
            compare(record[source_name + "_paired_difference"][metric], expected, "Reported paired difference", 1e-12)
    fixed_mode = 0 if choice["fallback_dynamic"] else 1
    for metric in METRICS:
        compare(record["fixed_fallback_exact"][metric], exact[metric][si, fixed_mode].mean(), "Original fallback mean", 1e-12)


def verify_statistics(root, data, exact, actual, choices, saved_bootstrap):
    reported = read_json(root / "results.json")
    require(reported["protocol_sha256"] == PROTOCOL_SHA256 and reported["all_row_count"] == COUNT
            and reported["generator_seed_count"] == 3 and reported["corruption_realizations_per_row"] == 1,
            "Summary population/protocol changed")
    for field in ("generator_updated", "policy_refitted", "route_reselected", "writer_cluster_interval",
                  "per_row_writer_ids_available", "new_benchmark", "all_modality_generalization_established"):
        require(reported[field] is False, "Summary scope incorrectly expanded: " + field)
    require(reported["all_rows_including_duplicates_retained"] is True, "Summary does not retain all rows")
    compare(reported["label_counts"], np.bincount(data["label"], minlength=10), "Reported class counts")
    for si, seed in enumerate(SEEDS):
        verify_seed_summary(reported["seeds"][str(seed)], exact, actual, choices[str(seed)], si)
    paired = exact["utility"][:, 0] - exact["utility"][:, 1]
    per_image = paired.mean(0)
    rng = np.random.default_rng(np.random.SeedSequence([MASTER_SEED, COUNT, 5000]))
    rebuilt = np.asarray([per_image[rng.integers(COUNT, size=COUNT)].mean() for _ in range(5000)])
    error = compare(saved_bootstrap, rebuilt, "All paired-row bootstrap replicates", 1e-12)
    compare(reported["paired_image_bootstrap_95"], np.quantile(rebuilt, [0.025, 0.975]), "Bootstrap interval", 1e-12)
    compare(reported["primary_mean_gap"], paired.mean(), "Primary all-row mean", 1e-12)
    compare(reported["primary_per_seed_gap"], paired.mean(1), "Primary seed means", 1e-12)
    for metric in METRICS:
        compare(reported["mean_exact_differences"][metric], (exact[metric][:, 0] - exact[metric][:, 1]).mean(),
                "Mean exact difference", 1e-12)
    compare(reported["maximum_expected_probability_mass_error"],
            np.max(np.abs(exact["route_probabilities"].sum(-1) - 1)), "Reported mass error", 1e-12)
    compare(reported["maximum_actual_macs"], actual["macs"].max(), "Reported maximum actual cost")
    completion = read_json(root / "completion.json")
    require(completion["status"] == "evaluation_completed" and completion["all_rows"] == COUNT
            and completion["protocol_sha256"] == PROTOCOL_SHA256 and completion["source_relation_passed"] is True
            and completion["labels_or_results_used_to_fit_or_select"] is False, "Completion receipt mismatch")
    compare(completion["primary_mean_gap"], paired.mean(), "Completion primary result", 1e-12)
    return reported, dict(replicates=5000, maximum_replicate_error=error,
                          common_image_indices_for_three_fixed_seeds=True,
                          seed_retraining_uncertainty_included=False, writer_cluster_interval=False)


def make_rows(exact, actual):
    rows = []
    for estimator, arrays in (("exact", exact), ("sampled", actual)):
        for si, label in enumerate([str(seed) for seed in SEEDS] + ["mean"]):
            for metric in METRICS:
                values = arrays[metric].mean(-1)
                dynamic, static = values[si] if si < 3 else values.mean(0)
                for mode, value in (("dynamic", dynamic), ("static", static), ("dynamic_minus_static", dynamic - static)):
                    rows.append(dict(estimator=estimator, seed=label, mode=mode, metric=metric, value=float(value)))
    return rows


def write_csv(path, rows):
    with Path(path).open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=("estimator", "seed", "mode", "metric", "value"))
        writer.writeheader()
        writer.writerows(rows)


def plot_metrics(output, exact, actual, interval):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels = [str(seed) for seed in SEEDS] + ["Mean"]
    titles = {"utility": "Net utility J", "quality": "Joint quality G", "accuracy": "Digit accuracy",
              "pixel_error": "Weighted pixel MSE (lower better)", "macs": "Registered dense Linear MACs"}
    colors = ("#2459a6", "#8499b8", "#d36e24", "#d8b899")
    fig, axes = plt.subplots(3, 2, figsize=(13, 12))
    position = np.arange(4)
    for ax, metric in zip(axes.flat, METRICS):
        series = []
        for arrays in (exact, actual):
            means = arrays[metric].mean(-1)
            for mode in range(2):
                series.append(np.append(means[:, mode], means[:, mode].mean()))
        for index, values in enumerate(series):
            ax.bar(position + (index - 1.5) * .19, values, .18, color=colors[index])
        ax.set_xticks(position, labels)
        ax.set_title(titles[metric])
        ax.grid(axis="y", alpha=.2)
        ax.set_axisbelow(True)
    finish_plot(fig, axes, position, labels, colors, exact, actual, interval, output)
    plt.close(fig)


def finish_plot(fig, axes, position, labels, colors, exact, actual, interval, output):
    import matplotlib.pyplot as plt
    ax = axes.flat[-1]
    for index, arrays in enumerate((exact, actual)):
        gaps = (arrays["utility"][:, 0] - arrays["utility"][:, 1]).mean(1)
        ax.bar(position + (index - .5) * .3, np.append(gaps, gaps.mean()), .28, color=colors[index * 2])
    ax.axhline(0, color="black", linewidth=.8)
    ax.vlines(3 - .15, interval[0], interval[1], color="black", linewidth=1.3)
    ax.hlines(interval, 3 - .20, 3 - .10, color="black", linewidth=1.3)
    ax.set_xticks(position, labels)
    ax.set_title("Dynamic minus static net utility")
    ax.grid(axis="y", alpha=.2)
    handles = [plt.Rectangle((0, 0), 1, 1, color=color) for color in colors]
    fig.legend(handles, ["Exact dynamic", "Exact static", "Sampled dynamic", "Sampled static"],
               loc="upper center", ncol=4, frameon=False)
    fig.suptitle("Frozen V2 on the unused official Optdigits partition", y=.965)
    fig.text(.5, .02, "All 3823 rows; 3 fixed seeds. Whisker: paired image-row bootstrap for the exact mean gap, not writer-cluster CI.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .04, 1, .94))
    fig.savefig(output / "metrics_comparison.png", dpi=180)
    fig.savefig(output / "metrics_comparison.svg")


def write_report(output, result, checks):
    ci = result["paired_image_bootstrap_95"]
    lines = ["# 固定 V2 在官方未用分区上的确认核验", "",
             f"主比较为全部 {COUNT} 行、三个冻结 seed 的 exact expected net utility 差。",
             f"动态减旧 validation 所选静态：**{result['primary_mean_gap']:+.12f}**；",
             f"paired image-row bootstrap 95% 区间：**[{ci[0]:+.12f}, {ci[1]:+.12f}]**。", "",
             "| Seed | 动态 exact J | 静态 exact J | Exact 差 | 动态 sampled J | 静态 sampled J |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for seed in SEEDS:
        row = result["seeds"][str(seed)]
        lines.append(f"| {seed} | {row['exact']['dynamic']['utility']:.9f} | {row['exact']['static']['utility']:.9f} | "
                     f"{row['exact_paired_difference']['utility']:+.9f} | {row['actual']['dynamic']['utility']:.9f} | "
                     f"{row['actual']['static']['utility']:.9f} |")
    lines += ["", "## 质量与费用差", "", "| 指标 | Exact 动态减静态 |", "| --- | ---: |"]
    for metric in METRICS:
        lines.append(f"| {metric} | {result['mean_exact_differences'][metric]:+.12f} |")
    lines += report_limits(checks)
    with (output / "REPORT_ZH.md").open("x", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def report_limits(checks):
    duplicate = checks["dataset"]["duplicate_diagnostics"]
    replay = checks["same_core_replay"]
    versions = checks["numerical_environments"]
    return ["", "## 核验范围", "",
            "归档逐文件 SHA、冻结协议、V2 来源与 policy seal、官方 tes 原行关系、全部 tra 像素和标签、固定噪声均已核验。",
            "独立算术检查覆盖全部实际路径动作、费用、token 保持规则、预算、保存图像评分和 bootstrap。",
            "另对全部路径使用同一冻结 NumPy 核心重放；这提供可重现性证据，不能称为独立实现了神经生成内核。",
            "有限期望审查复用冻结核心生成状态，另行实现 bank 决策、终值和费用积分，没有调用原 fit_policy 或 confirmation 评价器。", "",
            f"最初的 2e-7 score 校验失败并已保留：{replay['original_score_tolerance_exceeded_calls']} 次超过该阈值。",
            f"生成端 NumPy {versions['producer_numpy']}、核验端 {versions['checker_numpy']}；最大 score 差 {replay['maximum_score_error']:.12g}。",
            "后续明确沿用既有 native rollout 的 2e-6 跨版本 profile，没有更改实验或原始结果。",
            f"{replay['score_calls_below_recorded_decision_radius']}/{replay['score_calls']} 次 score 调用误差低于记录状态决策余量；全部动作、token、路线和整数费用相同。",
            "这不是位级一致声明，也不是对未观察状态的统一误差保证。", "",
            f"tra 内重复像素组 {duplicate['tra_duplicate_groups']} 个；超出各组首行的重复行 {duplicate['tra_repeated_rows_beyond_first']}；",
            f"与旧 tes 具有相同像素的 tra 行 {duplicate['tra_rows_matching_any_tes']}。主分析全部保留。", "",
            "## 解释边界", "",
            "这是同一 Optdigits benchmark 的以前未用官方分区。官方元数据声明两分区书写者分离；65列数据没有逐行 writer ID。",
            "区间是 paired image-row bootstrap，不是 writer-cluster CI，也不包含重新训练 seed 的不确定性。",
            "三个模型、旧 validation 所选政策、静态路线和一次 corruption 均固定。没有按确认结果重新选超参、fallback 或样本。",
            "结果不能单独证明自然文字、声音、视频、一般递归 NDU、HCSN 微观生成或全模态大模型目标已经完成。", "",
            "![Exact 与实际采样指标比较](metrics_comparison.png)", "",
            "完整机器可读核验见 summary.json；逐 seed、均值与各指标见 metrics.csv。"]


def analyze(archive, receipt, field, v2_archive, extraction, output):
    extraction, output = Path(extraction).resolve(), Path(output).resolve()
    require(not output.is_relative_to(extraction) and not extraction.is_relative_to(output), "Use separate extraction and report directories")
    require(all(not Path(path).resolve().is_relative_to(folder)
                for path in (archive, receipt, v2_archive) for folder in (extraction, output)),
            "Extraction/report directories overlap an input file")
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    names = ("analyze_confirmation.py", "check_confirmation_data.py", "check_confirmation_paths.py")
    source_identity = {name: digest(source / name) for name in names}
    try:
        outer = safe_extract(archive, receipt, field, extraction)
        protocol, choices = verify_provenance(extraction, Path(v2_archive))
        data, dataset = verify_dataset(extraction, protocol)
        exact, actual, bootstrap = load_outputs(extraction)
        arithmetic = independent_metric_checks(data, exact, actual, choices)
        traces = independent_trace_checks(actual, choices)
        reported, statistics = verify_statistics(extraction, data, exact, actual, choices, bootstrap)
        core = load_frozen_core(extraction)
        finite = verify_all_exact(extraction, core, data, exact, choices)
        replay = replay_all_paths(extraction, core, data, actual, choices)
        environment = read_json(extraction / "environment.json")
        require(traces["checked_paths"] == replay["replayed_paths"] == 22938, "Incomplete path audit")
        require(source_identity == {name: digest(source / name) for name in names}, "Checker source changed during audit")
        checks = dict(archive=outer, dataset=dataset, independent_metric_arithmetic=arithmetic,
                      independent_trace_arithmetic=traces, finite_expectation=finite,
                      same_core_replay=replay, summary_and_bootstrap=statistics,
                      numerical_environments=dict(producer_numpy=environment["numpy"], checker_numpy=np.__version__,
                                                  producer_python=environment["python"], checker_python=platform.python_version()))
        summary = dict(schema="hepta.ndu.confirmation.audit.v1", status="passed",
                       checker_source_sha256=source_identity, numpy_version=np.__version__,
                       frozen_protocol_sha256=PROTOCOL_SHA256, pinned_v2_zip_sha256=V2_ZIP_SHA256,
                       checks=checks, result=reported,
                       scope="Artifact correctness, independent arithmetic and explicitly shared-core reproducibility; no training or new model selection")
        private_prefixes = ("/workspace/", "/mnt/data/", "/home/", "/Users/")
        require(not any(prefix in json.dumps(summary) for prefix in private_prefixes), "Private path leaked to summary")
        write_csv(output / "metrics.csv", make_rows(exact, actual))
        plot_metrics(output, exact, actual, reported["paired_image_bootstrap_95"])
        write_report(output, reported, checks)
        for name in ("metrics.csv", "REPORT_ZH.md", "metrics_comparison.svg"):
            text = (output / name).read_text()
            require(not any(prefix in text for prefix in private_prefixes), "Private path leaked to public artifact")
        write_json(output / "summary.json", summary)
        return summary
    except Exception as error:
        write_json(output / "AUDIT_FAILURE.json", dict(status="failed", exception=type(error).__name__,
                   detail="Audit did not complete. Consult the local execution log; no success claim is made."))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--receipt-sha256-path", default="sha256")
    parser.add_argument("--v2-archive", type=Path, required=True)
    parser.add_argument("--extract-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = analyze(args.archive, args.receipt, args.receipt_sha256_path,
                     args.v2_archive, args.extract_dir, args.output_dir)
    print(json.dumps(dict(status=report["status"], primary_mean_gap=report["result"]["primary_mean_gap"],
                          paired_image_bootstrap_95=report["result"]["paired_image_bootstrap_95"])))
