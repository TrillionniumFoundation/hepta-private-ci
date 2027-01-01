"""Verify retained service artifacts and summarize; never run model or native code."""
from pathlib import Path
import base64, hashlib, json

ROOT = Path(__file__).resolve().parent

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, path
    else:
        path.write_bytes(raw)

def document(path, value):
    save(path, (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False)+"\n").encode())

def main():
    manifest = []
    for source in sorted((ROOT / "retained_downloads").rglob("*.transport.json")):
        packet = json.loads(source.read_bytes())
        assert len(packet["parts"]) == packet["artifact_pages"]
        if packet["encoding"] == "utf8":
            raw = "".join(packet["parts"]).encode("utf-8")
        else:
            assert packet["encoding"] == "base64"
            raw = b"".join(base64.b64decode(part, validate=True) for part in packet["parts"])
        identity = pin(raw)
        assert identity["sha256"] == packet["artifact"]["sha256"], source
        relative = source.relative_to(ROOT / "retained_downloads").as_posix().removesuffix(".transport.json")
        name = relative.rsplit("/", 1)[-1]
        suffix = ".so" if name == "native" else ".o" if name == "object" else "" if name.endswith(".smt2") else ".json"
        destination = ROOT / "artifacts" / (relative+suffix)
        save(destination, raw)
        manifest.append({"path": destination.relative_to(ROOT).as_posix(), **identity, "service_artifact": packet["artifact"], "download_pages": packet["artifact_pages"]})
    chain = json.loads((ROOT / "RETAINED_CHAIN.private.json").read_bytes())
    summary = {"schema": "hepta.wsp.f64-native-primitives.qualification.v1", "kind": "functional_and_scoped_formal_qualification", "model_forward_calls": 0, "gradient_steps": 0, "production_adoptions": 0, "cases": {}, "total_native_calls": 0, "total_reference_VM_calls": 0}
    for kind, count in (("word",252),("extent",123)):
        directory = ROOT / "artifacts" / kind
        measurements = json.loads((directory / "measurements.json").read_bytes())
        cost = json.loads((directory / "cost_ledger.json").read_bytes())
        workload = json.loads((ROOT / (kind+".workload.json")).read_bytes())
        assert measurements["outcome"] == "unchanged" and measurements["planned_workload_complete"]
        assert measurements["planned_cases"] == len(measurements["observations"]) == count
        assert measurements["baseline_artifact"]["sha256"] == measurements["candidate_artifact"]["sha256"] == pin((directory / "native.so").read_bytes())["sha256"]
        runs = {}
        for role in ("baseline","candidate"):
            native = measurements["native_runs"][role]["normal"]
            reference = measurements["reference_runs"][role]
            for run in (native, reference):
                assert run["termination_confirmed"] and run["returncode"] == 0
                assert run["report"]["complete"]
                assert run["report"]["completed_cases"] == run["report"]["planned_cases"] == count
                assert len(run["report"]["observations"]) == count
            assert native["report"]["measured_calls"] == count and native["report"]["warmup"] == 0
            assert not measurements["native_runs"][role]["traps"]
            assert all(o["mismatch"] is False and o["status"] == "returned" for o in native["report"]["observations"])
            assert all(o["status"] == "returned" for o in reference["report"]["observations"])
            runs[role] = {"native_calls": count, "reference_VM_calls": count, "native_elapsed_ns_including_FFI": native["report"]["total_native_ns"], "native_child_wall_ns": native["wall_ns"], "VM_child_wall_ns": reference["wall_ns"], "native_mismatches": 0}
            summary["total_native_calls"] += count
            summary["total_reference_VM_calls"] += count
        cases = workload["cases"]
        assert len(cases) == count
        for index, observed in enumerate(measurements["observations"]):
            assert observed["index"] == index and observed["arguments"] == cases[index]["arguments"]
            expected = cases[index]["expected"]["values"]
            for role in ("baseline_native","baseline_vm","candidate_native","candidate_vm"):
                assert observed[role]["values"] == expected and observed[role]["status"] == "returned"
        proof = chain["proof_details"][kind]
        assert proof["outcome"] == "proved" and proof["deadline_met"]
        validation = proof["validation"]
        assert validation["complete"] and validation["ok"] and validation["checker"]["producer_reemission_used"] is False
        assert len(proof["queries"]) == len(validation["obligations"]) == 5
        # Retain full envelopes and the unmodified obligations, not a broader claim.
        document(directory / "independent_validation_report.json", proof)
        context_id = cost["context"]["id"]
        own_entries = [entry for entry in cost["entries"] if entry["context_id"] == context_id]
        cost_scoped = {key:value for key,value in cost.items() if key not in ("entries","unattributed_discovery_artifact_read_wall_ns")}
        cost_scoped.update(entries=own_entries, excluded_other_or_unscoped_entries=len(cost["entries"])-len(own_entries), scope_note="Only records explicitly bound to this exact context are listed. Historical unscoped totals are not this experiment's cost. External discovery/model costs remain null and incomplete; retrieval after evaluation is outside this ledger prefix.")
        document(directory / "context_cost_summary.json", cost_scoped)
        summary["cases"][kind] = {"planned_cases": count, "runs": runs, "core_sha256": validation["core_sha256"], "native_sha256": pin((directory / "native.so").read_bytes())["sha256"], "native_bytes": len((directory / "native.so").read_bytes()), "object_sha256": pin((directory / "object.o").read_bytes())["sha256"], "independent_validation_seconds": validation["elapsed_seconds"], "independent_validation_model_counts": validation["model_counts"], "scoped_claims": validation["claims"], "context_tool_wall_ns_before_evaluation": cost["context_tool_wall_ns_before_evaluation"], "evaluation_wall_ns_through_report": cost["evaluation_wall_ns_through_report"], "native_child_wall_ns": cost["native_child_wall_ns"], "external_costs_complete": cost["external_costs_complete"], "full_search_cost_complete": cost["full_search_cost_complete"], "net_optimization_benefit_proved": False, "metric": measurements["metric"], "improvement_ratio": measurements["improvement_ratio"]}
    document(ROOT / "ARTIFACT_MANIFEST.json", manifest)
    document(ROOT / "QUALIFICATION_SUMMARY.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
