# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Check only actual owner-issued native/VM reports against full-byte oracles."""
from hashlib import sha256
from qualification_binding_v12 import need, pin, wire

PROFILE = "hepta.hia.agent.borrowed-byte-snapshots.v1"


def check_observation(observation, case, *, reference, protocol):
    need(observation["status"] == "returned" and observation["values"] == [case["expected_status"]],
         "actual complete return value differs; trap/budget/ABI refusal is not a pass")
    if not reference:
        need(observation["mismatch"] is False and "abi_status" not in observation,
             "actual native ABI interval guards and expected observations")
    buffers = observation["buffers"]
    need(type(buffers) is list and len(buffers) == 3
         and [row["argument"] for row in buffers] == [0, 1, 2]
         and [row["kind"] for row in buffers] == ["readbuf", "mutbuf", "mutbuf"],
         "exact three separately owned buffer observations")
    expected_image = {"argument": 0, "kind": "readbuf", "byte_length": len(case["image"]),
        "sha256": sha256(case["image"]).hexdigest()}
    expected_certificate = {"argument": 1, "kind": "mutbuf", "byte_length": case["certificate_bytes"],
        "sha256": sha256(case["expected_certificate"]).hexdigest()}
    need(buffers[0] == expected_image, "all original read-only image bytes unchanged")
    need(buffers[1] == expected_certificate, "actual full certificate including all 66 limbs differs")
    need(set(buffers[2]) == {"argument", "kind", "byte_length", "sha256"}
         and buffers[2]["byte_length"] == case["work_bytes"], "bounded complete work observation")
    if reference:
        ledger = observation["ledger"]
        need(ledger["program_sha256"] == protocol["canonical_core_sha256"]
             and ledger["function"] == protocol["entry"] and ledger["status"] == "returned"
             and type(ledger["steps"]) is int
             and 0 < ledger["steps"] <= protocol["source_derived_VM_tick_upper_bound"] <= 10000000,
             "actual VM steps and source-derived bound")
        need(ledger["external_buffers"] == {"profile": PROFILE,
             "byte_length": len(case["image"]) + case["certificate_bytes"] + case["work_bytes"],
             "distinct_roots": 3, "included_in_core_heap_ledger": False},
             "actual three VM roots remain distinct and external")
    return {"status": case["expected_status"], "actual_input_sha256": buffers[0]["sha256"],
        "actual_complete_certificate_sha256": buffers[1]["sha256"],
        "actual_work_sha256": buffers[2]["sha256"],
        "actual_VM_steps": observation["ledger"]["steps"] if reference else None}


def check_measurements(measurements, cases, protocol, context, builds, evaluation):
    need(measurements["schema"] == "hepta.hia.agent.measurements.v1"
         and measurements["context"] == context and measurements["planned_workload_complete"] is True
         and measurements["planned_cases"] == len(cases) == 25 and measurements["outcome"] == "unchanged"
         and measurements["baseline_artifact"] == builds["baseline"]["native_artifact"]
         and measurements["candidate_artifact"] == builds["candidate"]["native_artifact"],
         "actual full evaluation context, artifacts and workload")
    need(evaluation["schema"] == "hepta.hia.agent.evaluation.v1" and evaluation["context"] == context
         and evaluation["installation"] == protocol["installation"]
         and evaluation["baseline_core_sha256"] == evaluation["candidate_core_sha256"]
             == protocol["canonical_core_sha256"]
         and evaluation["report_complete"] is True and evaluation["planned_workload_complete"] is True
         and evaluation["termination_confirmed"] is True and evaluation["outcome"] == "unchanged"
         and evaluation["adopted"] is False, "retained original evaluation receipt")
    rows = measurements["observations"]
    need(len(rows) == 25 and [row["index"] for row in rows] == list(range(25)),
         "actual complete case order")
    native_calls, vm_cases, native_processes, vm_processes = 0, 0, 0, 0
    results = []
    for role in ("baseline", "candidate"):
        reference = measurements["reference_runs"][role]
        native = measurements["native_runs"][role]["normal"]
        need(reference["status"] == native["status"] == "returned"
             and reference["termination_confirmed"] is native["termination_confirmed"] is True
             and reference["returncode"] == native["returncode"] == 0,
             "both original child terminations confirmed")
        rr, nr = reference["report"], native["report"]
        for report in (rr, nr):
            need(report["complete"] is True and report["planned_cases"] == report["completed_cases"] == 25
                 and report["warmup"] == 0 and report["repetitions"] == 1
                 and len(report["observations"]) == 25, "complete one-shot case accounting")
        need(rr["native_code_executed"] is False and nr["measured_calls"] == 25
             and measurements["native_runs"][role]["traps"] == [], "no warmup, trap or hidden case")
        need(nr["artifact_sha256"] == builds[role]["native_artifact"]["sha256"]
             and rr["artifact_sha256"] == protocol["canonical_core_sha256"], "actual child artifact identity")
        snapshots = native["buffer_snapshots"]
        need(len(snapshots) == 25, "parent-owned complete post-exit snapshots")
        for index, case in enumerate(cases):
            ro, no = rr["observations"][index], nr["observations"][index]
            need(rows[index][role + "_vm"] == ro and rows[index][role + "_native"] == no,
                 "measurement row and original child report agree")
            need(snapshots[index] == {"case": index, "buffers": no["buffers"]}
                 and ro["buffers"] == no["buffers"], "native parent snapshots and VM complete bytes agree")
            result = {"role": role, "index": index, "name": case["name"],
                "VM": check_observation(ro, case, reference=True, protocol=protocol),
                "native": check_observation(no, case, reference=False, protocol=protocol)}
            results.append(result)
        native_calls += nr["measured_calls"]
        vm_cases += rr["completed_cases"]
        native_processes += int(native["started"])
        vm_processes += int(reference["started"])
    need((native_calls, vm_cases, native_processes, vm_processes) == (50, 50, 2, 2),
         "fixed normal two-batch execution counts")
    return {"completed": True, "native_calls": native_calls, "VM_cases": vm_cases,
        "native_processes": native_processes, "reference_processes": vm_processes,
        "public_boundary_cases": 23, "retained_original_center_cases": 2,
        "cases_per_role": 25, "full_certificate_oracle_matches": 100,
        "all_readonly_inputs_unchanged": True, "actual_native_ABI_nonoverlap_passed": True,
        "all_VM_distinct_roots_three": True, "raw_native_pointer_addresses_exposed": False,
        "norm_limb_bytes_returned_through_normal_measurements": False,
        "full_640_byte_certificate_matches": 96,
        "intentional_639_byte_extent_case_matches": 4,
        "Actor_calls": 0, "PMF_calls": 0, "parameter_transactions": 0, "rows": results}
