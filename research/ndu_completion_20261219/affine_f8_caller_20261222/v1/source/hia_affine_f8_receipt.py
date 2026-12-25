"""Saved-query custody for conditional full f8; never grants production admission."""
from hashlib import sha256
import json
from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_call_evidence import FIXED
from .hia_affine_f8_binding import PROFILE,SCHEMA,LIMITS,START,END,TEXT_SHA,CALLS,CALLEES
from .hia_affine_f8_proof import OBLIGATIONS,PROOF_LIMITS
from .hia_affine_f8_evidence import F7_SOURCE_FREEZE,METADATA


def check_f8_receipt(report,read_query):
    require(type(report) is dict and report.get("schema") == SCHEMA
            and report.get("profile") == PROFILE,"f8 receipt scope")
    for key in ("whole_affine_lowering_refinement","hardware_ISA_proved",
                "production_adopted","serialized_receipt_authorizes_execution"):
        require(report.get(key) is False,"f8 receipt must not promote:"+key)
    require(report["limits"] == {"model":LIMITS,"proof":PROOF_LIMITS}
            and report["callee_frame_contracts_are_premises"] is True,"f8 conditional fixed profile")
    require("The full fixed text is IMMUTABLE and DISJOINT from writable result and the complete 12288-byte combined stack."
            in report["assumptions"],"f8 explicit immutable/separated code premise")
    subject = report["subject"]
    require(subject["function"] == "f8" and subject["range"] == [START,END]
            and subject["local_text_sha256"] == TEXT_SHA and subject["call_sites"] == list(CALLS)
            and subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_image_sha256"] == PINS["image"][1],"f8 exact full subject")
    rows = report["obligations"]
    require(type(rows) is list and len(rows) <= len(OBLIGATIONS),"f8 ordered query prefix")
    for i,(row,(name,expected)) in enumerate(zip(rows,OBLIGATIONS)):
        filename = "f8-"+str(i).zfill(2)+"-"+name+".smt2"
        require(row["function"] == "f8" and row["name"] == name
                and row["expected"] == expected and row["query_file"] == filename,"f8 obligation identity")
        raw = read_query(filename)
        require(type(raw) is bytes and len(raw) == row["query_bytes"] <= PROOF_LIMITS["query_bytes_each"]
                and sha256(raw).hexdigest() == row["query_sha256"],"f8 exact query bytes")
        if row.get("returned") is True:
            saved = read_query(filename+".result.json")
            require(type(saved) is bytes and json.loads(saved) == row,"f8 separate complete result bytes")
    if report.get("complete") is True:
        require(report["status"] == "smt_validated_full_f8_conditional_model"
                and report["full_function_in_python_models"] is True
                and report["first_error"] is None and len(rows) == 5,"f8 complete five-query evidence")
        require(all(r.get("started") is True and r.get("returned") is True
                    and r.get("result") == r["expected"] for r in rows),"f8 actual complete outcomes")
        callee = report["retained_callee_contracts"]
        leaf,full = callee["f6"],callee["f7"]
        require(callee["status"] == "retained_f6_and_full_f7_conditional_contracts"
                and callee["files"] == 58 and callee["bytes"] == leaf["bytes"]+full["bytes"]
                and callee["new_callee_solver_checks"] == 0 and callee["whole_affine_proved"] is False
                and callee["canonical_core_sha256"] == subject["canonical_core_sha256"]
                and callee["solver"] == report["solver"],"f8 complete retained callee join")
        require(leaf["status"] == "retained_local_model_evidence"
                and leaf["files"] == 33 and leaf["bytes"] == 128365
                and leaf["new_leaf_solver_calls"] == 0 and leaf["whole_affine_proved"] is False
                and leaf["local_proof_sha256"] == FIXED["LOCAL_PROOF.json"][1]
                and leaf["qualification_result_sha256"] == FIXED["RESULT.json"][1]
                and leaf["manifest_sha256"] == FIXED["OUTPUT_MANIFEST.json"][1]
                and leaf["canonical_core_sha256"] == subject["canonical_core_sha256"]
                and leaf["solver"] == report["solver"],"f8 retained exact f6 leaf facts")
        require(full["status"] == "retained_full_f7_conditional_model_contract"
                and full["files"] == 25 and 0 < full["bytes"] <= 33554432
                and full["new_callee_solver_checks"] == 0 and full["whole_affine_proved"] is False
                and full["expected_source_freeze"] == F7_SOURCE_FREEZE
                and full["combined_child_stack_bytes"] == 8192
                and set(full["metadata_pins"]) == METADATA
                and full["transitive_f6"] == leaf
                and full["canonical_core_sha256"] == subject["canonical_core_sha256"]
                and full["solver"] == report["solver"],"f8 retained exact full-f7 facts")
        decoded,counts = report["decode"],report["counts"]
        expected = {str(s["pc"]):CALLEES[s["callee"]]["range"][0] for s in CALLS}
        require(decoded["complete"] is True and decoded["returned_instructions"] == 495
                and {str(k):v for k,v in decoded["call_sites"].items()} == expected
                and counts["core"]["complete"] is True
                and counts["frame_validation"]["ordinary_frame_writes"] == [1,4]
                and counts["frame_validation"]["child_private_reallocation"] is False
                and counts["maximum_parent_stack_bytes"] <= LIMITS["private_parent_stack_bytes"]
                and counts["summaries"]["attempted"] == counts["summaries"]["completed"]
                and counts["child_machine_instructions_executed"] == counts["new_callee_solver_checks"] == 0,
                "f8 complete CFG/frame and honest summary work")
    else:
        require(report.get("full_function_in_python_models") is False,"f8 incomplete cannot pass")
    return {"custody_checked":True,"scope":"complete original f8 conditional Python-model composition",
            "whole_affine_proved":False,"execution_or_adoption_authorized":False}
