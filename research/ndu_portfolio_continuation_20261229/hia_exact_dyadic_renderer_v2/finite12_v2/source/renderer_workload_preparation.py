"""Data-only preparation for one twelve-case hosted HIA evaluation.

No subprocess, network, model, compiler, HIA import or evaluator is called.
Runtime supplies the existing immutable retainer and one absolute deadline.
"""
from hashlib import sha256
import json
import time

from renderer_fixed_cases import NAMES, make_case, check_hand_anchors
from renderer_integer_oracle import expected_output, new_work

CANDIDATE_BLOB = "13b1c85d7c5228e0a43a3e429e19c73aa51ef4bc"
CANDIDATE_SHA256 = "8b7dc8c5647f6c8e45099a73ed574ad0cda301de48d7fa6513d2dd9f4951339a"
ORACLE_BLOB = "17d9938f9ba520b0e466a2fb014fa007540ae1f8"
FIXTURE_BLOB = "e91b81afaa08b17f0232c21a098596bc8d5fdd9b"
SOURCE_ACCEPTANCE = "cb8ec6f979c2ffda7cea892a350311e7052b704b"
MAX_FILES = 64
MAX_FILE_BYTES = 1 << 20
MAX_DATA_BYTES = 4 << 20
MAX_CHECKPOINT_ATTEMPTS = 660000
OBJECTIVE = {
    "schema": "hepta.hia.agent.objective.v1",
    "metric": "artifact_bytes", "required_claims": ["core_admission"],
    "allow_unchanged": True, "min_improvement_ratio": 0,
    "require_net_benefit": False,
}
COST_POLICY = {
    "schema": "hepta.hia.agent.cost-policy.v1",
    "external_costs": {
        "model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None,
    },
    "external_costs_complete": False, "expected_invocations": "0",
}


def _json(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _observation(argument, kind, record):
    return {"argument": argument, "kind": kind,
            "byte_length": record["bytes"], "sha256": record["sha256"]}


def prepare(*, retain, checkpoint, partial):
    """Materialize exact inputs/expected bytes before any HIA scientific call.

    retain(name, bytes) uses Runtime's existing create-only writer. A return
    reports delivery only; Runtime must independently verify its actual receipt.
    On failure partial keeps every generated original, the current oracle prefix
    and the exact pending bytes. This function performs no automatic retry.
    """
    if (type(partial) is not dict or partial or not callable(retain)
            or not callable(checkpoint)):
        raise ValueError("fresh partial and existing Runtime callbacks required")
    partial.update(stage="entry", originals={}, records={}, pending=None,
                   data_bytes=0, checkpoint_attempts=0, retention_attempts=0,
                   retention_returns=0, oracle_work=new_work(), case_progress=None, fixture_progress=None,
                   actual_hia_calls=0, actual_native_calls=0, completed=False,
                   primary_exception=None, primary_traceback=None,
                   secondary_exceptions=[], secondary_diagnostic_lost=False,
                   provisional=None)
    start_wall, start_cpu = None, None

    def remember_secondary(stage, error):
        try:
            partial["secondary_exceptions"].append({
                "stage": stage, "exception": error,
                "traceback": error.__traceback__,
            })
        except BaseException:
            try:
                partial["secondary_diagnostic_lost"] = True
            except BaseException:
                pass

    def check():
        partial["checkpoint_attempts"] += 1
        if partial["checkpoint_attempts"] > MAX_CHECKPOINT_ATTEMPTS:
            raise ValueError("fixed preparation checkpoint cap")
        checkpoint()

    def save(name, raw):
        partial["pending"] = {"path": name, "bytes": raw}
        limit = 4096 if name.endswith("/ORACLE.json") else 65536 if name == "PREPARATION.json" else MAX_FILE_BYTES
        if (type(name) is not str or len(name) > 128 or type(raw) is not bytes
                or len(raw) > limit or name in partial["originals"]
                or len(partial["originals"]) >= MAX_FILES
                or partial["data_bytes"] + len(raw) > MAX_DATA_BYTES):
            raise ValueError("fixed preparation original capacity")
        check()
        record = {"path": name, "bytes": len(raw), "sha256": sha256(raw).hexdigest()}
        partial["originals"][name] = raw
        partial["data_bytes"] += len(raw)
        partial["retention_attempts"] += 1
        retain(name, raw)
        partial["retention_returns"] += 1
        partial["records"][name] = record
        check()
        partial["pending"] = None
        return record

    try:
        start_wall = time.monotonic_ns()
        start_cpu = time.process_time_ns()
        check()
        cases, summaries = [], []
        for index, name in enumerate(NAMES):
            partial.update(stage="fixture", case_index=index, case_name=name)
            fixture_progress = {}
            partial["fixture_progress"] = fixture_progress
            case = make_case(index, checkpoint=check, progress=fixture_progress)
            prefix = "cases/" + ("%02d_" % index) + name + "/"
            input_record = save(prefix + "input.bin", case["input"])
            initial_record = save(prefix + "initial_output.bin", case["initial_output"])
            progress = {}
            partial.update(stage="oracle", case_progress=progress)
            before = dict(partial["oracle_work"])
            status, output = expected_output(
                case["input"], case["initial_output"], checkpoint=check,
                work=partial["oracle_work"], progress=progress)
            output_record = save(prefix + "expected_output.bin", output)
            check_hand_anchors(case, status, output, checkpoint=check)
            expected = {
                "status": "returned", "values": [status],
                "buffers": [_observation(0, "readbuf", input_record),
                            _observation(1, "mutbuf", output_record)],
            }
            cases.append({
                "function": "dr_render",
                "arguments": [{"bytes_hex": case["input"].hex()},
                              {"bytes_hex": case["initial_output"].hex()}],
            })
            summary = {
                "schema": "hepta.hia-renderer.independent-case-original.v1",
                "index": index, "name": name, "kind": case["kind"], "n": case["n"],
                "weight_numerator_hex": hex(case["weight"]), "weight_denominator_bits": 127,
                "input": input_record, "initial_output": initial_record,
                "expected_output": output_record, "expected_core_status": status,
                "expected_observation": expected,
                "expected_abi_status": 0, "expected_full_buffer_bound": True,
                "oracle_work_before": before, "oracle_work_after": dict(partial["oracle_work"]),
                "last_signed_numerator_hex": None if status else hex(progress["numerator"]),
                "maximum_round_error_numerator_hex": None if status else hex(progress["maximum_error"]),
                "maximum_observed_numerator_bits": progress["maximum_integer_bits"],
                "expected_is_observation": False, "candidate_calls": 0,
            }
            save(prefix + "ORACLE.json", _json(summary))
            summaries.append(summary)
            partial["case_progress"] = None
            partial["fixture_progress"] = None
        work = partial["oracle_work"]
        exact = {
            "oracle_attempts": 12, "oracle_returns": 12, "normal_returns": 8,
            "rejected_returns": 4, "domain_attempts": 48800, "domain_checks": 48800,
            "round_attempts": 19520, "rounded_words": 19520,
        }
        if any(work[key] != value for key, value in exact.items()):
            raise AssertionError("fixed preparation actual counter mismatch")
        if work["search_attempts"] != work["search_comparisons"]:
            raise AssertionError("incomplete independent rounding search")
        workload = {
            "schema": "hepta.hia.agent.workload.v2",
            "foreign_buffer_exports": [{"function": "dr_render", "max_buffer_bytes": 32836}],
            "cases": cases, "warmup_iterations": 0, "repetitions": 1,
        }
        workload_record = save("WORKLOAD.json", _json(workload))
        objective_record = save("OBJECTIVE.json", _json(OBJECTIVE))
        cost_record = save("COST_POLICY.json", _json(COST_POLICY))
        receipt = {
            "schema": "hepta.hia-renderer.workload-preparation.v1",
            "candidate_source_blob": CANDIDATE_BLOB, "candidate_source_sha256": CANDIDATE_SHA256,
            "source_acceptance_blob": SOURCE_ACCEPTANCE,
            "oracle_source_blob": ORACLE_BLOB, "fixture_source_blob": FIXTURE_BLOB,
            "workload": workload_record, "objective": objective_record, "cost_policy": cost_record,
            "cases": summaries, "actual_oracle_work": dict(work),
            "actual_reference_vm_calls": 0, "actual_native_calls": 0,
            "planned_hia_evaluations": 1, "planned_reference_vm_calls": 24,
            "planned_native_calls": 24, "planned_measured_native_calls": 24,
            "warmup_calls": 0, "adoption_calls": 0,
            "workload_external_snapshot_bytes": sum(
                row["input"]["bytes"] + row["initial_output"]["bytes"] for row in summaries),
            "declared_source_identity_is_runtime_attestation": False,
            "records_before_this_receipt": list(partial["records"].values()),
            "checkpoint_attempts_before_this_receipt": partial["checkpoint_attempts"],
            "retention_returns_before_this_receipt": partial["retention_returns"],
            "preparation_wall_ns_through_receipt_construction": str(time.monotonic_ns() - start_wall),
            "preparation_cpu_ns_through_receipt_construction": str(time.process_time_ns() - start_cpu),
            "expected_bytes_are_actual_native_capture": False,
        }
        receipt_record = save("PREPARATION.json", _json(receipt))
        result = {"workload": workload_record, "objective": objective_record,
                  "cost_policy": cost_record, "receipt": receipt_record}
        partial.update(stage="last_deadline", preparation_receipt=receipt_record,
                       provisional=result,
                       wall_ns_before_final_checkpoint=str(time.monotonic_ns() - start_wall),
                       cpu_ns_before_final_checkpoint=str(time.process_time_ns() - start_cpu))
        check()
        partial.update(stage="prepared", completed=True)
        return result
    except BaseException as primary:
        # Diagnostic work must never replace the original exception or traceback.
        try:
            try:
                partial["primary_exception"] = primary
                partial["primary_traceback"] = primary.__traceback__
                partial["completed"] = False
            except BaseException as error:
                remember_secondary("primary_capture", error)
            for name, clock, origin in (
                    ("wall_ns_through_failure", time.monotonic_ns, start_wall),
                    ("cpu_ns_through_failure", time.process_time_ns, start_cpu)):
                try:
                    partial[name] = None if origin is None else str(clock() - origin)
                except BaseException as error:
                    remember_secondary(name, error)
        except BaseException as error:
            remember_secondary("failure_diagnostics", error)
        raise
