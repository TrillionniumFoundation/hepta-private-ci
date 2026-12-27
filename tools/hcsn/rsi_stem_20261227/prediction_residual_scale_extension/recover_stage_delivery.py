"""Validate exact recovered receipts and derive partial delivery reports only."""
import argparse
import csv
import hashlib
import json
import runpy
import shutil
import tempfile
from pathlib import Path


PREFIX = "research/hcsn_rsi_stem_20261227/prediction_residual_scale_extension"
SOURCE = "tools/hcsn/rsi_stem_20261227/prediction_residual_scale_extension"


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def rankings(label, arm, selection):
    scores = selection["candidate_scores"]
    assert len(scores) == 8
    assert min(scores, key=lambda name: scores[name]["mse"]) == selection["selected"]
    assert not selection["external_development_used_for_selection"]
    assert not selection["external_test_used"]
    assert len(selection["folds"]) == 3
    result = []
    for rank, (candidate, row) in enumerate(sorted(scores.items(), key=lambda item: item[1]["mse"]), 1):
        assert row["rows"] == 85238
        result.append(dict(scale=label, arm=arm, rank=rank, candidate=candidate,
                           selected=candidate == selection["selected"], cv_mse=row["mse"],
                           validation_transition_presentations=row["rows"],
                           **{"fold_" + str(i + 1) + "_mse": fold["scores"][candidate]
                              for i, fold in enumerate(selection["folds"])}))
    return result


def verify_index(folder, arm, plan):
    index = read(folder / ("features_" + arm + ".json"))
    assert index["complete"] and index["plan_sha256"] == digest(folder / "plan.json")
    assert index["arm"] == arm
    for part in ("train", "development"):
        offset = 0
        for chunk in index["chunks"]:
            if chunk["partition"] == part:
                assert chunk["start"] == offset
                assert chunk["parent_checkpoint_sha256"] == plan["bases"][arm]["sha256"]
                assert chunk["batch_size"] == 8 and chunk["cpu_threads"] == 2
                assert chunk["scan_mode"] == plan["config"]["scan_mode"]
                offset = chunk["stop"]
        assert offset == plan["partitions"][part]["windows"]
    assert sum(chunk["stop"] - chunk["start"] for chunk in index["chunks"]) == 5404
    return index


def parent_count(delivery, scale, plan, plan_hash):
    name = {"0.5B": "0p5B", "1B": "1B"}[scale] + "_parent_net_changes.json"
    path = delivery / "research/hcsn_rsi_stem_20261227/parent_parameter_audit" / name
    count = read(path)
    assert count["parent"] == plan["bases"]["all"]
    assert count["reference"] == plan["bases"]["initial_body"]
    assert count["plan_sha256"] == plan_hash and count["selected_parent_steps"] == 64
    assert count["reference_counted_sections_are_exact_step0"] and count["no_dataset_or_labels_read"]
    return dict(receipt=str(path.relative_to(delivery)), sha256=digest(path),
                sections=count["sections"], source_sha256=count["source_sha256"],
                selected_parent_steps=64, reference_counted_sections_are_exact_step0=True)


def flat_binding_map(provenance, stage):
    return {Path(row["local_path"]).name: dict(path=row["remote_path"], sha256=row["sha256"],
                                               bytes=row["bytes"], origin=row["origin"])
            for row in provenance["records"] if "/" + stage + "/" in row["local_path"]}


def completed_pair(delivery, helper, provenance):
    folder = delivery / PREFIX / "stage_500m_v1"
    mapping = {"plan.json": "plan.json", "runtime_verification.json": "runtime_verification.json",
               "pilot_all.json": "pilot_all.json", "initial_body.manifest.json": "bases/initial_body.manifest.json",
               "raw_selection.json": "raw_input_baseline/selection.json",
               "raw_report.json": "raw_input_baseline/report.json"}
    for arm in ("all", "initial_body"):
        mapping["features_" + arm + ".json"] = "features_" + arm + ".json"
        for stem in ("selection", "report", "materialization"):
            mapping[stem + "_" + arm + ".json"] = "fit/" + arm + "/" + stem + ".json"
        mapping["head_patch_" + arm + ".npz"] = "fit/" + arm + "/head_patch.npz"
    with tempfile.TemporaryDirectory(prefix="hcsn_receipt_layout_") as temporary:
        root = Path(temporary)
        for name, relative in mapping.items():
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / name, destination)
        result, _ = helper["phase"](root, "0.5B")
    result["source_bindings"] = flat_binding_map(provenance, "stage_500m_v1")
    result["schema"] = "hepta.hcsn.prediction-residual.partial-scale-delivery.v1"
    result["complete_scope"] = "0.5B all and matched step0 pair, full 135-window DEV GPU numeric qualification."
    result["full_three_scale_stage_complete"] = False
    result["selected64_parent_numeric_net_changes"] = parent_count(delivery, "0.5B", result["plan"], digest(folder / "plan.json"))
    for arm in ("all", "initial_body"):
        verify_index(folder, arm, result["plan"])
    return result


def partial_all(delivery, helper, provenance):
    folder = delivery / PREFIX / "stage_1b_all_v1"
    plan = read(folder / "plan.json")
    selection = read(folder / "selection_all.json")
    report = read(folder / "report_all.json")
    material = read(folder / "materialization_all_stdout.json")
    reference = read(folder / "initial_body.manifest.json")
    raw_selection = read(folder / "raw_selection.json")
    raw_report = read(folder / "raw_report.json")
    index = verify_index(folder, "all", plan)
    assert not plan["external_test_included"] and plan["retrospective_only"]
    assert selection["plan_sha256"] == digest(folder / "plan.json")
    assert selection["feature_index_sha256"] == digest(folder / "features_all.json")
    assert selection["base_checkpoint"] == report["base_checkpoint"] == plan["bases"]["all"]
    assert report["selection_sha256"] == digest(folder / "selection_all.json")
    assert raw_report["selection_sha256"] == digest(folder / "raw_selection.json")
    assert reference["artifact"] == plan["bases"]["initial_body"] and reference["reference_training_steps"] == 0
    assert selection["selected"] == report["selected"] == material["selected"] == "ridge:1"
    assert material["verification_windows"] == 8 and material["verify_device"] == "cuda"
    assert material["reloaded_runtime_hidden_max_abs_difference"] == 0
    assert material["non_prediction_tensors_bitwise_unchanged"] == 310
    assert material["zero_decoder_exact_raw_persistence"] and not material["external_test_used"]
    assert sum(item["changed_numeric_elements"] for item in material["changes"].values()) == 10244
    assert not report["external_development_used_for_selection"] and not report["external_test_used"]
    metrics = dict(all_residual_cpu=report["external_development"]["metrics"]["selected_fp32_readout"],
                   all_old_level_head_cpu=report["external_development"]["metrics"]["parent_level_head"],
                   persistence=report["external_development"]["metrics"]["zero_residual_persistence"],
                   training_mean=report["external_development"]["metrics"]["training_mean_residual"],
                   raw_input8=raw_report["metrics"]["development"])
    width, layers = plan["config"]["width"], plan["config"]["layers"]
    params = (plan["config"]["input_dim"] + 1) * width + 4 * layers * width * (width + 1) + sum(x["dim"] for x in plan["config"]["heads"].values()) * (width + 1)
    assert params == reference["actual_parameters"] == 996582409
    return dict(schema="hepta.hcsn.prediction-residual.partial-scale-delivery.v1", scale="1B", actual_parameters=params,
                width=width, layers=layers, plan=plan, reference=reference,
                complete_scope="1B all arm complete fit/materialization with 8-window GPU reload qualification only.",
                paired_initial_arm_complete=False, full_135_dev_gpu_profile_complete=False,
                full_three_scale_stage_complete=False, selections={"all": selection["selected"], "raw_input8": raw_selection["selected"]},
                selected_cv_mse={"all": selection["candidate_scores"][selection["selected"]]["mse"],
                                 "raw_input8": raw_selection["candidate_scores"][raw_selection["selected"]]["mse"]},
                development_metrics=metrics, materializations={"all": material},
                materialization_receipt_origin="Exact durable process stdout; remote materialization.json bytes were not retrieved.",
                candidate_rankings=rankings("1B", "all", selection) + rankings("1B", "raw_input8", raw_selection),
                costs={"all": dict(feature_seconds=index["feature_seconds"], fit_seconds=report["elapsed_fit_and_evaluate_seconds"],
                                    feature_chunks=len(index["chunks"]), feature_cache_bytes=sum(x["bytes"] for x in index["chunks"]),
                                    collected_windows=5404, full_dev_gpu_seconds=None)},
                source_bindings=flat_binding_map(provenance, "stage_1b_all_v1"),
                head_patch=dict(path="/home/alex/hcsn_stem49878/prediction_residual_results/paired_1b_selected64_v1/fit/all/head_patch.npz",
                                sha256=report["patch_sha256"], included_in_local_packet=False),
                comparisons={"all_cpu_vs_" + name: helper["compare"](metrics["all_residual_cpu"], metrics[name])
                             for name in ("persistence", "raw_input8")},
                selected64_parent_numeric_net_changes=parent_count(delivery, "1B", plan, digest(folder / "plan.json")),
                operational_status=provenance["operational_status"])


def table(metrics):
    lines = ["| 方法 | 标准化 MSE | 原始 MSE（bp²） | 标准化 MAE |",
             "|---|---:|---:|---:|"]
    for name, value in metrics.items():
        lines.append(f"| {name} | {value['mse']:.12f} | {value['raw_mse']:.12f} | {value['mae']:.12f} |")
    return "\n".join(lines)


def readme(result):
    paired = result["scale"] == "0.5B"
    intro = ("两组完整 5404 窗口、TRAIN 时间折选参、真实模型和全部 135 个 DEV 窗口 GPU 数值核验均已完成。"
             if paired else "已编辑主体的完整 5404 窗口、TRAIN 时间折选参和真实模型已完成，8 窗口 GPU 重载通过；匹配初始化主体与完整 135 窗口 GPU 数值核验尚未完成。")
    conclusion = ("两组均选择 ridge:1。已编辑主体的标准化 MSE 比初始化主体高约 0.00858%，原始 MSE 低约 0.00051%；这一混合微小差异不支持稳定的主体学习收益。"
                  if paired else "TRAIN 时间折选择 ridge:1。这里的离线 DEV 结果来自 CPU 读出，不能替代尚未完成的完整 GPU 数值核验；匹配初始化主体未完成，不能从此单臂结果宣称主体增益或尺度规律。")
    caveat = """本阶段选择只使用三个 TRAIN 内部时间块：拟合窗口 1317/2634/3951，每折验证 1317 个窗口，并清除交界重叠与父模型已消费的验证转移。候选为 zero、mean 以及六个固定 ridge 强度，按总标准化平方误差选择。所有候选在 candidate_rankings.csv 与 selection 原件中公开。

完整训练为 5269 个窗口、121187 次转移呈现、56417 个唯一时间对；外部 DEV 为 135 个窗口、3105 次呈现、1629 个唯一时间对。重复呈现不算独立事件。父模型此前用 DEV 选择 selected64，归一化和主体跨 TRAIN 折共享，所以此处是有条件的回顾性实验，不是全链路未见验证。未读取 test 或未来 worker 评分。

预测目标是 t=0..22 的真实下一条观测增量，除以前一阶段 TRAIN 标准差；解码为未裁剪的已知当前观测加该增量。零头严格等于 persistence。最后一个事件之后的外推、连续跨窗口状态和通用文本能力未在这里验证。

新阶段只替换 Prediction 头，Body/Input 的已有编辑来自父 selected64；两者计数分列于 STAGE_REPORT.json。完整权重、原始逐行数据和隐藏特征仍在 Pocket4；交付只包含代码、已校验的收据、聚合指标和小型头补丁（若已取回）。

计时是实际 feature/保存、拟合和资格阶段的计时，不含所有解释器、权重加载及设备初始化成本，不构成受控速度基准。三个尺度复用同一数据、fold、alpha 和表示解码，但宽度/深度、历史计算量与主体净修改比例不同；不能据此声称稳健缩放规律或通用 foundation model 已成立。
"""
    number = "8196" if paired else "10244"
    unchanged = "246" if paired else "310"
    origin = ("本目录收据为恢复后逐 SHA256 核对的原始远端文件。" if paired else
              "materialization_all_stdout.json 是 durable job 原始 stdout 的精确字节；并未冒称远端 materialization.json 的原字节。1B head_patch.npz 尚未拉回，仅保留报告中的 SHA 与远端路径。")
    blocks = [f"# {result['scale']} Prediction residual 阶段快照", intro, conclusion,
              table(result["development_metrics"]),
              f"每组实际 Prediction 头净改变 {number} 个数值元素，另有 {unchanged} 个张量逐位及 dtype 保持。头从 BF16 改为 FP32，解码语义是增量，旧绝对头 runtime 不可直接加载本阶段制品。",
              caveat, "## 原件与恢复状态", origin,
              "STAGE_REPORT.json 是仅从已验证收据生成的新汇总；SOURCE_MANIFEST.json 列出本快照文件，根 RECOVERY_PROVENANCE.json 记录原件来源与连接故障时的未知作业状态。两者不能作为全部三尺度实验已完成的声明。"]
    return "\n\n".join(blocks) + "\n"


def main(delivery):
    base = delivery / PREFIX
    provenance = read(base / "RECOVERY_PROVENANCE.json")
    for binding in provenance["records"]:
        path = delivery / binding["local_path"]
        assert path.stat().st_size == binding["bytes"] and digest(path) == binding["sha256"], path
    stdout = provenance["stdout_origin"]
    assert (delivery / stdout["local_path"]).stat().st_size == stdout["remote_stdout_range"]["bytes"]
    assert stdout["terminal_receipt"]["state"] == "succeeded" and stdout["terminal_receipt"]["exit_code"] == 0
    helper_path = delivery / SOURCE / "aggregate_scale_v2.py"
    assert digest(helper_path) == "3a56ad7e5e647b6af7da1838054d5e7a7ad0d8f0e07388d27d5e1ae1e22a162a"
    helper = runpy.run_path(str(helper_path))
    reports = [completed_pair(delivery, helper, provenance), partial_all(delivery, helper, provenance)]
    reference_path = delivery / "research/hcsn_rsi_stem_20261227/prediction_residual_phase/plan.json"
    reference = read(reference_path)
    frozen_sources = delivery / "tools/hcsn/rsi_stem_20261227/prediction_residual_phase"
    for name, sha256 in reference["phase_sources"].items():
        assert digest(frozen_sources / name) == sha256
    for report, stage in zip(reports, ("stage_500m_v1", "stage_1b_all_v1")):
        plan = report["plan"]
        for key in ("dataset_sha256", "normalization_digest", "phase_sources", "folds", "parent_exposed_windows", "parent_exposed_unique_pairs", "target", "decoder"):
            assert plan[key] == reference[key], key
        for partition in ("train", "development"):
            for key in ("sha256", "windows", "transition_presentations", "unique_timestamp_pairs"):
                assert plan["partitions"][partition][key] == reference["partitions"][partition][key]
        raw_selection = read(base / stage / "raw_selection.json")
        assert raw_selection["parent_plan_sha256"] == digest(base / stage / "plan.json")
        assert report["reference"]["comparison_parent"]["sha256"] == reference["bases"]["all"]["sha256"]
        report["frozen_100m_protocol_match"] = dict(plan_sha256=digest(reference_path),
                                                    numerical_sources_verified=True,
                                                    folds_targets_units_and_exposure_match=True)
    artifacts = []
    for name, report in zip(("stage_500m_v1", "stage_1b_all_v1"), reports):
        report["claims"] = dict(robust_learned_body_advantage_established=False, robust_scale_law_established=False,
                                general_foundation_capability_established=False)
        report["reporting_source_sha256"] = digest(__file__)
        report["recovery_provenance_sha256"] = digest(base / "RECOVERY_PROVENANCE.json")
        folder = base / name
        write(folder / "STAGE_REPORT.json", report)
        (folder / "README_ZH.md").write_text(readme(report))
        with (folder / "candidate_rankings.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(report["candidate_rankings"][0]))
            writer.writeheader()
            writer.writerows(report["candidate_rankings"])
        files = [dict(path=p.name, sha256=digest(p), bytes=p.stat().st_size)
                 for p in sorted(folder.iterdir()) if p.is_file() and p.name != "SOURCE_MANIFEST.json"]
        write(folder / "SOURCE_MANIFEST.json", dict(schema="hepta.hcsn.partial-scale-manifest.v1",
                                                     complete_scope=report["complete_scope"],
                                                     source=str(Path(SOURCE) / Path(__file__).name),
                                                     source_sha256=digest(__file__), files=files))
        for arm, material in report["materializations"].items():
            artifacts.append(dict(scale=report["scale"], arm=arm, **material["artifact"],
                                  selected=material["selected"],
                                  full_135_dev_gpu_profile_complete=report["scale"] == "0.5B",
                                  qualification_receipt=name + "/" + ("runtime_verification.json" if report["scale"] == "0.5B" else "materialization_all_stdout.json")))
    write(base / "ARTIFACT_INDEX.json", dict(schema="hepta.hcsn.residual-partial-artifacts.v1",
                                              full_three_scale_stage_complete=False, artifacts=artifacts))
    files = []
    for tree in (base, delivery / SOURCE):
        for path in sorted(tree.rglob("*")):
            if path.is_file() and path.suffix != ".pyc" and path != base / "DELIVERY_MANIFEST.json":
                files.append(dict(path=str(path.relative_to(delivery)), sha256=digest(path), bytes=path.stat().st_size))
    write(base / "DELIVERY_MANIFEST.json", dict(schema="hepta.hcsn.residual-partial-delivery.v1",
                                                raw_records_or_hidden_feature_arrays_included=False,
                                                full_three_scale_stage_complete=False, files=files))
    print(json.dumps(dict(files=len(files), manifest_sha256=digest(base / "DELIVERY_MANIFEST.json"),
                          stage_counts={name: len(report["candidate_rankings"])
                                        for name, report in zip(("0.5B", "1B_all"), reports)})))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--delivery", required=True)
    main(Path(parser.parse_args().delivery).resolve())
