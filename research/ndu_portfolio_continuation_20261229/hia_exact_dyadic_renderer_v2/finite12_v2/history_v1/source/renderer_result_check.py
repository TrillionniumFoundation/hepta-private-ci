"""Read-only finite12 retained-report comparison. No HIA or oracle calls."""
from hashlib import sha256
import json

CAPS = {"workload": 1 << 20, "preparation": 1 << 16,
        "measurements": 8 << 20, "evaluation": 1 << 20, "ledger": 4 << 20}
BINDING_KEYS = {"context", "native_artifact", "native_artifact_bytes",
                "workload_artifact", "objective_artifact", "core_sha256",
                "preparation_sha256", "measurements_artifact",
                "evaluation_artifact", "ledger_artifact"}


def _same(left, right):
    return json.dumps(left, sort_keys=True, separators=(",", ":"), allow_nan=False) == json.dumps(
        right, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _require(condition, message):
    if condition is not True:
        raise AssertionError(message)


def _integer(value, expected, name):
    _require(type(value) is int and value == expected, name)


def _value(row):
    return {key: row[key] for key in ("status", "values", "buffers")}


def check_retained(raws, binding, *, checkpoint, partial):
    """Runtime binds retained originals before this read-only comparison.

    It grants no execution/owner authority. Failure retains raw inputs and the
    actual comparison prefix. There is no renderer, reference or report retry.
    """
    if (type(raws) is not dict or set(raws) != set(CAPS)
            or type(binding) is not dict or set(binding) != BINDING_KEYS
            or type(partial) is not dict or partial or not callable(checkpoint)):
        raise ValueError("fixed retained-report inputs required")
    partial.update(stage="entry", raws=raws, binding=binding, checked_rows=[],
                   provisional=None, delivered=False)
    try:
        hashes = {
            "workload": binding["workload_artifact"]["sha256"],
            "preparation": binding["preparation_sha256"],
            "measurements": binding["measurements_artifact"]["sha256"],
            "evaluation": binding["evaluation_artifact"]["sha256"],
            "ledger": binding["ledger_artifact"]["sha256"],
        }
        docs = {}
        for name in CAPS:
            checkpoint()
            raw = raws[name]
            _require(type(raw) is bytes and len(raw) <= CAPS[name], name + " raw bound")
            digest = hashes[name]
            _require(type(digest) is str and len(digest) == 64
                     and all(c in "0123456789abcdef" for c in digest), name + " digest shape")
            _require(sha256(raw).hexdigest() == digest, name + " exact raw identity")
            docs[name] = json.loads(raw)
        workload, prep = docs["workload"], docs["preparation"]
        measured, evaluated, ledger = docs["measurements"], docs["evaluation"], docs["ledger"]
        schemas = {"workload": "hepta.hia.agent.workload.v2",
                   "preparation": "hepta.hia-renderer.workload-preparation.v1",
                   "measurements": "hepta.hia.agent.measurements.v1",
                   "evaluation": "hepta.hia.agent.evaluation.v1",
                   "ledger": "hepta.hia.agent.cost-ledger.v1"}
        for name, schema in schemas.items():
            _require(docs[name]["schema"] == schema, name + " schema")
        _require(prep["candidate_source_blob"] == "13b1c85d7c5228e0a43a3e429e19c73aa51ef4bc",
                 "frozen HIA source")
        _require(prep["oracle_source_blob"] == "17d9938f9ba520b0e466a2fb014fa007540ae1f8", "oracle source binding")
        _require(prep["fixture_source_blob"] == "e91b81afaa08b17f0232c21a098596bc8d5fdd9b", "fixture source binding")
        _require(prep["source_acceptance_blob"] == "cb8ec6f979c2ffda7cea892a350311e7052b704b", "candidate source review")
        _require(prep["workload"]["sha256"] == hashes["workload"], "prepared workload binding")
        _integer(workload["warmup_iterations"], 0, "warmup")
        _integer(workload["repetitions"], 1, "repetitions")
        _require(_same(workload["foreign_buffer_exports"],
                       [{"function": "dr_render", "max_buffer_bytes": 32836}]), "borrowed export")
        for rows in (workload["cases"], prep["cases"], measured["observations"]):
            _integer(len(rows), 12, "case count")
        _integer(measured["planned_cases"], 12, "planned cases")
        for document in (measured, evaluated, ledger):
            _require(_same(document["context"], binding["context"]), "original context")
        for document in (measured, evaluated):
            for label in ("baseline", "candidate"):
                _require(_same(document[label + "_artifact"], binding["native_artifact"]),
                         "same original artifact on both labels")
            _require(document["planned_workload_complete"] is True, "complete workload")
            _require(document["outcome"] == "unchanged", "same-artifact finite outcome")
        for field in ("workload", "objective"):
            _require(_same(measured[field], binding[field + "_artifact"]), field + " reference")
        _require(_same(evaluated["measurements"], binding["measurements_artifact"]), "measurement reference")
        _require(_same(evaluated["full_cost_ledger"], binding["ledger_artifact"]), "ledger reference")
        _require(evaluated["report_complete"] is True and evaluated["termination_confirmed"] is True,
                 "confirmed original evaluation return")
        _require(evaluated["adopted"] is False and evaluated["net_optimization_benefit_proved"] is False,
                 "no adoption or net-benefit claim")
        for label in ("baseline", "candidate"):
            _require(evaluated[label + "_core_sha256"] == binding["core_sha256"], "same actual Core")
        size = binding["native_artifact_bytes"]
        _require(type(size) is int and 0 < size <= (8 << 20), "captured native artifact size")
        _require(measured["metric"] == "artifact_bytes"
                 and measured["baseline_value"] == str(size)
                 and measured["candidate_value"] == str(size), "unchanged artifact bytes")
        _require(ledger["external_costs_complete"] is False and ledger["entries_truncated"] is False
                 and ledger["net_optimization_benefit_proved"] is False
                 and ledger["future_execution_count"] == "0", "cost scope")
        _require(all(ledger["external_costs"][k] is None
                     for k in ("model_tokens", "model_wall_ns", "discovery_wall_ns")), "unknown external costs")
        counts = {"reference": 0, "native": 0}
        for label in ("baseline", "candidate"):
            checkpoint()
            partial.update(stage="label", current_label=label)
            reference = measured["reference_runs"][label]
            native_bundle = measured["native_runs"][label]
            _require(native_bundle["traps"] == [], "Core refusals must be normal returns")
            native = native_bundle["normal"]
            for run in (reference, native):
                _require(run["status"] == "returned" and run["termination_confirmed"] is True,
                         "confirmed child return")
                _integer(run["returncode"], 0, "child exit")
                report = run["report"]
                _require(report["complete"] is True, "complete child report")
                _integer(report["planned_cases"], 12, "child planned cases")
                _integer(report["completed_cases"], 12, "child completed cases")
                _integer(len(report["observations"]), 12, "child observations")
                _integer(report["warmup"], 0, "child warmup")
                _integer(report["repetitions"], 1, "child repetitions")
            _require(reference["report"]["artifact_sha256"] == binding["core_sha256"],
                     "reference canonical source")
            _require(reference["report"]["native_code_executed"] is False, "VM scope")
            _require(native["report"]["artifact_sha256"] == binding["native_artifact"]["sha256"],
                     "native image identity")
            _integer(native["report"]["measured_calls"], 12, "native measured calls")
            counts["reference"] += reference["report"]["completed_cases"]
            counts["native"] += native["report"]["measured_calls"]
            for index in range(12):
                checkpoint()
                partial["current_index"] = index
                summary = prep["cases"][index]
                case, row = workload["cases"][index], measured["observations"][index]
                _integer(summary["index"], index, "oracle index")
                _integer(row["index"], index, "actual index")
                _require(set(case) == {"function", "arguments"} and case["function"] == "dr_render",
                         "optional expected deliberately absent from service workload")
                _require(row["function"] == "dr_render"
                         and _same(row["arguments"], case["arguments"]), "original call arguments")
                status = 0 if index < 8 else 11 if index < 10 else 10
                _integer(summary["expected_core_status"], status, "fixed expected Core status")
                expected = {"status": "returned", "values": [status], "buffers": [
                    {"argument": 0, "kind": "readbuf", "byte_length": summary["input"]["bytes"],
                     "sha256": summary["input"]["sha256"]},
                    {"argument": 1, "kind": "mutbuf", "byte_length": summary["expected_output"]["bytes"],
                     "sha256": summary["expected_output"]["sha256"]}]}
                _require(_same(summary["expected_observation"], expected), "frozen independent expected")
                vm, machine = row[label + "_vm"], row[label + "_native"]
                _require(_same(vm, reference["report"]["observations"][index]), "full VM report binding")
                _require(_same(machine, native["report"]["observations"][index]), "full native report binding")
                _require(_same(_value(vm), expected), "independent expected VM value and buffer digests")
                _require(_same(_value(machine), expected), "independent expected native value and buffer digests")
                _require(machine["mismatch"] is False, "native service mismatch")
                _require("abi_status" not in machine or
                         type(machine["abi_status"]) is int and machine["abi_status"] == 0, "ABI status")
                partial["checked_rows"].append({"label": label, "index": index, "core_status": status})
        result = {
            "schema": "hepta.hia-renderer.finite12-independent-report-check.v1",
            "scope": "complete-buffer SHA/length/return comparison against retained independent expected bytes",
            "actual_reference_entry_calls": counts["reference"], "actual_native_entry_calls": counts["native"],
            "matched_label_case_rows": len(partial["checked_rows"]),
            "actual_native_raw_buffers_archived": False,
            "universal_native_refinement": False, "adoption_authority": False,
        }
        partial.update(stage="last_deadline", provisional=result)
        checkpoint()
        partial.update(stage="returned", delivered=True)
        return result
    except BaseException as primary:
        partial["primary_exception"] = primary
        raise
