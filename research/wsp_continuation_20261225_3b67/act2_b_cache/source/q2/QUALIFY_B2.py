#!/usr/bin/env python3
"""Wire-only recovery using the original trusted capture and completed oracle."""
import argparse
from fractions import Fraction
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import struct
import sys
import time
import traceback

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


C = module("act2_native_common", HERE / "COMMON.py")
need, pin = C.need, C.pin


def native_environment(p, result):
    helper = module("frozen_primitive_service_helpers", HERE / "reference/QUALIFY_RN_Q2.py")
    need(not any(name.startswith("HEPTA_HIA_") for name in os.environ), "no ambient native override")
    source = Path(p["hepta_source"])
    need(helper.package_identity(source) == p["hepta_package_sha256"], "fixed complete Hepta package")
    for name, identity in p["hepta_support_sources"].items():
        C.read(source / name, identity)
    linker = p["expected_linker"]
    found = shutil.which("ld")
    need(found is not None and str(Path(found).resolve(strict=True)) == linker["path"], "fixed original GNU ld selection")
    need(pin(C.read(linker["path"], cap=16 << 20))["sha256"] == linker["sha256"], "fixed linker bytes")
    dependencies = p["dependencies"]
    inventory_raw = C.read(dependencies["inventory"], dependencies["inventory_identity"])
    inventory = json.loads(inventory_raw)
    need(sys.version == inventory["python"] and sys.executable == "/usr/bin/python3", "original native coordinator interpreter")
    root = Path(dependencies["root"])
    need(root.resolve(strict=True) == root and stat.S_IMODE(root.stat().st_mode) == 0o700 and
         root.stat().st_uid == os.getuid(), "existing private dependency closure")
    actual, directories = set(), set()
    for path in root.rglob("*"):
        info = path.lstat()
        need(path.resolve(strict=True) == path and info.st_uid == os.getuid() and
             (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)), "ordinary owned dependency entries")
        (directories if stat.S_ISDIR(info.st_mode) else actual).add(str(path.relative_to(root)))
    need(actual == set(dependencies["active_files"]), "complete fixed 121-file dependency set")
    expected_dirs = {str(parent) for name in actual for parent in Path(name).parents if str(parent) != "."}
    need(directories == expected_dirs, "no unpinned dependency directories")
    for name in dependencies["active_files"]:
        C.read(root / name, {key: inventory["files"][name][key] for key in ("bytes", "sha256")})
    need("torch" not in sys.modules and "numpy" not in sys.modules, "no framework import in native process")
    result["native_environment"] = {"hepta_package_sha256": p["hepta_package_sha256"],
                                  "dependency_inventory": pin(inventory_raw), "dependency_files": len(actual),
                                  "linker": linker, "downloads": 0, "installs": 0}
    return source, root


def decisions(p, raw, oracle):
    """Reuse v2 records only after actual all-byte native equivalence succeeds."""
    labels, old = json.loads(raw["labels"]), json.loads(raw["semantic_protocol"])
    candidate = json.loads(raw["candidate_manifest"])
    need(candidate["candidate_id"] == old["candidate_id"] and
         candidate["action_training_profile"]["profile_id"] == old["action_profile_id"], "same frozen decision profile")
    need(labels["schema"] == "original72-frozen-labels-v1" and
         labels["capture_manifest_sha256"] == old["label_binding"]["capture_manifest_sha256"] and
         labels["original_index_sha256"] == old["label_binding"]["original_index_sha256"], "same frozen label sources")
    need([row["index"] for row in labels["rows"]] == list(range(72)) and
         all(row["role"] == ("PRICE" if index < 32 else "ACT") for index, row in enumerate(labels["rows"])),
         "same complete PRICE/ACT axis")
    need(sum(row["parent_correct"] is True for row in labels["rows"][32:]) == 20 and
         sum(row["parent_correct"] is False for row in labels["rows"][32:]) == 20, "same balanced exposed labels")
    records = {"original_actual": json.loads(raw["baseline_result"]),
               "stage_actual": json.loads(raw["stage_actual_evaluation"]),
               "inverse_actual": json.loads(raw["restored_actual_evaluation"])}
    answers = {}
    for name, record in records.items():
        observations = record["v2_observations"]
        need(len(observations) == 72 and record["status"] == "passed", "complete original semantic record")
        rows = [row for row in oracle if row["profile"] == name]
        need(len(rows) == 72, "complete native-equivalent decision axis")
        correct = covered = 0
        total_cost, price_preserved = Fraction(), True
        for index, (row, observed) in enumerate(zip(rows, observations)):
            answer = bytes.fromhex(row["oracle"]["output_hex"])
            logits = struct.unpack("<ff", answer)
            need(all(math.isfinite(value) for value in logits), "finite native-equivalent logits")
            action = int(logits[1] > logits[0])
            need(observed["index"] == index and observed["raw_action"] == action, "same raw action")
            probability, report = observed["v2_ACT_probability"], observed["inference_report"]
            if probability is None:
                need(report["action_correct_probs"] is None, "original OOD None contract")
            else:
                need(type(probability) is float and math.isfinite(probability) and 0 <= probability <= 1 and
                     report["action_correct_probs"] == [probability], "same recorded probability")
            recommendation = observed["recommendation"]
            need(report["recommendations"] == [recommendation], "same recorded recommendation")
            if name != "original_actual":
                need(record["rows"][index]["actual_logits"] == pin(answer), "original evaluation byte binding")
            if index < 32:
                price_preserved &= answer == raw["baseline_logits"][index * 8:(index + 1) * 8]
            else:
                target = int(not labels["rows"][index]["parent_correct"])
                need(observed["parent_correct"] == labels["rows"][index]["parent_correct"] and
                     observed["target"] == target, "same exposed target")
                correct += int(action == target)
                covered += int(probability is not None)
                selected_action = 0 if recommendation == "RESEARCH_ONLY_ACT_CANDIDATE" else 1
                total_cost += Fraction(1, 2) if selected_action else (
                    Fraction(0) if labels["rows"][index]["parent_correct"] else Fraction(3))
        cost = total_cost / 40
        gates = {"PRICE32_ACT2_logits_byte_preserved": price_preserved,
                 "ACT40_raw_correct_not_lower": correct >= p["fixed_gate"]["ACT40_raw_correct_min"],
                 "ACT40_recommendation_cost_not_higher": cost <= Fraction(*p["fixed_gate"]["recommendation_cost_max"]),
                 "ACT40_coverage_not_lower": covered >= p["fixed_gate"]["ACT40_v2_coverage_min"]}
        decision = "ACCEPT" if all(gates.values()) else "REJECT"
        need(decision == p["expected_quality_decisions"][name], "fixed known-control decision changed")
        answers[name] = {"gates": gates, "decision": decision, "ACT40_raw_correct": correct,
            "ACT40_v2_covered": covered, "ACT40_recommendation_cost": [cost.numerator, cost.denominator],
            "v2_recomputed": False, "v2_reuse_condition": "same complete logits bytes, source, profile and labels",
            "new_holdout": False, "PRICE_gate_is_ACT2_logits_not_PRICE_forecast": True}
    return answers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--capture-job", required=True)
    parser.add_argument("--capture-binding-sha256", required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site and not any(key in sys.modules for key in ("torch", "numpy")),
         "fresh isolated non-Torch native coordinator")
    p, raw_protocol = C.protocol(HERE, args.protocol, args.protocol_sha256)
    os.umask(0o077)
    output = HERE / "native_q2"
    output.mkdir(mode=0o700, exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    result = {"schema": "hepta.actual-act2-B-cache-native-qualification.v1", "passed": False,
        "protocol": pin(raw_protocol), "phase": "preflight", "failures": [],
        "model_forwards": 0, "v2_recomputed": 0, "backward": 0, "optimizer": 0,
        "owned_slot_invocations": 0, "live_model_modified": False, "new_holdout": False,
        "native_softmax": False, "full_native_encoder": False, "generic_Torch_BLAS_equivalence": False,
        "execution_request_started": False, "Core_top_level_observed": 0, "native_top_level_observed": 0,
        "oracle_counts": {key: 0 for key in ("top_level_intents", "top_level_returns", "reference_scalar_intents",
            "reference_scalar_returns", "mul_intents", "mul_returns", "add_intents", "add_returns")},
        "compile_counts": {key: 0 for key in ("import_intents", "import_returns", "admission_intents",
            "admission_returns", "emit_intents", "emit_returns", "encoding_intents", "encoding_returns")}}
    service = journal = client = None
    binding_bytes = None
    def write(name, value):
        return C.write(output / name, value)
    def expire(*_):
        raise TimeoutError("fixed 300s native-qualification main-body limit")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(p["native_resources"]["main_alarm_seconds"])
    try:
        result["sources_before"], result["inputs_before"] = C.check_sources(HERE, p), C.check_inputs(p)
        result["resource_readback"] = C.resource_readback(p["native_resources"], output)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        inherited_module = module("original_capture_and_oracle", HERE / "INHERITED.py")
        inheritance = inherited_module.load(p, args.capture_job, args.capture_binding_sha256)
        binding, binding_bytes = inheritance["binding"], inheritance["binding_raw"]
        need(binding["capture_cgroup"]["path"] != result["resource_readback"]["task_cgroup"]["path"],
             "new native cgroup is separate from completed original capture")
        result["capture_binding"], result["capture_job_id"] = pin(binding_bytes), args.capture_job
        result["capture_success_bound_before_native_request"] = True
        result["inherited_capture_protocol"] = pin(inheritance["prior_protocol_raw"])
        result["inherited_capture_head_calls"] = 72
        result["new_capture_head_calls"] = 0
        capture = inheritance["capture"]
        source, dependencies = native_environment(p, result)
        temporary = output / "tmp"
        temporary.mkdir(mode=0o700)
        os.environ["TMPDIR"] = str(temporary)
        import tempfile
        need(Path(tempfile.gettempdir()) == temporary, "task-private native temporary root")
        result["initialization_wall_seconds"] = time.perf_counter() - start
        result["phase"] = "reuse_completed_original_oracle"
        raw = C.input_bytes(p)
        prior_root = Path(inheritance["prior_root"])
        cached = {name: C.read(prior_root / "capture_q1" / (name + ".private.f32le"), capture["outputs"][name])
                  for name in ("BASE", "T", "B_PRODUCT", "LOGITS")}
        oracle = inheritance["oracle"]["cases"]
        result["profiles"] = inheritance["prior_result"]["profiles"]
        result["changed_payload_word_indices"] = inheritance["prior_result"]["changed_payload_word_indices"]
        result["oracle"] = write("ORACLE.private.json", inheritance["oracle_raw"])
        result["inherited_oracle_counts"] = inheritance["oracle"]["counts"]
        result["oracle_reused_without_new_reference_calls"] = True
        need(result["inherited_oracle_counts"] == p["recovery"]["completed_q1_oracle_counts"],
             "original 222/871 reference accounting preserved separately from zero new calls")
        for row in oracle:
            answer = row["oracle"]
            if row["profile"] == "synthetic_contract":
                need(answer["status"] == row["required_status"] and
                     answer["output_hex"] == row["arguments"][1]["bytes_hex"], "atomic error-output contract")
            else:
                need(answer["status"] == 0 and answer["output_hex"] == row["actual_Torch_logits_hex"],
                     "strict original Torch logit equivalence; no tolerance fallback")
                if row["profile"] == "original_actual":
                    products = b"".join(step["packed_result"].to_bytes(4, "little")
                                        for step in answer["scalar_trace"] if step["operation"] == "mul")
                    index = row["row"]
                    need(products == cached["B_PRODUCT"][index * 8:(index + 1) * 8],
                         "actual K=1 BLAS product words equal standalone RN multiplication")
        result["actual_Torch_products_and_logits_exact_before_native"] = True
        workload, repair = inherited_module.repair_workload(inheritance["oracle"], inheritance["workload"])
        result["wire_repair"] = repair
        result["workload"] = write("WORKLOAD.json", workload)
        need(result["workload"] == p["recovery"]["corrected_workload"], "same schema-qualified workload bytes")
        sys.path[:0] = [str(dependencies), str(source)]
        from hepta.hia_agent_contract import WORKLOAD_SCHEMA, validate
        validate(workload, WORKLOAD_SCHEMA, "workload")
        result["schema_only_checks_this_run"] = 1
        from hepta.hia_agent_service import HIAAgentService
        from tools.hia_agent_native_qualification import Session, ToolClient
        need("torch" not in sys.modules and "numpy" not in sys.modules, "native process remains framework-free")
        service = HIAAgentService(output / "service", artifact_roots=(str(output),))
        need(all(getattr(service, field) is None for field in (
            "producer", "scalar_call_execution", "hosted_scalar", "typed_workspace", "complete_pipeline_source")),
            "fixed original direct native producer")
        journal = (output / "JOURNAL.jsonl").open("xb")
        def record(value):
            journal.write(C.canonical(value) + b"\n")
            journal.flush()
            os.fsync(journal.fileno())
        client = ToolClient(service.call, validate=True, journal=record)
        class PinnedWorkloadSession(Session):
            workload_artifact_requests = 0
            def artifact(self, content):
                if content is not workload:
                    return super().artifact(content)
                need(self.workload_artifact_requests == 0, "single exact workload path handoff")
                C.read(output / "WORKLOAD.json", result["workload"])
                self.workload_artifact_requests += 1
                result["workload_artifact_requests"] = self.workload_artifact_requests
                artifact = self.client.result("hia_artifact", self.arguments(
                    context=False, artifact_profile=self.profiles["artifact"],
                    source={"kind": "path", "path": str(output / "WORKLOAD.json"),
                            "expected_sha256": result["workload"]["sha256"],
                            "max_bytes": result["workload"]["bytes"]}))["artifact"]
                need(artifact["sha256"] == result["workload"]["sha256"], "actual workload artifact binding")
                result["workload_artifact"] = artifact
                return artifact
        result["phase"] = "artifact_context_admission"
        program = PinnedWorkloadSession(client, prefix=p["operation_key"])
        program.freeze(workload, budget=p["context_budget"])
        need(program.workload_artifact_requests == 1, "one pinned path handoff")
        counts = result["compile_counts"]
        result["phase"] = "compile"
        counts["import_intents"] += 1
        candidate = program.import_program(C.read(HERE / "B2_PROGRAM.hia", p["new_sources"]["B2_PROGRAM.hia"]).decode(),
                                           format="hia-asm.v1")
        counts["import_returns"] += 1
        counts["admission_intents"] += 1
        verified = program.verify(candidate)
        counts["admission_returns"] += 1
        write("CORE_VERIFICATION.json", verified)
        counts["emit_intents"] += 1
        built = program.emit(candidate, receipts=[verified["verification_receipt"]])
        counts["emit_returns"] += 1
        write("BUILD.json", built)
        counts["encoding_intents"] += 1
        encoded = program.encoding(candidate, built)
        counts["encoding_returns"] += 1
        write("ENCODING.json", encoded)
        need(all(row["status"] == "proved" for row in encoded["checks"]), "complete encoding rederivation")
        build_record = program.read_json(built["build_receipt"])
        write("BUILD_RECEIPT.json", build_record)
        need(build_record["native_build"]["status"] == "native_emitted_not_executed" and
             build_record["native_build"]["claims"]["native_execution_qualified"] is False and
             build_record["native_build"]["toolchain"] == p["expected_linker"], "fixed compiler receipt")
        result["zero_workload_evaluations"], result["additional_arithmetic_entrypoint_probes"] = 0, 0
        result["phase"] = "actual_bounded_native_qualification"
        result["execution_request_started"] = True
        result["Core_top_level_observed"] = result["native_top_level_observed"] = None
        evaluated = program.evaluate(built, built, receipts=[verified["verification_receipt"], encoded["verification_receipt"]])
        result["evaluation_file"] = write("EVALUATION.json", evaluated)
        raw_measurements = program.read(evaluated["measurements"])
        result["measurements"] = write("MEASUREMENTS.json", raw_measurements)
        measurements = json.loads(raw_measurements)
        rows = measurements["observations"]
        observed_count = {"Core": 0, "native": 0}
        for row in rows:
            for label in ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native"):
                if label in row:
                    observed_count["native" if label.endswith("_native") else "Core"] += 1
        result["Core_top_level_observed"], result["native_top_level_observed"] = observed_count["Core"], observed_count["native"]
        result["evaluation_termination_confirmed"] = evaluated["termination_confirmed"]
        need(evaluated["termination_confirmed"] and evaluated["report_complete"] and
             evaluated["planned_workload_complete"] and evaluated["outcome"] == "unchanged",
             "complete native terminal and workload")
        need(measurements["planned_cases"] == len(rows) == len(oracle) == 222, "complete actual observation axis")
        for index, (row, expected) in enumerate(zip(rows, oracle)):
            need(row["index"] == index and row["function"] == expected["function"] and
                 row["arguments"] == workload["cases"][index]["arguments"], "actual native input identity")
            for label in ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native"):
                observed, wanted = row[label], expected["oracle"]["expected_observation"]
                need({key: observed[key] for key in wanted} == wanted,
                     "strict actual buffer/result mismatch: " + expected["id"] + ":" + label)
        need(observed_count == {"Core": 444, "native": 444}, "two complete passes and no warmup")
        result["four_projection_exact_matches"] = True
        result["native_image"] = write("B2_PROGRAM.so", program.read(built["native_artifact"]))
        result["cost_ledger_observed_prefix"] = write("OBSERVED_COST_LEDGER_PREFIX.json", program.read(evaluated["full_cost_ledger"]))
        result["phase"] = "strict_decision_equivalence"
        result["quality_decisions"] = decisions(p, raw, oracle)
        old_decision_protocol = json.loads(raw["semantic_protocol"])
        decision_key = {"schema": "hepta.act2-byte-bound-decision-evidence-key.v1",
            "dependencies": {name: pin(raw[name]) for name in
                ("labels", "candidate_manifest", "numeric_profile", "inference_source", "semantic_protocol")},
            "temperature": old_decision_protocol["temperature"],
            "profile_id": old_decision_protocol["action_profile_id"],
            "logit_profiles": {name: item["expected_logits"] for name, item in result["profiles"].items()},
            "new_v2_evaluation": False}
        result["decision_evidence_key"] = decision_key
        result["decision_evidence_key_identity"] = pin(C.canonical(decision_key))
        result["sources_after"], result["inputs_after"] = C.check_sources(HERE, p), C.check_inputs(p)
        need(result["sources_before"] == result["sources_after"] and result["inputs_before"] == result["inputs_after"],
             "all original inputs and prepared sources unchanged")
        need(C.read(args.protocol) == raw_protocol and
             inherited_module.load(p, args.capture_job, args.capture_binding_sha256) == inheritance,
             "same original capture protocol, completed oracle and failure evidence after run")
        native_environment(p, result)
        C.read(output / "WORKLOAD.json", result["workload"])
        C.read(output / "ORACLE.private.json", result["oracle"])
        need("torch" not in sys.modules and "numpy" not in sys.modules, "no framework import or hidden model execution")
        result["passed"], result["phase"] = True, "complete"
    except BaseException as error:
        result["failures"].append({"phase": result["phase"], "type": type(error).__name__,
                                   "message": str(error), "traceback": traceback.format_exc()})
    finally:
        signal.alarm(0)
        cleanup_start = time.perf_counter()
        for name, handle in (("service", service), ("journal", journal)):
            if handle is not None:
                try:
                    handle.close()
                except BaseException as error:
                    result["passed"] = False
                    result["failures"].append({"phase": "cleanup:" + name, "type": type(error).__name__, "message": str(error)})
        result["cleanup_wall_seconds"] = time.perf_counter() - cleanup_start
        result["wall_seconds_through_pre_result"] = time.perf_counter() - start
        result["coordinator_CPU_seconds"] = time.process_time() - cpu
        result["maxrss_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["artifact_bytes_before_result"] = C.artifact_bytes(output)
        if result["artifact_bytes_before_result"] > p["artifact_limit_bytes"]:
            result["passed"] = False
            result["failures"].append({"phase": "artifact_limit", "message": "bound exceeded; no evidence removed"})
        identity = write("RESULT.json", result)
        print(json.dumps({"passed": result["passed"], "result": identity,
                          "Core_observed": result["Core_top_level_observed"],
                          "native_observed": result["native_top_level_observed"], "new_model_calls": 0}, sort_keys=True), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
