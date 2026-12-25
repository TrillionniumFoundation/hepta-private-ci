"""Project closed saved-margin records, without importing the science or actor code."""
import csv
from fractions import Fraction
import gzip
import hashlib
import json
import os
from pathlib import Path

WORK = Path("/workspace/scratch/282018167c22")
RAW = WORK / "ordered_f64_margin_actual_20261221/run_v1"
EXEC = WORK / "ordered_f64_margin_actual_20261221_execution"
HERE = Path(__file__).resolve().parent
PINS = {RAW / "MANIFEST.json": "056844b73646bcca7490a1c790e1184e552121ab03c14ce583d8f851058c2411",
        EXEC / "MANIFEST.json": "25d4719885eb5ad8f43b0c7571bdf1472709a54bee8d80a58d669f57f44afcf2"}


def identity(path):
    assert path.is_file() and not path.is_symlink(), str(path)
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def put(path, data):
    with path.open("xb") as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())


def save(name, value):
    put(HERE / name, (json.dumps(value, ensure_ascii=False, sort_keys=True,
                               separators=(",", ":"), allow_nan=False) + "\n").encode())


def verify(root):
    declaration = json.loads((root / "MANIFEST.json").read_bytes())
    actual = {p.relative_to(root).as_posix(): identity(p) for p in root.rglob("*")
              if p.is_file() and p != root / "MANIFEST.json"}
    assert declaration["output_complete"] is True and actual == declaration["files"]
    return dict(manifest=identity(root / "MANIFEST.json"), files=actual)


def count(rows):
    return {
        "cases": len(rows), "strict_margin_holds": sum(r["strict_margin_holds"] for r in rows),
        "nontrivial_strict_margins": sum(r["strict_margin_holds"] and not r["singleton_menu"] for r in rows),
        "exact_ties": sum(r["exact_tie"] for r in rows), "inconclusive": sum(not r["strict_margin_holds"] for r in rows),
        "native_logit_bits_different": sum(not r["native_logits_bitwise_equal_legacy"] for r in rows),
        "native_matches_exact_unique": sum(r["native_matches_exact_unique"] for r in rows),
        "mathematical_failures": sum(not r["mathematical_checks_passed"] for r in rows),
        **{k: sum(r["action_differences"][k] for r in rows) for k in
           ("native_vs_saved_logit", "native_vs_saved_softmax", "saved_softmax_vs_saved_logit")},
    }


def displayed(value, source):
    return {"exact_fraction": str(value), "display_approximate": format(float(value), ".12e"), "source": source}


def main():
    assert {p.name for p in HERE.iterdir()} == {"project_results.py"}
    for path, expected in PINS.items(): assert identity(path)["sha256"] == expected
    before = {"raw": verify(RAW), "execution": verify(EXEC)}
    inner = json.loads((RAW / "analysis/RESULT.json").read_bytes())
    outer = json.loads((RAW / "RESULT.json").read_bytes())
    old_summary = json.loads((RAW / "analysis/SUMMARY.json").read_bytes())
    terminal = json.loads((EXEC / "EXEC_TERMINAL.json").read_bytes())
    wait = json.loads((RAW / "CHILD_WAIT.json").read_bytes())
    assert inner["passed"] and outer["passed"] and terminal["exit_code"] == 0
    assert wait["actual_popen_wait_exit"] == 0 and wait["descendant_cleanup"]["final_waitid"] == "ECHILD"
    data = (RAW / "analysis/CASES.jsonl").read_bytes()
    rows = [json.loads(line) for line in data.splitlines()]
    assert len(rows) == len({r["name"] for r in rows}) == 60
    with (RAW / "analysis/CASES.csv").open(newline="") as stream: assert len(list(csv.DictReader(stream))) == 60
    columns, pairs = [], []
    for row in rows:
        by_action = {c["action"]: c for c in row["columns"]}
        assert set(by_action) == set(row["legal"]) and len(by_action) == len(row["columns"])
        for c in row["columns"]:
            error = Fraction(c["native_logit"]) - Fraction(c["exact_logit"])
            assert error == Fraction(c["error"]) and abs(error) == Fraction(c["absolute_error"])
            assert (abs(error) <= Fraction(c["bound"])) is c["error_within_bound"]
            columns.append((row["name"], c["action"], Fraction(c["bound"]), abs(error)))
        for item in row["margin_checks"]:
            a, b = by_action[row["native_action"]], by_action[item["other"]]
            gap = Fraction(a["native_logit"]) - Fraction(b["native_logit"])
            required = Fraction(a["bound"]) + Fraction(b["bound"])
            assert gap == Fraction(item["native_gap"]) and required == Fraction(item["required_gap"])
            assert (gap > required) is item["strict"] and (gap == required) is item["equality"]
            pairs.append((row["name"], row["native_action"], item["other"], gap, required, gap-required))
    groups = {"all": rows, **{f"seed/{s}": [r for r in rows if r["seed"] == s] for s in (1103, 2207, 3301)},
              **{f"group/{g}": [r for r in rows if r["group"] == g] for g in sorted({r["group"] for r in rows})}}
    observed = {name: count(value) for name, value in groups.items()}
    for name, result in observed.items():
        original = old_summary["all"] if name == "all" else old_summary[
            "by_seed" if name.startswith("seed/") else "by_group"][name.split("/", 1)[1]]
        assert all(original[key] == value for key, value in result.items())
    slack = min(pairs, key=lambda x: x[5]); gap = min(pairs, key=lambda x: x[3])
    required = max(pairs, key=lambda x: x[4]); bound = max(columns, key=lambda x: x[2])
    error = max(columns, key=lambda x: x[3])
    margins = {"minimum_strict_slack": displayed(slack[5], list(slack[:3])),
               "minimum_native_gap": displayed(gap[3], list(gap[:3])),
               "maximum_required_pair_bound": displayed(required[4], list(required[:3])),
               "maximum_column_bound": displayed(bound[2], list(bound[:2])),
               "maximum_actual_absolute_error": displayed(error[3], list(error[:2]))}
    assert slack[5] > 0
    bounds = {k: displayed(Fraction(old_summary["all"][k]), "ORIGINAL_SUMMARY.json.gz/all/"+k)
              for k in ("max_saved_case_ideal_softmax_tv_linear_upper", "max_saved_case_ideal_softmax_tv_envelope_upper")}
    save("SUMMARY.json", {
        "schema": "hepta.ordered-margin.public-results.v1", "passed": True,
        "scientific_publication": "e393da4598cbc1cdf13df2fd2c1e495b4fb492ab",
        "execution_publication": "fc49ccbae6e4248e4ed64751a6c7c88353d93e05",
        "scientific_source_freeze_sha256": inner["source_freeze_sha256"],
        "execution_candidate_sha256": "ede8e478941caf32779093fa1365c4c776199d7b165997ef5cab8eb4ae66607b",
        "observed": observed, "saved_ledger": inner["saved_ledger"], "ideal_softmax_bounds": bounds, "saved_margin_ranges": margins,
        "posthoc_stored_fraction_consistency": {"columns": len(columns), "margin_pairs": len(pairs), "original_dot_recomputed": False},
        "new_actor_calls": 0, "new_native_calls": 0, "new_model_calls": 0, "new_random_draws": 0, "optimizer_updates": 0,
        "all_history_equivalence": False, "rounded_softmax_global_equivalence": False,
        "natural_route_coverage_established": False, "new_latency_or_quality_measurement": False,
        "selection": old_summary["selection"], "source": identity(Path(__file__)),
        "raw_manifest": identity(RAW / "MANIFEST.json"), "execution_manifest": identity(EXEC / "MANIFEST.json")})
    containers = {}
    for origin, name in [(RAW / "analysis/CASES.jsonl", "CASES.jsonl.gz"),
                         (RAW / "analysis/SUMMARY.json", "ORIGINAL_SUMMARY.json.gz"),
                         (RAW / "analysis/MANIFEST.json", "ORIGINAL_SCIENCE_MANIFEST.json.gz"),
                         (RAW / "MANIFEST.json", "ORIGINAL_RUN_MANIFEST.json.gz")]:
        original = origin.read_bytes(); payload = gzip.compress(original, mtime=0)
        assert gzip.decompress(payload) == original
        put(HERE / name, payload); containers[name] = {"original_bytes_identity": identity(origin), "compressed_identity": identity(HERE / name)}
    put(HERE / "CASES.csv", (RAW / "analysis/CASES.csv").read_bytes())
    save("EXECUTION_PUBLIC.json", {
        "schema": "hepta.ordered-margin.public-execution.v1", "actual_session_id": 98440, "actual_initial_chunk": "91733c",
        "actual_terminal_chunk": terminal["chunk_id"], "actual_outer_tool_exit": terminal["exit_code"],
        "actual_child_popen_wait_exit": wait["actual_popen_wait_exit"], "actual_children_started": wait["actual_children_started"],
        "timed_out": wait["timed_out"], "kernel_normal_exit_status_zero": wait["kernel_terminal"]["si_code"] == 1 and wait["kernel_terminal"]["si_status"] == 0,
        "final_waitid": wait["descendant_cleanup"]["final_waitid"], "observed_adopted_children": wait["descendant_cleanup"]["observed"],
        "original_receipt_sha256": identity(EXEC / "ACTUAL_EXECUTION_RECEIPT.json")["sha256"],
        "outer_wall_seconds": outer["wall_seconds"], "inner_main_elapsed_ns": inner["main_elapsed_ns"],
        "timing_scope": "Saved analysis only; main excludes process startup/import; not inference performance"})
    document = f"""# Ordered F64 actor：保存状态的严格动作判据实际结果

## 实际结果

唯一保存分析外部工具退出 0、子进程真实 wait 0、最终 ECHILD，未超时。60 个预声明状态全部满足严格非平凡动作判据，数学检查失败、精确并列及 inconclusive 均为 0。54 个状态的 native logits 与旧 NumPy logits 位模式不同；这 60 点的 native argmax、旧 logits argmax、旧浮点 softmax 后 argmax 动作差异均为 0。

| 保存组 | 状态数 | 严格判据通过 | logits 位差异 | 动作差异 |
| --- | ---: | ---: | ---: | ---: |
| retained_route | 54 | 54 | 54 | 0 |
| retained_remaining | 6 | 6 | 0 | 0 |
| 合计 | 60 | 60 | 54 | 0 |

三个种子 1103、2207、3301 各 20 点：各 20 个严格通过、18 个 logits 位差异、0 个动作差异。完整逐点 CSV 和无损压缩 JSONL 全部保留。

## 60 个保存点内的余量

| 指标 | 可读近似值 |
| --- | ---: |
| 最小严格余量 gap−Eₐ−Eⱼ | {margins["minimum_strict_slack"]["display_approximate"]} |
| 最小 native gap | {margins["minimum_native_gap"]["display_approximate"]} |
| 最大两列误差界 Eₐ+Eⱼ | {margins["maximum_required_pair_bound"]["display_approximate"]} |
| 最大单列误差界 | {margins["maximum_column_bound"]["display_approximate"]} |
| 最大实际单列绝对误差 | {margins["maximum_actual_absolute_error"]["display_approximate"]} |

每个极值的 exact Fraction、状态名称和动作列索引都在 SUMMARY.json。小数只作显示；判定始终使用精确有理数和严格大于。上述不同极值可能来自不同保存点，不是未观察集合的统一界。

## 证明与观察的范围

科学程序校验原 532 次调用、1064 条 before/after 记录和 300 条 comparison，再按预声明 legacy_f64_logits_available is True 选 60 点，没有按 margin 大小或结果筛选。54 点来自既有强制路线资格状态，6 点来自既有 remaining 输入；不是新增自然路线覆盖或新数据。

逐列误差界覆盖声明的有序 F64 算术；严格 native gap 大于两列误差界之和，推出这些给定点与精确实数 affine 唯一最大动作相同。旧 NumPy/softmax 动作一致另外来自保存结果比对；没有把实数排序定理扩成全输入浮点 softmax 等价。

公开投影只凭保存 Fraction 字段再核 {len(columns)} 个列误差等式、{len(pairs)} 个 margin 比较和公开计数，没有重新计算原 96 维 dot，也没有调用原分析器、生成器或原生模型。

最大保存点的理想 softmax TV 线性界约 {bounds["max_saved_case_ideal_softmax_tv_linear_upper"]["display_approximate"]}，包络保守界约 {bounds["max_saved_case_ideal_softmax_tv_envelope_upper"]["display_approximate"]}；准确值保留。这不是旧 exp/除法舍入界，不证明 NDU value regret 或其他历史/权重/输入上的行为。

## 执行与费用

科学发布 e393da4598cbc1cdf13df2fd2c1e495b4fb492ab；外层发布 fc49ccbae6e4248e4ed64751a6c7c88353d93e05。固定 CPython 3.12.16、-I -S -B、新空 pycache；原输入、声明 runtime 和源首末一致。唯一 session 98440、terminal chunk 1b7694；公开退出范围见 EXECUTION_PUBLIC.json。

本次新增 actor/native/model/随机抽样/optimizer update 全为 0。外层 {outer["wall_seconds"]:.9f}s、内部主体 {inner["main_elapsed_ns"]/1e9:.9f}s 都是保存分析开销，不是推理延迟。旧 288-MAC 账本只保留为来源，不构成新部署完整费用。

没有建立全历史统一动作等价、全模型原生化、生产无记录性能、概率训练等价或模型质量改进；原 wholepath 正负耗时结果保持原样。

## 原件和投影

CASES.csv 为原字节；四份 .gz 各自无损包含原完整 JSON/JSONL，manifest 绑定压缩与解压身份。SUMMARY.json、EXECUTION_PUBLIC.json、本文为只读派生。project_results.py 保留投影过程，MANIFEST.json 排除自身。科学合同见 ../ordered_f64_margin_analysis_20261221/THEORY_ZH.md 与 PROTOCOL_ZH.md。
"""
    put(HERE / "README_ZH.md", document.encode())
    assert before == {"raw": verify(RAW), "execution": verify(EXEC)}
    save("MANIFEST.json", {"schema": "hepta.ordered-margin.public-manifest.v1",
        "files": {p.name: identity(p) for p in HERE.iterdir() if p.is_file()},
        "gzip_originals": containers, "excludes_self": True, "science_rerun": False})
    print(json.dumps({"passed": True, "cases": 60, "stored_columns": len(columns), "stored_margin_pairs": len(pairs),
                      "margin_displays": {k: v["display_approximate"] for k, v in margins.items()},
                      "manifest": identity(HERE / "MANIFEST.json")}), flush=True)


if __name__ == "__main__":
    main()

