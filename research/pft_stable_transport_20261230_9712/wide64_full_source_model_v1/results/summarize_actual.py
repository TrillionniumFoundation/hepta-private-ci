"""Read only retained exact outputs. No Z3 import, model evaluation or new query."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import shutil
import time

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "actual_v1"
OUT = ROOT / "public_actual_v1"
PINS = {"FULL_SOURCE_MODEL_RESULTS_V1.json": "c4795e8c551081970438591593cf0ac3456001fd4e71567790235f0048213595",
        "FULL_SOURCE_OPERATOR_V1.json": "af78afad2c5a00f9fff45167be2d5e864a7f59bf15740a214be95ec901c11d77"}
FREEZE_SHA = "28d61641244afe205e0058ca8138be58c5ee2d1a359b6141c784f3b838b3a2e6"

def ident(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": sha256(data).hexdigest()}

def write(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")

def tool_object(path):
    raw = json.loads(path.read_text())
    return raw.get("structuredContent") or json.loads(next(x["text"] for x in raw["content"] if x["type"] == "text"))

def main():
    wall, cpu = time.monotonic(), time.process_time()
    summary_source_before = ident(Path(__file__))
    OUT.mkdir(exist_ok=False)
    runtime_names = ["ACTUAL_ACCEPTED_V1.private.json", "ACTUAL_STATUS_V1.private.json"]
    runtime_before = {name: ident(ROOT / name) for name in runtime_names}
    accepted = tool_object(ROOT / runtime_names[0])
    terminal = tool_object(ROOT / runtime_names[1])
    assert accepted["job"]["id"] == terminal["job_id"] == "1a2caae5d54-13a23-1e06"
    assert accepted["reused"] is False and accepted["job"]["idempotency_key"] == "pft971240-hia-wide64-source-model-v1"
    assert accepted["job"]["request_digest"] == "520dcd8843d23301b2493f79d4f7114f63fecda705f75a99f9e383bce83420f3"
    assert terminal["exit_code"] == 2 and terminal["timed_out"] is False
    assert terminal["output_complete"] is terminal["output_durable"] is True
    assert terminal["automatic_retry"] is False
    before = {name: ident(RAW / name) for name in PINS}
    assert all(before[name]["sha256"] == expected for name, expected in PINS.items())
    freeze_raw = (ROOT / "FULL_SOURCE_FREEZE_V1.json").read_bytes()
    assert sha256(freeze_raw).hexdigest() == FREEZE_SHA
    freeze = json.loads(freeze_raw)
    report = json.loads((RAW / "FULL_SOURCE_MODEL_RESULTS_V1.json").read_text())
    operator = json.loads((RAW / "FULL_SOURCE_OPERATOR_V1.json").read_text())
    assert report["status"] == operator["status"] == "source_model_unknown"
    assert report["error"] == "solver unknown at query 5"
    assert operator["child_exit_code"] == 2 and operator["child_reaped"] is True
    assert operator["child_wall_timeout"] is False
    assert operator["source_before"] == operator["source_after"]
    assert operator["source_before"]["files"] == freeze["files"]
    assert operator["source_before"]["freeze"]["sha256"] == FREEZE_SHA
    assert report["source_unchanged"] is operator["source_unchanged"] is True
    inventory = operator["output_files_before_receipt"]
    assert set(p.name for p in RAW.iterdir()) == set(inventory) | {"FULL_SOURCE_OPERATOR_V1.json"}
    assert len(inventory) + 1 == 16
    assert all(ident(RAW / name) == expected for name, expected in inventory.items())
    queries = report["queries"]
    assert [q["status"] for q in queries] == ["unsat", "sat", "sat", "sat", "sat", "unknown"]
    assert [q["expected"] for q in queries] == ["unsat", "sat", "sat", "sat", "sat", "unsat"]
    assert queries[5]["reason_unknown"] == "timeout"
    assert queries[5]["timeout_ms"] == 50000
    assert queries[0]["additional_input_constraints"] == queries[5]["additional_input_constraints"] == []
    counts = report["counts"]
    assert counts["queries_prepared"] == counts["solver_checks_attempted"] == counts["solver_checks_completed"] == 6
    trace = [json.loads(line) for line in (RAW / "PROGRESS.jsonl").read_text().splitlines()]
    completed = [item["detail"] for item in trace if item["event"] == "query_completed"]
    assert completed == queries
    assert trace[-1]["event"] == "child_finished" and trace[-1]["counts"] == counts
    assert trace[-1]["detail"] == {"status": "source_model_unknown", "exit_code": 2}
    safe_names = sorted(name for name in inventory if name != "FULL_SOURCE_MODEL_RESULTS_V1.json")
    for name in safe_names:
        text = (RAW / name).read_text()
        assert all(marker not in text for marker in ("/home/", "/workspace/", "ssh_target", "remote_job_dir"))
        shutil.copyfile(RAW / name, OUT / name)
    public_queries = []
    for q in queries:
        item = dict(q)
        if "witness" in q:
            witness = dict(q["witness"])
            numbers = [int(x) for x in witness["u64_inputs"]]
            left, right = numbers[0] * numbers[1], numbers[2] * numbers[3]
            exact = 0 if left < right else 1 if left == right else 2
            assert witness["integer_products"] == [str(left), str(right)]
            assert int(witness["actual_return"]) == int(witness["oracle_return"]) == exact
            item["witness"] = witness
            if q["index"] == 4:
                low_left, low_right = left % (1 << 64), right % (1 << 64)
                low_compare = 0 if low_left < low_right else 1 if low_left == low_right else 2
                assert exact == 2 and low_compare == 0
                item["readonly_integer_analysis"] = {"low64_only_comparison": low_compare,
                                                     "exact_128_product_comparison": exact}
        public_queries.append(item)
    observed = report["resources_observed"]
    public = {
        "schema": "hia-wide64-source-model-public-results-v1",
        "status": "source_model_unknown",
        "conclusion": "Final unrestricted full-source product comparison remains unresolved after its frozen 50-second SMT budget.",
        "full_source_equivalence_proved": False,
        "counterexample_returned_by_final_query": False,
        "absence_of_counterexamples_proved": False,
        "auxiliary_queries_matched_expectations": 5,
        "solver_outcomes": {"unsat": 1, "fixed_witness_sat": 4, "unknown": 1},
        "scope": report["scope"],
        "full_program_reference_completed": report["full_program_reference_completed"],
        "source_freeze": ident(ROOT / "FULL_SOURCE_FREEZE_V1.json"),
        "source_archive": {"bytes": 38850, "sha256": "7f7057d10548f6585d6d8ce6f3943582b488333e4f7f920cca628609006cdaee"},
        "request_json_sha256": "ea8aa8a97e3aec8689ee42f3c889cc7063aaa02db30c5f80698b979abfc2a028",
        "runtime_canonical_request_digest": "520dcd8843d23301b2493f79d4f7114f63fecda705f75a99f9e383bce83420f3",
        "private_runtime_record_identities": runtime_before,
        "source_before": operator["source_before"],
        "source_after": operator["source_after"],
        "source_unchanged": True,
        "raw_report": before["FULL_SOURCE_MODEL_RESULTS_V1.json"],
        "raw_operator": before["FULL_SOURCE_OPERATOR_V1.json"],
        "raw_original_output_files_verified": 16,
        "original_output_identities": {**inventory, "FULL_SOURCE_OPERATOR_V1.json": before["FULL_SOURCE_OPERATOR_V1.json"]},
        "solver": report["solver"],
        "document_audit": report["document_audit"],
        "ast_records": report["ast_records"],
        "expansion_profile": report["expansion_profile"],
        "expanded_source": report["expanded_source"],
        "counts": counts,
        "queries": public_queries,
        "trace_events": len(trace),
        "trace_query_completion_records_equal_original_results": True,
        "operator_exit_code": 2,
        "outer_runtime_timed_out": False,
        "runtime_output_complete_and_durable": True,
        "child_reaped": True,
        "child_wall_timeout": False,
        "cost": operator["cost"],
        "cost_scope": operator["cost_scope"],
        "child_report_wall_seconds": report["child_wall_seconds"],
        "resources_observed": {"cpu_affinity_count": len(observed["affinity"]),
            "rlimit_as": observed["rlimit_as"], "rlimit_cpu": observed["rlimit_cpu"],
            "rlimit_fsize": observed["rlimit_fsize"], "rlimit_core": observed["rlimit_core"],
            "cgroup_independently_observed": False},
        "actual_submissions": 1, "reexecutions": 0, "tactic_changes": 0,
        "new_native_executions": 0, "new_model_forwards": 0, "new_npz_loads": 0,
        "live_modifications": 0,
        "public_exclusions": ["physical interpreter path", "raw runtime host/task metadata"],
        "fixed_sat_role": "Reachability or deliberately wrong-oracle control; not refinement counterexamples."
    }
    write("WIDE64_SOURCE_MODEL_PUBLIC_RESULTS_V1.json", public)
    lines = [
        "# wide64 完整源模型一次实测：关键全输入查询仍未知", "",
        "结论：唯一冻结任务正常收集完成；完整四 u64 输入乘积比较在 50 秒 SMT 预算后返回 unknown，reason=timeout。没有得到完整源程序等价性通过，也没有返回真实反例。", "",
        "前五项辅助查询符合预期：正常终态与内存不变 UNSAT；小于、等于、大于三个固定输入见证 SAT；原正确源与故意错误的低 64 位 oracle 不同这一控制 SAT。四项 SAT 都是预期见证，不能解读为四个等价性反例。", "",
        "| 查询 | 实际结果 | check wall 秒 |", "|---|---|---:|"
    ]
    for q in queries:
        lines.append("| " + q["name"] + " | " + q["status"] + " | %.9f |" % q["solver_check_wall_seconds"])
    lines += ["", "## 覆盖与身份", "",
        "原两函数共 34 项静态操作，两次 helper 调用完整展开为 50 项非 call 操作、十次固定 SHR32。实际调用冻结 _scalar_call_profile 和 _Theory.reference；全部原程序进入 Core 模型。四个最终查询输入自由，未把手写中间界或进位等式加入约束。",
        "加载的是冻结 Core 的 14 个完整 AST 节点，不是整份 checker 模块，也不是官方 canonical admission。原源、展开、六份 SMT2、四份固定见证模型和完整进度均保留，16 个原始输出逐 SHA 校验通过。八个源文件前后相同，Z3 4.15.4 的 binding/native library 两摘要匹配。",
        "", "## 实际资源与计量范围", "",
        "operator wall = %.12f 秒；child CPU = %.6f 秒；child 峰值 RSS = %d KiB。子进程已回收，所以这些资源值已知；runtime 的外层 timeout=false，退出码 2 表示受控的 source_model_unknown。" %
        (operator["cost"]["operator_wall_seconds"], operator["cost"]["child_cpu_seconds"], operator["cost"]["child_maxrss_kib"]),
        "实际观察单 CPU affinity、RLIMIT_AS=512 MiB、CPU soft/hard=65/66 秒。没有独立观测 cgroup，不能把请求参数冒充 cgroup 实测。",
        "wall 包含前置源校验、child、必要有界回收与结果核验；不含后置源校验、最终清点、receipt 落盘、远端文件收集或 Library 上传。此摘要脚本的只读整理成本另列，不能并入模型运行或误称训练成本。",
        "", "## 保留的未闭合项", "",
        "完整任意输入源模型比较仍未知。原进位数学证明和前五项辅助结果不替代第六项 UNSAT。保持原 job/key，不重跑、不换 tactic、不追加隐藏输入限制。",
        "本次没有新的 HIA admission、ELF 构建、机器模型核验、native 执行、模型 forward、NPZ 解码、权重更新或训练。后续 emitter ABI、Core-to-x86 refinement 与正式 HIA 全链仍须独立处理。", ""]
    (OUT / "WIDE64_SOURCE_MODEL_RESULTS_V1_ZH.md").write_text("\n".join(lines))
    shutil.copyfile(Path(__file__), OUT / Path(__file__).name)
    after = {name: ident(RAW / name) for name in PINS}
    assert before == after
    assert all(ident(RAW / name) == expected for name, expected in inventory.items())
    runtime_after = {name: ident(ROOT / name) for name in runtime_names}
    assert runtime_before == runtime_after
    summary_source_after = ident(Path(__file__))
    assert summary_source_before == summary_source_after
    analysis_cost = {"schema": "wide64-readonly-summary-cost-v1",
        "wall_seconds": time.monotonic() - wall, "cpu_seconds": time.process_time() - cpu,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "scope": "This one read-only summary process; excludes remote collection, packaging, Library and prior metadata inspection.",
        "source_before": summary_source_before, "source_after": summary_source_after,
        "input_before": before, "input_after": after, "new_smt_queries": 0,
        "private_runtime_input_before": runtime_before, "private_runtime_input_after": runtime_after,
        "new_native_executions": 0, "new_model_forwards": 0, "new_npz_loads": 0}
    write("READONLY_SUMMARY_EXECUTION_V1.json", analysis_cost)
    manifest = {"schema": "hia-wide64-public-delivery-v1", "status": "source_model_unknown",
        "files": {p.name: ident(p) for p in sorted(OUT.iterdir())},
        "raw_report_sha256": PINS["FULL_SOURCE_MODEL_RESULTS_V1.json"],
        "raw_operator_sha256": PINS["FULL_SOURCE_OPERATOR_V1.json"],
        "source_freeze_sha256": FREEZE_SHA,
        "private_raw_results_preserved": True,
        "full_source_equivalence_proved": False}
    write("PUBLIC_DELIVERY_MANIFEST_V1.json", manifest)
    print(json.dumps({"public_files": len(list(OUT.iterdir())), "status": public["status"],
          "public_result": ident(OUT / "WIDE64_SOURCE_MODEL_PUBLIC_RESULTS_V1.json"),
          "public_report": ident(OUT / "WIDE64_SOURCE_MODEL_RESULTS_V1_ZH.md"),
          "manifest": ident(OUT / "PUBLIC_DELIVERY_MANIFEST_V1.json"),
          "readonly_cost": analysis_cost}, sort_keys=True))

if __name__ == "__main__":
    main()
