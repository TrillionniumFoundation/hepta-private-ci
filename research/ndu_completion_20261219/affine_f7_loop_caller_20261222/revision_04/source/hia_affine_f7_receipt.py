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
from .hia_affine_f7_pairing import (PAIRING_PROFILE,PAIRING_LIMITS,PARTITION_SOURCES,
    ORIGINAL_ASSUMPTIONS_SHA256,ORIGINAL_VIOLATION_SHA256)


def check_pairing(report):
    p = report["terminal_pairing"]
    require(p["profile"] == PAIRING_PROFILE and p["limits"] == PAIRING_LIMITS
            and p["identity_limits"] == IDENTITY_LIMITS and p["complete"] is True
            and p["first_error"] is None and p["additional_solver_checks"] == 0
            and p["additional_parser_calls"] == 0 and p["new_smt_assumptions"] == 0
            and p["whole_affine_proved"] is False,"f7 complete bounded pairing certificate")
    require(p["original_assumptions_sha256"] == ORIGINAL_ASSUMPTIONS_SHA256
            and p["original_goal_sha256"] == ORIGINAL_VIOLATION_SHA256
            and all(report["source_identity"].get(k) == v for k,v in PARTITION_SOURCES.items()),
            "f7 original domain/goal/fixed partition-model identities")
    raw_roots = list(ORIGINAL_ASSUMPTIONS_SHA256)+[ORIGINAL_VIOLATION_SHA256]
    normalized_roots = [p["equivalent_goal_sha256"]]+p["normalized_assumptions_sha256"]
    require(len(p["normalized_assumptions_sha256"]) == 15
            and len(p["assumption_facts"]) <= PAIRING_LIMITS["assumption_literals"],
            "f7 complete normalized original assumptions")
    for i,fact in enumerate(p["assumption_facts"]):
        require(fact["ordinal"] == i and type(fact["positive"]) is bool
                and type(fact["from_assertion"]) is int and 0 <= fact["from_assertion"] < 15,
                "f7 original-assumption literal provenance")
        normalized_roots.append(fact["normalized_literal_sha256"])
    normals,counts = {},{"raw":0,"normal":0,"literal_false":0,"assumption_false":0,"reductions":0}
    for side,wanted in (("reference",report["counts"]["core"]["terminal_outcomes"]),
                        ("machine",report["counts"]["machine_outcomes"])):
        rows = p["rows"][side]
        require(len(rows) == wanted <= PAIRING_LIMITS["outcomes_each"],"f7 all original terminal rows")
        table = {}
        normals[side] = table
        for i,row in enumerate(rows):
            require(row["ordinal"] == i,"f7 ordered original terminal rows")
            counts["raw"] += 1
            raw_roots.extend(row["raw_sha256"][k] for k in ("path","value","memory"))
            reductions = row.get("assumption_reductions",[])
            for reduction in reductions:
                require(type(reduction["fact_ordinal"]) is int
                        and 0 <= reduction["fact_ordinal"] < len(p["assumption_facts"])
                        and type(reduction["same_polarity"]) is bool,"f7 exact assumption reduction record")
            counts["reductions"] += len(reductions)
            status = row["status"]
            require(status in {"normalized","literal_false","assumption_false"},"f7 no unfinished pairing row")
            if status == "normalized":
                require(row["kind"] == "return" and row["Store8_structurally_equal"] is True
                        and all(r["same_polarity"] for r in reductions),"f7 normal return/whole Store8")
                normalized_roots.extend(row["normalized_sha256"][k] for k in ("path","value","memory"))
                table[i] = row
                counts["normal"] += 1
            else:
                counts[status] += 1
                require(row["normal_guard_is_false_under_original_assumptions"] is True,
                        "f7 omitted terminal has empty original-domain guard")
                if status == "assumption_false":
                    require(reductions and reductions[-1]["same_polarity"] is False,
                            "f7 assumption-contradiction certificate")
    require(counts["literal_false"] == p["explicitly_false_rows"]
            and counts["assumption_false"] == p["assumption_false_rows"],"f7 complete false-row accounting")
    used = {"reference":set(),"machine":set()}
    identical = 0
    for pair in p["pairs"]:
        indices = {side:pair[side+"_ordinal"] for side in used}
        require(all(i in normals[s] and i not in used[s] for s,i in indices.items()),
                "f7 pairing no duplicate or missing row")
        a,b = [normals[s][indices[s]] for s in ("reference","machine")]
        require(pair["guard_structurally_equal"] is True
                and a["normalized_sha256"]["path"] == b["normalized_sha256"]["path"]
                and type(pair["value_structurally_equal"]) is bool,"f7 matched normalized guard")
        if pair["value_structurally_equal"]:
            require(a["normalized_sha256"]["value"] == b["normalized_sha256"]["value"],
                    "f7 structurally equal word identity")
            identical += 1
        for side,i in indices.items():
            used[side].add(i)
    require(all(used[s] == set(normals[s]) for s in used)
            and len(p["pairs"]) == p["canonical_guard_pairs"] <= 512
            and identical == p["identical_value_pairs"]
            and len(p["pairs"])-identical == p["difference_terms"],"f7 full canonical guard bijection")
    require(len(p["identity"]) == 2 and p["identity"][0]["root_sha256"] == raw_roots
            and p["identity"][1]["root_sha256"] == normalized_roots,"f7 raw/normalized ordered DAG custody")
    for identity in p["identity"]:
        require(identity["profile"] == IDENTITY_PROFILE and identity["limits"] == IDENTITY_LIMITS
                and identity["complete"] is True and identity["returned"] is True
                and identity["parser_calls"] == identity["solver_checks"] == 0
                and identity["roots"] == len(identity["root_sha256"]) <= IDENTITY_LIMITS["roots"]
                and all(0 <= identity[k] <= IDENTITY_LIMITS[k] for k in ("nodes","edges","identity_bytes")),
                "f7 pure bounded identity passes")
    for name,work in p["operations"].items():
        require(name in {"simplify","Store","Extract","guard_And","structural_eq",
                         "value_difference","pair_And","final_Or"} and 0 <= work["attempted"] == work["started"] == work["returned"]
                <= PAIRING_LIMITS[name],"f7 completed bounded pure operation:"+name)
    require(p["guard_flatten_visits"] <= PAIRING_LIMITS["guard_flatten_visits"]
            and p["guard_literals_total"] <= PAIRING_LIMITS["guard_literals_total"]
            and p["guard_pending_maximum"] <= PAIRING_LIMITS["guard_pending"],"f7 guard work caps")
    exact = {"simplify":15+counts["raw"]+3*counts["normal"],"Store":8*counts["normal"],
        "Extract":8*counts["normal"],"structural_eq":counts["normal"]+2*len(p["pairs"])+counts["reductions"],
        "value_difference":p["difference_terms"],"pair_And":p["difference_terms"],"final_Or":1}
    require(all(p["operations"].get(k,{}).get("returned",0) == v for k,v in exact.items())
            and p["literal_constructors"] == {"BoolVal":2,"BV64":8},"f7 full actual pairing work")
    row = report["obligations"][5]
    require(row["goal_transform"] == {"profile":PAIRING_PROFILE,
            "original_goal_sha256":ORIGINAL_VIOLATION_SHA256,
            "equivalent_goal_sha256":p["equivalent_goal_sha256"],
            "original_assumptions_sha256":ORIGINAL_ASSUMPTIONS_SHA256}
            and row["serialization"]["original_assertion_sha256"] ==
                list(ORIGINAL_ASSUMPTIONS_SHA256)+[p["equivalent_goal_sha256"]],
            "f7 equivalent sixth goal is the actually saved and checked AST")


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
        check_pairing(report)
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
