"""Saved query custody; no new service, owner or production claim."""
from hashlib import sha256
from .hia_safe_core import ARTIFACT_OBLIGATIONS, require
from .hia_affine_leaf_binding import PINS
from .hia_affine_call_binding import PROFILE, SCHEMA, SPECS, LIMITS
from .hia_affine_call_evidence import FIXED


def check_call_receipt(report, read_query):
    require(type(report) is dict and report.get("schema") == SCHEMA
            and report.get("profile") == PROFILE, "conditional call receipt scope")
    for key in ("whole_affine_lowering_refinement","machine_checked_hardware_ISA_refinement",
                "production_adoption_authority","serialized_receipt_authorizes_execution"):
        require(report.get(key) is False, "conditional receipt must not promote "+key)
    require(report["limits"] == LIMITS, "conditional call limits")
    require("The complete fixed text is IMMUTABLE and DISJOINT from every writable caller/child stack byte."
            in report["assumptions"], "immutable/disjoint text premise must remain explicit")
    subject = report["subject"]
    require(subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_flat_image_sha256"] == PINS["image"][1]
            and subject["call_sites"] == [s["id"] for s in SPECS],
            "conditional call receipt subject")
    expected = [(s["id"],name,answer) for s in SPECS for name,answer in ARTIFACT_OBLIGATIONS]
    rows = report["obligations"]
    require(type(rows) is list and len(rows) <= 15, "conditional query prefix")
    for i,(row,(site,name,answer)) in enumerate(zip(rows,expected)):
        require(row["site"] == site and row["name"] == name and row["expected"] == answer,
                "conditional query order")
        filename = site+"-"+str(i%5).zfill(2)+"-"+name+".smt2"
        require(row["query_file"] == filename, "conditional query file identity")
        raw = read_query(filename)
        require(type(raw) is bytes and len(raw) == row["query_bytes"] <= 1048576
                and sha256(raw).hexdigest() == row["query_sha256"],
                "conditional retained query bytes")
    if report.get("complete") is True:
        require(report.get("status") == "smt_validated_conditional_calls"
                and report.get("conditional_ok") is True and report.get("first_error") is None
                and len(rows) == 15 and len(report["capsules"]) == 3,
                "complete conditional evidence")
        require(all(r.get("started") is True and r.get("returned") is True
                    and r.get("result") == r["expected"] for r in rows),
                "complete conditional query outcomes")
        require([r["id"] for r in report["capsules"]] == [s["id"] for s in SPECS]
                and all(r["completed"] is True for r in report["capsules"]),
                "complete conditional capsule inventory")
        evidence = report["callee_evidence"]
        require(evidence["status"] == "retained_local_model_evidence"
                and evidence["local_proof_sha256"] == FIXED["LOCAL_PROOF.json"][1]
                and evidence["qualification_result_sha256"] == FIXED["RESULT.json"][1]
                and evidence["manifest_sha256"] == FIXED["OUTPUT_MANIFEST.json"][1]
                and evidence["files"] == 33 and evidence["bytes"] == 128365
                and evidence["leaf_query_count"] == 15 and evidence["new_leaf_solver_calls"] == 0,
                "saved leaf proof custody")
    else:
        require(report.get("conditional_ok") is False, "partial cannot pass")
    return {"custody_checked":True,"callee_scope":"retained local model only",
            "whole_affine_proved":False,"execution_or_adoption_authorized":False}


def retain_call_queries_in_existing_store(store, report, read_query):
    check_call_receipt(report,read_query)
    refs = []
    for row in report["obligations"]:
        raw = read_query(row["query_file"])
        ref = store.put(raw,"machine-validation-query")
        reread,_metadata = store.get(ref,kind="machine-validation-query")
        require(reread == raw, "existing query store readback")
        refs.append({"name":row["query_file"],"sha256":row["query_sha256"],"artifact":ref})
    return {"scope":PROFILE,"validation":report,"queries":refs,
            "lowering_refinement_satisfied":False,"production_adopted":False}
