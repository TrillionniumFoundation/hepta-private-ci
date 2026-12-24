"""Custody/shape checks for two conditional buffer words, never public admission."""
from hashlib import sha256
import json
from .hia_safe_core import require
from .hia_affine_leaf_binding import PINS
from .hia_affine_buffer_binding import PROFILE, SCHEMA, LIMITS, SUBJECTS
from .hia_affine_buffer_proof import OBLIGATIONS, PROOF_LIMITS, ASSUMPTIONS, UNPROVED, LEAF_HASHES
from .hia_affine_buffer_bounds import METHOD, REDUCTION_LIMITS, check_reduction_record
from .hia_affine_buffer_coverage import COVERAGE_METHOD, COVERAGE_LIMITS, check_coverage_record


def bounded_count(value, cap, label):
    require(type(value) is int and 0 <= value <= cap, "buffer count:"+label)


def check_buffer_receipt(report, read_query):
    require(type(report) is dict and report.get("schema") == SCHEMA
            and report.get("profile") == PROFILE, "buffer receipt scope")
    for key in ("whole_affine_lowering_refinement", "machine_checked_hardware_ISA_refinement",
                "production_adoption_authority", "serialized_receipt_authorizes_execution"):
        require(report.get(key) is False, "buffer receipt does not authorize:"+key)
    require(report["limits"] == LIMITS and report["proof_limits"] == PROOF_LIMITS
            and report["assumptions"] == list(ASSUMPTIONS)
            and report["unproved"] == list(UNPROVED), "buffer exact bounds and conditional scope")
    require(report["memory_bounds_method"] == METHOD
            and report["memory_bounds_limits"] == REDUCTION_LIMITS
            and report["memory_bounds_functions"] == ["f1"],
            "buffer exact conditional bounds-reduction method")
    require(report["coverage_method"] == COVERAGE_METHOD
            and report["coverage_limits"] == COVERAGE_LIMITS
            and report["coverage_functions"] == ["f1"], "buffer exact frontier-reduction method")
    subject = report["subject"]
    require(subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_flat_image_sha256"] == PINS["image"][1]
            and subject["local_functions"] == list(SUBJECTS)
            and subject["provenance"] ==
                {k: {"bytes": n, "sha256": h} for k,(n,h) in PINS.items()},
            "buffer fixed whole-image/source provenance")
    rows = report["obligations"]
    require(type(rows) is list and len(rows) <= PROOF_LIMITS["main_queries"],
            "buffer query prefix")
    expected = [(fn, name, answer) for fn in SUBJECTS for name,answer in OBLIGATIONS]
    names = set()
    for position, (row, (fn, name, answer)) in enumerate(zip(rows,expected)):
        wanted = fn+"-"+str(position % len(OBLIGATIONS)).zfill(2)+"-"+name+".smt2"
        require(row["function"] == fn and row["name"] == name and row["expected"] == answer
                and row["query_file"] == wanted and wanted not in names, "buffer ordered query")
        names.add(wanted)
        if "query_sha256" in row:
            raw = read_query(wanted)
            require(type(raw) is bytes and len(raw) == row["query_bytes"] <=
                    PROOF_LIMITS["query_bytes_each"]
                    and sha256(raw).hexdigest() == row["query_sha256"],
                    "buffer retained original query")
        else:
            require(position == len(rows)-1 and not row.get("started",False),
                    "only final unstarted query may lack saved bytes")
    complete = report.get("complete") is True
    if not complete:
        require(report.get("local_ok") is False, "buffer incomplete cannot pass")
        return {"custody_checked": True, "complete": False,
                "independent_result_files_checked": False, "whole_affine_proved": False,
                "execution_or_adoption_authorized": False}
    require(report["status"] == "smt_validated_local" and report["local_ok"] is True
            and report["phase"] == "complete" and report["first_error"] is None
            and len(rows) == PROOF_LIMITS["main_queries"], "buffer complete proof state")
    identity = report["source_identity"]
    require(type(identity) is dict and identity == report["source_identity_after"]
            and all(identity.get("extension/"+k) == v for k,v in LEAF_HASHES.items())
            and report["solver"] == report["solver_after"]
            and report["solver"]["version"] == LIMITS["solver_version"],
            "buffer source and solver before/after")
    for row in rows:
        require(row["started"] is row["returned"] is True and row["result"] == row["expected"]
                and row["serialization_complete"] is row["solver_assertions_equal"] is True
                and row["assertion_count"] == 21 and row["serialized_bytes"] == row["query_bytes"],
                "buffer actual original-assertion solver result")
        raw = read_query(row["query_file"]+".result.json")
        require(type(raw) is bytes and len(raw) <= PROOF_LIMITS["query_bytes_each"]
                and json.loads(raw) == row, "buffer independent saved result equals proof row")
        if row["result"] == "sat":
            require(row["diagnostic_text_is_complete_valuation"] is False
                    and type(row["manual_16384_character_truncation"]) is bool
                    and len(row["diagnostic_model_text"]) <= 16384,
                    "buffer diagnostic printer scope")
    require(report["actual_queries"] == {"attempted":14, "solver_checks_started":14,
                                         "solver_checks_returned":14}, "buffer actual checks")
    bodies = report["bodies"]
    require(type(bodies) is list and [r["function"] for r in bodies] == list(SUBJECTS),
            "buffer exact complete body order")
    bounds_custody, coverage_custody = [], []
    for row in bodies:
        name, c, m, spec, dec = (row["function"], row["core"], row["machine"],
                                 row["specification"], row["decode"])
        require(row["completed"] is True and row["subject"] == SUBJECTS[name]
                and row["caller_assumptions_count"] == 20 and c["complete"] is True
                and m["complete"] is True
                and spec["complete"] is True and spec["positions"] == 8
                and spec["terminal_outcomes"] == 9 and dec["complete"] is True
                and dec["consumed_bytes"] == LIMITS["function_bytes"]
                and dec["backedge"] == SUBJECTS[name]["backedge"]
                and dec["byte_memory_site"] == SUBJECTS[name]["byte_site"],
                "buffer complete original models and independent specification")
        for field, cap in (("processed_blocks","core_processed_blocks"),
                           ("processed_operations","core_processed_operations"),
                           ("popped_states","core_popped_states")):
            bounded_count(c[field], LIMITS[cap], field)
        for field, cap in (("steps","machine_steps"),("states","machine_states"),
                           ("decoded_instructions","decoded_instructions"),
                           ("maximum_stack_bytes","private_stack_bytes")):
            bounded_count(m[field], LIMITS[cap], field)
        bounded_count(c["maximum_backedges"], LIMITS["backedges"], "Core backedges")
        bounded_count(m["maximum_backedges"], LIMITS["backedges"], "machine backedges")
        require(dec["returned_instructions"] == m["decoded_instructions"]
                and m["header_observations"] == m["invariant_checks"],
                "buffer decode and explicit index-observation work")
        query = rows[list(SUBJECTS).index(name)*len(OBLIGATIONS)+1]
        if name == "f1":
            reduction = check_reduction_record(row["memory_bounds_reduction"], query)
            bounds_custody.append({"function":name, **reduction})
            require(reduction["byte_records"] == m["byte_loads"]+m["byte_stores"]
                    and row["memory_bounds_reduction"]["fault_slots"] == m["memory_access_checks"],
                    "buffer reducer consumes the actual complete byte-fault inventory")
            coverage_query = rows[list(SUBJECTS).index(name)*len(OBLIGATIONS)+3]
            coverage = check_coverage_record(row["coverage_reduction"],
                row["memory_bounds_reduction"],coverage_query,row,identity)
            coverage_custody.append({"function":name, **coverage})
        else:
            require("memory_bounds_reduction" not in row and
                    "memory_bounds_reduction" not in query, "other bounds goal unchanged")
            require("coverage_reduction" not in row and "coverage_reduction" not in
                    rows[list(SUBJECTS).index(name)*len(OBLIGATIONS)+3],
                    "other coverage goal unchanged")
    io = report["io"]
    require(io["attempted_files"] == io["completed_files"] == 28
            and io["failures"] == [] and io["returned_write_bytes"] == io["reserved_bytes"]
            <= PROOF_LIMITS["main_query_bytes"], "buffer complete bounded query custody")
    return {"custody_checked": True, "complete": True,
            "independent_result_files_checked": True, "whole_affine_proved": False,
            "memory_bounds_custody": bounds_custody, "coverage_custody": coverage_custody,
            "execution_or_adoption_authorized": False}
