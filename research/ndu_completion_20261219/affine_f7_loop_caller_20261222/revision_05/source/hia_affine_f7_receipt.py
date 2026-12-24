"""Saved-query custody for complete conditional f7; no public admission authority."""
from hashlib import sha256
import json
from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_call_evidence import FIXED
from .hia_affine_f7_binding import PROFILE,SCHEMA,LIMITS,START,END,TEXT_SHA,CALLS
from .hia_affine_f7_proof import OBLIGATIONS,PROOF_LIMITS
from .hia_affine_f7_dag import SERIALIZATION_PROFILE,DAG_LIMITS
from .hia_affine_f7_identity import IDENTITY_PROFILE,IDENTITY_LIMITS
from .hia_affine_f7_observable import (REDUCTION_PROFILE,REDUCTION_LIMITS,MERGE_SOURCES,
    ORIGINAL_ASSUMPTIONS_SHA256,ORIGINAL_VIOLATION_SHA256)


def check_reduction(report):
    p = report["observable_reduction"]
    require(p["profile"] == REDUCTION_PROFILE and p["limits"] == REDUCTION_LIMITS
            and p["identity_limits"] == IDENTITY_LIMITS and p["complete"] is True
            and p["phase"] == "complete" and p["first_error"] is None
            and p["additional_solver_checks"] == p["additional_parser_calls"] == p["new_smt_assumptions"] == 0
            and p["whole_affine_proved"] is False and p["all_rows_are_return"] is True
            and p["new_goal_is_original_scalar_ite"] is True
            and p["guard_bijection_required"] is p["guard_exclusivity_required"] is False,
            "f7 complete bounded coverage/Store8 certificate")
    require(p["original_assumptions_sha256"] == ORIGINAL_ASSUMPTIONS_SHA256
            and p["original_goal_sha256"] == ORIGINAL_VIOLATION_SHA256
            and all(report["source_identity"].get(k) == v for k,v in MERGE_SOURCES.items()),
            "f7 original domain/goal/fixed priority-merge identities")
    merges = p["merge_sha256"]
    require(set(merges) == {"reference","machine"}
            and all(type(merges[k]) is list and len(merges[k]) == 4 for k in merges),
            "f7 original merge four-tuples")
    raw_roots = list(ORIGINAL_ASSUMPTIONS_SHA256)+[
        ORIGINAL_VIOLATION_SHA256,p["coverage_goal_sha256"],p["equivalent_goal_sha256"],
        p["base_memory_sha256"]]+merges["reference"]+merges["machine"]
    normalized_roots = [p["equivalent_goal_sha256"]]
    count = 0
    for side,wanted in (("reference",report["counts"]["core"]["terminal_outcomes"]),
                        ("machine",report["counts"]["machine_outcomes"])):
        rows = p["rows"][side]
        require(type(rows) is list and 1 <= len(rows) == wanted <= REDUCTION_LIMITS["outcomes_each"],
                "f7 all original terminal rows")
        for i,row in enumerate(rows):
            require(row["ordinal"] == i and row["kind"] == "return" and row["complete"] is True
                    and row["Store8_structurally_equal"] is True,
                    "f7 all ordered original return/full-Array rows")
            raw_roots.extend(row["raw_sha256"][k] for k in ("path","value","memory"))
            normalized = row["normalized_sha256"]
            require(normalized["expected_memory"] == normalized["actual_memory"],
                    "f7 common-base Store8 whole Array identity")
            normalized_roots.extend(normalized[k] for k in ("value","expected_memory","actual_memory"))
            count += 1
    require(len(p["identity"]) == 2 and p["identity"][0]["root_sha256"] == raw_roots
            and p["identity"][1]["root_sha256"] == normalized_roots,
            "f7 original merged goal/all rows and normalized Store8 DAG custody")
    for identity in p["identity"]:
        require(identity["profile"] == IDENTITY_PROFILE and identity["limits"] == IDENTITY_LIMITS
                and identity["complete"] is True and identity["attempted"] is True and identity["returned"] is True
                and identity["parser_calls"] == identity["solver_checks"] == 0
                and identity["roots"] == len(identity["root_sha256"]) <= IDENTITY_LIMITS["roots"]
                and all(0 <= identity[k] <= IDENTITY_LIMITS[k] for k in ("nodes","edges","identity_bytes")),
                "f7 pure bounded identity passes")
    exact = {"simplify":3*count+2,"Store":8*count,"Extract":8*count,
             "structural_eq":count+2,"neq":3,"Not":3,"And":1,"Or":2}
    require(set(p["operations"]) == set(exact),"f7 exact pure-operation inventory")
    for name,wanted in exact.items():
        work = p["operations"][name]
        require(work["attempted"] == work["started"] == work["returned"] == wanted
                <= REDUCTION_LIMITS[name],"f7 completed bounded pure operation:"+name)
    require(p["literal_constructors"] == {"BV64":8},"f7 full reduction constructor work")
    coverage,row = report["obligations"][4:6]
    before = p["same_invocation_coverage"]
    cover_roots = list(ORIGINAL_ASSUMPTIONS_SHA256)+[p["coverage_goal_sha256"]]
    require(coverage["name"] == "all_inputs_reach_a_terminal_model_outcome"
            and coverage["started"] is coverage["returned"] is True
            and coverage["result"] == coverage["expected"] == "unsat"
            and before["index"] == 4 and before["query_prefix_count"] == 5
            and before["same_invocation_row"] is True and before["result"] == "unsat"
            and all(before[k] == coverage[k] for k in ("query_file","query_bytes","query_sha256"))
            and before["assertion_sha256"] == coverage["serialization"]["original_assertion_sha256"] == cover_roots
            and before["saved_prefix"]["attempted_files"] == before["saved_prefix"]["completed_files"] == 10
            and before["saved_prefix"]["failures"] == [],
            "f7 this invocation's actual saved coverage binds original H and AST")
    require(row["goal_transform"] == {"profile":REDUCTION_PROFILE,
            "original_goal_sha256":ORIGINAL_VIOLATION_SHA256,
            "equivalent_goal_sha256":p["equivalent_goal_sha256"],
            "original_assumptions_sha256":ORIGINAL_ASSUMPTIONS_SHA256,
            "coverage_goal_sha256":p["coverage_goal_sha256"],
            "coverage_query_sha256":coverage["query_sha256"]}
            and row["serialization"]["original_assertion_sha256"] ==
                list(ORIGINAL_ASSUMPTIONS_SHA256)+[p["equivalent_goal_sha256"]],
            "f7 equivalent scalar sixth goal is actually saved and checked")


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
        check_reduction(report)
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
