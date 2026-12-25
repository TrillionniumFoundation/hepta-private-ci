"""Reconcile retained results only; never invoke the VM, solver, compiler, or ELF."""
import argparse
import collections
import json
import os
from pathlib import Path

from make_request import build_request
from posterior_contract import admit_abi, decode_word, workload
from qualification_io import (
    admit_prepared, artifact_ref, create_bytes, create_json, parse_json, read_json, sha256,
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepared", type=Path, required=True)
    parser.add_argument("--references", type=Path, required=True)
    parser.add_argument("--import-request", type=Path, required=True)
    parser.add_argument("--import-response", type=Path, required=True)
    parser.add_argument("--retained", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    phase, completed = "prepared_admission", 0
    checked_artifacts = {}

    def raw_artifact(reference):
        reference = artifact_ref(reference)
        path = args.retained / reference["id"]
        require(path.is_file() and not path.is_symlink(), "missing original artifact")
        raw = path.read_bytes()
        require(sha256(raw) == reference["sha256"], "retained artifact digest differs")
        checked_artifacts[reference["id"]] = {"bytes": len(raw), **reference}
        return raw

    def artifact(name):
        reference = refs[name]
        raw = raw_artifact(reference)
        return parse_json(raw, limit=64 * 1024 * 1024)

    try:
        prep = admit_prepared(args.prepared)
        refs = read_json(args.references)
        create_bytes(args.output / "REFERENCES.original.json", args.references.read_bytes())
        create_bytes(args.output / "IMPORT_REQUEST.original.json", args.import_request.read_bytes())
        create_bytes(args.output / "IMPORT_RESPONSE.original.json", args.import_response.read_bytes())
        phase = "retained_identity"
        import_request = read_json(args.import_request)
        import_response = read_json(args.import_response)["structuredContent"]
        expected_import = build_request("candidate", args.prepared, refs)
        require(import_request["tool"] == expected_import["tool"]
                and import_request["arguments"] == expected_import["arguments"],
                "saved import request does not bind the frozen assembly")
        require(import_response["status"] == "completed"
                and import_response["result"]["core_admitted"] is True
                and import_response["result"]["adopted"] is False
                and import_response["result"]["candidate"] == refs["candidate"],
                "saved completed import response binds another candidate")
        raw_artifact(refs["source"])
        matrix = read_json(args.prepared / "WORKLOAD.json")
        require(matrix == workload(), "prepared workload differs from frozen independent oracle")
        measurement, evaluation = artifact("measurements"), artifact("evaluation")
        build, proof = artifact("build_receipt"), artifact("lowering_evidence")
        context, cost = artifact("context_manifest"), artifact("cost_ledger")
        require(refs["context_manifest"]["sha256"] == refs["context"]["sha256"],
                "context manifest is not the admitted context")
        for name, local in (
            ("workload", args.prepared / "WORKLOAD.json"),
            ("objective", args.prepared / "source_snapshot/OBJECTIVE.json"),
            ("cost", args.prepared / "source_snapshot/COST_POLICY.json"),
        ):
            require(raw_artifact(refs[name]) == local.read_bytes(),
                    "retained task input differs from frozen bytes: " + name)
        require(context["workload"] == refs["workload"]
                and context["objective"] == refs["objective"]
                and cost["context"] == refs["context"], "task context/input linkage differs")
        core, encoding, lowering = (artifact(x) for x in
                                    ("core_receipt", "encoding_receipt", "lowering_receipt"))
        canonical = artifact("candidate")
        require(canonical["schema"] == "hepta.hia.program.v6"
                and canonical["exports"] == ["posterior16"]
                and len(canonical["functions"]) == 1, "canonical Core interface differs")
        function = canonical["functions"][0]
        require(function["name"] == "posterior16" and function["returns"] == ["u32"]
                and [x["type"] for x in function["params"]] == ["u8", "u8"]
                and function["effects"] == [] and len(function["blocks"]) == 3
                and sum(len(x["ops"]) for x in function["blocks"]) == 56,
                "actual admitted Core signature/inventory differs")
        raw_artifact(build["native_artifact"])
        raw_artifact(build["object_artifact"])
        require(build["core_sha256"] == refs["candidate"]["sha256"], "Core/build mismatch")
        require(measurement["baseline_artifact"] == measurement["candidate_artifact"]
                == build["native_artifact"], "baseline/candidate identity differs")
        require(evaluation["measurements"] == refs["measurements"]
                and evaluation["build_receipt"] == refs["build_receipt"]
                and evaluation["full_cost_ledger"] == refs["cost_ledger"],
                "evaluation references do not bind original artifacts")
        require(measurement["workload"]["sha256"] == prep["workload_sha256"],
                "evaluation used a different workload")
        require(measurement["context"] == evaluation["context"] == core["context"],
                "verification and evaluation contexts differ")
        require(measurement["context"] == refs["context"], "import context differs")
        profile = read_json(args.prepared / "source_snapshot/CONTEXT_PROFILE.json")
        expected_budget = dict(profile["budget"], cost_policy=refs["cost"])
        require(context["budget"] == expected_budget, "admitted budget differs")
        require(context["catalog_sha256"] == profile["catalog_sha256"]
                and context["compiler_profile"] == profile["compiler_profile"]
                and context["target_profile"] == profile["target_profile"],
                "context uses a different installed profile")
        require(measurement["planned_cases"] == 345
                and measurement["planned_workload_complete"] is True
                and measurement["outcome"] == "unchanged", "measurement incomplete")
        require(evaluation["report_complete"] is True
                and evaluation["termination_confirmed"] is True
                and evaluation["planned_workload_complete"] is True
                and evaluation["adopted"] is False
                and evaluation["net_optimization_benefit_proved"] is False,
                "evaluation termination/scope differs")
        phase = "proof_identity"
        for receipt, wanted in (
            (core, ["core_admission", "behavior_equivalence"]),
            (encoding, ["encoding_check"]), (lowering, ["lowering_refinement"]),
        ):
            require(receipt["candidate"] == refs["candidate"], "proof candidate differs")
            require(receipt["validation_profile"] == profile["validation_profile"],
                    "proof profile differs")
            require([x["claim"] for x in receipt["checks"]] == wanted, "proof claims differ")
            for check in receipt["checks"]:
                require(check["status"] == "proved", "unproved required claim")
                require(check["subject"]["context"] == measurement["context"],
                        "proof subject context differs")
                raw_artifact(check["evidence_artifact"])
                raw_artifact(check["assumptions_artifact"])
        require(proof["outcome"] == "proved" and proof["deadline_met"] is True,
                "native refinement did not finish as proved")
        require(proof["method"] == "independent_safe_core_machine_validation"
                and proof["service_profile"] == "hia.agent.safe-core.scalar-supplied-elf.x86_64.v1",
                "unsupported independent proof scope")
        require(proof["validation"]["core_sha256"] == refs["candidate"]["sha256"],
                "independent model checked another Core")
        require(proof["proof_binding"]["subject"]["native_artifact"] == build["native_artifact"]
                and proof["proof_binding"]["subject"]["build_receipt"] == refs["build_receipt"]
                and proof["proof_binding"]["subject"]["candidate"] == refs["candidate"],
                "native proof binds another artifact")
        obligations = proof["validation"]["obligations"]
        require([x["result"] for x in obligations] == ["sat", "unsat", "unsat", "unsat", "unsat"]
                and all(x["result"] == x["expected"] for x in obligations),
                "five native obligations did not all pass")
        require(len(proof["queries"]) == 5, "missing native SMT queries")
        for query, obligation in zip(proof["queries"], obligations, strict=True):
            raw = raw_artifact(query["artifact"])
            require(sha256(raw) == query["sha256"] == obligation["query_sha256"],
                    "SMT query digest mismatch")
        phase = "actual_returns"
        require(len(measurement["observations"]) == 345, "actual observation count differs")
        counts = collections.Counter()
        with (args.output / "ACTUAL_ROWS.jsonl").open("x", encoding="utf-8") as stream:
            for index, (case, observation) in enumerate(
                zip(matrix["cases"], measurement["observations"], strict=True)
            ):
                # Preserve even the first failing complete row before checking it.
                stream.write(json.dumps({"case": case, "actual": observation},
                                        sort_keys=True, allow_nan=False) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
                require(observation["index"] == index
                        and observation["function"] == "posterior16"
                        and observation["arguments"] == case["arguments"], "case binding differs")
                admit_abi(observation["arguments"])
                for role in ("baseline", "candidate"):
                    for kind in ("native", "vm"):
                        result = observation[role + "_" + kind]
                        run = (measurement["native_runs"][role]["normal"] if kind == "native"
                               else measurement["reference_runs"][role])
                        report = run["report"]
                        require(run["returncode"] == 0 and run["termination_confirmed"]
                                and report["complete"], "child did not terminate completely")
                        require(report["completed_cases"] == report["planned_cases"] == 345
                                and report["repetitions"] == 1 and report["warmup"] == 0,
                                "child workload parameters differ")
                        require(result == report["observations"][index], "child row mismatch")
                        require(result["status"] == "returned"
                                and result["values"] == case["expected"]["values"], "wrong return")
                        if kind == "native":
                            require(result["mismatch"] is False
                                    and report["measured_calls"] == 345, "native mismatch/count")
                        else:
                            require(all(x == 0 for x in result["ledger"]["resources"].values()),
                                    "unexpected VM resource use")
                        decoded = decode_word(case["arguments"], result["values"][0])
                        if role == "candidate" and kind == "native":
                            counts[decoded["status"]] += 1
                            create_json(args.output / "decoded" / f"{index:03d}.json", decoded)
                completed += 1
        require(dict(counts) == {"defined": 287, "impossible_evidence": 2,
                                "domain_rejected": 56}, "wrong output categories")
        phase = "child_stream_recovery"
        for role in ("baseline", "candidate"):
            for kind in ("native", "vm"):
                run = (measurement["native_runs"][role]["normal"] if kind == "native"
                       else measurement["reference_runs"][role])
                raw = (json.dumps(run["report"], sort_keys=True, separators=(",", ":")) + "\n").encode()
                require(sha256(raw) == run["stdout_sha256"]
                        and sha256(b"") == run["stderr_sha256"],
                        "cannot recover exact child stream from retained report")
                create_bytes(args.output / (role + "_" + kind + ".stdout.json"), raw)
                create_bytes(args.output / (role + "_" + kind + ".stderr.txt"), b"")
        create_json(args.output / "RESULT.json", {
            "status": "passed", "unique_cases": 345, "counts": dict(counts),
            "candidate_native_calls": 345, "same_artifact_baseline_native_calls": 345,
            "candidate_vm_calls": 345, "same_core_baseline_vm_calls": 345,
            "actual_returns_checked": 1380, "host_fraction_decode_is_not_hia_float": True,
            "native_artifact": build["native_artifact"], "core": refs["candidate"],
            "independent_native_scope": proof["service_profile"],
            "external_costs_complete": cost.get("external_costs_complete"),
            "full_search_cost_complete": cost.get("full_search_cost_complete"),
            "new_native_or_vm_calls_by_this_reader": 0, "adopted": False,
            "source_manifest_sha256": prep["source_manifest_sha256"],
        })
    except Exception as error:
        create_json(args.output / "FAILURE.json", {
            "phase": phase, "completed_rows": completed, "error_type": type(error).__name__,
            "error": str(error), "new_native_or_vm_calls": 0, "automatic_retry": False,
        })
        raise
    finally:
        create_json(args.output / "CHECKED_ARTIFACTS.json",
                    {"artifacts": list(checked_artifacts.values())})


if __name__ == "__main__":
    main()
