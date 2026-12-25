"""Project one closed failed audit; no scientific recomputation or retry."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT_MANIFEST = "097d6e1539d7f0e5afb1abeba339e1228957478845087f9b6d06c956646bca4b"


def identity(p):
    if not p.is_file() or p.is_symlink():
        raise ValueError("Regular input/output required")
    b = p.read_bytes()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def read(p):
    return json.loads(p.read_bytes())


def write(p, value):
    with p.open("x", encoding="utf-8") as f:
        f.write(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    root, public = args.bundle.resolve(), Path(__file__).resolve().parent
    if {p.name for p in public.iterdir()} != {"project_results.py"}:
        raise ValueError("Fresh public projection only")
    before = {p.relative_to(root).as_posix(): identity(p) for p in root.rglob("*") if p.is_file()}
    if before["MANIFEST.json"]["sha256"] != ROOT_MANIFEST:
        raise ValueError("Fixed failure bundle")
    if read(root / "MANIFEST.json")["files"] != {k: v for k, v in before.items() if k != "MANIFEST.json"}:
        raise ValueError("All retained evidence members")
    o, a = read(root / "run/RESULT.json"), read(root / "run/audit/AUDIT.json")
    r, d = read(root / "execution/ACTUAL_EXECUTION_RECEIPT.json"), read(root / "execution/FAILURE_DIAGNOSIS.json")
    terminal = read(root / "execution/ACTUAL_TOOL_TERMINAL.json")
    if not (terminal["exit_code"] == r["actual_tool_exit"] == o["actual_child_exit"] == a["exit_code"] == 1
            and a["passed"] is False and o["passed"] is False and not o["timed_out"]
            and a["stage"] == "input_identity_and_actual_exit" and all(k not in a for k in ("moments", "states", "comparisons"))
            and d["old_frozen_identity_equal"] is True and d["old_whole_identity_equal"] is False):
        raise ValueError("Actual failed invocation and exact scope")
    summary = {"schema": "hepta.stratified-saved-audit.public-failure.v1", "passed": False,
        "actual_invocations": 1, "automatic_retry": False, "actual_tool_exit": 1, "actual_child_popen_wait_exit": 1,
        "timeout": False, "final_echild": o["descendant_cleanup"], "audit_stage": a["stage"],
        "science_publication": r["source_publication"], "execution_publication": r["execution_publication"],
        "science_freeze_sha256": a["source_freeze_sha256"], "execution_freeze_sha256": o["execution_freeze_sha256"],
        "requested_saved_states": 76035, "verified_states_this_run": 0, "requested_comparisons": 75, "verified_comparisons_this_run": 0,
        "failure": "Auditor compared frozen identities together with dynamic loaded-runtime observations",
        "fixed_source_and_input_bytes_unchanged": True, "old_frozen_identities_equal": True,
        "old_whole_observations_equal": False, "added_module_names": d["added_module_names"],
        "added_mapped_file_basenames": [Path(p).name for p in d["added_mapped_files"]],
        "old_common_module_paths_unchanged": d["all_common_module_paths_unchanged"],
        "original_solver_result_recomputed": False, "original_success_retracted": False,
        "science_source_modified_or_threshold_relaxed": False,
        "timing": {"tool_call_wall_seconds": terminal["wall_time_seconds"], "outer_main_seconds": o["main_elapsed_seconds"],
                   "child_main_ns": a["main_elapsed_ns"], "scope": "Audit orchestration only, not estimator or model performance"},
        "artifact_sha256": {k: before[k]["sha256"] for k in ("MANIFEST.json", "run/MANIFEST.json", "run/audit/MANIFEST.json",
            "execution/MANIFEST.json", "execution/ACTUAL_EXECUTION_RECEIPT.json", "execution/ACTUAL_TOOL_TERMINAL.json")},
        "scope": "Failure before numerical review; no new DP/model/native/atoms or sampling; no numeric pass claim"}
    write(public / "SUMMARY.json", summary)
    write(public / "RAW_RUN_MANIFEST.json", read(root / "run/MANIFEST.json"))
    write(public / "RAW_EXECUTION_MANIFEST.json", read(root / "execution/MANIFEST.json"))
    report = """# 保存状态独立审计：首次实际来源门失败

本次唯一执行的外工具真实退出为 **1**，审计子进程实际 `Popen.wait` 同为 **1**；非超时，最终 ECHILD、无遗留 adopted child。科学阶段停在 `input_identity_and_actual_exit`，没有进入 moments、76,035 个保存状态或 75 行四方法比较的数值复核。此次不能记作这些数值已通过独立审计。

确定原因在本次审计器 `provenance.py`：它将原 outer 的整个 `identity_before` 与 `identity_after` 比较。原执行合同则比较其中的 `frozen` 固定身份；`loaded_runtime` 是运行前后的观测。原保存 `frozen`（包含 819 个运行时文件身份）相同，共有模块路径没有变化；导入 Owner 后观测新增 12 个模块和 4 个已记录的映射扩展，因此整个观测对象不相等。这个误拒是审计器的来源合同错误，不是已发现的 Bellman 或成本计算错误。

原分层执行的真实成功记录与全部结果保持原样。本次失败也保持原样，没有改源、放宽门槛、自动重试或把内部 passed 当作 OS 退出。后继修正需要独立版本审阅和执行授权；当前不把尚未执行的修正当成闭合。

科学源固定 [ceccf3ef](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ceccf3ef5158a19b1f812ae49171f4d4308fd007/research/ndu_completion_20261219/stratified_mlmc_saved_audit_20261221)，执行外层固定 [87546bde](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/87546bde92435b1ba07388b946d8af345a50d074/research/ndu_completion_20261219/stratified_mlmc_saved_audit_execution_20261221)。原固定研究结果见 [c051d6ee](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c051d6ee2ef715b163343b3dc00988341c903c8f/research/ndu_completion_20261219/stratified_mlmc_hard_budget_20261221)。

SUMMARY 保留真实退出、来源差异、完整负向结论与原件 SHA；两份 RAW_MANIFEST 为完整原清单的等值紧凑 JSON。原工具回包、请求、详细 traceback、完整双层 streams、源与输入身份均进入私有证据归档。投影仅读取既有 JSON 和字节，不执行原 solver、审计器、模型或新样本。审计作者参与过上游 saved-cost 工作，不称整条研究作者独立复现。
"""
    with (public / "RESULTS_ZH.md").open("x", encoding="utf-8") as f:
        f.write(report)
    after = {p.relative_to(root).as_posix(): identity(p) for p in root.rglob("*") if p.is_file()}
    if before != after:
        raise ValueError("Original evidence changed during projection")
    payloads = {p.name: identity(p) for p in public.iterdir() if p.is_file()}
    write(public / "PUBLIC_MANIFEST.json", {"schema": "hepta.stratified-saved-audit.public-projection.v1",
        "projection_complete": True, "scientific_passed": False, "source_bundle_sha256": ROOT_MANIFEST,
        "original_evidence_unchanged": True, "private_paths_or_credentials_projected": False, "excludes_self": True, "files": payloads})
    print(json.dumps({"projection_complete": True, "scientific_passed": False, "payload_files": len(payloads)}))


if __name__ == "__main__":
    main()
