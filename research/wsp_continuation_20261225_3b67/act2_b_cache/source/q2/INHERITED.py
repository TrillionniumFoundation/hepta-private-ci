"""Read-only reuse of the original successful capture and completed q1 oracle."""
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("b2_recovery_common", HERE / "COMMON.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
need = C.need


def identified(item):
    return C.read(item["path"], {key: item[key] for key in ("bytes", "sha256")})


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def load(p, capture_job, binding_sha256):
    recovery = p["recovery"]
    need(capture_job == recovery["capture_job"], "only original actual capture job")
    old_raw = identified(recovery["capture_protocol"])
    old = json.loads(old_raw)
    root = Path(old["root"])
    need(str(root) == recovery["prior_root"] and p["inputs"] == old["inputs"],
         "separate unchanged original capture protocol and original inputs")
    need(p["new_sources"]["B2_PROGRAM.hia"] == old["new_sources"]["B2_PROGRAM.hia"],
         "unchanged numeric HIA program")
    for item in recovery["prior_files"].values():
        identified(item)
    C.read(root / "BIND_CAPTURE.py", old["new_sources"]["BIND_CAPTURE.py"])
    binder = module("original_b2_capture_binding", root / "BIND_CAPTURE.py")
    binding_raw = identified(recovery["capture_binding"])
    need(C.pin(binding_raw)["sha256"] == binding_sha256, "explicit original binding identity")
    binding = json.loads(binding_raw)
    need(binder.validate_capture(old, old_raw, capture_job) == binding,
         "original capture validated against its own original protocol")
    capture_raw = C.read(root / "capture_q1/RESULT.json", binding["capture_result"])
    capture = json.loads(capture_raw)
    failure_raw = identified(recovery["prior_result"])
    failure = json.loads(failure_raw)
    need(failure["passed"] is False and failure["phase"] == "artifact_context_admission" and
         failure["execution_request_started"] is False and
         all(value == 0 for value in failure["compile_counts"].values()) and
         failure["actual_Torch_products_and_logits_exact_before_native"] is True, "known q1 failure boundary")
    job = Path(p["durable_jobs_root"]) / recovery["prior_native_job"]
    request_raw, exit_raw, witness_raw = (C.read(job / name) for name in
                                         ("request.json", "exit.json", "exit.witness.json"))
    request, terminal, witness = (json.loads(raw) for raw in (request_raw, exit_raw, witness_raw))
    jid = recovery["prior_native_job"]
    need(request["job_id"] == terminal["job_id"] == witness["job_id"] == jid and
         request["launch_nonce"] == terminal["launch_nonce"] == witness["launch_nonce"] and
         witness["exit_sha256"] == C.pin(exit_raw)["sha256"], "original failed native launch and exit witness")
    command = [item.replace("{protocol_sha256}", C.pin(old_raw)["sha256"])
                    .replace("{capture_job_id}", capture_job).replace("{capture_binding_sha256}", binding_sha256)
               for item in old["native_command"]["args"]]
    need(request["executable"] == old["native_command"]["executable"] and request["args"] == command and
         request["cwd"] == str(root), "original failed command")
    need(terminal["exit_code"] == 1 and terminal["output_complete"] and terminal["output_durable"] and
         not terminal["cancelled"] and not terminal["timed_out"] and
         terminal["log_errors"] == {"stdout": None, "stderr": None} and
         terminal["log_synced"] == {"stdout": True, "stderr": True} and
         terminal["log_truncated"] == {"stdout": False, "stderr": False}, "known complete q1 terminal")
    for label in ("stdout", "stderr"):
        log = C.read(job / (label + ".log"))
        need(len(log) == terminal["log_bytes"][label]["seen"] == terminal["log_bytes"][label]["stored"],
             "complete original native log")
    journal_raw = identified(recovery["prior_journal"])
    rows = [json.loads(line) for line in journal_raw.splitlines()]
    need(len(rows) == 12, "original complete six-pair journal")
    tools = []
    for index in range(6):
        intent, response = rows[2 * index:2 * index + 2]
        need(intent["phase"] == "intent" and response["phase"] == "response" and
             intent["sequence"] == response["sequence"] == index + 1 and
             intent["tool"] == response["tool"], "original intent/response pairing")
        tools.append((intent["tool"], response["response"]["status"]))
    need(tools == [("hia_describe", "completed"), ("hia_read", "completed"),
                   ("hia_artifact", "completed"), ("hia_artifact", "completed"),
                   ("hia_artifact", "completed"), ("hia_context", "rejected")] and
         rows[-1]["response"]["error"]["code"] == "E_HIA_SCHEMA", "no prior compiler or execution dispatch")
    oracle_raw = identified(recovery["prior_oracle"])
    workload_raw = identified(recovery["prior_workload"])
    oracle, workload = json.loads(oracle_raw), json.loads(workload_raw)
    need(C.pin(oracle_raw) == failure["oracle"] and C.pin(workload_raw) == failure["workload"],
         "original completed oracle and rejected workload bytes")
    need(oracle["counts"] == failure["oracle_counts"] == recovery["completed_q1_oracle_counts"],
         "original actual oracle accounting")
    need(len(oracle["cases"]) == len(workload["cases"]) == 222 and
         sum(len(row["oracle"]["scalar_trace"]) for row in oracle["cases"]) == 871,
         "original complete stored trace extent")
    return {"prior_root": str(root), "prior_protocol": old, "prior_protocol_raw": old_raw,
            "binding": binding, "binding_raw": binding_raw, "capture": capture,
            "prior_result": failure, "prior_result_raw": failure_raw,
            "oracle": oracle, "oracle_raw": oracle_raw, "workload": workload, "workload_raw": workload_raw,
            "prior_exit": C.pin(exit_raw), "prior_journal": C.pin(journal_raw)}


def repair_workload(oracle, original):
    """Remove only the unsupported snapshot.kind fields; do no arithmetic."""
    fixed = json.loads(json.dumps(original, sort_keys=True, allow_nan=False))
    need(len(original["cases"]) == len(oracle["cases"]) == 222 and
         original["schema"] == "hepta.hia.agent.workload.v2" and
         original["warmup_iterations"] == 0 and original["repetitions"] == 1, "original case axis")
    removed = 0
    for item, prior, row in zip(fixed["cases"], original["cases"], oracle["cases"]):
        need(prior["function"] == row["function"] == "act2_b2_rne" and
             prior["arguments"] == row["arguments"] and prior["expected"] == row["oracle"]["expected_observation"],
             "original full expected observation and argument binding")
        need(len(item["arguments"]) == 2, "two frozen borrowed buffers")
        for index, argument in enumerate(item["arguments"]):
            need(set(argument) == {"kind", "bytes_hex"} and
                 argument["kind"] == ("readbuf" if index == 0 else "mutbuf"), "exact unsupported extra field")
            del argument["kind"]
            removed += 1
    restored = json.loads(json.dumps(fixed, sort_keys=True, allow_nan=False))
    for item in restored["cases"]:
        for index, argument in enumerate(item["arguments"]):
            argument["kind"] = "readbuf" if index == 0 else "mutbuf"
    need(restored == original and removed == 444, "only 444 snapshot.kind fields removed")
    return fixed, {"removed_snapshot_kind_fields": removed, "case_order_and_payloads_unchanged": True,
                   "all_original_expected_observations_unchanged": True, "original_oracle_bytes_unchanged": True,
                   "new_reference_or_model_calls": 0}
