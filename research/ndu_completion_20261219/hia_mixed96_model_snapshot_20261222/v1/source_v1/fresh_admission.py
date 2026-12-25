"""Fresh context and receipts through the existing public tool methods."""
from hashlib import sha256
import json
import struct
import time
from host_backend import FUNCTION, require
from checkpoint_snapshot import OFFSET, wire
from isolated_lease_backend import CORE, ELF
from fresh_evidence import measured, proofs
from byte_inputs import write_json

PREFIX = "ndu-mixed96-model-snapshot-admission-282018167c22-v1/"
SLOT = "ndu_mixed96_model_copy_v1"


def prepare(service, pair, retained, deps, output, deadline):
    output.mkdir(mode=0o700)
    phase_deadline = min(deadline, time.monotonic() + 300)
    calls = []
    def clock():
        require(time.monotonic() < phase_deadline, "E_MODEL_FRESH_RETURN_DEADLINE")
    def call(name, tool, arguments):
        clock()
        args = {"catalog_sha256": service.catalog_sha256, "request_key": PREFIX + name, **arguments}
        write_json(output / (name + ".request.json"), {"tool": tool, "arguments": args})
        event = {"name": name, "tool": tool, "issued": False, "response_returned": False,
                 "first_error": None, "started_ns": time.monotonic_ns(),
                 "arguments_sha256": sha256(wire(args)).hexdigest()}
        calls.append(event)
        primary = None
        try:
            event["issued"] = True
            response = service.call(tool, args)
            event["response_returned"] = True
            write_json(output / (name + ".response.json"), response)
            require(response["status"] == "completed", "E_MODEL_FRESH_TOOL:" + name)
            clock()
            return response["result"]
        except BaseException as error:
            primary = error
            event["first_error"] = {"type": type(error).__name__, "message": str(error)}
            raise
        finally:
            event["elapsed_ns"] = time.monotonic_ns() - event["started_ns"]
            try:
                write_json(output / (name + ".actual.json"), event)
            except BaseException as error:
                if primary is not None:
                    primary.add_note("fresh call evidence write failed: " + type(error).__name__)
                    raise primary from error
                raise
    primary = None
    try:
        original = retained["fresh_inputs"]
        for key in ("source", "objective", "cost"):
            raw, _ = service.store.get(original[key]["artifact"])
            require(len(raw) == original[key]["bytes"]
                    and sha256(raw).hexdigest() == original[key]["artifact"]["sha256"],
                    "E_MODEL_FRESH_ORIGINAL_INPUT")
        old_word = struct.unpack_from("<Q", pair["parent"], OFFSET)[0]
        new_word = struct.unpack_from("<Q", pair["candidate"], OFFSET)[0]
        case = {"function": FUNCTION, "arguments": [old_word, old_word, new_word],
                "expected": {"status": "returned", "values": [new_word]}}
        workload = {"schema": "hepta.hia.agent.workload.v1", "cases": [case],
                    "warmup_iterations": 0, "repetitions": 1}
        cost = json.loads(service.store.get(original["cost"]["artifact"])[0])
        cost["expected_invocations"] = "192"
        def artifact(name, value):
            return call(name, "hia_artifact", {"artifact_profile": service.profiles["artifact"],
                "source": {"kind": "utf8", "text": json.dumps(value, separators=(",", ":"),
                                                            allow_nan=False) + "\n"}})["artifact"]
        workload_ref, cost_ref = artifact("workload", workload), artifact("cost", cost)
        context_result = call("context", "hia_context", {
            "compiler_profile": service.profiles["compiler"], "target_profile": service.profiles["target"],
            "baseline_program": None, "workload": workload_ref, "objective": original["objective"]["artifact"],
            "budget": {"max_candidates": 1, "max_model_tokens": 0, "max_total_wall_ms": 2300000,
                "max_native_wall_ms": 10000, "max_memory_bytes": "268435456", "cost_policy": cost_ref}})
        context = context_result["context"]
        require(context != retained["adopt_request"]["context"], "E_MODEL_FRESH_DISTINCT_CONTEXT")
        candidate = call("candidate", "hia_candidate", {"context": context,
            "change": {"kind": "import", "format": "hia-asm.v1", "source": original["source"]["artifact"]}})
        require(candidate["candidate"]["sha256"] == CORE and candidate["core_admitted"] is True,
                "E_MODEL_FRESH_SAME_CORE")
        common = {"context": context, "candidate": candidate["candidate"], "base_program": None,
                  "validation_profile": service.profiles["validation"]}
        core = call("core", "hia_verify", {**common, "subject": {"kind": "core"},
                                           "claims": ["core_admission"]})
        require([c["claim"] for c in core["checks"]] == ["core_admission"]
                and all(c["status"] == "proved" for c in core["checks"]), "E_MODEL_FRESH_CORE_PROOF")
        built = call("emit", "hia_emit", {"context": context, "candidate": candidate["candidate"],
            "backend_profile": service.profiles["backend"], "output_kind": "shared",
            "codegen": {"kind": "canonical", "lowering_profile": service.profiles["lowering"]},
            "verification_receipts": [core["verification_receipt"]]})
        require(built["native_artifact"]["sha256"] == ELF, "E_MODEL_FRESH_SAME_ELF")
        machine = call("machine", "hia_verify", {**common,
            "subject": {"kind": "native_artifact", "backend_profile": service.profiles["backend"],
                        "native_artifact": built["native_artifact"], "build_receipt": built["build_receipt"]},
            "claims": ["encoding_check", "lowering_refinement"]})
        verification = [core["verification_receipt"], machine["verification_receipt"]]
        proof = proofs(service, built, machine, deps)
        evaluation = call("evaluate", "hia_evaluate", {"context": context,
            "baseline_artifact": built["native_artifact"], "candidate_artifact": built["native_artifact"],
            "build_receipt": built["build_receipt"], "verification_receipts": verification})
        require(all(evaluation[k] is True for k in
                    ("report_complete", "planned_workload_complete", "termination_confirmed"))
                and evaluation["outcome"] == "unchanged" and evaluation["adopted"] is False,
                "E_MODEL_FRESH_REAL_EVALUATION")
        observed = measured(service, evaluation["measurements"], case, context, built["native_artifact"],
                            calls[-1]["arguments_sha256"])
        adopt = {"catalog_sha256": service.catalog_sha256, "request_key": PREFIX + "adopt",
                 "context": context, "target_slot": SLOT, "expected_current": {"generation": "0", "epoch": "0"},
                 "candidate_artifact": built["native_artifact"],
                 "evaluation_receipt": evaluation["evaluation_receipt"], "verification_receipts": verification}
        result = {"schema": "ndu.hia.mixed96-model-fresh-admission.v1", "passed": True,
                  "context": context, "context_manifest": context_result["manifest"],
                  "native_artifact": built["native_artifact"], "adopt_request": adopt,
                  "evaluation_receipt": evaluation["evaluation_receipt"], "workload_case": case,
                  "proof_work": proof, "evaluation_work": observed,
                  "normal_tool_calls_before_adoption": len(calls),
                  "context_total_wall_ms": 2300000, "phase_return_cap_seconds": 300,
                  "first_model_word_only_not_repeated_12_plus_4": True}
        require(len(calls) == 8, "E_MODEL_FRESH_CALL_COUNT")
        clock()
        write_json(output / "RESULT.json", result)
        clock()
        return result
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            write_json(output / "CALLS.json", calls)
        except BaseException as error:
            if primary is not None:
                primary.add_note("fresh total call evidence write failed: " + type(error).__name__)
                raise primary from error
            raise
        if primary is None:
            clock()
