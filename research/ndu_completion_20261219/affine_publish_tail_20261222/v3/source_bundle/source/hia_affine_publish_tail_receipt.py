"""Validate all nine saved pairs and consumed old evidence; no extra proof search."""
from hashlib import sha256
import json

from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_publish_binding import REFERENCE_SOURCES
from .hia_affine_publish_tail_binding import PROFILE, TEXT_SHA256, CALLEE_SHA256
from .hia_affine_publish_tail_evidence import PLAN_SHA256
from .hia_affine_publish_tail_proof import (SCHEMA, STATUS, LIMITS, ASSUMPTIONS,
    NEW_NAMES, QUERIES, LEAF_RETAINED, EXTRA_RETAINED, PROJECTION_METHOD, PROJECTION_LIMITS,
    RETURN_COMPONENTS)

FALSE_CLAIMS = ("whole_f0_lowering_refinement", "whole_affine_lowering_refinement",
    "caller_reachability_proved", "machine_checked_hardware_ISA_refinement",
    "atomic_publication_proved", "production_adoption_authority",
    "serialized_receipt_authorizes_execution")


def check_tail_receipt(proof, read_query, expected_solver, expected_new_sources):
    require(type(proof) is dict and proof["schema"] == SCHEMA and proof["profile"] == PROFILE
            and proof["status"] == STATUS and proof["conditional_ok"] is True
            and proof["complete"] is True and proof["phase"] == "complete"
            and proof["first_error"] is None, "tail complete conditional proof")
    require(all(proof[n] is False for n in FALSE_CLAIMS)
            and proof["assumptions"] == list(ASSUMPTIONS) and proof["limits"] == LIMITS
            and proof["solver"] == expected_solver, "tail unchanged conditions and scope")
    require(type(proof["elapsed_seconds"]) in (int,float)
            and 0 <= proof["elapsed_seconds"] <= 60, "tail completed proof time cap")
    subject = proof["subject"]
    require(subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_image_sha256"] == PINS["image"][1]
            and subject["canonical_core_sha256"] ==
            "db2dea0cef514c07b94c059f5ee064da522493497daf0832fe7714023a9dbc9e"
            and subject["function"] == "f0" and subject["block"] == "bPublish"
            and subject["range"] == [8160,8323] and subject["text_bytes"] == 163
            and subject["text_sha256"] == TEXT_SHA256
            and subject["decoded_instructions"] == 24 and subject["frame_bytes"] == 3376
            and subject["pc_coordinate"] == "flat_image_byte_offset"
            and subject["call"] == {"pc":8264,"continuation":8269,"target":10329,
                "range":[10329,11252],"text_sha256":CALLEE_SHA256}
            and subject["callee_summary_consumed"] is subject["new_smt_executed"] is True,
            "tail exact subject and conditional summary")
    expected_work = {"runs":4,"instruction_steps":96,"summary_applications":4,
        "word_loads":57,"word_stores":50,"byte_loads":456,"byte_stores":400}
    require(proof["model_initialization_complete"] is True
            and proof["model_work"] == expected_work and proof["complete_model_runs"] == 4
            and proof["caller_assumptions_count"] == 28
            and proof["old_solver_checks_reexecuted"] == proof["new_native_calls"] == 0,
            "tail complete local work without old-query replay")
    certificate = proof["projection_certificate"]
    require(proof["projection_method"] == PROJECTION_METHOD
            and proof["projection_limits"] == PROJECTION_LIMITS
            and proof["memory_ledger_events"] == 100
            and proof["original_external_byte_formula_direct_solver_result"] is None
            and proof["original_return_slot_formula_direct_solver_result"] is None
            and certificate["complete"] is True and certificate["first_error"] is None
            and certificate["method"] == PROJECTION_METHOD and certificate["phase"] == "complete"
            and certificate["rewrite_returns"] == 64
            and certificate["original_return_formula_submitted"] is False
            and certificate["original_return_goal_checked"] is True
            and certificate["return_components"] == list(RETURN_COMPONENTS)
            and certificate["complete_return_ABI_retained"] is True
            and certificate["original_formula_submitted"] is False
            and certificate["guards_are_query_goals_not_assumptions"] is True
            and certificate["whole_external_address_domain_retained"] is True
            and certificate["full_original_memory_chain_checked"] is True
            and certificate["private_callee_projection_requires_original_query_3"] is True
            and len(certificate["events"]) == 25,
            "tail complete word-ledger projection certificate")
    expected_projection = dict(events=25,loads=13,stores=12,private_stores=10,
        external_stores=2,rewrites=64,structural_byte_terms=256,
        observation_selects=2,guards=17,return_values=10)
    require(set(certificate["counts"]) == set(PROJECTION_LIMITS)
            and all(certificate["counts"][k] == v for k,v in expected_projection.items())
            and type(certificate["counts"]["display_bytes"]) is int
            and 0 <= certificate["counts"]["display_bytes"] <= PROJECTION_LIMITS["display_bytes"],
            "tail exact projection work and bounded display")
    retained = proof["retained_evidence"]
    require(retained == proof["retained_evidence_after"] and retained["complete"] is True
            and retained["plan_sha256"] == PLAN_SHA256
            and retained["proof_sha256"] ==
            "f1abaa26d7633566527d749b419530ed2f4c96fd2f970b4698bbcb8689e145ec"
            and retained["canonical_core_sha256"] == subject["canonical_core_sha256"]
            and retained["full_image_sha256"] == subject["full_image_sha256"]
            and retained["retained_solver"] == expected_solver
            and retained["whole_affine_proved"] is retained["production_adoption_authority"] is False,
            "tail complete fixed retained evidence before and after")
    for key in ("retained_io_before","retained_io_after"):
        io = proof[key]
        require(io["complete"] is True and io["reads_started"] == io["reads_returned"] == 39
                and io["returned_bytes"] == 619419 and io["query_result_pairs"] == 18
                and io["previous_solver_checks_replayed"] == 0
                and io["internal_failed_read_bytes_unknown"] is False,
                "tail complete retained read accounting:"+key)
    require(set(expected_new_sources) == {n+".py" for n in NEW_NAMES},
            "tail external source freeze map")
    identity = proof["source_identity"]
    retained_hashes = dict(LEAF_RETAINED)
    retained_hashes.update({n:pin[1] for n,pin in EXTRA_RETAINED.items()})
    require(all(identity.get("extension/"+n) == h for n,h in expected_new_sources.items())
            and all(identity.get("extension/"+n) == h for n,h in retained_hashes.items())
            and all(identity.get("existing/"+n) == h for n,h in REFERENCE_SOURCES.items()),
            "tail loaded exact source identities")
    rows, preserved, total = proof["obligations"], [], 0
    require(type(rows) is list and len(rows) == 9, "tail complete saved query list")
    for i,((name,expected),row) in enumerate(zip(QUERIES,rows)):
        filename = "tail-"+str(i).zfill(2)+"-"+name+".smt2"
        require(type(row["index"]) is int and row["index"] == i
                and row["name"] == name and row["expected"] == expected
                and row["query_file"] == filename and row["started"] is row["returned"] is True
                and row["result"] == expected and row["negative_control"] is (i>=6)
                and type(row["timeout_ms_requested"]) is int
                and 1 <= row["timeout_ms_requested"] <= 20000
                and row["assertion_count"] == 29, "tail actual query outcome:"+name)
        if i in (4,5):
            require(row["formula_reduction"] == dict(method=PROJECTION_METHOD,complete=True,
                    target=("external_byte" if i == 4 else "return_slot_and_epilogue"),
                    same_28_assumptions=True,guards_added_to_assumptions=False,
                    original_formula_submitted=False,requires_complete_nine_obligations=True),
                    "tail reduced query cannot impersonate original direct solver result")
        raw, result = read_query(filename), read_query(filename+".result.json")
        require(type(raw) is bytes and 0 < len(raw) <= 1048576
                and len(raw) == row["query_bytes"] == row["serialized_bytes"]
                and sha256(raw).hexdigest() == row["query_sha256"]
                and raw.endswith(b"\n(check-sat)\n") and raw.count(b"(check-sat)") == 1
                and type(result) is bytes and 0 < len(result) <= 1048576
                and json.loads(result) == row, "tail script/result custody:"+name)
        if expected == "sat":
            require(row["model_printer_is_complete_valuation"] is False
                    and type(row["manual_length_truncated"]) is bool,
                    "tail diagnostic printer scope")
        total += len(raw)+len(result)
        preserved.append(dict(query=filename,query_sha256=sha256(raw).hexdigest(),
                              result_sha256=sha256(result).hexdigest()))
    io = proof["io"]
    require(io["attempted_files"] == io["completed_files"] == 18
            and io["reserved_bytes"] == io["returned_write_bytes"] == total
            and io["failures"] == [], "tail complete query writes")
    return dict(schema="hepta.hia.publish-tail.saved-query-check.v1",complete=True,
        query_pairs=9,query_files=18,script_and_result_bytes=total,
        actual_sat=4,actual_unsat=5,actual_unknown=0,preserved=preserved,
        retained_evidence_plan_sha256=PLAN_SHA256,old_checks_reexecuted=0,
        scope="Conditional same-image tail and retained f3 summary only.",
        serialized_receipt_authorizes_execution=False)
