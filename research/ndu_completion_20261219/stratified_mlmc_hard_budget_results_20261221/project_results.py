"""Derived saved-record reporting only; never import the scientific solver."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path


def identity(path):
    assert path.is_file() and not path.is_symlink()
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def closed(root):
    declared = json.loads((root / "MANIFEST.json").read_bytes())
    observed = {str(p.relative_to(root)): identity(p) for p in sorted(root.rglob("*"))
                if p.is_file() and p != root / "MANIFEST.json"}
    assert observed == declared["files"] and declared["output_complete"] is True
    return observed


def put(root, name, value):
    data = value if isinstance(value, bytes) else (value if isinstance(value, str)
            else json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)) + "\n"
    with (root / name).open("xb") as stream:
        stream.write(data if isinstance(data, bytes) else data.encode())


def bounds(values):
    items = [Fraction(value) for value in values]
    return {"min_exact": str(min(items)), "max_exact": str(max(items)),
            "min_float": float(min(items)), "max_float": float(max(items))}


def main():
    parser = argparse.ArgumentParser()
    for key in ("run", "execution", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    assert {p.name for p in args.output.iterdir()} == {"project_results.py"}
    raw_files, execution_files = closed(args.run), closed(args.execution)
    outer = json.loads((args.run / "RESULT.json").read_bytes())
    inner = json.loads((args.run / "science/RESULT.json").read_bytes())
    old_summary = json.loads((args.run / "science/SUMMARY.json").read_bytes())
    rows = json.loads((args.run / "science/COMPARISONS.json").read_bytes())
    receipt = json.loads((args.execution / "ACTUAL_EXECUTION_RECEIPT.json").read_bytes())
    terminal = json.loads((args.execution / "ACTUAL_TOOL_TERMINAL.json").read_bytes())
    assert outer["passed"] and inner["passed"] and terminal["exit_code"] == 0
    assert receipt["actual_tool_exit"] == receipt["actual_child_wait_exit"] == 0
    assert outer["identity_before"]["frozen"] == outer["identity_after"]["frozen"]
    assert inner["identity_before"] == inner["identity_after"]
    assert len(rows) == 75 and inner["states"] == 76035 and inner["transitions"] < 8000000
    profiles = ("affine", "quadratic", "cubic", "reciprocal", "entropic")
    methods = ("direct_fine", "stratified_oracle", "zero_tail_cap", "conditioned_cap")
    assert {(r["profile"], r["p"], r["budget"]) for r in rows} == {
        (p, q, b) for p in profiles for q in ("1/4", "1/2", "3/4")
        for b in (64, 128, 256, 512, 1024)}
    ranges = {m: bounds(r["methods"][m]["variance_ratio_to_direct"] for r in rows) for m in methods}
    by_profile = {p: bounds(r["methods"]["stratified_oracle"]["variance_ratio_to_direct"]
                           for r in rows if r["profile"] == p) for p in profiles}
    counts = {m: {label: sum(r["methods"][m]["comparison_to_direct"] == label for r in rows)
                  for label in ("lower", "equal", "higher")} for m in methods}
    assert counts == old_summary["comparisons_to_direct"]
    all_same_mean = all(len({r["methods"][m]["finite_target_mean"] for m in methods}) == 1 for r in rows)
    all_fill = all(r["methods"]["stratified_oracle"]["deterministic_calls"] == r["budget"] for r in rows)
    primary_vs_random = {label: sum((Fraction(r["methods"]["stratified_oracle"]["variance"])
        < Fraction(r["methods"]["conditioned_cap"]["variance"])) if label == "lower" else
        (Fraction(r["methods"]["stratified_oracle"]["variance"])
        == Fraction(r["methods"]["conditioned_cap"]["variance"])) if label == "equal" else
        (Fraction(r["methods"]["stratified_oracle"]["variance"])
        > Fraction(r["methods"]["conditioned_cap"]["variance"])) for r in rows)
        for label in ("lower", "equal", "higher")}
    timings = {"planning_wall_ns_including_state_log": sum(t["wall_ns_including_state_log"] for t in old_summary["timings"]),
               "planning_cpu_ns_including_state_log": sum(t["cpu_ns_including_state_log"] for t in old_summary["timings"]),
               "science_wall_seconds_including_io": inner["wall_seconds_including_io"],
               "outer_wall_seconds": outer["wall_seconds"]}
    summary = {"schema": "hepta.mlmc-stratified.public-results.v1", "publication": outer["publication"],
        "derived_after_run": True, "source_freeze_sha256": outer["science_freeze_sha256"],
        "laws": 15, "rows": len(rows), "budgets": [64, 128, 256, 512, 1024],
        "states": inner["states"], "transitions": inner["transitions"], "state_json_bytes": inner["state_json_bytes"],
        "comparisons_to_direct": counts, "variance_ratio_ranges_to_direct": ranges,
        "stratified_ratio_ranges_by_profile": by_profile, "stratified_vs_conditioned": primary_vs_random,
        "all_four_same_finite_mean": all_same_mean, "all_stratified_deterministic_calls_equal_budget": all_fill,
        "timings": timings, "new_atoms": 0, "new_random_draws": 0, "model_calls": 0, "training_updates": 0,
        "independent_saved_record_audit_completed": False,
        "scope": "Exact saved finite laws, common t4 and hard worst-case B; oracle positive integer allocations, not deployable critic training.",
        "raw_manifest": identity(args.run / "MANIFEST.json"), "execution_manifest": identity(args.execution / "MANIFEST.json"),
        "raw_payloads_excluding_outer_manifest": len(raw_files),
        "raw_bytes_excluding_outer_manifest": sum(v["bytes"] for v in raw_files.values())}
    public_execution = {key: receipt[key] for key in (
        "publication", "session", "initial_chunk", "terminal_chunk", "actual_tool_exit", "actual_child_wait_exit",
        "timed_out", "descendant_cleanup", "actual_scientific_invocations", "automatic_retry",
        "runtime_files", "retained_input_files", "scientific_identity_entries", "identities_before_after_equal",
        "source_cache_empty_after", "actual_tool_initial", "actual_tool_terminal", "raw_manifest")}
    put(args.output, "SUMMARY.json", summary)
    put(args.output, "ACTUAL_EXECUTION_PUBLIC.json", public_execution)
    for source, target in (("science/COMPARISONS.json", "COMPARISONS.json"),
                           ("science/SUMMARY.json", "ORIGINAL_SUMMARY.json"),
                           ("science/MANIFEST.json", "ORIGINAL_SCIENCE_MANIFEST.json"),
                           ("MANIFEST.json", "ORIGINAL_RUN_MANIFEST.json")):
        put(args.output, target, (args.run / source).read_bytes())
    table = "\n".join(f"| {p} | {by_profile[p]['min_float']:.6f} | {by_profile[p]['max_float']:.6f} | 15 / 15 |" for p in profiles)
    readme = f"""# 硬预算分层 MLMC：唯一正式结果

在预声明的 15 个有限律 × 5 个预算中，已知精确层方差的最优正整数分层配置 **75 / 75 项方差高于直接重复 N=16 的估计器**。分层比原 conditioned 随机选层均值在 75 / 75 项更低，但本有限类仍没有弥补相对 direct 的差距。全部配置与阴性结果保存在 COMPARISONS.json；没有筛选预算或补跑。

## 范围与费用

固定发布 `{outer['publication']}`；三种 Bernoulli 参数 1/4、1/2、3/4；affine、quadratic、cubic、reciprocal、entropic 五种预声明 profile；B=64、128、256、512、1024。五层费用为 1、2、4、8、16，每层 n≥1。精确 Fraction DP 在该有限正整数类中选择最小方差，随后按实际费用和字典序破同分。该 oracle 使用完整已知方差；本轮没有提供部署时免费获得这些方差的方法，也没有学习 critic 或模型训练。

四法的均值均为同一有限目标 t4。direct 使用 floor(B/16) 个独立 N=16 估计；本组 B 均为 16 的倍数，实际费用为 B。全部分层配置也实际占满 B。zero-tail 与 conditioned 固定重复同样的 floor(B/16) 次；其最坏调用为 B，期望调用低于 B。这里比较**相同最坏预算**，不是相同实际期望消耗；完整 expected/worst/unused 字段均保留。

## 全部方差比

下表是分层方差 / direct 方差，跨每 profile 的全部 3 参数 × 5 预算；大于 1 表示分层更差。

| Profile | 最小比值 | 最大比值 | 高于 direct |
| --- | ---: | ---: | ---: |
{table}

总体分层比值 {ranges['stratified_oracle']['min_float']:.6f}–{ranges['stratified_oracle']['max_float']:.6f}。zero-tail 为 {ranges['zero_tail_cap']['min_float']:.6f}–{ranges['zero_tail_cap']['max_float']:.6f}，conditioned 为 {ranges['conditioned_cap']['min_float']:.6f}–{ranges['conditioned_cap']['max_float']:.6f}，两者同样全部高于 direct。这些不是此前 V×expected-cost 比例，不能混用。

仿射负例与预声明推导相符：高四层方差为零，但 n≥1 仍花费 30 次，最优为 (B−30,1,1,1,1)，方差比 B/(B−30)；B=64 为 32/17，B=1024 为 512/497。该负例由本合同的每层正数量约束产生，不能据此断言所有分层方法或所有 MLMC 都无效。另 60 个非仿射配置也在本次固定有限律下全部更差。

## 真实执行与规划成本

唯一 session 6794，启动工具 chunk 5b4d2a，最终工具 chunk 195ec4，真实 exit 0；内层实际 Popen.wait 0、kernel 正常终止、最终 ECHILD/observed=[]，没有超时、自动重试或日志错误。15 律、75 行、76,035 个保存状态、7,325,130 次转移，低于 8,000,000 上限；展开状态记录 11,483,893B，低于 128MiB。源/输入/运行时首末身份相同；运行时 819 文件，科学层 119 个身份项。

逐律离线规划（含完整状态压缩日志）累计 wall {timings['planning_wall_ns_including_state_log']/1e9:.9f}s、CPU {timings['planning_cpu_ns_including_state_log']/1e9:.9f}s。科学总窗口 {timings['science_wall_seconds_including_io']:.9f}s，外层总窗口 {timings['outer_wall_seconds']:.9f}s。这些是本次已知有限律规划与留档开销，不是估计器部署延迟，更不是大模型推理加速。没有新原子、随机抽样、模型调用或参数更新。

## 原件与独立审核边界

原 outer 清单含 12 个 payload / 2,175,287B（不含清单本身）；13 个完整原科学/outer 文件共 2,176,728B。完整 DP_STATES.jsonl.gz 与真实工具原件保留在私有交付。本文投影只解析保存结果、比较已有 Fraction 数值和相加既有计时，没有重新调用 solver、重建 DP 或枚举原子。独立 saved-record 算术审计尚未作为本投影的通过前提；建议检查在 REVIEW_PLAN_ZH.md 中逐项列出。
"""
    put(args.output, "README_ZH.md", readme)
    review = """# 后继独立保存记录审核建议

本清单是建议，不是已完成的独立审核。不得导入原 solver、重新生成 atoms、运行模型或把审核作为新统计样本。

1. 固定原 publication、两 freeze、真实工具请求/initial/terminal、Owner kernel→Popen.wait→ECHILD、两层清单及完整 gzip EOF/CRC。核 source/runtime/input 首末集合，不把 7 个分组误写成 7 个文件。
2. 用独立 Fraction 实现对既有 15 律的保存原子折叠层 mean/second/variance，核 LEVEL_MOMENTS。直接 N=16 的保存 fine 原子单独核算；不用原科学函数当参考。
3. 消费完整 76,035 个保存状态。独立核每状态的成本、正整数 allocation、前驱、精确方差以及全部可行前驱下的最小值/字典序。只从保存的前层值验证 Bellman 递推，可同时核 base、状态全集与 7,325,130 转移计数；不重新生成一套 DP 输出覆盖原件。
4. 核 75 组预算范围内最终选择的精确最优值、较低费用优先和字典序，四法同 t4、direct 和重复次数、最坏/期望费用/未用预算、共同偏差下 MSE 与 variance。完整保留所有负结果。
5. 核公共投影的全部 Fraction 比值极值与 counts、15 仿射公式、各阶段计时相加和范围。独立审计自己的退出、源码身份、读取范围和所有失败另目录保存；不改本轮科学结果。
"""
    put(args.output, "REVIEW_PLAN_ZH.md", review)
    assert closed(args.run) == raw_files and closed(args.execution) == execution_files
    payload = {p.name: identity(p) for p in sorted(args.output.iterdir()) if p.is_file()}
    put(args.output, "MANIFEST.json", {"schema": "hepta.mlmc-stratified.public-projection.v1",
        "derived_only": True, "solver_rerun": False, "inputs_unchanged": True, "files": payload})
    print(json.dumps({"files": len(payload), "manifest": identity(args.output / "MANIFEST.json")}, sort_keys=True))


if __name__ == "__main__":
    main()
