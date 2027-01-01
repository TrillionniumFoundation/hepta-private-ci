"""Finite scalar-call execution integration using existing Agent custodians."""
from hashlib import sha256
import time

from .hia_agent_contract import installation_manifest
from .hia_agent_store import reject, decode_data
from .hia_scalar_call_execution_scope import PROFILE, selected_scalar_call_execution
from . import hia_agent_scalar_call_execution as execution


def execution_inputs(self, artifact, context=None):
    if self.scalar_call_execution != PROFILE or selected_scalar_call_execution() != PROFILE or installation_manifest() != self.identities:
        reject("E_HIA_EXECUTION_PROFILE", "original scalar-call operator selection and installation are required", "execution")
    data, metadata, program = self._native(artifact, context)
    subject_ref = metadata.get("execution_subject")
    subject, _ = self.store.get_json(subject_ref, kind=execution.SUBJECT_KIND)
    expected = {"schema": execution.SUBJECT_SCHEMA,
        **{key: value for key, value in metadata.items() if key != "execution_subject"},
        "input_sha256": program.input_sha256, "final_image_sha256": sha256(data).hexdigest(),
        "native_build": subject.get("native_build") if type(subject) is dict else None}
    if (type(subject) is not dict or set(subject) != execution.SUBJECT_KEYS or subject != expected
            or metadata.get("execution_profile") != PROFILE):
        reject("E_HIA_EXECUTION_BINDING", "scalar-call subject differs from immutable artifact metadata", "execution")
    # Reconsume actual retained build inputs. This descriptor is not a synthetic
    # build receipt and does not replace the candidate's real build receipt.
    record = {"schema": "hepta.hia.agent.build.v1", **metadata, "native_build": subject["native_build"]}
    object_bytes = self._validate_native_build(record, data, metadata, program)
    inputs = {"schema": execution.INPUT_SCHEMA, "execution_profile": PROFILE,
        "subject_ref": subject_ref, "subject": subject, "core": program.as_dict(),
        "object_bytes_hex": object_bytes.hex(), "source_identity": execution.source_identity()}
    execution.admit_inputs(inputs, data, metadata["signatures"])
    return inputs


def run_execution(self, data, signatures, cases, *, execution_inputs, **options):
    from .hia_agent_runner import run_native_batch
    started = time.monotonic_ns()
    outcome = run_native_batch(data, signatures, cases, _mode=execution.MODE,
                              _execution_inputs=execution_inputs, **options)
    streams = outcome.pop("_execution_process_output", {})
    outcome["execution_process_output"] = {name: self.store.put(raw, "execution-process-" + name)
                                           for name, raw in streams.items()}
    queries = outcome.pop("_execution_queries", [])
    outcome["execution_queries"] = [{"name": row["name"], "sha256": row["sha256"],
        "artifact": self.store.put(row["data"], "machine-validation-query")} for row in queries]
    outcome["execution_subject"] = execution_inputs["subject_ref"]
    outcome[execution.FIELD] = PROFILE
    outcome["wall_ns"] = str(max(int(outcome["wall_ns"]), time.monotonic_ns() - started))
    if int(outcome["wall_ns"]) >= int(options["timeout_ms"]) * 1_000_000:
        outcome["status"] = "budget_exceeded"
    return outcome


def check_execution_evaluation(self, evaluation, context):
    measurements, _ = self.store.get_json(evaluation["measurements"], kind="measurements")
    workload, _ = self.store.get_json(context["workload"])
    subjects = {}
    for label in ("baseline", "candidate"):
        artifact = evaluation[label + "_artifact"]
        inputs = execution_inputs(self, artifact, context["ref"])
        subjects[label] = inputs["subject_ref"]
        data, _metadata, program = self._native(artifact, context["ref"])
        run = measurements.get("native_runs", {}).get(label, {})
        normal = run.get("normal")
        if (type(normal) is not dict or normal.get("status") != "returned"
                or normal.get("termination_confirmed") is not True or run.get("traps") != []
                or normal.get("execution_subject") != inputs["subject_ref"] or normal.get(execution.FIELD) != PROFILE):
            reject("E_HIA_EXECUTION_BINDING", "adoption lacks exact scalar-call execution evidence", "adoption")
        queries = []
        for row in normal.get("execution_queries", []):
            raw, _ = self.store.get(row["artifact"], kind="machine-validation-query")
            queries.append({"name": row["name"], "sha256": row["sha256"], "data": raw})
        report = normal["report"]
        streams = normal.get("execution_process_output")
        if type(streams) is not dict or set(streams) != {"stdout", "stderr"} or normal.get("returncode") != 0:
            reject("E_HIA_EXECUTION_BINDING", "scalar-call process originals are incomplete", "adoption")
        for name in ("stdout", "stderr"):
            raw, _ = self.store.get(streams[name], kind="execution-process-" + name)
            if sha256(raw).hexdigest() != normal.get(name + "_sha256") or (
                    name == "stderr" and raw != b"" or name == "stdout" and decode_data(raw) != report):
                reject("E_HIA_EXECUTION_BINDING", "scalar-call observation differs from original process bytes", "adoption")
        if (report.get("warmup") != int(workload["warmup_iterations"])
                or report.get("repetitions") != int(workload["repetitions"])):
            reject("E_HIA_EXECUTION_BINDING", "scalar-call evidence differs from the frozen workload", "adoption")
        execution.check_report(report, inputs, bytes.fromhex(inputs["object_bytes_hex"]),
                               data, program, workload["cases"], queries, deadline_met=True)
    if (evaluation.get(execution.FIELD) != PROFILE or evaluation.get("execution_subjects") != subjects
            or measurements.get(execution.FIELD) != PROFILE or measurements.get("execution_subjects") != subjects
            or measurements.get("context") != context["ref"] or measurements.get("workload") != context["workload"]
            or any(measurements.get(label + "_artifact") != evaluation[label + "_artifact"] for label in ("baseline", "candidate"))):
        reject("E_HIA_EXECUTION_BINDING", "evaluation does not retain both scalar-call execution subjects", "adoption")


def discovery_examples():
    """A complete normal Core example in the actually selected execution domain."""
    params = [{"name": "value", "type": "u8"}]
    def function(name, ops, returned):
        return {"name": name, "params": params, "returns": ["u8"], "effects": [], "entry": "entry",
            "blocks": [{"id": "entry", "params": params, "ops": ops,
                        "term": {"op": "ret", "values": [returned]}}]}
    document = {"schema": "hepta.hia.program.v8", "module": "discovery_scalar_calls", "exports": ["identity"],
        "functions": [function("helper", [], "value"), function("identity", [
            {"op": "call", "args": ["value"], "out": [{"name": "result", "type": "u8"}],
             "attrs": {"function": "helper"}}], "result")]}
    program = execution.admit_program(document)
    return {"schema": "hepta.hia.agent.examples.v1", "core": program.as_dict(), "candidate_import_format": "core-json",
        "execution_profile": PROFILE,
        "workload": {"schema": "hepta.hia.agent.workload.v1", "cases": [
            {"function": "identity", "arguments": [23], "expected": {"status": "returned", "values": [23]}}],
            "warmup_iterations": 0, "repetitions": 1},
        "objective": {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
            "required_claims": ["core_admission", "lowering_refinement"], "allow_unchanged": True,
            "min_improvement_ratio": 0.0},
        "cost_policy": {"schema": "hepta.hia.agent.cost-policy.v1", "external_costs": {
            "model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
            "external_costs_complete": False, "expected_invocations": "0"}}
