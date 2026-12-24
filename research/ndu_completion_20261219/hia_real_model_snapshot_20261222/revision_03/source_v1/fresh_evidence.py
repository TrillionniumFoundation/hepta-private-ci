"""Check new ordinary admission receipts and complete child streams as saved bytes."""
from hashlib import sha256
import json
from host_backend import require, frozen
from isolated_lease_backend import CORE, ELF


def measured(service, reference, case, context, artifact, request_sha):
    value, _ = service.store.get_json(reference, kind="measurements")
    require(value["context"] == context and value["baseline_artifact"] == value["candidate_artifact"] == artifact
            and value["outcome"] == "unchanged" and value["planned_workload_complete"] is True
            and value["planned_cases"] == 1 and len(value["observations"]) == 1,
            "E_MODEL_FRESH_MEASUREMENT")
    output = value["ordinary_process_output"]
    require(output["complete"] is True and output["captures"] == 4
            and output["scope"] == "all started reference and native children",
            "E_MODEL_FRESH_FOUR_OUTPUTS")
    records, ordinals, native_ns = [], set(), 0
    for label in ("baseline", "candidate"):
        native = value["native_runs"][label]
        require(native["traps"] == [], "E_MODEL_FRESH_NO_TRAPS")
        for mode, run in (("reference", value["reference_runs"][label]), ("native", native["normal"])):
            require(run["status"] == "returned" and run["returncode"] == 0
                    and run["started"] is True and run["termination_confirmed"] is True,
                    "E_MODEL_FRESH_CHILD_TERMINAL")
            report = run["report"]
            require(report["complete"] is True and report["planned_cases"] == report["completed_cases"] == 1
                    and report["warmup"] == 0 and report["repetitions"] == 1
                    and len(report["observations"]) == 1, "E_MODEL_FRESH_ONE_CASE")
            row = report["observations"][0]
            require(row["status"] == "returned" and row["values"] == case["expected"]["values"],
                    "E_MODEL_FRESH_EXPECTED_WORD")
            if mode == "native":
                require(report["measured_calls"] == 1 and row["mismatch"] is False,
                        "E_MODEL_FRESH_ONE_NATIVE")
                native_ns += int(report["total_native_ns"])
            saved = run["process_output"]
            record, _ = service.store.get_json(saved["receipt"], kind="process-output-receipt")
            binding, observation = record["binding"], record["observation"]
            require(saved["complete"] is True and record["schema"] == "hepta.hia.agent.process-output.v1"
                    and binding == {"tool": "hia_evaluate", "context": context,
                                    "baseline": artifact, "candidate": artifact, "request_sha256": request_sha}
                    and record["operation_complete"] is True and record["retention_errors"] == []
                    and type(record["ordinal"]) is int and 0 <= record["ordinal"] < 4
                    and record["ordinal"] == saved["ordinal"] and record["ordinal"] not in ordinals,
                    "E_MODEL_FRESH_OUTPUT_BINDING")
            ordinals.add(record["ordinal"])
            require(observation["scope"] == {"phase": mode, "subject": label}
                    and observation["pipes_drained"] is True and observation["group_absence_observed"] is True
                    and observation["returncode"] == 0 and observation["timed_out"] is False
                    and observation["first_error"] is None, "E_MODEL_FRESH_OUTPUT_TERMINAL")
            for name in ("stdout", "stderr"):
                stream = record["streams"][name]
                data, _ = service.store.get(stream["artifact"])
                require(stream["complete"] is True and stream["observed_scope"] == "complete_stream"
                        and len(data) == stream["retained_bytes"] == stream["observed_bytes"]
                        and sha256(data).hexdigest() == stream["retained_sha256"]
                        == stream["observed_sha256"] == run[name + "_sha256"],
                        "E_MODEL_FRESH_COMPLETE_RAW_STREAM")
                if name == "stdout":
                    require(json.loads(data) == report, "E_MODEL_FRESH_RAW_REPORT")
                else:
                    require(data == b"", "E_MODEL_FRESH_EMPTY_STDERR")
            records.append({"mode": mode, "subject": label, "receipt": saved["receipt"],
                            "wall_ns": run["wall_ns"]})
    require(ordinals == {0, 1, 2, 3}, "E_MODEL_FRESH_CAPTURE_SET")
    return {"reference_cases": 2, "native_calls": 2, "native_measured_ns": str(native_ns),
            "complete_raw_streams": 8, "children": records}


def proofs(service, built, machine, deps):
    build, _ = service.store.get_json(built["build_receipt"], kind="build-receipt")
    checks = machine["checks"]
    require([c["claim"] for c in checks] == ["encoding_check", "lowering_refinement"]
            and all(c["status"] == "proved" for c in checks), "E_MODEL_FRESH_MACHINE_PROOFS")
    encoding, _ = service.store.get_json(checks[0]["evidence_artifact"])
    refinement, _ = service.store.get_json(checks[1]["evidence_artifact"])
    require(encoding["bytes_equal"] is True and encoding["object_identity_equal"] is True
            and encoding["actual_sha256"] == encoding["rederived_sha256"] == ELF,
            "E_MODEL_FRESH_REDERIVATION")
    for actual in (build["native_build"], encoding["native_build"]):
        require(actual["ok"] is True and actual["artifact_sha256"] == ELF
                and actual["core_sha256"] == CORE and actual["parent_death_guarded_linker"] is True
                and len(actual["commands"]) == 2, "E_MODEL_FRESH_TWO_BUILDS")
        for command in actual["commands"]:
            require(command["argv"][0] == deps["linker_path"] and command["returncode"] == 0
                    and command["status"] == "completed" and command["stdout_complete"] is True
                    and command["stderr_complete"] is True, "E_MODEL_FRESH_LINKER_TERMINAL")
            for name in ("stdout", "stderr"):
                require(len(bytes.fromhex(command[name + "_hex"])) == command[name + "_total_bytes"],
                        "E_MODEL_FRESH_LINKER_RAW")
    validation = refinement["validation"]
    obligations = validation["obligations"]
    require(refinement["outcome"] == "proved" and refinement["deadline_met"] is True
            and validation["ok"] is True and validation["complete"] is True
            and validation["core_sha256"] == CORE and len(obligations) == 5
            and len(refinement["queries"]) == 5
            and refinement["solver"]["binding_sha256"] == deps["solver_binding_sha256"]
            and refinement["solver"]["library_sha256"] == deps["solver_library_sha256"],
            "E_MODEL_FRESH_FIVE_SMT_QUERIES")
    for index, (query, actual) in enumerate(zip(refinement["queries"], obligations)):
        raw, _ = service.store.get(query["artifact"])
        expected = "sat" if index == 0 else "unsat"
        require(query["name"] == actual["query_file"]
                and sha256(raw).hexdigest() == query["sha256"] == actual["query_sha256"]
                and actual["expected"] == actual["result"] == expected
                and actual["reason_unknown"] is None, "E_MODEL_FRESH_ACTUAL_SOLVER_RESULT")
    return {"actual_builds": 2, "linker_commands": 4, "solver_queries": 5,
            "build_receipt": built["build_receipt"],
            "encoding_evidence": checks[0]["evidence_artifact"],
            "refinement_evidence": checks[1]["evidence_artifact"],
            "proof_assumptions_and_unproved_obligations_retained": True}
