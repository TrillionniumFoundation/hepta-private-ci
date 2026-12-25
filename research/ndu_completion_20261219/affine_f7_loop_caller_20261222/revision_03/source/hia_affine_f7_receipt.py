"""Saved-query custody for complete conditional f7; no public admission authority."""
from hashlib import sha256
import json
from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_call_evidence import FIXED
from .hia_affine_f7_binding import PROFILE,SCHEMA,LIMITS,START,END,TEXT_SHA,CALLS
from .hia_affine_f7_proof import OBLIGATIONS,PROOF_LIMITS
from .hia_affine_f7_dag import SERIALIZATION_PROFILE,DAG_LIMITS


def check_f7_receipt(report,read_query):
    require(type(report) is dict and report.get("schema") == SCHEMA
            and report.get("profile") == PROFILE,"f7 receipt scope")
    for key in ("whole_affine_lowering_refinement","hardware_ISA_proved",
                "production_adopted","serialized_receipt_authorizes_execution"):
        require(report.get(key) is False,"f7 receipt must not promote:"+key)
    require(report["limits"] == {"model":LIMITS,"proof":PROOF_LIMITS}
            and report["callee_frame_contracts_are_premises"] is True,"f7 conditional fixed profile")
    require("The full fixed text is IMMUTABLE and DISJOINT from writable result and the complete 8192-byte combined stack."
            in report["assumptions"],"f7 explicit immutable/separated code premise")
    subject = report["subject"]
    require(subject["function"] == "f7" and subject["range"] == [START,END]
            and subject["local_text_sha256"] == TEXT_SHA and subject["call_sites"] == list(CALLS)
            and subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_image_sha256"] == PINS["image"][1],"f7 exact full subject")
    rows = report["obligations"]
    require(type(rows) is list and len(rows) <= len(OBLIGATIONS),"f7 ordered query prefix")
    for i,(row,(name,expected)) in enumerate(zip(rows,OBLIGATIONS)):
        filename = "f7-"+str(i).zfill(2)+"-"+name+".smt2"
        require(row["function"] == "f7" and row["name"] == name
                and row["expected"] == expected and row["query_file"] == filename,"f7 obligation identity")
        raw = read_query(filename)
        require(type(raw) is bytes and len(raw) == row["query_bytes"] <= PROOF_LIMITS["query_bytes_each"]
                and sha256(raw).hexdigest() == row["query_sha256"],"f7 exact query bytes")
        if row.get("returned") is True:
            encoding = row["serialization"]
            require(encoding["profile"] == SERIALIZATION_PROFILE
                    and encoding["limits"] == DAG_LIMITS and encoding["complete"] is True
                    and encoding["parser_calls"] == 1 and encoding["parser_returned"] is True
                    and encoding["solver_assertions_equal"] is True
                    and encoding["roundtrip_equal_assertions"] == encoding["assertions"]
                    == len(encoding["original_assertion_sha256"])
                    and encoding["query_bytes"] == len(raw)
                    and encoding["additional_free_constants"] == 0
                    and encoding["rewritten_or_simplified_assertions"] == 0
                    and encoding["extra_solver_checks"] == 0,
                    "f7 exact saved-to-checked DAG roundtrip")
            saved = read_query(filename+".result.json")
            require(type(saved) is bytes and json.loads(saved) == row,"f7 separate complete result bytes")
    if report.get("complete") is True:
        require(report["status"] == "smt_validated_full_f7_conditional_model"
                and report["full_function_in_python_models"] is True
                and report["first_error"] is None and len(rows) == 7,"f7 complete seven-query evidence")
        require(all(r.get("started") is True and r.get("returned") is True
                    and r.get("result") == r["expected"] for r in rows),"f7 actual complete outcomes")
        callee = report["retained_callee_contracts"]
        require(callee["status"] == "retained_local_model_evidence"
                and callee["files"] == 33 and callee["bytes"] == 128365
                and callee["new_leaf_solver_calls"] == 0 and callee["whole_affine_proved"] is False
                and callee["local_proof_sha256"] == FIXED["LOCAL_PROOF.json"][1]
                and callee["qualification_result_sha256"] == FIXED["RESULT.json"][1]
                and callee["manifest_sha256"] == FIXED["OUTPUT_MANIFEST.json"][1]
                and callee["canonical_core_sha256"] == subject["canonical_core_sha256"]
                and callee["solver"] == report["solver"],"f7 retained exact f6 leaf facts")
        decoded,counts = report["decode"],report["counts"]
        require(decoded["complete"] is True and decoded["returned_instructions"] == 435
                and {str(k):v for k,v in decoded["call_sites"].items()} == {"572":12809}
                and {str(k):v for k,v in decoded["backedges"].items()} == {"699":272,"1177":704}
                and counts["core"]["complete"] is True and counts["f6_core_model"]["complete"] is True
                and counts["frame_validation"]["ordinary_frame_writes"] == [1,4]
                and counts["frame_validation"]["child_private_reallocation"] is False
                and counts["maximum_parent_stack_bytes"] <= LIMITS["private_parent_stack_bytes"]
                and counts["summaries"]["attempted"] == counts["summaries"]["completed"]
                and counts["child_machine_instructions_executed"] == counts["old_callee_solver_replays"] == 0
                and counts["new_f6_core_lemma_queries"] == 1,"f7 full models and honest summary work")
        require(counts["maximum_high_backedges"] <= LIMITS["high_backedges"]
                and counts["maximum_low_backedges"] <= LIMITS["low_backedges"]
                and counts["machine_extra_invariant_word_reads"] == 3*counts["machine_header_observations"],
                "f7 bounded loops and observer work")
    else:
        require(report.get("full_function_in_python_models") is False,"f7 incomplete cannot pass")
    return {"custody_checked":True,"scope":"full f7 conditional Python-model composition plus f6 source jam lemma",
            "whole_affine_proved":False,"execution_or_adoption_authorized":False}
