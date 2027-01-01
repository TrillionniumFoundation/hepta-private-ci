#!/usr/bin/env python3
"""Verify retained bytes, proof bindings and all measured values. No HIA runs.

This checker uses Python integers and does not rewrite the original workloads.
Run after immutable artifact readback has completed. It does not invoke a solver,
execute native code, authorize a model update, or establish performance gains.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from collections import Counter
from pathlib import Path

U = 1 << 64
L = 1 << 27
INVALID = U - 1
CATALOG = "e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9"
INSTALLATION = {
    "backend_sha256": "b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98",
    "catalog_sha256": CATALOG,
    "native_helpers_sha256": "7989f17fd12929886b3dc33c00a51efbc42fe886bffd9d5850e1fed090f7f9cc",
    "worker_sha256": "66cafa9be89f637b5cff3ac4d66430d2282c16830399542db4920a44426d7498",
}
HASHES = {
    "original_shift_v1.hepta": "3faa667573dc42268dd70bcb822f4219583f40f915b234149da1753fc46a35fe",
    "retained_workload.json": "f7b432f0dc0e055d0d921c25f25e23d4728d87bf008042d6eb093d9098ec06b0",
    "retained_objective.json": "c479aeba224c0ab2d72fe38aba08fb854312177a8cfc407fb96c954cf6770823",
    "v4b_checked_quotient/sequence_bias_checked_quotient_v4b.hepta": "f2143f63cbdf09a75a0f2cb0f4c0b7e724d16a8f0918ed123a98a112cdb530ec",
    "v4b_checked_quotient/workload_checked_quotient_v4b.json": "9f40891da1335239f66880ca4ee4f22106bb504b4de46ccb9ba12f461aecd329",
    "v4b_checked_quotient/core.json": "509927ca3ab9c0141589d8ef7537fed70c8bdc94bc93139b62eb21ee76ecd1e9",
    "v4b_checked_quotient/elf.so": "e51807e4f690df7c89e4c6db81c4577283b99b41c713c3f9a64ed1e2cd79298a",
    "v4b_checked_quotient/object.o": "b480db9609c8c3ea4a720e49255f4f119644558121878701615a9bd2a5bee325",
    "v4b_checked_quotient/build.json": "1068fbcc0f61bf213a80d8b1466a6b0c794999c1f3a707fd740e6d104f21fa84",
    "v4b_checked_quotient/context.json": "a364502479b5c1920b416b8888b3b2e7c0354ec7df95be8a8c38b262e8f08782",
    "v4b_checked_quotient/proof.json": "3baef468ed6d076f9f814caf4f732746670ed6140f9ad8e7fcaf85bb871d7465",
    "v4b_checked_quotient/evaluation_receipt.json": "0581fa3d87b7386ad60eb796b050da9db95ceca30d37f19713914926fab72d37",
    "v4b_checked_quotient/core_verification.json": "bd2b2149fc3d1616c112106d3c0f4646ae1ad03b5bbd8de794686fe48c327dae",
    "v4b_checked_quotient/native_verification.json": "87706c8c62e66b81888d0c61d1829e73cbc15b1a25aeeb174831e0c977c6dc3d",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_bytes())


def unpack(value):
    if value.get("structuredContent"):
        return value["structuredContent"]
    if "content" in value and isinstance(value["content"], list):
        return json.loads(next(item["text"] for item in value["content"] if item["type"] == "text"))
    return value


def signed(raw: int) -> int:
    assert type(raw) is int and 0 <= raw < U
    return raw if raw < U // 2 else raw - U


def original_oracle(raw_bias: int, raw_delta: int) -> int:
    bias, delta = signed(raw_bias), signed(raw_delta)
    if abs(bias) > L or delta == 0 or delta % 256:
        return INVALID
    result = bias + delta // 256
    return result + L if abs(result) <= L else INVALID


def checked_quotient_oracle(raw_bias: int, raw_delta: int, quotient: int) -> int:
    assert type(quotient) is int and 0 <= quotient < U
    delta = signed(raw_delta)
    # Ordinary, unbounded integer multiplication is intentionally independent
    # of the implementation's wrapped multiplication plus separate range guard.
    if quotient > 2 * L or quotient * 256 != abs(delta):
        return INVALID
    return original_oracle(raw_bias, raw_delta)


def reconstruct(base: Path, name: str, expected_ref: dict, destination: str) -> dict:
    folder = base / "readback" / name
    index = read_json(folder / "INDEX.json")
    assert index["artifact"] == expected_ref
    parts, cursor, page_audit, failures = [], None, [], []
    for page in range(index["pages"]):
        request = read_json(folder / f"page_{page}_request.json")
        result = read_json(folder / f"page_{page}_result.json")
        assert request["artifact"] == expected_ref and request["catalog_sha256"] == CATALOG
        assert request.get("cursor") == cursor and request["max_bytes"] == 65536
        assert result["artifact"] == expected_ref and result["encoding"] == index["encoding"]
        response_paths = sorted(folder.glob(f"page_{page}_response*.json"))
        accepted, synchronous = [], []
        for path in response_paths:
            response = unpack(read_json(path))
            if response.get("status") == "accepted":
                accepted.append(response["operation"])
            elif response.get("status") == "completed":
                synchronous.append((path, response))
            elif response.get("error_code"):
                failures.append({"path": str(path.relative_to(base)), "error_code": response["error_code"]})
        assert len(accepted) + len(synchronous) == 1, (name, page, "one actual completed response path required")
        if accepted:
            job = accepted[0]
            worker = read_json(folder / f"page_{page}_worker_report.json")
            assert worker["complete"] is True and worker["response"]["status"] == "completed"
            assert worker["response"]["result"] == result
            for key, value in INSTALLATION.items():
                assert worker[key] == value
            segments = {}
            for path in sorted(folder.glob(f"page_{page}_stdout_*.json")):
                response = unpack(read_json(path))
                if response.get("error_code"):
                    failures.append({"path": str(path.relative_to(base)), "error_code": response["error_code"]})
                    continue
                assert response["job_id"] == job["job_id"]
                assert response["stderr"]["size"] == 0
                segment = response["stdout"]
                if segment["size"] == 0:
                    continue
                offset = segment["offset"]
                if offset in segments:
                    assert segments[offset] == segment, "conflicting bytes at the same offset"
                segments[offset] = segment
            offset, stream, total = 0, bytearray(), None
            for position, segment in sorted(segments.items()):
                assert position == offset
                data = bytes.fromhex(segment["bytes_hex"])
                assert segment["next_offset"] == position + len(data)
                if total is None:
                    total = segment["size"]
                assert total == segment["size"]
                stream.extend(data)
                offset = segment["next_offset"]
            assert offset == total and segments[max(segments)]["eof"] is True
            assert json.loads(stream) == worker
            page_audit.append({"page": page, "mode": "accepted_job_then_complete_stream", "job_id": job["job_id"], "worker_report_bytes": len(stream), "worker_report_sha256": sha(stream)})
        else:
            path, response = synchronous[0]
            assert response["contract_version"] == "hepta.hia.agent-native.v1"
            assert response["result"] == result
            assert not (folder / f"page_{page}_worker_report.json").exists()
            assert not list(folder.glob(f"page_{page}_stdout_*.json"))
            page_audit.append({"page": page, "mode": "direct_completed_response", "request_id": response["request_id"], "response_path": str(path.relative_to(base)), "response_sha256": sha(path.read_bytes()), "background_job_observed": False})
        parts.append(result["content"].encode() if result["encoding"] == "utf8" else base64.b64decode(result["content"], validate=True))
        cursor = result["next_cursor"]
        assert (cursor is None) == (page == index["pages"] - 1)
    data = b"".join(parts)
    assert sha(data) == expected_ref["sha256"], (name, "whole artifact digest mismatch")
    output = base / "v4b_checked_quotient" / destination
    if output.exists():
        assert output.read_bytes() == data
    else:
        output.write_bytes(data)
    return {"artifact": expected_ref, "bytes": len(data), "pages": len(parts), "page_streams": page_audit, "preserved_transport_failures": failures}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    base, artifacts = args.base, {}
    data_dir = base / "v4b_checked_quotient"
    for relative, expected in HASHES.items():
        data = (base / relative).read_bytes()
        assert sha(data) == expected, relative
        artifacts[relative] = {"sha256": expected, "bytes": len(data)}
    receipt = read_json(data_dir / "evaluation_receipt.json")
    readbacks = {
        "measurements": reconstruct(base, "measurements", receipt["measurements"], "measurements.json"),
        "cost_ledger": reconstruct(base, "cost_ledger", receipt["full_cost_ledger"], "full_cost_ledger.json"),
    }
    for name, reference in zip(["core_verification", "native_verification"], receipt["verification_receipts"]):
        readbacks[name] = reconstruct(base, name, reference, name + ".json")
    measurements = read_json(data_dir / "measurements.json")
    core = read_json(data_dir / "core.json")
    proof = read_json(data_dir / "proof.json")
    build = read_json(data_dir / "build.json")
    context = read_json(data_dir / "context.json")
    objective = read_json(base / "retained_objective.json")
    workload = read_json(data_dir / "workload_checked_quotient_v4b.json")
    original = read_json(base / "retained_workload.json")
    oracle_record = read_json(data_dir / "ORACLE_CASES_DECIMAL.json")
    assert objective["required_claims"] == ["core_admission", "encoding_check", "lowering_refinement"]
    assert objective["metric"] == "artifact_bytes" and objective["allow_unchanged"] is True
    assert objective["min_improvement_ratio"] == 0 and objective["require_net_benefit"] is False
    assert context["objective"]["sha256"] == HASHES["retained_objective.json"]
    assert context["workload"]["sha256"] == HASHES["v4b_checked_quotient/workload_checked_quotient_v4b.json"]
    assert context["context_is_execution_authority"] is False
    assert receipt["outcome"] == "unchanged" and receipt["adopted"] is False
    assert receipt["net_optimization_benefit_proved"] is False
    assert receipt["planned_workload_complete"] is True and receipt["report_complete"] is True
    assert receipt["termination_confirmed"] is True
    assert receipt["baseline_artifact"] == receipt["candidate_artifact"] == build["native_artifact"]
    assert receipt["baseline_core_sha256"] == receipt["candidate_core_sha256"] == build["core_sha256"]
    assert receipt["context"] == build["context"] == measurements["context"]
    import_request = read_json(base / "bias4b_import_request.raw.json")
    import_result = read_json(base / "bias4b_import_terminal.raw.json")["response"]["result"]
    emit_request = read_json(base / "bias4b_emit_request.raw.json")
    evaluate_request = read_json(base / "bias4b_evaluate_request.raw.json")
    assert import_request["change"]["kind"] == "import" and import_request["change"]["format"] == "hia-asm.v1"
    assert import_request["change"]["source"]["sha256"] == HASHES["v4b_checked_quotient/sequence_bias_checked_quotient_v4b.hepta"]
    assert import_result["candidate"] == emit_request["candidate"] == build["candidate"]
    assert import_result["core_admitted"] is True and import_result["adopted"] is False
    assert emit_request["codegen"] == build["codegen"] and emit_request["codegen"]["kind"] == "canonical"
    assert emit_request["output_kind"] == build["output_kind"] == "shared"
    for request in [import_request, emit_request, evaluate_request]:
        assert request["context"] == receipt["context"] and request["catalog_sha256"] == CATALOG
    assert evaluate_request["baseline_artifact"] == evaluate_request["candidate_artifact"] == build["native_artifact"]
    assert evaluate_request["build_receipt"] == receipt["build_receipt"]
    assert evaluate_request["verification_receipts"] == receipt["verification_receipts"]
    assert build["native_build"]["claims"]["fallback_used"] is False
    assert build["native_build"]["claims"]["direct_machine_code"] is True
    for obj in [receipt, build, context]:
        assert obj["installation"] == INSTALLATION
    assert measurements["objective"] == context["objective"]
    assert measurements["workload"] == context["workload"]
    assert measurements["universal_equivalence_or_native_refinement_proved"] is False
    assert measurements["baseline_artifact"] == measurements["candidate_artifact"] == build["native_artifact"]
    assert measurements["baseline_value"] == measurements["candidate_value"] == "13712"
    assert measurements["improvement_ratio"] == 0
    assert measurements["outcome"] == "unchanged" and measurements["planned_workload_complete"] is True
    final_status = unpack(read_json(base / "bias4b_evaluate_final_status.raw.json"))
    assert final_status["job_id"] == "1a2d20b5dac-5600-13c1" and final_status["exit_code"] == 0
    assert final_status["state"] == "succeeded" and final_status["automatic_retry"] is False
    assert final_status["output_complete"] is True and final_status["output_durable"] is True
    assert not any(final_status["log_truncated"].values())
    assert final_status["cancelled"] is False and final_status["timed_out"] is False
    assert len(core["functions"]) == 1
    fn = core["functions"][0]
    assert fn["name"] == "bias_q" and fn["returns"] == ["u64"]
    assert [p["type"] for p in fn["params"]] == ["u64"] * 3
    assert len(fn["blocks"]) == 1 and len(fn["blocks"][0]["ops"]) == 34
    assert proof["outcome"] == "proved" and proof["deadline_met"] is True
    assert proof["method"] == "independent_safe_core_machine_validation"
    assert proof["service_profile"] == "hia.agent.safe-core.scalar-supplied-elf.x86_64.v1"
    assert proof["proof_binding"]["execution_authority_granted"] is False
    assert proof["proof_binding"]["global_safety_proved"] is False
    assert proof["proof_binding"]["profile"] == {"id": "hia-validation-v1", "sha256": "df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b"}
    assert proof["artifact_binding"]["native_artifact"] == build["native_artifact"]
    assert proof["artifact_binding"]["object_artifact"] == build["object_artifact"]
    assert proof["artifact_binding"]["candidate_core_sha256"] == build["core_sha256"]
    assert proof["validation"]["limits"]["operations"] == 64
    assert proof["validation"]["limits"]["blocks"] == 16
    assert proof["validation"]["ok"] is True and proof["validation"]["complete"] is True
    assert proof["validation"]["checker"]["producer_reemission_used"] is False
    assert len(proof["queries"]) == len(proof["validation"]["obligations"]) == 5
    query_results = []
    for i, (query, obligation) in enumerate(zip(proof["queries"], proof["validation"]["obligations"])):
        raw = (data_dir / f"query_{i}.smt2").read_bytes()
        assert sha(raw) == query["sha256"] == query["artifact"]["sha256"] == obligation["query_sha256"]
        assert query["name"] == obligation["query_file"]
        assert obligation["result"] == obligation["expected"] == ("sat" if i == 0 else "unsat")
        assert obligation["reason_unknown"] is None
        query_results.append({"name": obligation["name"], "sha256": sha(raw), "bytes": len(raw), "result": obligation["result"]})
    actual_claims = {}
    for name in ["core", "native"]:
        worker = read_json(base / f"bias4b_{name}_terminal.raw.json")
        verification = read_json(data_dir / f"{name}_verification.json")
        assert worker["complete"] is True and worker["response"]["status"] == "completed"
        assert verification["checks"] == worker["response"]["result"]["checks"]
        assert verification["context"] == receipt["context"] and verification["installation"] == INSTALLATION
        for key, value in INSTALLATION.items():
            assert worker[key] == value
        assert worker["response"]["result"]["verification_receipt"] in receipt["verification_receipts"]
        for check in worker["response"]["result"]["checks"]:
            assert check["claim"] not in actual_claims
            assert check["subject"]["context"] == receipt["context"]
            assert check["subject"]["candidate"] == build["candidate"]
            assert check["subject"]["candidate_core_sha256"] == build["core_sha256"]
            assert check["profile"] == check["validator"] == proof["proof_binding"]["profile"]
            assert check["execution_authority_granted"] is False and check["global_safety_proved"] is False
            if name == "native":
                assert check["subject"]["native_artifact"] == build["native_artifact"]
                assert check["subject"]["build_receipt"] == receipt["build_receipt"]
            actual_claims[check["claim"]] = check["status"]
    assert actual_claims == {c: "proved" for c in objective["required_claims"]}

    cases, old_cases = workload["cases"], original["cases"]
    assert len(cases) == len(measurements["observations"]) == 485
    assert len(old_cases) == 421
    assert workload["warmup_iterations"] == 0 and workload["repetitions"] == 1
    assert len({tuple(c["arguments"]) for c in cases}) == 485
    native_totals, rows, kinds = {}, [], Counter()
    for i, (case, observed, recorded) in enumerate(zip(cases, measurements["observations"], oracle_record["rows"])):
        arguments = case["arguments"]
        expected = checked_quotient_oracle(*arguments)
        assert observed["index"] == i and observed["function"] == case["function"] == "bias_q"
        assert observed["arguments"] == arguments
        assert case["expected"] == {"status": "returned", "values": [expected]}
        assert recorded["index"] == i and list(map(int, recorded["arguments_decimal"])) == arguments
        assert int(recorded["expected_decimal"]) == expected
        if i < 421:
            assert recorded["original_index"] == i and recorded["kind"] == "prepared_original_case"
            assert arguments[:2] == old_cases[i]["arguments"]
            assert arguments[2] == abs(signed(arguments[1])) // 256
            assert old_cases[i]["expected"] == case["expected"]
            assert expected == original_oracle(*old_cases[i]["arguments"])
        else:
            assert expected == INVALID
            assert original_oracle(*arguments[:2]) != INVALID
            assert arguments[2] != abs(signed(arguments[1])) // 256
            assert arguments[:2] == old_cases[recorded["original_index"]]["arguments"]
            correct_quotient = abs(signed(arguments[1])) // 256
            wrong_quotients = {"one_too_small": correct_quotient - 1, "one_too_large": correct_quotient + 1, "wrapping_multiply_alias": correct_quotient + (1 << 56), "maximum_u64": INVALID}
            assert arguments[2] == wrong_quotients[recorded["kind"]]
            if recorded["kind"] == "wrapping_multiply_alias":
                assert (arguments[2] * 256) % U == abs(signed(arguments[1]))
                assert arguments[2] > 2 * L
        kinds[recorded["kind"]] += 1
        for side in ["baseline", "candidate"]:
            native, vm = observed[side + "_native"], observed[side + "_vm"]
            assert native["status"] == vm["status"] == "returned"
            assert native["values"] == vm["values"] == [expected]
            assert native["mismatch"] is False and int(native["elapsed_ns"]) >= 0
            ledger = vm["ledger"]
            assert ledger["program_sha256"] == ledger["input_sha256"] == build["core_sha256"]
            assert ledger["function"] == "bias_q" and ledger["word_bits"] == 64
            assert ledger["result"] == expected and ledger["values"] == [expected]
            assert ledger["status"] == "returned" and ledger["source_used"] is False
            assert ledger["steps"] == 36 and all(v == 0 for v in ledger["resources"].values())
            assert ledger["claims"] == {"backend_refinement_proved": False, "finite_core_execution": True, "whole_language_soundness_proved": False}
        rows.append({"index": i, "kind": recorded["kind"], "original_index": recorded.get("original_index"), "arguments_decimal": list(map(str, arguments)), "expected_decimal": str(expected), "baseline_native_decimal": str(observed["baseline_native"]["values"][0]), "candidate_native_decimal": str(observed["candidate_native"]["values"][0]), "baseline_vm_decimal": str(observed["baseline_vm"]["values"][0]), "candidate_vm_decimal": str(observed["candidate_vm"]["values"][0]), "semantic_result": "update" if expected != INVALID else "rejected_sentinel", "all_equal": True})
    for side in ["baseline", "candidate"]:
        run = measurements["native_runs"][side]
        normal, report = run["normal"], run["normal"]["report"]
        assert normal["started"] is True and normal["returncode"] == 0 and normal["status"] == "returned"
        assert normal["termination_confirmed"] is True
        assert normal["stderr_sha256"] == sha(b"") and run["traps"] == []
        assert report["complete"] is True and report["artifact_sha256"] == build["native_artifact"]["sha256"]
        assert report["planned_cases"] == report["completed_cases"] == report["measured_calls"] == 485
        assert report["warmup"] == 0 and report["repetitions"] == 1
        assert report["observations"] == [o[side + "_native"] for o in measurements["observations"]]
        canonical_stdout = (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode()
        assert sha(canonical_stdout) == normal["stdout_sha256"]
        assert int(report["total_native_ns"]) == sum(int(o["elapsed_ns"]) for o in report["observations"])
        assert int(run["total_native_ns"]) == int(report["total_native_ns"])
        reference = measurements["reference_runs"][side]
        vm_report = reference["report"]
        assert reference["started"] is True and reference["returncode"] == 0 and reference["status"] == "returned"
        assert reference["termination_confirmed"] is True and reference["stderr_sha256"] == sha(b"")
        assert vm_report["complete"] is True and vm_report["native_code_executed"] is False
        assert vm_report["completed_cases"] == vm_report["planned_cases"] == 485
        assert vm_report["warmup"] == 0 and vm_report["repetitions"] == 1
        assert vm_report["artifact_sha256"] == build["core_sha256"]
        assert vm_report["observations"] == [o[side + "_vm"] for o in measurements["observations"]]
        canonical_vm_stdout = (json.dumps(vm_report, sort_keys=True, separators=(",", ":")) + "\n").encode()
        assert sha(canonical_vm_stdout) == reference["stdout_sha256"]
        native_totals[side] = {"calls": 485, "total_call_ns_decimal": report["total_native_ns"], "subprocess_wall_ns_decimal": normal["wall_ns"], "stdout_sha256": normal["stdout_sha256"]}
    updates = sum(row["semantic_result"] == "update" for row in rows)
    assert updates == 16
    assert sum(row["semantic_result"] == "rejected_sentinel" for row in rows) == 469
    assert kinds == Counter({"prepared_original_case": 421, "one_too_small": 16, "one_too_large": 16, "wrapping_multiply_alias": 16, "maximum_u64": 16})
    accepted_original_indices = {i for i, case in enumerate(old_cases) if original_oracle(*case["arguments"]) != INVALID}
    for kind in ["one_too_small", "one_too_large", "wrapping_multiply_alias", "maximum_u64"]:
        assert {row["original_index"] for row in rows if row["kind"] == kind} == accepted_original_indices
    summary = {"schema": "hepta.sequence-bias-independent-readback-review.v1", "status": "passed", "artifact_bytes_verified": artifacts, "readbacks": readbacks, "context": receipt["context"], "claims": actual_claims, "solver": proof["solver"], "query_results": query_results, "source_operations": 34, "profile_operation_limit": 64, "unique_cases": 485, "original_cases": 421, "additional_wrong_quotient_cases": 64, "case_kinds": dict(kinds), "accepted_update_cases": updates, "rejected_sentinel_cases": 469, "native_calls_total": 970, "vm_executions_total": 970, "per_value_observations_checked": 1940, "duplicated_report_entries_not_counted_again": True, "native_totals": native_totals, "candidate_equals_baseline": True, "outcome": "unchanged", "adopted": False, "old_two_input_conversion_qualified": False, "new_three_input_checked_abi_qualified": True, "performance_improvement_claimed": False, "production_owner_integrated": False, "scope": "Retained artifact integrity and per-value numerical audit; formal lowering result is the recorded independent HIA checker result with its original assumptions."}
    (base / "INDEPENDENT_VALUE_AUDIT.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    (base / "INDEPENDENT_VALUE_ROWS.json").write_text(json.dumps({"schema": "hepta.sequence-bias-readback-values.v1", "rows": rows}, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: summary[k] for k in ["status", "unique_cases", "accepted_update_cases", "rejected_sentinel_cases", "native_calls_total", "vm_executions_total", "per_value_observations_checked", "old_two_input_conversion_qualified", "new_three_input_checked_abi_qualified"]}))


if __name__ == "__main__":
    main()
