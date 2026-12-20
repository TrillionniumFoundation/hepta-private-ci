import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT.parent / "continuous_policy_two_stage_torch_observable_transport_v5"
checks = 0

def need(x, why):
    global checks
    checks += 1
    if not x:
        raise AssertionError(why)

def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def unwrap(x):
    need(not x.get("isError", False), "normal tool response")
    return x.get("structuredContent") or json.loads(next(t["text"] for t in x["content"] if t["type"] == "text"))

evidence_raw = (ROOT / "ROOT_ACTUAL_STAGE_OBSERVATIONS.json").read_bytes()
e = json.loads(evidence_raw)
status = unwrap(e["original_status"])
launch = unwrap(e["original_launch"])
logs = unwrap(e["original_logs"])
fence = unwrap(e["original_retirement"])
need(status["job_id"] == launch["job"]["id"] == "1a2945a13d1-d253-109", "same original recovery job")
need(status["state"] == "succeeded" and status["exit_code"] == 0 and status["terminal_publication_confirmed"], "original terminal")
need(status["output_complete"] and status["output_durable"] and not status["log_truncated"]["stdout"] and not status["log_truncated"]["stderr"], "complete original logs")
need(logs["job_id"] == status["job_id"] and logs["stdout"]["eof"] and logs["stderr"]["eof"] and logs["stderr"]["size"] == 0, "original streams")
stdout = json.loads(logs["stdout"]["text"])
need(stdout == {"complete": True, "exit_code": 0, "failure": None, "scientific_unit_started": False}, "original stdout")
need(fence["job_id"] == "1a293ea1fd1-774e-ca3e" and fence["future_original_launch_fenced"] and fence["retirement_publication_confirmed"], "original launch fenced")
need(fence["historical_execution_outcome"] == "unknown", "old history retained")
request = json.loads((ROOT / "STAGE_PROCESS.json").read_text())
need(request == e["request"] and launch["job"]["idempotency_key"] == request["idempotency_key"], "new frozen management identity")
need(launch["job"]["args"] == request["args"] and not launch["reused"], "exact original arguments")
need(launch["job"]["request_digest"] == fence["request_digest"] == "c3d308ca96789d3a16cb60a8cef14af3a9fae7ca83e2f514eb1c368b7de1dac3", "same workload digest separate management identity")
files = e["full_files"]
need(files["truncated"] is False and files["encoding"] == "utf-8" and not files["atomic_snapshot"], "honest complete independent-file read")
by_name = {}
for row in files["files"]:
    name = Path(row["path"]).name
    need(name not in by_name and row["eof"], "unique full original file")
    raw = row["text"].encode()
    need(len(raw) == row["size"] and hashlib.sha256(raw).hexdigest() == row["sha256"], "original file bytes")
    by_name[name] = row
need(set(by_name) == {"STAGING.json", "environment.json", "INPUT.json", "RUN.json", "STAGING_SOURCE.original.py", "validate_index3.py"}, "exact received file set")
stage = json.loads(by_name["STAGING.json"]["text"])
environment = json.loads(by_name["environment.json"]["text"])
need(stage["complete"] and stage["exit_code"] == 0 and stage["scientific_unit_not_started"], "normal staging report")
need(stage["scientific_imports_or_execution"] == stage["subprocesses"] == 0 and not stage["installation_performed"], "staging only")
need(stage["wire_postimage_unchanged"] and stage["original_checkpoint_unchanged"], "reported original postimages")
for remote, local in {"INPUT.json":"INPUT.json", "RUN.json":"RUN.json", "STAGING_SOURCE.original.py":"stage.py", "validate_index3.py":"validate_index3.py"}.items():
    need(by_name[remote]["text"].encode() == (ORIGINAL / local).read_bytes(), "full frozen source/input equality")
expanded = (ORIGINAL / "STAGE_INPUT.expanded.json").read_bytes()
need(ident(expanded)["sha256"] == "5f4a0c7572b6d5a50eec6a616d329395bcd0b8dc6112acf2aff1440c716a40c7", "frozen expanded wire")
conf = json.loads(expanded)
expected = {}
for row in conf["payloads"]:
    raw = row["content"].encode() if row["encoding"] == "utf-8" else base64.b64decode(row["content"], validate=True)
    need(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"], "frozen payload")
    need(row["name"] not in expected, "unique payload")
    expected[row["name"]] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
need(len(expected) == 21, "all 21 payloads")
expected["STAGING_SOURCE.original.py"] = {k: ident((ORIGINAL/"stage.py").read_bytes())[k] for k in ("bytes", "sha256")}
expected["STAGING_INPUT.original.json"] = {k: ident(expanded)[k] for k in ("bytes", "sha256")}
expected["inputs/checkpoint_677d.f32le"] = conf["checkpoint_pin"]
expected["environment.json"] = {"bytes": by_name["environment.json"]["size"], "sha256": by_name["environment.json"]["sha256"]}
need(stage["staged_files"] == expected and len(expected) == stage["staged_count_before_report"] == 25, "exact whole staged namespace map")
need(sum(r["bytes"] for r in expected.values()) == stage["staged_bytes_before_report"] == 5886427, "complete staged bytes")
need(environment["complete"] and environment["scientific_imports_or_queries"] == 0 and not environment["installation_performed"], "environment read-only")
need(environment["python_resolved"]["sha256"] == "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a", "runtime pin")
need(environment["runner_sha256"] == stage["runner"]["sha256"] == "0df08f51d8771a50c224045249cdb935894467a1699181dea23b9d9d3d7b2ef9", "runner pin")
need(environment["input_sha256"] == stage["science_input"]["sha256"] == "59e4453da74d3dac178f1b30c7a5b8bc25502762de8fd3039b79d3f3848cdbfb", "science input pin")
infos = e["file_infos"]
need(len(infos) == 27, "all staged and original file observations")
seen = set()
for entry in infos:
    need(entry["result"]["status"] == "fulfilled", "normal info transport")
    row = unwrap(entry["result"]["value"])
    pin = entry["expected"]
    need(row["path"] not in seen, "unique info path")
    seen.add(row["path"])
    need(row["path"] == pin["path"] and row["size"] == pin["bytes"] and row["sha256"] == pin["sha256"] and row["metadata"]["link_count"] == 1, "independent complete-file postimage")
prefix = conf["task_root"] + "/"
need(seen == {prefix+n for n in expected} | {stage["wire_path"], conf["checkpoint_source"]}, "exact independent file-info coverage")
need(e["science_attempt_absent_at_reception"], "original science still not dispatched")
out = {"schema":"hepta.two-stage-index3.v5-stage-recovery.root-normal.v1", "normal":True, "checks":checks,
       "original_job_id":status["job_id"], "original_request_digest":launch["job"]["request_digest"],
       "management_key":request["idempotency_key"], "stage_exit_code":0, "staged_files":25,
       "staged_bytes":5886427, "independent_file_infos":27, "complete_received_files":6,
       "input_observations":ident(evidence_raw), "receiver":ident(Path(__file__).read_bytes()),
       "old_job_historical_execution":"unknown", "old_future_launch_fenced":True,
       "new_stage_normal_does_not_resolve_old_history":True,
       "science_dispatched":False, "science_gate_ready_for_one_explicit_original_request":True,
       "python_Torch_validation_complete":False, "candidate_adopted":False}
raw = (json.dumps(out,indent=2)+"\n").encode()
with (ROOT/"ROOT_STAGE_NORMAL.json").open("xb") as stream:
    stream.write(raw)
print(json.dumps({"result":out,"identity":ident(raw)}))
