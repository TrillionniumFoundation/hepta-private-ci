"""Pure admission validator copied from the frozen numeric qualification.

The function body is unchanged from RUN_NUMERIC_V1.py SHA256
20b3b00c99fd66bfe01fb8768064bcbe326c6d921e7866aa3a7c18af2b7ffc17.
No Hepta service, VM or native execution occurs in this module.
"""
import hashlib

EXPECTED_CODES = (0, 10, 11)
NORMAL_STEP_BOUND = 7_540_370


def require(value, message):
    if not value:
        raise RuntimeError(message)


def exact_int(value, expected):
    return type(value) is int and value == expected


def validate_evaluation(evaluation, receipt, measurements, costs, context, workload_ref,
                        candidate, build, receipts, workload, installation, image):
    artifact = build["native_artifact"]
    require(artifact["sha256"] == image["sha256"], "artifact differs from frozen ELF")
    for value in (evaluation, receipt):
        require(value.get("outcome") == "unchanged" and value.get("report_complete") is True
                and value.get("planned_workload_complete") is True
                and value.get("termination_confirmed") is True and value.get("adopted") is False,
                "original evaluation did not complete all frozen cases")
        require(value.get("baseline_artifact") == artifact
                and value.get("candidate_artifact") == artifact, "evaluation image subject differs")
    require(receipt.get("context") == context and receipt.get("installation") == installation
            and receipt.get("build_receipt") == build["build_receipt"]
            and receipt.get("verification_receipts") == receipts
            and receipt.get("baseline_core_sha256") == candidate["sha256"]
            and receipt.get("candidate_core_sha256") == candidate["sha256"],
            "evaluation receipt context, Core or original proof binding differs")
    require(measurements.get("context") == context and measurements.get("workload") == workload_ref
            and measurements.get("baseline_artifact") == artifact
            and measurements.get("candidate_artifact") == artifact
            and measurements.get("outcome") == "unchanged"
            and measurements.get("planned_workload_complete") is True
            and exact_int(measurements.get("planned_cases"), 3), "measurement identity differs")
    require(costs.get("context") == context and costs.get("external_costs_complete") is False
            and costs.get("full_search_cost_complete") is False,
            "cost scope differs; caller costs must not become certified")
    require(set(measurements["reference_runs"]) == {"baseline", "candidate"}
            and set(measurements["native_runs"]) == {"baseline", "candidate"},
            "exactly two reference and two native roles required")
    require(len(measurements["observations"]) == 3, "case observation count differs")
    steps, summaries = {}, []
    for role in ("baseline", "candidate"):
        ref = measurements["reference_runs"][role]
        native = measurements["native_runs"][role]
        require(native.get("traps") == [], "frozen status-code cases must not trap")
        normal = native.get("normal")
        for run in (ref, normal):
            require(type(run) is dict and run.get("status") == "returned"
                    and run.get("started") is True and run.get("termination_confirmed") is True
                    and exact_int(run.get("returncode"), 0), "child did not return and terminate")
        rr, nr = ref["report"], normal["report"]
        for report in (rr, nr):
            require(report.get("complete") is True and exact_int(report.get("planned_cases"), 3)
                    and exact_int(report.get("completed_cases"), 3)
                    and exact_int(report.get("warmup"), 0)
                    and exact_int(report.get("repetitions"), 1)
                    and len(report.get("observations", [])) == 3,
                    "child case, warmup or repetition count differs")
        require(rr.get("native_code_executed") is False and rr.get("artifact_sha256") == candidate["sha256"],
                "reference artifact or execution mode differs")
        require(nr.get("artifact_sha256") == image["sha256"] and exact_int(nr.get("measured_calls"), 3),
                "native image or actual call count differs")
        role_steps = []
        snapshots = normal.get("buffer_snapshots")
        require(type(snapshots) is list and len(snapshots) == 3, "original post-exit snapshots missing")
        for index, (rrow, nrow, case) in enumerate(zip(rr["observations"], nr["observations"], workload["cases"])):
            for row in (rrow, nrow):
                require(row.get("status") == "returned" and row.get("values") == [EXPECTED_CODES[index]]
                        and type(row["values"][0]) is int, "status-code result differs")
                require(type(row.get("buffers")) is list and len(row["buffers"]) == 3,
                        "complete external byte observations missing")
            require(nrow.get("mismatch") is False and nrow["buffers"] == rrow["buffers"],
                    "Core/native full snapshot digests differ")
            require(snapshots[index] == dict(case=index, buffers=nrow["buffers"]),
                    "reported native bytes differ from original post-exit snapshots")
            ledger = rrow["ledger"]
            tick = ledger.get("steps")
            require(type(tick) is int and 0 < tick <= 10000000
                    and ledger.get("status") == "returned"
                    and ledger.get("program_sha256") == candidate["sha256"],
                    "original reference budget or Core ledger differs")
            if index == 0:
                require(tick <= NORMAL_STEP_BOUND, "observed normal case exceeds source-derived tick bound")
            require(all(ledger["resources"].get(key) == 0 for key in
                    ("live_bytes", "live_owners", "live_local_loans", "live_chains", "live_chain_nodes")),
                    "reference retains live resources")
            role_steps.append(tick)
            for argument, (item, initial, kind) in enumerate(zip(nrow["buffers"], case["arguments"],
                                                               ("readbuf", "readbuf", "mutbuf"))):
                data = bytes.fromhex(initial["bytes_hex"])
                require(type(item.get("argument")) is int and item["argument"] == argument
                        and item.get("kind") == kind and exact_int(item.get("byte_length"), len(data)),
                        "external extent or role differs")
                if kind == "readbuf" or index in (1, 2):
                    require(item.get("sha256") == hashlib.sha256(data).hexdigest(),
                            "readonly or rejected output bytes changed")
            observed = measurements["observations"][index]
            require(observed.get("index") == index and observed.get("function") == case["function"]
                    and observed.get("arguments") == case["arguments"]
                    and observed.get(role + "_vm") == rrow and observed.get(role + "_native") == nrow,
                    "combined observation differs from original child report")
        steps[role] = role_steps
        summaries.append(dict(role=role,reference_completed_cases=3,native_measured_calls=3,
                              reference_wall_ns=ref["wall_ns"],native_wall_ns=normal["wall_ns"]))
    require(steps["baseline"] == steps["candidate"], "same Core has differing deterministic tick observations")
    return dict(reference_cases=6,reference_processes=2,native_calls=6,native_processes=2,
                reference_steps=steps,roles=summaries,return_codes=list(EXPECTED_CODES),
                all_three_external_buffer_digests_agree=True,rejected_output_unchanged=True,
                decoded_native_frame_capture=False,slot_owner=False,adopted=False,
                full_domain_equivalence=False,numerical_oracle_inference=False)
