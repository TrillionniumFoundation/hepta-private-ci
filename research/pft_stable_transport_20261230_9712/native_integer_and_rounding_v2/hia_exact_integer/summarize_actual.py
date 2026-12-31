"""Read retained HIA evidence only; no HIA, ELF, model or solver execution."""
from pathlib import Path
import hashlib
import json
import statistics

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "COMPARE_U32_PRODUCTS.core.json": "f60991c05edb13695f8440b658a12f025afeb248984072c97ae8e3e04be9cd33",
    "WORKLOAD_U32_V1.json": "d685967840d2c5e13650c192b4f88c4935a90fd72c0cfcd8da7aae3453c57751",
    "canonical.core.json": "f73694fffacbc1bac26346d191bb21822395977d97b326732a67d10168508714",
    "compare_u32_products.o": "7cf0d21957176559dd299715fa3c545f942f41bdea855f6c9a33ff2387e95b9c",
    "compare_u32_products.so": "8e36bd70ddb4000e9e0efeb47dce57bf763e9d47f9dee7a4842d24bff8774fdd",
    "build_receipt.private.json": "defd49558be7a2f87cbcb9c2e9e50c194473544922fa06f82713949d6ff83d3a",
    "native_evidence.private.json": "a925b3fd4938a2a1fca3beb9c74dc27903796ee18fa39b8126b30f9436759c5b",
    "measurements.private.json": "eb8f6bd410351e279442b2681e4d57ef4a7797de7c032ed8f6ac5f56bdc776fc",
    "evaluation_receipt.private.json": "33a76c123864f4418404a2b4b20d3bc137eeb0120bb69ebf37da31ad1d65c147",
    "cost_ledger.private.json": "a2ac2af8ff7fd25ae448931cda8b7f2dbbcd85783bc83642e7c72515441a08f8",
    "LOCAL_CONTROL_RESULTS_V1.json": "bef15e3801f76a21ab3e233793efb66fab1d289b222f55080ca74edab2897a13",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    data = (ROOT/name).read_bytes()
    assert sha(data) == EXPECTED[name], name
    return json.loads(data)


def terminal(stage):
    x = json.loads((ROOT/"recovered_session"/f"u32_{stage}_terminal.json").read_text())
    x = x.get("response", x)
    x = x.get("structuredContent") or json.loads(x["content"][0]["text"])
    assert x["status"] == "completed", stage
    return x


def main():
    before = {n: sha((ROOT/n).read_bytes()) for n in EXPECTED}
    assert before == EXPECTED
    source, core = read("COMPARE_U32_PRODUCTS.core.json"), read("canonical.core.json")
    assert source == core and core["exports"] == ["compare_u32_products"]
    workload, build = read("WORKLOAD_U32_V1.json"), read("build_receipt.private.json")
    proof, m = read("native_evidence.private.json"), read("measurements.private.json")
    receipt, cost = read("evaluation_receipt.private.json"), read("cost_ledger.private.json")
    native_sha, core_sha = EXPECTED["compare_u32_products.so"], EXPECTED["canonical.core.json"]
    ctx = receipt["context"]
    for x in [build, m, receipt, cost]:
        assert x["context"] == ctx
    for x in [receipt["baseline_artifact"], receipt["candidate_artifact"],
              m["baseline_artifact"], m["candidate_artifact"], build["native_artifact"]]:
        assert x["sha256"] == native_sha
    assert build["core_sha256"] == core_sha
    assert receipt["candidate_core_sha256"] == receipt["baseline_core_sha256"] == core_sha
    assert receipt["build_receipt"]["sha256"] == EXPECTED["build_receipt.private.json"]
    assert receipt["measurements"]["sha256"] == EXPECTED["measurements.private.json"]
    assert receipt["full_cost_ledger"]["sha256"] == EXPECTED["cost_ledger.private.json"]
    assert receipt["outcome"] == m["outcome"] == "unchanged"
    assert all(receipt[k] for k in ["planned_workload_complete", "report_complete", "termination_confirmed"])
    assert receipt["adopted"] is False and receipt["net_optimization_benefit_proved"] is False
    v = proof["validation"]
    assert proof["outcome"] == "proved" and proof["deadline_met"] and v["complete"] and v["ok"]
    assert v["input_sha256"] == core_sha and v["subject"]["final_image_sha256"] == native_sha
    assert v["subject"]["object_sha256"] == EXPECTED["compare_u32_products.o"]
    obligations = [("caller_contract_nonvacuous", "sat"), ("machine_memory_access_bounds", "unsat"),
        ("sysv_stack_alignment_and_preservation", "unsat"),
        ("all_inputs_reach_a_terminal_model_outcome", "unsat"),
        ("core_to_final_image_return_abort_and_caller_bytes", "unsat")]
    assert len(v["obligations"]) == len(proof["queries"]) == 5
    for i, (ob, qr, spec) in enumerate(zip(v["obligations"], proof["queries"], obligations)):
        assert (ob["name"], ob["result"]) == spec and ob["expected"] == ob["result"]
        assert ob["reason_unknown"] is None
        b = (ROOT/"proof_queries"/f"query_{i}.smt2").read_bytes()
        assert sha(b) == ob["query_sha256"] == qr["sha256"] == qr["artifact"]["sha256"]
    q4 = (ROOT/"proof_queries"/"query_4.smt2").read_text()
    assert all(f"abi_word_{i} () (_ BitVec 64)" in q4 for i in range(4))
    assert all(f"((_ extract 31 0) abi_word_{i})" in q4 for i in range(4))
    assert len(workload["cases"]) == len(m["observations"]) == 96
    assert m["planned_workload_complete"] and m["metric"] == "artifact_bytes"
    assert m["baseline_value"] == m["candidate_value"] == "13768"
    assert m["universal_equivalence_or_native_refinement_proved"] is False
    for ob, case in zip(m["observations"], workload["cases"]):
        assert ob["arguments"] == case["arguments"]
        for kind in ["baseline_native", "candidate_native", "baseline_vm", "candidate_vm"]:
            assert ob[kind]["status"] == "returned" and ob[kind]["values"] == case["expected"]["values"]
    sides = {}
    for side in ["baseline", "candidate"]:
        run = m["native_runs"][side]["normal"]; report = run["report"]
        assert run["started"] and run["returncode"] == 0 and run["termination_confirmed"]
        assert report["complete"] and report["completed_cases"] == report["measured_calls"] == 96
        assert report["warmup"] == 0 and report["repetitions"] == 1
        assert all(not r["mismatch"] for r in report["observations"])
        xs = [int(r["elapsed_ns"]) for r in report["observations"]]
        assert sum(xs) == int(report["total_native_ns"])
        sides[side] = {"native_calls": 96, "mismatches": 0, "call_sum_ns": sum(xs),
            "call_min_ns": min(xs), "call_median_ns": statistics.median(xs), "call_max_ns": max(xs),
            "native_child_wall_ns": int(run["wall_ns"])}
    assert cost["entries_truncated"] is False and cost["full_search_cost_complete"] is False
    own = [e for e in cost["entries"] if e["context_id"] == ctx["id"]]
    assert len(own) == 4 and all(e["status"] == "completed" for e in own)
    own_sum = sum(int(e["wall_ns"]) for e in own)
    assert own_sum == int(cost["context_tool_wall_ns_before_evaluation"])
    stages = ["source", "workload", "objective", "cost_policy", "context", "candidate",
              "core_verify", "emit", "native_verify"]
    attributed = {}
    for stage in stages:
        rid = terminal(stage)["request_id"]
        rows = [e for e in cost["entries"] if e["request_id"] == rid]
        assert len(rows) == 1 and rows[0]["status"] == "completed"
        assert rows[0]["details"]["replayed"] is False
        attributed[stage] = int(rows[0]["wall_ns"])
    prefix_sum = sum(attributed[k] for k in stages[:5])
    evaluation_ns = int(cost["evaluation_wall_ns_through_report"])
    assert sum(x["native_child_wall_ns"] for x in sides.values()) == int(cost["native_child_wall_ns"])
    assert {n: sha((ROOT/n).read_bytes()) for n in EXPECTED} == before
    result = {"schema": "pft971240.hia-exact-integer-public-results.v1", "status": "passed",
        "scope": "four u32 inputs; exact full integer product comparison; output u32 in {0,1,2}",
        "identities": EXPECTED, "canonical_json_equal_source": True,
        "native_artifact_bytes": 13768, "native_object_bytes": 1640,
        "whole_program_admission": "proved", "native_lowering_refinement": "proved",
        "proof_method": proof["method"], "proof_obligations": v["obligations"],
        "proof_query_count": 5, "sat_count": 1, "unsat_count": 4,
        "proof_model_counts": v["model_counts"], "proof_scalar_call_profile": v["scalar_call_profile"],
        "proof_elapsed_seconds": v["elapsed_seconds"], "proof_assumptions": v["assumptions"],
        "raw_64bit_abi_words_with_low32_normalization_in_query": True,
        "hardware_isa_or_checker_soundness_proved": False,
        "native_runs": sides, "native_calls_total": 192, "vm_reference_observations_total": 192,
        "native_and_vm_output_checks": 384, "outcome": "unchanged",
        "baseline_and_candidate_same_artifact": True,
        "cost_attribution": {"ledger_rows": len(cost["entries"]), "context_bound_rows": len(own),
            "unscoped_rows": sum(e["context_id"] is None for e in cost["entries"]),
            "unique_request_attributed_server_ns_by_stage": attributed,
            "context_bound_pre_evaluation_ns": own_sum,
            "artifact_retention_and_context_creation_ns": prefix_sum,
            "evaluation_through_report_ns": evaluation_ns,
            "attributed_pipeline_sum_ns": prefix_sum+own_sum+evaluation_ns,
            "native_child_wall_ns_included_in_evaluation": int(cost["native_child_wall_ns"]),
            "reference_wall_ns_included_in_evaluation": int(m["reference_wall_ns"]),
            "proof_elapsed_is_nested_in_verify": True,
            "unattributed_global_history_ns_excluded": int(cost["unattributed_discovery_artifact_read_wall_ns"]),
            "external_costs": cost["external_costs"], "external_costs_complete": False,
            "full_search_cost_complete": False, "post_evaluation_evidence_reads_in_sum": False,
            "native_cpu_ns": None, "native_peak_rss_bytes": None,
            "actual_cgroup_independently_observed": False,
            "timing_scope": "server operation durations; native call timings include ctypes FFI; nested durations not added twice"},
        "resource_request": {"memory_bytes": 536870912, "native_wall_ms": 120000, "total_wall_ms": 900000},
        "selected_special_loaded_scalar_call_execution_claimed": False,
        "separate_proof_then_ordinary_evaluation_observed": True,
        "net_optimization_benefit_proved": False, "adopted": False,
        "wide_u64_status": "math and local controls only; shift outside both discovered machine proof profiles",
        "wide_u64_native_attempts": 0, "models_executed": 0, "npz_loads": 0,
        "full_rational_solver_migrated": False,
        "recovery": {"original_source_freeze_bytes_lost": True,
            "original_source_freeze_sha256_observed": "f0d8cd83933ef15860fba1a3bf8cee232c2ee34539159c31ecc15f89558a3f6d",
            "author_files_restored_to_original_observed_sha": True, "control_or_candidate_reruns": 0}}
    with (ROOT/"HIA_INTEGER_PUBLIC_RESULTS_V1.json").open("x") as f:
        json.dump(result, f, indent=2); f.write("\n")
    print(json.dumps({"status": "passed", "native_calls": 192, "native_and_vm_output_checks": 384,
        "pipeline_ns": prefix_sum+own_sum+evaluation_ns, "query_results": "1 sat, 4 unsat", "new_executions": 0}))


if __name__ == "__main__":
    main()
