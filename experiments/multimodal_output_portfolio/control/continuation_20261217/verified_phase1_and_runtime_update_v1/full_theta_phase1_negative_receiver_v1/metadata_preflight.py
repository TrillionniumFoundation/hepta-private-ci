"""Metadata-only package preflight. Never import/parse/execute candidate Python."""
import base64
import difflib
import hashlib
import json
from pathlib import Path
import stat

HERE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/full_theta_phase1_negative_receiver_v1")
TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-negative-receiver-v1"
CHECKS = 0


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(why)


def raw(name):
    path = HERE / name
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and not path.is_symlink(), "regular local package input " + name)
    return path.read_bytes()


def pin(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(content)).encode("ascii") + b"\0" + content).hexdigest()}


def bound(content, record, why):
    actual = pin(content)
    need(all(actual[key] == record[key] for key in ("bytes", "sha256")), why)
    if "git_blob" in record:
        need(actual["git_blob"] == record["git_blob"], why + " Git object")
    return actual


def load(name):
    return json.loads(raw(name))


def save(name, content):
    path = HERE / name
    if path.exists():
        need(path.read_bytes() == content, "do not replace different metadata " + name)
    else:
        with path.open("xb") as handle:
            need(handle.write(content) == len(content), "complete metadata write " + name)
    need(path.read_bytes() == content, "full metadata readback " + name)


current = raw("receive_negative.py")
draft = raw("history/receive_negative_50604.py")
need(pin(current) == {"bytes": 54363, "sha256": "c731e6a235c6dfbec9e86ea54314d3488ddd33681b29959999e36b59ae9baec4",
                     "git_blob": "366f17e57bf904cbb4d4572aa09c97893984dba1"}, "current frozen source")
need(pin(draft) == {"bytes": 50604, "sha256": "df5264fabbcc1bb94755179d3a200dd66b23810a2ea68e745fe2d08e0ffed6a9",
                   "git_blob": "4c00456c6f18ac463687884cc0bf38bf25f2eebc"}, "preserved earlier draft")
delta = "".join(difflib.unified_diff(draft.decode("utf-8").splitlines(keepends=True),
                                    current.decode("utf-8").splitlines(keepends=True),
                                    fromfile="history/receive_negative_50604.py",
                                    tofile="receive_negative.py"))
save("SOURCE_FROM_DRAFT.diff", delta.encode("utf-8"))
spec_raw = raw("INPUT.json")
spec = json.loads(spec_raw)
need(pin(spec_raw) == {"bytes": 18858, "sha256": "7480526f53e694258c806965e0478f57b2032ead345aba27751741a44c2236c0",
                      "git_blob": "a011b3fa0cd5a790ca2fd837afe7f37c551a1446"}, "frozen concrete INPUT")
bound(current, spec["receiver_source"], "input current source binding")
need(spec["budget"] == load("WORK_BUDGET.json"), "whole input/contract budget equality")
need(spec["output_root"] == TASK + "/actual_one"
     and spec["execution_authority"] == "ROOT-only-reviewed-data-reception"
     and spec["original_science_reexecution_authorized"] is False, "data-only authority")
stage_files = load("STAGE_FILES.json")
wire_raw = raw("STAGE_INPUT.json")
wire = json.loads(wire_raw)
need(pin(wire_raw) == {"bytes": 834069, "sha256": "90b3f8a6fe6356cdab3377b94df1a7b9d0885080eac9053a61da7abb279d55fd",
                      "git_blob": "509374186110466d1000e51601077733ebc40d3f"}, "complete fixed wire")
need(stage_files["file_count"] == len(stage_files["files"]) == len(wire["files"]) == 14,
     "exact prepared-file count")
need(wire["task"] == stage_files["task"] == TASK
     and wire["schema"] == "phase-I-negative-data-stage-input.v1", "new independent namespace")
rows = {r["relative"]: r for r in stage_files["files"]}
need(len(rows) == 14 and set(rows) == {r["relative"] for r in wire["files"]}, "exact wire names")
payload = {}
for item in wire["files"]:
    name = item["relative"]
    need(name and not name.startswith("/") and ".." not in Path(name).parts, "relative staged file")
    content = base64.b64decode(item["base64"], validate=True)
    bound(content, item, "whole wire decoded payload")
    bound(content, rows[name]["local"], "stage local pin")
    bound(content, rows[name]["target"], "stage target pin")
    need(rows[name]["local"]["path"] == str(HERE / "upload_payload" / name)
         and rows[name]["target"]["path"] == TASK + "/" + name, "exact local/remote paths")
    need(content == raw("upload_payload/" + name), "complete local upload copy")
    payload[TASK + "/" + name] = content
need(sum(len(value) for value in payload.values()) == stage_files["bytes"] == 623381,
     "exact payload total")
need(payload[TASK + "/INPUT.json"] == spec_raw
     and payload[TASK + "/source/receive_negative.py"] == current, "current source/input copied")
copied_pins = []


def bind_copied(value):
    if isinstance(value, dict):
        if {"path", "bytes", "sha256"} <= value.keys() and value["path"].startswith(TASK + "/"):
            need(value["path"] in payload, "every copied input pin has an exact staged file")
            bound(payload[value["path"]], value, "recursive copied-input binding")
            copied_pins.append(value["path"])
        for child in value.values():
            bind_copied(child)
    elif isinstance(value, list):
        for child in value:
            bind_copied(child)


bind_copied(spec)
need(set(copied_pins) == set(payload) - {TASK + "/INPUT.json"}, "complete copied input closure")
process = load("PROCESS.json")
need(process["host"] == "desktop" and process["executable"] == "/usr/bin/systemd-run"
     and process["idempotency_key"] == "ndu-phase1-negative-receiver-data-v1"
     and process["stdin"] == "" and process["cwd"] == TASK
     and process["timeout_seconds"] == 125 and process["memory_max_bytes"] == 134217728
     and process["cpu_quota_percent"] == 100 and process["nice"] == 15, "complete actual receiver process")
args = process["args"]
expected_tail = [spec["runtime"]["python_executable"], "-I", "-B", "-u",
                 TASK + "/source/receive_negative.py", "--input", TASK + "/INPUT.json",
                 "--input-sha256", pin(spec_raw)["sha256"]]
need(args[-len(expected_tail):] == expected_tail, "exact interpreter/source/input argv")
for flag in ["--unit=hepta-phase1-negative-receiver-v1.service", "--property=RuntimeMaxSec=110s",
             "--property=MemoryMax=1073741824", "--property=MemorySwapMax=0",
             "--property=CPUQuota=100%", "--property=CPUAffinity=0", "--property=Nice=15"]:
    need(args.count(flag) == 1, "fixed carrier option " + flag)
need(not any(s.startswith(("--setenv=HOME=", "--setenv=home=", "--setenv=CODEX_HOME=")) for s in args),
     "no HOME override")
stage_source = raw("stage.py")
stage_process = load("STAGE_PROCESS.json")
need(stage_process["args"] == ["-I", "-B", "-c", stage_source.decode("utf-8")]
     and stage_process["executable"] == spec["runtime"]["python_executable"]
     and stage_process["stdin"] == ""
     and stage_process["idempotency_key"] == "ndu-phase1-negative-receiver-stage-v1"
     and stage_process["timeout_seconds"] == 35, "full embedded stage source identity")
bound(stage_source, load("STAGE_SOURCE_PIN.json")["source"], "stage source pin")
bound(wire_raw, load("STAGE_SOURCE_PIN.json")["wire"], "stage wire pin")
plan = load("BINARY_UPLOAD_PLAN.json")
bound(wire_raw, plan["wire"], "upload plan wire")
need(plan["chunk_count"] == len(plan["chunks"]) == 13 and plan["chunk_bytes"] == 65536,
     "fixed complete upload menu")
restored = bytearray()
for index, item in enumerate(plan["chunks"]):
    request_raw = raw(item["request"]["file"])
    bound(request_raw, item["request"], "chunk request identity")
    request = json.loads(request_raw)
    decoded = base64.b64decode(request["data_base64"], validate=True)
    bound(decoded, item["decoded"], "chunk decoded identity")
    need(item["index"] == index and item["offset"] == request["offset"] == len(restored),
         "contiguous upload offsets")
    need(request["action"] == "chunk" and request["host"] == "desktop"
         and request["path"] == TASK + ".STAGE_INPUT.json"
         and request["upload_id"] == "ndu-phase1-negative-receiver-wire-v1"
         and request["expected_version"] == "absent", "fixed upload identity and absent postimage")
    restored.extend(decoded)
need(bytes(restored) == wire_raw, "every wire byte restored from all thirteen requests")
commit_raw = raw(plan["commit_request"]["file"])
bound(commit_raw, plan["commit_request"], "commit request pin")
commit = json.loads(commit_raw)
need(commit == {"action": "commit", "host": "desktop", "path": TASK + ".STAGE_INPUT.json",
                "upload_id": "ndu-phase1-negative-receiver-wire-v1", "expected_version": "absent",
                "size": len(wire_raw), "sha256": pin(wire_raw)["sha256"]}, "whole commit request")
info_raw = raw(plan["file_info_request"]["file"])
bound(info_raw, plan["file_info_request"], "post-commit metadata request pin")
need(json.loads(info_raw) == {"host": "desktop", "path": TASK + ".STAGE_INPUT.json"},
     "exact post-commit file-info request")
result = {"schema": "phase-I-negative-receiver-metadata-preflight.v1", "normal_metadata_only": True,
          "checks_before_publication": CHECKS, "source": pin(current), "input": pin(spec_raw),
          "process": pin(raw("PROCESS.json")), "stage_source": pin(stage_source),
          "stage_process": pin(raw("STAGE_PROCESS.json")), "wire": pin(wire_raw),
          "stage_payload_files": len(rows), "stage_payload_bytes": 623381,
          "upload_chunks": 13, "all_chunk_bytes_equal_wire": True,
          "all_decoded_payload_bytes_equal_prepared_copies": True,
          "source_executions_or_imports_or_AST_or_compile": 0, "H_calls": 0,
          "model_codec_solver_calls": 0, "Git_ref_changes": 0,
          "original_remote_bytes_not_observed_by_this_local_preflight": True}
encoded = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode("ascii")
save("METADATA_PREFLIGHT.json", encoded)
print(encoded.decode("ascii"), end="")

