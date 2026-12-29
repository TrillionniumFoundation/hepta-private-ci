"""Verify immutable HIA records; this script never loads or reruns the ELF."""
from pathlib import Path
import argparse
import gzip
import hashlib
import json
from generate_inputs_recovery_v3 import (
    ORIGINAL_SOURCE_SHA256, ORIGINAL_WORKLOAD_SHA256, REFERENCE_SHA256,
    Q, U64, canonical, create, integer_oracle, load_reference, reference_oracle,
)


def checked_json(path, digest=None):
    if path.exists():
        raw = path.read_bytes()
    else:
        raw = gzip.decompress(path.with_name(path.name+".gz").read_bytes())
    observed = hashlib.sha256(raw).hexdigest()
    if digest is not None and observed != digest:
        raise ValueError("uncompressed artifact SHA256 mismatch: " + str(path))
    return json.loads(raw), observed


def verify_run(root, subdirectory, workload_name, module, adapter):
    base = root/"research/cell_federation/hia_transport"
    directory = base/subdirectory
    evaluation, _ = checked_json(directory/"EVALUATION_RESPONSE.json")
    result = evaluation["result"]
    context_response, _ = checked_json(directory/"CONTEXT.json")
    context = context_response["result"]["context"]
    candidate_response, _ = checked_json(directory/"CANDIDATE.json")
    candidate = candidate_response["result"]["candidate"]
    emission, _ = checked_json(directory/"EMISSION.json")
    build, _ = checked_json(directory/"NATIVE_BUILD.json",
                            emission["result"]["build_receipt"]["sha256"])
    checked_json(directory/"EVALUATION_RECEIPT.json", result["evaluation_receipt"]["sha256"])
    measurements, _ = checked_json(directory/"MEASUREMENTS.json",
                                   result["measurements"]["sha256"])
    cost, _ = checked_json(directory/"COST_LEDGER.json", result["full_cost_ledger"]["sha256"])
    checked_json(directory/"CONTEXT_MANIFEST.json", context["sha256"])
    workload, workload_sha = checked_json(root/"tools/cell_learning/hia"/workload_name,
                                          measurements["workload"]["sha256"])
    core_sha = hashlib.sha256((base/"CANONICAL_CORE.json").read_bytes()).hexdigest()
    elf_sha = hashlib.sha256((base/"affine_row.so").read_bytes()).hexdigest()
    object_sha = hashlib.sha256((base/"affine_row.o").read_bytes()).hexdigest()
    assert candidate["sha256"] == core_sha == build["core_sha256"]
    assert build["candidate"] == candidate and build["context"] == context
    assert build["native_artifact"]["sha256"] == elf_sha and build["object_sha256"] == object_sha
    assert build["native_build"]["core_sha256"] == core_sha
    assert build["native_build"]["artifact_sha256"] == elf_sha
    assert build["signatures"] == {"affine_row": {"params": ["u64", "u64"], "returns": ["u64"]}}
    assert result["baseline_artifact"] == result["candidate_artifact"] == build["native_artifact"]
    assert result["adopted"] is False and result["outcome"] == "unchanged"
    assert all(result[key] is True for key in
               ("planned_workload_complete", "report_complete", "termination_confirmed"))
    assert measurements["context"] == cost["context"] == context
    assert measurements["candidate_artifact"] == measurements["baseline_artifact"] == build["native_artifact"]
    assert measurements["metric"] == "artifact_bytes" and measurements["improvement_ratio"] == 0
    assert measurements["universal_equivalence_or_native_refinement_proved"] is False
    assert measurements["planned_workload_complete"] is True
    cases, observations = workload["cases"], measurements["observations"]
    assert measurements["planned_cases"] == len(cases) == len(observations)
    arms = ("baseline_native", "candidate_native", "baseline_vm", "candidate_vm")
    counts = {arm: dict(returned=0, trapped=0) for arm in arms}
    max_wire_cases = []
    for index, (case, observation) in enumerate(zip(cases, observations)):
        assert observation["index"] == index
        assert case["function"] == observation["function"] == "affine_row"
        assert case["arguments"] == observation["arguments"]
        expected = integer_oracle(case["arguments"])
        assert reference_oracle(module, adapter, case["arguments"]) == expected == case["expected"]
        if U64-1 in case["arguments"]:
            max_wire_cases.append(index)
            assert expected["status"] == "trapped"
        for arm in arms:
            actual = observation[arm]
            assert actual["status"] == expected["status"]
            counts[arm][actual["status"]] += 1
            if actual["status"] == "returned":
                assert actual["values"] == expected["values"] and actual.get("mismatch", False) is False
            elif arm.endswith("_native"):
                assert actual["returncode"] == -6
            if arm.endswith("_vm"):
                assert actual["ledger"]["program_sha256"] == core_sha
    for arm in ("baseline", "candidate"):
        vm = measurements["reference_runs"][arm]["report"]
        assert vm["complete"] and vm["completed_cases"] == len(cases)
        assert vm["native_code_executed"] is False
        normal = measurements["native_runs"][arm]["normal"]["report"]
        assert normal["artifact_sha256"] == elf_sha and normal["complete"]
        assert normal["completed_cases"] == counts[arm+"_native"]["returned"]
    checks = []
    for stem in ("CORE_VERIFICATION", "NATIVE_VERIFICATION"):
        response, _ = checked_json(directory/(stem+".json"))
        checked_json(directory/(stem+"_RECEIPT.json"),
                     response["result"]["verification_receipt"]["sha256"])
        assert response["result"]["adopted"] is False
        assert response["result"]["candidate"] == candidate
        for check in response["result"]["checks"]:
            assert check["subject"]["context"] == context
            assert check["subject"]["candidate_core_sha256"] == core_sha
            checks.append(dict(claim=check["claim"], status=check["status"]))
    assert dict(claim="core_admission", status="proved") in checks
    assert dict(claim="encoding_check", status="proved") in checks
    selected_cost = {key: value for key, value in cost.items() if key != "entries"}
    selected_cost["ledger_entries"] = len(cost["entries"])
    selected_cost["this_context_entries"] = sum(row.get("context_id") == context["id"] for row in cost["entries"])
    job_name = "EVALUATION_JOB.json" if subdirectory else "ORIGINAL_EVALUATION_JOB.json"
    job, _ = checked_json(directory/job_name)
    return dict(context=context, workload_sha256=workload_sha,
        original_job=job["accepted"]["operation"], original_request_id=job["accepted"]["request_id"],
        source_sha256=ORIGINAL_SOURCE_SHA256, canonical_core_sha256=core_sha,
        native_elf_sha256=elf_sha, native_object_sha256=object_sha,
        native_build_host=build["native_build"]["build_host"], cases=len(cases),
        counts=counts, u64_max_wire_case_indices=max_wire_cases,
        objective="artifact_bytes", outcome="unchanged", speedup_claim=False,
        net_benefit_claim=False, adopted=False, checks=checks, cost=selected_cost)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--transport", type=Path)
    args = parser.parse_args()
    module = load_reference(args.transport or args.root/"tools/cell_learning/transport.py")
    fields = dict(schema="fixed-two-scalar", normalization="Q24",
        target_units="oracle", objective="squared-error", action_ids=("oracle",), generation=0)
    src = module.FeatureContract(encoder="hia-fixed-source-v1", width=2, **fields)
    dst = module.FeatureContract(encoder="hia-fixed-target-v1", width=1, **fields)
    adapter = module.AffineAdapter(src, dst, ((3*Q//2, 0), (-Q//4, 0), (Q//8, Q)),
                                   "explicit-known-affine-map")
    base = args.root/"research/cell_federation/hia_transport"
    raw_source = args.root/"tools/cell_learning/hia/affine_row.core.json"
    assert hashlib.sha256(raw_source.read_bytes()).hexdigest() == ORIGINAL_SOURCE_SHA256
    original = verify_run(args.root, "", "workload.json", module, adapter)
    extra = verify_run(args.root, "cancellation_v3", "cancellation_workload.v3.json", module, adapter)
    assert original["workload_sha256"] == ORIGINAL_WORKLOAD_SHA256
    assert original["cases"] == 62 and original["counts"]["candidate_native"] == dict(returned=46, trapped=16)
    assert extra["cases"] == 3 and extra["counts"]["candidate_native"] == dict(returned=1, trapped=2)
    assert original["context"] != extra["context"]
    assert original["native_elf_sha256"] == extra["native_elf_sha256"]
    unsupported = "E_HIA_SAFE_CORE: operation lies outside Safe Core: int.mul.checked"
    assert unsupported in (base/"REFINEMENT_EVIDENCE.json").read_text()
    archive, _ = checked_json(base/"ARCHIVE_MANIFEST.json")
    for item in archive["archives"]:
        packed = (args.root/item["compressed_path"]).read_bytes()
        unpacked = gzip.decompress(packed)
        assert len(packed) == item["compressed_bytes"] <= archive["blob_size_limit_bytes"]
        assert hashlib.sha256(packed).hexdigest() == item["compressed_sha256"]
        assert len(unpacked) == item["uncompressed_bytes"]
        assert hashlib.sha256(unpacked).hexdigest() == item["uncompressed_sha256"]
        assert int.from_bytes(packed[4:8], "little") == 0
    report = dict(schema="hepta.cell-affine.native-record-verification.v1",
        original=original, separate_cancellation=extra,
        reference_transport_sha256=REFERENCE_SHA256,
        record_verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        lowering_refinement="unsupported", unsupported_reason=unsupported,
        new_native_execution=False, gzip_roundtrip_verified=True,
        scope="Immutable bytes and finite recorded native/VM behavior; not universal Core-to-ELF refinement")
    create(base/"NATIVE_VALIDATION.json", canonical(report))
    print(json.dumps(dict(result="PASS", original_counts=original["counts"],
        separate_cancellation_counts=extra["counts"],
        original_job=original["original_job"], cancellation_job=extra["original_job"],
        original_u64_max_indices=original["u64_max_wire_case_indices"],
        cancellation_u64_max_indices=extra["u64_max_wire_case_indices"],
        native_elf_sha256=original["native_elf_sha256"],
        lowering_refinement="unsupported", native_rerun=False, gzip_roundtrip_verified=True), sort_keys=True))


if __name__ == "__main__":
    main()
