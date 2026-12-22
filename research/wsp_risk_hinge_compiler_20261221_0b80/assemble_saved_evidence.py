"""Read already completed receipts only; no HIA, native, solver or model execution."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent

def unwrap(value):
    if value.get("structuredContent"):
        return value["structuredContent"]
    if "result" in value or "status" in value and "contract_version" in value:
        return value
    return json.loads(next(v["text"] for v in value["content"] if v["type"] == "text"))

def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    sources = [
        ("odd_v1", "odd_native_evidence_completed.json", "PROTOCOL_FROZEN.json", 38),
        ("odd_v2", "odd_v2_evidence_completed.json", "PROTOCOL_ODD_V2.json", 33),
        ("odd_v3", "odd_v3_evidence_recovered_1.json", "PROTOCOL_ODD_V3.json", 28),
    ]
    results = []
    dest = ROOT / "saved_evidence"
    dest.mkdir(exist_ok=True)
    for label, receipt, protocol, operations in sources:
        envelope = unwrap(json.loads((ROOT / "live" / receipt).read_bytes()))
        assert envelope["status"] == "completed"
        raw = envelope["result"]["content"].encode()
        assert hashlib.sha256(raw).hexdigest() == envelope["result"]["artifact"]["sha256"]
        evidence = json.loads(raw)
        validation = evidence["validation"]
        assert evidence["outcome"] == validation["status"] == "unknown"
        assert not validation["complete"] and not validation["ok"]
        assert len(validation["obligations"]) == 5
        assert [x["result"] for x in validation["obligations"]] == ["sat", "unsat", "unsat", "unsat", "unknown"]
        out = dest / (label + ".independent_evidence.json")
        out.write_bytes(raw)
        row = {
            "label": label,
            "operations": operations,
            "protocol": {"path": protocol, **pin(ROOT / protocol)},
            "actual_evidence": {"path": str(out.relative_to(ROOT)), **pin(out), "artifact": envelope["result"]["artifact"]},
            "candidate_core_sha256": validation["core_sha256"],
            "native_binding": evidence["artifact_binding"],
            "model_counts": validation["model_counts"],
            "checker_elapsed_seconds": validation["elapsed_seconds"],
            "obligations": validation["obligations"],
            "checker_source_identity": validation["source_identity"],
            "solver": validation["solver"],
            "scope": validation["property"],
            "assumptions": validation["assumptions"],
            "native_evaluate_requested": False,
            "new_native_calls": 0,
            "new_VM_calls": 0,
            "required_proof_satisfied": False,
            "query_artifacts": evidence["queries"],
            "query_raw_bytes_recovered": False,
        }
        results.append(row)
    first = json.loads((ROOT / "PROTOCOL_FROZEN.json").read_bytes())
    for name, expected in first["source_pins"].items():
        assert pin(ROOT / name) == expected, name
    summary = {
        "schema": "hepta.wsp.risk-atom-saved-evidence.v1",
        "status": "partial_functional_qualification_required_refinement_unknown",
        "source_pins_verified": len(first["source_pins"]),
        "odd_revisions": results,
        "bound_context": {"status": "operational_unknown", "request_key": "wsp0b80-risk-hinge-v1-bound-context", "host": "x230", "job_id": "1a29b836104-d253-7333", "replacement_allocated": False, "candidate_or_emit_or_evaluate_requested": False},
        "total_new_native_calls": 0,
        "total_new_VM_calls": 0,
        "total_new_model_forwards": 0,
        "total_new_fit_or_DP": 0,
        "production_adoptions": 0,
        "external_costs_complete": False,
        "full_search_cost_complete": False,
        "notes": ["Three final SMT read operations accepted then unknown; retained exact original identities, no replacement read.", "Checker unknown is a completed failed qualification outcome; the bound context and three read operations instead lack confirmed operational terminal states."]
    }
    (ROOT / "SAVED_EVIDENCE_SUMMARY.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"source_pins_verified": summary["source_pins_verified"], "revisions": [{"label": r["label"], "operations": r["operations"], "seconds": r["checker_elapsed_seconds"], "required_proof_satisfied": False} for r in results], "all_evaluations": 0}))

if __name__ == "__main__":
    main()
