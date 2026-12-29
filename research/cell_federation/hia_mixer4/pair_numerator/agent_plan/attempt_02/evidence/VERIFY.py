#!/usr/bin/env python3
"""Check retained pair evidence and independent integer semantics; execute no ELF."""
import gzip
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
Q = 1 << 24

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def stored_file(name):
    if name == "MANIFEST.json":
        return (ROOT / name).read_bytes()
    with zipfile.ZipFile(ROOT / "RETAINED_INPUTS.zip") as archive:
        return archive.read(name)

def raw_file(name):
    raw = stored_file(name)
    return gzip.decompress(raw) if name.endswith(".gz") else raw

def document(name):
    return json.loads(raw_file(name))

def main():
    manifest = document("MANIFEST.json")
    require(len(manifest["files"]) == 31, "immutable input count")
    container = (ROOT / "RETAINED_INPUTS.zip").read_bytes()
    require(len(container) == manifest["container"]["bytes"], "container size")
    require(digest(container) == manifest["container"]["sha256"], "container identity")
    with zipfile.ZipFile(ROOT / "RETAINED_INPUTS.zip") as archive:
        entries = archive.infolist()
        require(len(entries) == 31, "archive has no duplicate or extra members")
        require({x.filename for x in entries} == {x["path"] for x in manifest["files"]},
                "archive inventory")
        require(sum(x.file_size for x in entries) <= 16 << 20, "bounded retained inputs")
    names = set()
    for item in manifest["files"]:
        name = item["path"]
        require(Path(name).name == name and name not in names, "unique local filename")
        names.add(name)
        raw = stored_file(name)
        require(len(raw) == item["bytes"] and digest(raw) == item["sha256"], name)
        if "raw_sha256" in item:
            plain = gzip.decompress(raw)
            require(len(plain) == item["raw_bytes"], name + " raw size")
            require(digest(plain) == item["raw_sha256"], name + " raw digest")
    measurements = document("MEASUREMENTS.json.gz")
    ledger = document("FULL_COST_LEDGER.json.gz")
    receipt = document("EVALUATION_RECEIPT.json")
    refinement = document("CANDIDATE_REFINEMENT.json")
    build = document("CANDIDATE_BUILD.json")
    workload = document("FROZEN_WORKLOAD.json")
    cost = document("FROZEN_COST_POLICY.json")
    require(digest(raw_file("MEASUREMENTS.json.gz")) == receipt["measurements"]["sha256"], "measurement receipt")
    require(digest(raw_file("FULL_COST_LEDGER.json.gz")) == receipt["full_cost_ledger"]["sha256"], "cost receipt")
    require(digest(raw_file("FROZEN_WORKLOAD.json")) == measurements["workload"]["sha256"], "workload identity")
    require(cost["expected_invocations"] == ledger["future_execution_count"], "forecast identity")
    rows = measurements["observations"]
    cases = workload["cases"]
    require(len(rows) == len(cases) == measurements["planned_cases"] == 430, "complete frozen cases")
    require(workload["repetitions"] == 3 and workload["warmup_iterations"] == 1, "frozen schedule")
    valid_indices, invalid_indices = [], []
    for index, (row, case) in enumerate(zip(rows, cases)):
        require(row["index"] == index, "ordered case index")
        require(row["arguments"] == case["arguments"], "exact arguments including u64 maximum")
        require(row["function"] == case["function"] == "weighted_pair_q48", "function binding")
        args = row["arguments"]
        require(len(args) == 4 and all(type(x) is int and 0 <= x < (1 << 64) for x in args), "u64 inputs")
        w0, w1, x0, x1 = args
        valid = all(x <= Q for x in args) and w0 + w1 <= Q
        expected = {"status": "returned", "values": [w0 * x0 + w1 * x1]} if valid else {"status": "trapped"}
        require(case["expected"] == expected, "independent workload semantics")
        (valid_indices if valid else invalid_indices).append(index)
        for arm in ("baseline", "candidate"):
            for engine in ("native", "vm"):
                observation = row[arm + "_" + engine]
                require(observation["status"] == expected["status"], "return/trap agreement")
                if valid:
                    require(observation["values"] == expected["values"], "exact integer numerator")
                    if engine == "native":
                        require(observation["mismatch"] is False, "native mismatch")
                elif engine == "native":
                    require(observation["returncode"] == -6, "retained abort terminal")
    require(len(valid_indices) == 420 and len(invalid_indices) == 10, "case classes")
    native_calls = {}
    for arm in ("baseline", "candidate"):
        native = measurements["native_runs"][arm]
        normal = native["normal"]
        require(normal["started"] and normal["termination_confirmed"] and normal["returncode"] == 0, "normal child")
        report = normal["report"]
        require(report["complete"] and report["completed_cases"] == report["planned_cases"] == 420, "normal completion")
        require(report["repetitions"] == 3 and report["warmup"] == 1 and report["measured_calls"] == 1260, "actual schedule")
        require(report["observations"] == [rows[i][arm + "_native"] for i in valid_indices], "normal observations")
        require(sum(int(x["elapsed_ns"]) for x in report["observations"]) == int(report["total_native_ns"]), "native timing sum")
        traps = native["traps"]
        require([x["index"] for x in traps] == invalid_indices, "abort indices")
        require(all(x["started"] and x["termination_confirmed"] and x["returncode"] == -6 for x in traps), "abort completion")
        reference = measurements["reference_runs"][arm]
        require(reference["started"] and reference["termination_confirmed"] and reference["returncode"] == 0, "reference child")
        reference = reference["report"]
        require(reference["complete"] and reference["completed_cases"] == reference["planned_cases"] == 430, "reference completion")
        require(reference["native_code_executed"] is False, "reference is not native")
        require(reference["observations"] == [row[arm + "_vm"] for row in rows], "reference observations")
        native_calls[arm] = report["measured_calls"] + report["warmup"] * report["completed_cases"] + len(traps)
    elf = digest(raw_file("candidate-program.so"))
    baseline_elf = digest(raw_file("baseline-program.so"))
    core = digest(raw_file("CANONICAL_CORE.json"))
    require(elf == receipt["candidate_artifact"]["sha256"] and baseline_elf == receipt["baseline_artifact"]["sha256"], "both ELF identities")
    require(elf != baseline_elf, "registered candidate differs from canonical baseline")
    require(core == receipt["baseline_core_sha256"] == receipt["candidate_core_sha256"], "same Core")
    require(build["native_artifact"]["sha256"] == elf and build["core_sha256"] == core, "build bindings")
    require(build["object_sha256"] == digest(raw_file("candidate-program.o")), "object binding")
    proofs = {}
    for arm in ("baseline", "candidate"):
        proof = document(arm.upper()+"_REFINEMENT.json")
        arm_build = document(arm.upper()+"_BUILD.json")
        image_sha = digest(raw_file(arm+"-program.so"))
        require(arm_build["native_artifact"]["sha256"] == image_sha and arm_build["core_sha256"] == core,
                arm+" build bindings")
        require(arm_build["object_sha256"] == digest(raw_file(arm+"-program.o")), arm+" object binding")
        require(proof["outcome"] == "proved" and proof["deadline_met"] is True, arm+" refinement terminal")
        validation = proof["validation"]
        require(validation["complete"] is True and validation["ok"] is True, arm+" complete validation")
        require(proof["artifact_binding"]["final_image_sha256"] == image_sha, arm+" actual image proof")
        obligations = validation["obligations"]
        require([x["result"] for x in obligations] == ["sat", "unsat", "unsat", "unsat", "unsat"],
                arm+" five solver results")
        require(len(proof["queries"]) == len(obligations) == 5, arm+" five retained queries")
        for query, obligation in zip(proof["queries"], obligations):
            require(query["name"] == obligation["query_file"], arm+" query order")
            require(digest(raw_file(arm+"-"+query["name"])) == query["sha256"] == obligation["query_sha256"],
                    arm+" actual SMT bytes")
            require(obligation["result"] == obligation["expected"], arm+" required solver result")
        require(proof["proof_binding"]["execution_authority_granted"] is False, arm+" proof grants no authority")
        proofs[arm] = dict(model_counts=validation["model_counts"], elapsed_seconds=validation["elapsed_seconds"])
    plan_sha = digest(raw_file("MACHINE_PLAN.json"))
    require(plan_sha == "4d22e9eda49213c660cc18e67c55faf5d1f948872b19c771f8614bc3dbcf8d1b",
            "preregistered alignment-one plan")
    require(build["codegen"]["plan"]["sha256"] == plan_sha, "candidate machine plan bytes")
    require(document("BASELINE_BUILD.json")["codegen"]["kind"] == "canonical", "canonical baseline")
    require(build["machine_plan"]["function_alignment"] == 1, "registered function packing")
    require(document("MACHINE_PLAN.json") == build["machine_plan"], "exact decoded plan")
    require(len(receipt["verification_receipts"]) == 4, "four retained verification receipts")
    for name, reference in zip(("BASELINE_VERIFICATION.json", "CANDIDATE_VERIFICATION.json",
                                "CORE_VERIFICATION.json", "PLAN_VERIFICATION.json"), receipt["verification_receipts"]):
        require(digest(raw_file(name)) == reference["sha256"], "original verification receipt binding")
        verified = document(name)
        require(verified["candidate_core_sha256"] == core, "verified Core binding")
        expected = (["core_admission"] if name == "CORE_VERIFICATION.json" else
                    ["lowering_refinement"] if name == "PLAN_VERIFICATION.json" else
                    ["encoding_check", "lowering_refinement"])
        require([x["claim"] for x in verified["checks"]] == expected, "required verification claims")
        require(all(x["status"] == "proved" and x["execution_authority_granted"] is False
                    and x["global_safety_proved"] is False for x in verified["checks"]),
                "scoped successful claims; no authority or whole-language claim")
    require(receipt["report_complete"] and receipt["planned_workload_complete"] and receipt["termination_confirmed"], "complete report")
    require(receipt["outcome"] == measurements["outcome"] == "inconclusive", "fixed comparison remains inconclusive")
    require(receipt["adopted"] is False and receipt["net_optimization_benefit_proved"] is False, "no adoption or benefit")
    require(ledger["entries_truncated"] is False and ledger["full_search_cost_complete"] is False, "cost scope")
    require(ledger["external_costs_complete"] is False and ledger["net_optimization_benefit_proved"] is False, "unknown costs")
    require(all(value is None for value in ledger["external_costs"].values()), "external unknowns retained")
    scoped = [x for x in ledger["entries"] if x["context_id"] == receipt["context"]["id"]]
    unscoped = [x for x in ledger["entries"] if x["context_id"] is None]
    foreign = [x for x in ledger["entries"] if x["context_id"] not in (None, receipt["context"]["id"])]
    require(len(scoped) > 0 and not foreign, "context attribution; unscoped entries remain unattributed")
    return {
        "schema": "hepta.hia.pair-register-comparison-readback.v1", "immutable_inputs_verified": len(names),
        "frozen_cases": len(rows), "returned_cases_per_arm": len(valid_indices),
        "aborted_cases_per_arm": len(invalid_indices), "measured_calls_per_arm": 1260,
        "workload_native_calls_derived_from_complete_reports": native_calls,
        "individual_native_call_records_claimed": False,
        "same_elf": False, "candidate_elf_sha256": elf, "baseline_elf_sha256": baseline_elf,
        "core_sha256": core, "machine_plan_sha256": plan_sha,
        "independent_proofs": proofs,
        "scoped_independent_refinement": True, "SMT_replayed_by_this_reader": False,
        "native_executed_by_this_reader": False, "outcome": receipt["outcome"],
        "baseline_native_ns": measurements["baseline_value"], "candidate_native_ns": measurements["candidate_value"],
        "ordered_comparison_ratio": measurements["improvement_ratio"],
        "cost_entries": len(ledger["entries"]), "context_bound_entries": len(scoped), "unscoped_entries": len(unscoped),
        "cost_prefix_ns": {key: ledger[key] for key in ("context_tool_wall_ns_before_evaluation", "evaluation_wall_ns_through_report", "native_child_wall_ns", "unattributed_discovery_artifact_read_wall_ns")},
        "future_invocation_forecast": ledger["future_execution_count"],
        "machine_text_bytes": {arm: document(arm.upper()+"_BUILD.json")["native_build"]["machine_text_bytes"] for arm in ("baseline", "candidate")},
        "function_frames": {arm: document(arm.upper()+"_BUILD.json")["native_build"]["function_frames"] for arm in ("baseline", "candidate")},
        "external_costs_complete": False, "net_optimization_benefit_proved": False, "adopted": False,
        "whole_language_soundness_proved": False, "foundation_model_quality_claim": False
    }

if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True))
