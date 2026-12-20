"""Byte/JSON/static-text checks only. Never import or compile project code."""
from pathlib import Path
import difflib
import hashlib
import json
import re

ROOT = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/torch_v4_import_failure_diagnosis_v1")
spec = json.loads((ROOT / "METADATA_SPEC.json").read_text())
checks = []
def record(label, ok):
    checks.append({"label": label, "pass": bool(ok)})
    if not ok:
        raise ValueError(label)

for item in spec["files"]:
    body = (ROOT / item["file"]).read_bytes()
    record(item["file"] + ":bytes", len(body) == item["bytes"])
    record(item["file"] + ":sha256", hashlib.sha256(body).hexdigest() == item["sha256"])
    git = hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()
    record(item["file"] + ":git", git == item["git_blob"])

old = (ROOT / spec["old_source"]).read_text()
new = (ROOT / spec["new_source"]).read_text()
start = old.index("        print(json.dumps(failure,sort_keys=True,allow_nan=False),flush=True)\n")
suffix = old[start:]
record("old_source_prefix_through_line905_unchanged", new[:start] == old[:start])
record("old_failure_print_and_exit_suffix_unchanged", new.endswith(suffix))
insertion = new[start:len(new)-len(suffix)]
record("only_39_line_2155_byte_insertion", len(insertion.splitlines()) == 39 and len(insertion.encode()) == 2155)
record("remove_only_insertion_recovers_all_original_bytes", new[:start] + new[len(new)-len(suffix):] == old)
record("no_new_import_statement", re.search(r"(?m)^\s*(?:import |from )", insertion) is None)
record("no_new_function_definition", re.search(r"(?m)^\s*def ", insertion) is None)
record("all_existing_function_headers_equal", re.findall(r"(?m)^def .*$", old) == re.findall(r"(?m)^def .*$", new))
stage_pattern = r'trace_stage\("([^"]+)"\)'
record("all_22_stage_calls_equal", re.findall(stage_pattern, old) == re.findall(stage_pattern, new) and len(re.findall(stage_pattern, old)) == 22)
record("no_new_signal_timer_or_process_calls", all(x not in insertion for x in ("signal.", "setitimer", "subprocess", "Popen", "os.system", "exec(", "eval(", "compile(")))
record("failure_walk_and_retention_caps_literal", "failure_seen < 128" in insertion and "len(failure_frames) > 12" in insertion)
record("failure_trace_shares_original_16KiB_and_has_8KiB_cap", "min(8192, max(0, 16384 - TRACE_BYTES))" in insertion)
record("no_traceback_locals_or_globals_values", "f_locals" not in insertion and "f_globals" not in insertion)
generated = "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True), fromfile="a/validate_index3.py", tofile="b/validate_index3.failure_trace.py"))
record("exact_unified_diff", generated == (ROOT / spec["diff"]).read_text())

profile_source = (ROOT / "evidence/import_only.profile_import.py").read_text()
profile_process = json.loads((ROOT / "evidence/import_only.PROCESS.json").read_text())
record("historical_profile_wire_source_exact", profile_process["args"][-1] == profile_source)
raw = json.loads((ROOT / "evidence/import_only.ROOT_ORIGINAL_OBSERVATIONS.json").read_text())
decoded = {k: json.loads(v["content"][0]["text"]) for k, v in raw.items()}
record("historical_actual_launch_args_exact_to_frozen", decoded["launch"]["job"]["args"] == profile_process["args"])
record("historical_normal_success_and_complete_output", decoded["status"]["exit_code"] == 0 and decoded["status"]["state"] == "succeeded" and decoded["status"]["output_complete"] is True and decoded["status"]["output_durable"] is True)
for stream in ("stdout", "stderr"):
    body = (ROOT / ("evidence/import_only." + stream.upper() + ".actual.txt")).read_bytes()
    row = decoded["read"][stream]
    record("historical_" + stream + "_text_and_hex_exact", body == row["text"].encode() == bytes.fromhex(row["bytes_hex"]))
    record("historical_" + stream + "_whole_eof", row["offset"] == 0 and row["size"] == row["next_offset"] == len(body) and row["eof"] is True)

failure_output = (ROOT / "evidence/v4.science.stdout").read_text().splitlines()
stages = [json.loads(s[len("HEPTA_STAGE "):]) for s in failure_output if s.startswith("HEPTA_STAGE ")]
failure = json.loads(failure_output[-1])
record("actual_failure_six_stages_and_no_policy", len(stages) == 6 and stages[-1]["stage"] == "BEFORE_TORCH_IMPORT" and failure["counters"]["policy_entered"] == failure["counters"]["policy_returned"] == 0 and failure["counters"]["checks"] == 37590)
record("actual_failure_alarm_label_preserved", failure["error_type"] == "Limited" and failure["reason"] == "self_alarm85_not_outer_watchdog")
receipt = json.loads((ROOT / "evidence/v4.RECEIPT.json").read_text())
collection = json.loads((ROOT / "evidence/v4.COLLECTION.json").read_text())
record("actual_carrier_failure_stopped_no_science_products", receipt["process_exit_code"] == receipt["systemd_run_client_exit"] == 1 and receipt["unit_stopped_observed"] is True and receipt["unknown_lifecycle"] is False and collection["files"] == {} and collection["complete"] is False)
record("actual_argv_matches_old_science_source", receipt["argv"][-4] == hashlib.sha256(old.encode()).hexdigest())
record("actual_argv_matches_old_science_input", receipt["argv"][-2] == hashlib.sha256((ROOT / "evidence/v4.INPUT.json").read_bytes()).hexdigest())
report = {
    "schema": "hepta.torch-v4-import-failure.metadata-validation.v1",
    "status": "PASS",
    "files": len(spec["files"]),
    "bytes": sum(x["bytes"] for x in spec["files"]),
    "checks": checks,
    "checks_count": len(checks),
    "project_import_AST_compile_science_execution": False,
    "H_calls": 0,
    "ref_changes": 0,
    "functional_correctness_of_new_failure_logger_not_executed": True,
    "root_cause_identified": False
}
out = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
with (ROOT / "METADATA_VALIDATION.json").open("x", encoding="utf-8") as stream:
    stream.write(out)
print(json.dumps({"status": "PASS", "checks": len(checks), "files": len(spec["files"]), "bytes": report["bytes"], "metadata_output_bytes": len(out.encode()), "metadata_output_sha256": hashlib.sha256(out.encode()).hexdigest(), "project_source_not_executed": True}, sort_keys=True))
