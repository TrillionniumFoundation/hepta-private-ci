#!/usr/bin/env python3
"""Bind a successful durable capture exit to unchanged cache bytes; no model calls."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("act2_binding_common", HERE / "COMMON.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
need = C.need


def validate_capture(p, raw_protocol, job_id):
    need(type(job_id) is str and re.fullmatch(r"[0-9a-f]+-[0-9a-f]+-[0-9a-f]+", job_id),
         "explicit existing capture job identity")
    root = Path(p["durable_jobs_root"]) / job_id
    need(root.resolve(strict=True) == root, "canonical durable capture job directory")
    raw = {name: C.read(root / name) for name in
           ("request.json", "started.json", "child.json", "exit.json", "exit.witness.json", "stdout.log", "stderr.log")}
    request, started, child, exit_record, witness = (
        json.loads(raw[name]) for name in ("request.json", "started.json", "child.json", "exit.json", "exit.witness.json"))
    command = [part.replace("{protocol_sha256}", C.pin(raw_protocol)["sha256"])
               for part in p["capture_command"]["args"]]
    need(request["job_id"] == started["job_id"] == exit_record["job_id"] == witness["job_id"] == job_id and
         request["launch_nonce"] == started["launch_nonce"] == exit_record["launch_nonce"] == witness["launch_nonce"],
         "original launch identity across durable terminal")
    need(request["executable"] == p["capture_command"]["executable"] and request["args"] == command and
         request["cwd"] == str(HERE) and request["job_dir"] == str(root), "exact capture command and source")
    need(request["platform"] == "linux" and request["terminal_publication_protocol"] == 1 and
         request["execution_mode"] == "operator" and request["env"] == {}, "original explicit process contract")
    resources = p["capture_resources"]
    for field in ("memory_max_bytes", "cpu_quota_percent", "nice", "timeout_seconds"):
        need(request[field] == resources[field], "fixed capture resource: " + field)
    need(request["unit"] == "hepta-runtime-job-" + job_id, "capture unit identity")
    need(exit_record["exit_code"] == 0 and exit_record["terminal_publication_protocol"] == 1 and
         exit_record["output_complete"] and exit_record["output_durable"] and
         not exit_record["cancelled"] and not exit_record["timed_out"] and
         exit_record["log_synced"] == {"stdout": True, "stderr": True} and
         exit_record["log_truncated"] == {"stdout": False, "stderr": False} and
         exit_record["log_errors"] == {"stdout": None, "stderr": None},
         "trusted complete successful capture terminal")
    need(witness["terminal_publication_protocol"] == 1 and
         witness["exit_sha256"] == C.pin(raw["exit.json"])["sha256"], "exact original exit witness")
    for label in ("stdout", "stderr"):
        need(exit_record["log_bytes"][label]["seen"] == exit_record["log_bytes"][label]["stored"] ==
             len(raw[label + ".log"]), "complete capture log identity")
    need(type(child["pid"]) is int and child["pid"] > 0 and
         child["identity"]["kind"] == started["supervisor_identity"]["kind"] == "proc_start_ticks",
         "original process identity witnesses")
    capture_root = HERE / "capture_q1"
    captured_raw = C.read(capture_root / "RESULT.json", cap=1 << 20)
    captured = json.loads(captured_raw)
    stdout = json.loads(raw["stdout.log"])
    need(captured["schema"] == "hepta.actual-act2-B-cache-capture.v1" and
         captured["status"] == stdout["status"] == "passed" and not captured["failures"] and
         captured["phase"] == "complete" and captured["protocol"] == C.pin(raw_protocol) and
         captured["source"] == p["new_sources"]["CAPTURE.py"] and
         stdout["result"] == C.pin(captured_raw) and stdout["counts"] == captured["counts"],
         "successful capture output bound to durable stdout")
    for key in ("head_intents", "head_returns", "base_hook_returns",
                "A_linear_intents", "A_linear_returns", "B_linear_intents", "B_linear_returns"):
        need(captured["counts"][key] == 72, "complete actual capture count")
    for key in ("v2_inference", "full_encoder", "backward", "optimizer", "Core", "native", "owned_slot_invocations"):
        need(captured["counts"][key] == 0, "capture-only scope")
    need(captured["complete_rows"] == 72 and captured["total_actual_linear_returns_including_base"] == 216 and
         captured["parameter_words_unchanged"] and captured["capture_hook_removed_and_local_F_restored"] and
         captured["global_torch_linear_unchanged"], "actual capture contract")
    task_cgroup = captured["resource_readback"]["task_cgroup"]
    need(Path(task_cgroup["path"]).name == request["unit"] + ".service" and
         task_cgroup["memory.max"] == str(resources["memory_max_bytes"]), "actual capture cgroup identity")
    quota, period = task_cgroup["cpu.max"].split()
    need(quota != "max" and int(quota) * 100 == resources["cpu_quota_percent"] * int(period),
         "actual capture CPU quota")
    need(captured["resource_readback"]["pid"] == child["pid"], "capture is the actual durable child")
    expected_inputs = {name: {key: item[key] for key in ("bytes", "sha256")} for name, item in p["inputs"].items()}
    need(captured["sources_before"] == captured["sources_after"] == p["new_sources"] and
         captured["inputs_before"] == captured["inputs_after"] == expected_inputs, "complete capture before/after gates")
    sources_now, inputs_now = C.check_sources(HERE, p), C.check_inputs(p)
    need(sources_now == captured["sources_after"] and inputs_now == captured["inputs_after"],
         "capture dependency remains unchanged")
    cache_files = {}
    need(set(captured["outputs"]) == {"BASE", "T", "B_PRODUCT", "LOGITS"}, "complete captured boundary outputs")
    for name, size in (("BASE", 576), ("T", 288), ("B_PRODUCT", 576), ("LOGITS", 576)):
        identity = captured["outputs"][name]
        need(identity["bytes"] == size, "captured boundary extent")
        path = capture_root / (name + ".private.f32le")
        cache_files[path.name] = C.pin(C.read(path, identity))
    cache_files["CAPTURE_TRACE.private.json"] = C.pin(C.read(
        capture_root / "CAPTURE_TRACE.private.json", captured["capture_trace"]))
    need(captured["function_cache_key_identity"] == C.pin(C.canonical(captured["function_cache_key"])),
         "canonical reusable cache key")
    return {"schema": "hepta.act2-cache-trusted-capture-binding.v1", "protocol": C.pin(raw_protocol),
            "capture_job_id": job_id, "capture_job_root": str(root),
            "capture_terminal": {"exit_code": 0, "complete": True, "durable": True,
                                "cancelled": False, "timed_out": False, "launch_nonce": request["launch_nonce"]},
            "durable_files": {name: C.pin(data) for name, data in raw.items()},
            "capture_result": C.pin(captured_raw), "cache_files": cache_files,
            "function_cache_key_identity": captured["function_cache_key_identity"],
            "source_after": sources_now, "inputs_after": inputs_now,
            "capture_cgroup": task_cgroup, "captures": 72,
            "binding_new_model_calls": 0, "binding_new_Core_or_native_calls": 0,
            "original_exit_witness_required": True, "missing_or_unknown_terminal_is_refused": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--capture-job", required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site, "isolated binding interpreter")
    p, raw = C.protocol(HERE, args.protocol, args.protocol_sha256)
    binding = validate_capture(p, raw, args.capture_job)
    identity = C.write(HERE / "CAPTURE_BINDING.json", binding)
    print(json.dumps({"passed": True, "capture_job": args.capture_job,
                      "binding": identity, "new_model_calls": 0}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
