"""Pure envelopes and receipt checks for one isolated ordinary HIA workflow."""
from hashlib import sha256
import copy
import json


def require(ok, name):
    if not ok:
        raise RuntimeError(name)


def wire(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def pointer(value, path):
    for part in path.split("/")[1:]:
        part = part.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if type(value) is list else value[part]
    return value


def assign(value, path, replacement):
    parts = path.split("/")[1:]
    for part in parts[:-1]:
        part = part.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if type(value) is list else value[part]
    leaf = parts[-1].replace("~1", "/").replace("~0", "~")
    value[int(leaf) if type(value) is list else leaf] = copy.deepcopy(replacement)


def arguments(step, manifest, previous):
    result = copy.deepcopy(step["arguments"])
    for dest, name in step["profile_bindings"].items():
        value = manifest
        for part in name.split("."):
            value = value[part]
        assign(result, dest, value)
    for dest, source in step["bindings"].items():
        assign(result, dest, pointer(previous[source["step"]], source["pointer"]))
    return result


def envelope(tool, args, installation, profile_sha256):
    value = {"schema": "hia-agent-worker-request-v1", "tool": tool,
             "arguments": args, "profile_sha256": profile_sha256,
             "catalog_sha256": installation["catalog_sha256"]}
    value["request_sha256"] = sha256(wire(value)).hexdigest()
    return value


def report(raw, sent, installation):
    lines = raw.splitlines()
    require(len(lines) == 1, "one_complete_worker_report")
    result = json.loads(lines[0])
    require(result["schema"] == "hia-agent-worker-report-v1" and result["complete"] is True,
            "worker_protocol_complete")
    for key in ("tool", "request_sha256", "profile_sha256", "catalog_sha256"):
        require(result[key] == sent[key], "worker_correlation:" + key)
    for key in ("backend_sha256", "worker_sha256"):
        require(result[key] == installation[key], "worker_installation:" + key)
    require(result["response"]["contract_version"] == "hepta.hia.agent-native.v1",
            "service_contract")
    return result["response"]


def step_result(step, response):
    expected = step["expected"]
    require(response["status"] == expected["status"], "step_status:" + step["id"])
    if response["status"] == "rejected":
        error = response["error"]
        for name in ("code", "phase", "message"):
            require(error[name] == expected[name], "exact_abi_refusal:" + name)
        require(error["retry_action"] == "correct_input" and error["details_artifact"] is None,
                "admission_refusal_has_no_started_child_receipt")
        require("result" not in response, "rejection_is_not_measurement")
        return
    value = response["result"]
    if step["tool"] == "hia_verify":
        require(len(value["checks"]) == len(step["arguments"]["claims"]), "claim_inventory")
        require([x["claim"] for x in value["checks"]] == step["arguments"]["claims"]
                and all(x["status"] == "proved" for x in value["checks"]),
                "all_exact_requested_claims_proved")
        require(value["adopted"] is False, "no_adoption")
    if step["id"] == "positive_12.evaluate":
        for name in ("report_complete", "planned_workload_complete", "termination_confirmed", "outcome"):
            require(value[name] == expected[name], "positive_evaluation:" + name)
        require(value["adopted"] is False, "no_adoption")


def positive_measurements(measurements, cases, read_json, read_bytes):
    require(measurements["outcome"] == "unchanged"
            and measurements["planned_workload_complete"] is True
            and measurements["planned_cases"] == len(cases) == 12,
            "complete_12_measurement")
    require(measurements["baseline_artifact"] == measurements["candidate_artifact"],
            "same_program_regression")
    summary = measurements["ordinary_process_output"]
    require(summary["complete"] is True and summary["captures"] == 4
            and summary["scope"] == "all started reference and native children",
            "all_four_complete_output_captures")
    runs, ordinals = [], set()
    for label in ("baseline", "candidate"):
        native = measurements["native_runs"][label]
        require(native["traps"] == [], "no_planned_traps")
        for mode, run in (("reference", measurements["reference_runs"][label]),
                          ("native", native["normal"])):
            require(run["status"] == "returned" and run["returncode"] == 0
                    and run["started"] is True and run["termination_confirmed"] is True,
                    "actual_child_returned:" + mode + ":" + label)
            child = run["report"]
            require(child["complete"] is True and child["planned_cases"] == 12
                    and child["completed_cases"] == 12 and len(child["observations"]) == 12,
                    "complete_actual_child_cases")
            require(child["warmup"] == 0 and child["repetitions"] == 1,
                    "fixed_repetitions")
            if mode == "native":
                require(child["measured_calls"] == 12, "actual_native_calls")
            for case, observed in zip(cases, child["observations"]):
                require(observed["status"] == "returned"
                        and observed["values"] == case["expected"]["values"],
                        "exact_word_return")
                if mode == "native":
                    require(observed["mismatch"] is False, "native_exact_word_match")
            output = run["process_output"]
            require(output["complete"] is True, "run_retention_complete")
            receipt = read_json(output["receipt"])
            obs = receipt["observation"]
            binding = receipt["binding"]
            require(binding["tool"] == "hia_evaluate" and binding["context"] == measurements["context"]
                    and binding["baseline"] == measurements["baseline_artifact"]
                    and binding["candidate"] == measurements["candidate_artifact"], "output_binding")
            require(type(receipt["ordinal"]) is int and 0 <= receipt["ordinal"] < 4
                    and receipt["ordinal"] == output["ordinal"] and receipt["ordinal"] not in ordinals,
                    "unique_child_capture")
            ordinals.add(receipt["ordinal"])
            require(receipt["schema"] == "hepta.hia.agent.process-output.v1"
                    and receipt["operation_complete"] is True
                    and receipt["retention_errors"] == []
                    and obs["scope"] == {"phase": mode, "subject": label}
                    and obs["pipes_drained"] is True
                    and obs["group_absence_observed"] is True
                    and obs["returncode"] == 0 and obs["timed_out"] is False
                    and obs["first_error"] is None, "full_child_output_receipt")
            for stream in ("stdout", "stderr"):
                row = receipt["streams"][stream]
                data = read_bytes(row["artifact"])
                require(row["complete"] is True and row["observed_scope"] == "complete_stream"
                        and len(data) == row["retained_bytes"] == row["observed_bytes"]
                        and sha256(data).hexdigest() == row["retained_sha256"]
                        == row["observed_sha256"] == run[stream + "_sha256"],
                        "complete_raw_child_stream:" + stream)
            runs.append({"phase": mode, "subject": label, "receipt": output["receipt"],
                         "wall_ns": run["wall_ns"], "returncode": run["returncode"]})
    require(len(measurements["observations"]) == 12, "paired_observation_count")
    return {"word_cases": 12, "reference_cases": 24, "native_measured_calls": 24,
            "complete_child_streams": 8, "children": runs,
            "floating_point_evaluation": False, "hardware_CAS": False,
            "whole_batch_atomicity": False, "adopted": False}
