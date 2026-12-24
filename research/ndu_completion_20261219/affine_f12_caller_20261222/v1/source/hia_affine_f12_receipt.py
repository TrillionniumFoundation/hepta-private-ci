"""Saved-query custody for conditional full f12; never grants production admission."""
from hashlib import sha256
import json
from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_f12_binding import PROFILE,SCHEMA,LIMITS,START,END,TEXT_SHA,CALLS,CALLEES
from .hia_affine_f12_proof import OBLIGATIONS,PROOF_LIMITS
from .hia_affine_f12_evidence import FIXED


def check_f12_receipt(report,read_query):
    require(type(report) is dict and report.get("schema") == SCHEMA
            and report.get("profile") == PROFILE,"f12 receipt scope")
    for key in ("whole_affine_lowering_refinement","hardware_ISA_proved",
                "production_adopted","serialized_receipt_authorizes_execution"):
        require(report.get(key) is False,"f12 receipt must not promote:"+key)
    require(report["limits"] == {"model":LIMITS,"proof":PROOF_LIMITS}
            and report["callee_frame_contracts_are_premises"] is True,"f12 conditional fixed profile")
    require("The full fixed text is IMMUTABLE and DISJOINT from writable result and the complete 8192-byte combined stack."
            in report["assumptions"],"f12 explicit immutable/separated code premise")
    subject = report["subject"]
    require(subject["function"] == "f12" and subject["range"] == [START,END]
            and subject["local_text_sha256"] == TEXT_SHA and subject["call_sites"] == list(CALLS)
            and subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_image_sha256"] == PINS["image"][1],"f12 exact full subject")
    rows = report["obligations"]
    require(type(rows) is list and len(rows) <= len(OBLIGATIONS),"f12 ordered query prefix")
    for i,(row,(name,expected)) in enumerate(zip(rows,OBLIGATIONS)):
        filename = "f12-"+str(i).zfill(2)+"-"+name+".smt2"
        require(row["function"] == "f12" and row["name"] == name
                and row["expected"] == expected and row["query_file"] == filename,"f12 obligation identity")
        raw = read_query(filename)
        require(type(raw) is bytes and len(raw) == row["query_bytes"] <= PROOF_LIMITS["query_bytes_each"]
                and sha256(raw).hexdigest() == row["query_sha256"],"f12 exact query bytes")
        if row.get("returned") is True:
            saved = read_query(filename+".result.json")
            require(type(saved) is bytes and json.loads(saved) == row,"f12 separate complete result bytes")
    if report.get("complete") is True:
        require(report["status"] == "smt_validated_full_f12_conditional_model"
                and report["full_function_in_python_models"] is True
                and report["first_error"] is None and len(rows) == 5,"f12 complete five-query evidence")
        require(all(r.get("started") is True and r.get("returned") is True
                    and r.get("result") == r["expected"] for r in rows),"f12 actual complete outcomes")
        callee = report["retained_callee_contracts"]
        require(callee["status"] == "retained_f10_f11_model_contracts" and callee["files"] == 56
                and callee["bytes"] == 2453066 and callee["new_callee_solver_checks"] == 0
                and callee["whole_affine_proved"] is False
                and callee["f10_proof_sha256"] == FIXED["F10_PROOF.json"][1]
                and callee["f10_result_sha256"] == FIXED["RESULT.json"][1]
                and callee["f10_manifest_sha256"] == FIXED["OUTPUT_MANIFEST.json"][1]
                and callee["canonical_core_sha256"] == subject["canonical_core_sha256"]
                and callee["solver"] == report["solver"],"f12 retained exact callee facts")
        decoded,counts = report["decode"],report["counts"]
        expected = {str(s["pc"]):CALLEES[s["callee"]]["range"][0] for s in CALLS}
        require(decoded["complete"] is True
                and {str(k):v for k,v in decoded["call_sites"].items()} == expected
                and counts["core"]["complete"] is True
                and counts["frame_validation"]["ordinary_frame_writes"] == [1,4]
                and counts["frame_validation"]["child_private_reallocation"] is False
                and counts["maximum_parent_stack_bytes"] <= LIMITS["private_parent_stack_bytes"]
                and counts["summaries"]["attempted"] == counts["summaries"]["completed"]
                and counts["child_machine_instructions_executed"] == counts["new_callee_solver_checks"] == 0,
                "f12 complete CFG/frame and honest summary work")
    else:
        require(report.get("full_function_in_python_models") is False,"f12 incomplete cannot pass")
    return {"custody_checked":True,"scope":"complete original f12 conditional Python-model composition",
            "whole_affine_proved":False,"execution_or_adoption_authorized":False}
