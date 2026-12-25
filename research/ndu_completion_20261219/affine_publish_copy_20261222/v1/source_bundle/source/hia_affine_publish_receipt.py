"""Read the twelve saved query/result pairs; no proof search or execution authority."""
from hashlib import sha256
import json

from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_publish_binding import PROFILE, SCHEMA, LIMITS, REFERENCE_SOURCES, TEXT_SHA256
from .hia_affine_publish_proof import ASSUMPTIONS, NEW_NAMES, QUERIES, RETAINED

ASSERTION_COUNTS = (7,6,7,7,8,10,7,8,8,7,7,8)
FALSE_CLAIMS = (
    "whole_f0_lowering_refinement", "whole_affine_lowering_refinement",
    "caller_reachability_proved", "machine_checked_hardware_ISA_refinement",
    "atomic_publication_proved", "production_adoption_authority",
    "serialized_receipt_authorizes_execution",
)


def check_publish_receipt(proof, read_query, expected_solver, expected_new_sources):
    require(type(proof) is dict and proof["schema"] == SCHEMA and proof["profile"] == PROFILE
            and proof["status"] == "smt_validated_conditional_publish_copy"
            and proof["conditional_ok"] is True and proof["complete"] is True
            and proof["first_error"] is None and proof["phase"] == "complete",
            "complete conditional publication proof")
    require(all(proof[n] is False for n in FALSE_CLAIMS)
            and proof["assumptions"] == list(ASSUMPTIONS)
            and proof["limits"] == LIMITS and proof["solver"] == expected_solver,
            "publication original conditions and limits")
    require(type(proof["elapsed_seconds"]) in (int,float)
            and 0 <= proof["elapsed_seconds"] <= 60, "publication completed proof time cap")
    subject = proof["subject"]
    require(subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_flat_image_sha256"] == PINS["image"][1]
            and type(subject["canonical_core_sha256"]) is str
            and len(subject["canonical_core_sha256"]) == 64
            and subject["function"] == "f0" and subject["block"] == "bPublish"
            and subject["range"] == [7959,8160] and subject["text_bytes"] == 201
            and subject["text_sha256"] == TEXT_SHA256
            and subject["decoded_instructions"] == 40 and subject["frame_bytes"] == 3376
            and subject["source_offset"] == 32 and subject["copy_bytes"] == 256
            and subject["entry_correspondence_and_reachability_proved"] is False
            and subject["reference_copy_semantics"] == REFERENCE_SOURCES,
            "publication exact subject")
    require(subject["entry_slots"] == {"v148":-2400,"v149":-2416,"v150":-2432,
                                      "v151":-2448,"v152":-2464,"v153":-2480},
            "publication exact private source slots")
    require(proof["prefix_counts"] == {"states":6,"steps":40,"frame_loads":12,"frame_stores":5}
            and proof["prefix_terminal_rows"] == 6
            and proof["copy_native_iterations_executed"] == 0
            and proof["symbolic_move_byte_instances_planned"] == 2,
            "publication complete fixed local work")
    require(set(expected_new_sources) == {n+".py" for n in NEW_NAMES},
            "publication external source freeze map")
    identity = proof["source_identity"]
    require(all(identity.get("extension/"+n) == h for n,h in expected_new_sources.items())
            and all(identity.get("extension/"+n) == h for n,h in RETAINED.items())
            and all(identity.get("existing/"+n) == h for n,h in REFERENCE_SOURCES.items()),
            "publication loaded source identities")
    rows = proof["obligations"]
    require(type(rows) is list and len(rows) == 12, "publication complete query list")
    preserved,total = [],0
    for i,((name,expected),row) in enumerate(zip(QUERIES,rows)):
        filename = "publish-"+str(i).zfill(2)+"-"+name+".smt2"
        require(type(row["index"]) is int and row["index"] == i
                and row["name"] == name and row["expected"] == expected
                and row["query_file"] == filename and row["started"] is True
                and row["returned"] is True and row["result"] == expected
                and row["negative_control"] is (i>=8)
                and row["original_nonalias_contract_removed"] is (i==11)
                and type(row["timeout_ms_requested"]) is int
                and 1 <= row["timeout_ms_requested"] <= 20000
                and row["assertion_count"] == ASSERTION_COUNTS[i],
                "publication actual query outcome:"+name)
        raw = read_query(filename)
        require(type(raw) is bytes and 0 < len(raw) <= 1048576
                and len(raw) == row["query_bytes"] == row["serialized_bytes"]
                and sha256(raw).hexdigest() == row["query_sha256"]
                and raw.endswith(b"\n(check-sat)\n") and raw.count(b"(check-sat)") == 1,
                "publication complete script bytes:"+name)
        result_raw = read_query(filename+".result.json")
        require(type(result_raw) is bytes and 0 < len(result_raw) <= 1048576
                and json.loads(result_raw) == row, "publication independent result:"+name)
        if expected == "sat":
            require(row["model_printer_is_complete_valuation"] is False
                    and type(row["manual_length_truncated"]) is bool,
                    "model printer does not certify a complete valuation")
        total += len(raw)+len(result_raw)
        preserved.append(dict(query=filename,query_sha256=sha256(raw).hexdigest(),
                              result_sha256=sha256(result_raw).hexdigest()))
    io = proof["io"]
    require(io["attempted_files"] == io["completed_files"] == 24
            and io["reserved_bytes"] == io["returned_write_bytes"] == total
            and io["failures"] == [], "publication whole query writes")
    return dict(schema="hepta.hia.publish-copy.saved-query-check.v1",
                complete=True,query_files=24,query_pairs=12,script_and_result_bytes=total,
                actual_sat=5,actual_unsat=7,actual_unknown=0,preserved=preserved,
                scope="Conditional fixed-window model and induction only.",
                serialized_receipt_authorizes_execution=False)
