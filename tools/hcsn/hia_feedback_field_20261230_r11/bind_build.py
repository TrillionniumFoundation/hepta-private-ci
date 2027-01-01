"""Bind complete actual HIA responses and retained bytes; executes no native code."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import time

from jsonschema import Draft202012Validator
from resource_utils import require, save, sha
from service import BACKEND, FIELD, SCHEMA, SOURCE, TABLE_BYTES, EXPORT

CATALOG = "e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9"
PLAN_SHA = "6bc1e26d0bb86d5a6ac7924b6a6ecec619a0025c9e6de495c9b60feee10b7a88"
ORDER = (("source","hia_artifact"),("objective","hia_artifact"),
         ("workload","hia_artifact"),("cost","hia_artifact"),
         ("context","hia_context"),("candidate","hia_candidate"),
         ("core_verify","hia_verify"),("emit","hia_emit"),
         ("encoding_verify","hia_verify"),("evaluate","hia_evaluate"))
TEXT_INPUTS = dict(source="financial_feedback_g64.hepta",objective="OBJECTIVE.json",
                   workload="WORKLOAD.json",cost="COST_POLICY.json")


def bind(directory, catalog, plan_path, expected_preparation_sha, expected_final_sha):
    directory, catalog, plan_path = Path(directory),Path(catalog),Path(plan_path)
    began = time.monotonic()
    record = dict(schema="hepta.hcsn.financial-feedback.hia-binding.v1",
                  accepted=False, native_calls=0, failures=[], checked_operations=[])
    try:
        require(sha(catalog) == CATALOG, "Full discovered tool catalog identity")
        schemas = {t["name"]:t for t in json.loads(catalog.read_text())["tools"]}
        require(sha(plan_path) == PLAN_SHA, "Exact frozen HIA plan bytes")
        plan = json.loads(plan_path.read_text())
        require(plan["catalog_sha256"] == CATALOG and plan["source_sha256"] == SOURCE
                and plan["backend_implementation_sha256"] == BACKEND, "Frozen HIA plan")
        require(sha(directory/"PREPARATION_RESULTS.json") == expected_preparation_sha
                and sha(directory/"PREPARATION_FINAL_RECEIPT.json") == expected_final_sha,
                "Pinned original one-time preparation and resource results")
        preparation = json.loads((directory/"PREPARATION_RESULTS.json").read_text())
        final = json.loads((directory/"PREPARATION_FINAL_RECEIPT.json").read_text())
        require(preparation["execution_id"] == final["request_id"] == plan["preparation_request_id"]
                and preparation["accepted"] is True and final["accepted"] is True
                and final["scientific_accepted"] is True and final["worker_reaped"] is True
                and final["owned_descendants_reaped"] is True and final["science_gate_writes"] == 1
                and preparation["construction_calls"] == preparation["independent_checks"] == 1,
                "Exactly one accepted, reaped preparation phase")
        require(preparation["construction_sha256"] == sha(directory/"CONSTRUCTION.json")
                and preparation["independent_check_sha256"] == sha(directory/"INDEPENDENT_CHECK.json")
                and preparation["workload_sha256"] == sha(directory/"WORKLOAD.json")
                and preparation["workload_case_count"] == 2,
                "Original accepted arithmetic and exact workload bytes")
        trace = json.loads((directory/"BINDING_TRANSCRIPT.json").read_text())
        operations = trace["operations"]
        require([(o["name"],o["tool"]) for o in operations] == list(ORDER),
                "Exactly the frozen ten ordered context/build operations")
        requests, responses = {}, {}
        for entry in operations:
            request, tool, name = entry["request"],entry["tool"],entry["name"]
            filename = entry["response_file"]
            require(Path(filename).name == filename, "Response basename only")
            raw = (directory/filename).read_bytes()
            response = json.loads(raw)
            Draft202012Validator(schemas[tool]["inputSchema"]).validate(request)
            Draft202012Validator(schemas[tool]["outputSchema"]).validate(response)
            require(request["catalog_sha256"] == CATALOG and response["status"] == "completed",
                    "Complete original request, not UNKNOWN or inferred completion")
            requests[name],responses[name] = request,response["result"]
            record["checked_operations"].append(dict(name=name,tool=tool,
                request_key=request["request_key"],response_file=filename,
                response_sha256=hashlib.sha256(raw).hexdigest()))
        profiles = plan["profiles"]
        artifacts = {}
        for name, filename in TEXT_INPUTS.items():
            raw = (directory/filename).read_bytes()
            request, response = requests[name],responses[name]
            require(request["artifact_profile"] == profiles["artifact"]
                    and request["source"] == dict(kind="utf8",text=raw.decode("utf-8"))
                    and response["byte_length"] == len(raw)
                    and response["content_admitted_as_program"] is False
                    and response["execution_authority_granted"] is False
                    and response["artifact"]["sha256"] == hashlib.sha256(raw).hexdigest(),
                    "Exact retained text input: "+name)
            artifacts[name] = response["artifact"]
        require(artifacts["source"]["sha256"] == SOURCE, "Authored feedback source")
        context = responses["context"]["context"]
        context_request = requests["context"]
        budget = dict(plan["context_budget"],cost_policy=artifacts["cost"])
        require(context_request["compiler_profile"] == profiles["compiler"]
                and context_request["target_profile"] == profiles["target"]
                and context_request["baseline_program"] is None
                and context_request["objective"] == artifacts["objective"]
                and context_request["workload"] == artifacts["workload"]
                and context_request["budget"] == budget
                and responses["context"]["compiler_profile"] == profiles["compiler"]
                and responses["context"]["target_profile"] == profiles["target"]
                and responses["context"]["resource_reservation_held"] is False
                and responses["context"]["context_is_execution_authority"] is False,
                "Exact context and finite resource budget")
        candidate = responses["candidate"]["candidate"]
        require(requests["candidate"]["change"] ==
                dict(kind="import",format="hia-asm.v1",source=artifacts["source"])
                and requests["candidate"]["context"] == context
                and responses["candidate"]["core_admitted"] is True
                and responses["candidate"]["adopted"] is False, "One admitted source import")
        core_request = requests["core_verify"]
        core = responses["core_verify"]
        require(core_request["candidate"] == candidate and core_request["context"] == context
                and core_request["base_program"] is None
                and core_request["validation_profile"] == profiles["validation"]
                and core_request["subject"] == dict(kind="core")
                and core_request["claims"] == ["core_admission"], "Exact Core check request")
        require(len(core["checks"]) == 1, "One complete Core admission check")
        core_check = core["checks"][0]
        emit_request, emitted = requests["emit"],responses["emit"]
        native, build = emitted["native_artifact"],emitted["build_receipt"]
        require(emit_request["candidate"] == candidate and emit_request["context"] == context
                and emit_request["backend_profile"] == profiles["backend"]
                and emit_request["codegen"] == dict(kind="canonical",lowering_profile=profiles["lowering"])
                and emit_request["output_kind"] == "shared"
                and emit_request["verification_receipts"] == [core["verification_receipt"]]
                and emitted["candidate"] == candidate
                and emitted["backend_profile"] == profiles["backend"]
                and emitted["target_profile"] == profiles["target"]
                and emitted["codegen_backend"] == "hia-direct"
                and emitted["llvm_codegen_used"] is False
                and emitted["external_assembler_used"] is False
                and emitted["native_execution_observed"] is False
                and emitted["adopted"] is False, "One exact canonical shared build")
        encoded_request, encoded = requests["encoding_verify"],responses["encoding_verify"]
        subject = dict(kind="native_artifact",backend_profile=profiles["backend"],
                       native_artifact=native,build_receipt=build)
        require(encoded_request["candidate"] == candidate and encoded_request["context"] == context
                and encoded_request["base_program"] is None
                and encoded_request["validation_profile"] == profiles["validation"]
                and encoded_request["subject"] == subject
                and encoded_request["claims"] == ["encoding_check"]
                and len(encoded["checks"]) == 1, "Exact emitted-byte check request")
        for check,claim,method in ((core_check,"core_admission","core_admission"),
                (encoded["checks"][0],"encoding_check","complete_native_rederivation")):
            expected_subject = dict(kind="core") if claim == "core_admission" else dict(subject)
            expected_subject.update(context=context,target_profile=profiles["target"],candidate=candidate,
                candidate_core_sha256=core_check["subject"]["candidate_core_sha256"],
                base_program=None,base_core_sha256=None)
            require(check["schema"] == "hepta.hia.agent.proof-result.v1"
                and check["status"] == "proved" and check["claim"] == claim
                and check["property"]["id"] == claim and check["subject"] == expected_subject
                and check["profile"] == profiles["validation"]
                and check["checker"]["method"] == method
                and all(check["checker"]["installation"][key] == plan["compiler_implementation"][key]
                        for key in ("worker_sha256","backend_sha256","catalog_sha256"))
                and ("native_helpers_sha256" not in check["checker"]["installation"]
                    or check["checker"]["installation"]["native_helpers_sha256"] ==
                       plan["compiler_implementation"]["native_helpers_sha256"])
                and check["global_safety_proved"] is False
                and check["execution_authority_granted"] is False,
                "Complete scoped claim; no relabelled proof")
        evaluation_request,evaluation = requests["evaluate"],responses["evaluate"]
        require(evaluation_request["context"] == context
                and evaluation_request["baseline_artifact"] == evaluation_request["candidate_artifact"] == native
                and evaluation_request["build_receipt"] == build
                and evaluation_request["verification_receipts"] ==
                    [core["verification_receipt"],encoded["verification_receipt"]]
                and evaluation["baseline_artifact"] == evaluation["candidate_artifact"] == native
                and evaluation["report_complete"] is True
                and evaluation["planned_workload_complete"] is True
                and evaluation["termination_confirmed"] is True
                and evaluation["outcome"] in ("unchanged","improved","regressed")
                and evaluation["adopted"] is False, "Complete fixed same-artifact workload")
        retained = {"HIA_BUILD_RECEIPT.json":build,
            "HIA_CORE_RETAINED.json":core["verification_receipt"],
            "HIA_ENCODING_RETAINED.json":encoded["verification_receipt"],
            "HIA_EVALUATION_RETAINED.json":evaluation["evaluation_receipt"],
            "HIA_MEASUREMENTS.json":evaluation["measurements"],
            "HIA_FULL_COST_LEDGER.json":evaluation["full_cost_ledger"]}
        require(all(sha(directory/name) == ref["sha256"] for name,ref in retained.items()),
                "All complete retained receipt/measurement/cost bytes")
        require(sha(directory/"financial_feedback_g64.so") == native["sha256"], "Actual final ELF")
        construction = json.loads((directory/"CONSTRUCTION.json").read_text())
        independent = json.loads((directory/"INDEPENDENT_CHECK.json").read_text())
        table_sha = sha(directory/"FIELD_Q58.bin")
        require(construction["status"] == "accepted" and independent["accepted"] is True
                and construction["field_sha256"] == independent["field_sha256"] == FIELD
                and construction["table_sha256"] == independent["table_sha256"] == table_sha
                and (directory/"FIELD_Q58.bin").stat().st_size == TABLE_BYTES, "Actual accepted compact table")
        raw_files = {entry["name"]:entry["response_file"] for entry in operations}
        require(raw_files["core_verify"] == "HIA_CORE_RECEIPT.json"
                and raw_files["encoding_verify"] == "HIA_ENCODING_RECEIPT.json"
                and raw_files["evaluate"] == "HIA_EVALUATION_RECEIPT.json", "Consumer's exact response filenames")
        record.update(accepted=True,catalog_sha256=CATALOG,
            jsonschema_version=importlib.metadata.version("jsonschema"),
            native_sha256=native["sha256"],table_sha256=table_sha,source_sha256=SOURCE,
            context=context,candidate=candidate,scoped_checks=[core_check,encoded["checks"][0]],
            evaluation_outcome=evaluation["outcome"],retained_artifacts=retained,
            elapsed_seconds=time.monotonic()-began)
        save(directory/"HIA_BINDING.json",record)
        result = dict(schema=SCHEMA,accepted=True,backend_sha256=BACKEND,source_sha256=SOURCE,
            field_sha256=FIELD,table_sha256=table_sha,table_bytes=TABLE_BYTES,export=EXPORT,
            native_sha256=native["sha256"],core_sha256=core_check["subject"]["candidate_core_sha256"],
            core_admitted=True,encoding_verified=True,planned_workload_complete=True,planned_cases=2,
            construction_sha256=sha(directory/"CONSTRUCTION.json"),
            independent_check_sha256=sha(directory/"INDEPENDENT_CHECK.json"),
            build_receipt_sha256=sha(directory/"HIA_BUILD_RECEIPT.json"),
            core_verification_sha256=sha(directory/"HIA_CORE_RECEIPT.json"),
            encoding_receipt_sha256=sha(directory/"HIA_ENCODING_RECEIPT.json"),
            evaluation_receipt_sha256=sha(directory/"HIA_EVALUATION_RECEIPT.json"),
            binding_sha256=sha(directory/"HIA_BINDING.json"),workload_sha256=sha(directory/"WORKLOAD.json"),
            preparation_results_sha256=expected_preparation_sha,
            preparation_final_receipt_sha256=expected_final_sha,
            whole_program_lowering_refinement=False)
        with (directory/"SERVICE_BUILD.json").open("x",encoding="utf-8") as handle:
            handle.write(json.dumps(result,indent=2)+"\n")
    except BaseException as exc:
        record["accepted"] = False
        record["failures"].append(dict(type=type(exc).__name__,message=str(exc)))
        save(directory/"HIA_BINDING_FAILURE.json",record)
        raise
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("directory","catalog","plan","preparation-results-sha256","preparation-final-sha256"):
        parser.add_argument("--"+name,required=True)
    args = parser.parse_args()
    bind(args.directory,args.catalog,args.plan,args.preparation_results_sha256,
         args.preparation_final_sha256)
