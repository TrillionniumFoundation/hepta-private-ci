"""Pure data inspection of the preserved private V1 failure ZIP; no candidate imports."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

ROOT = Path("/dev/shm/hepta-ndu-repo-audit-publication/private_v1_actual_50354880829")
ZIP_SHA = "619a79adb25cf5416fb32da961cf593f869802119fdcf10c08e6b8a765e3b94b"
SOURCE = "8c4bc467385f24206fce64d2c05f9e4b4758f16b"
TREE = "14ce29df470d5c07352d0cdb875ffe1744d0fd5b"
EVENT = "80d660b80430a0820a7f04ac8046baedf67133b7"
BASE = "2bc2d45fb1d138c76a51160e2e8d8b911242f66b"
GATE = "experiments/multimodal_output_portfolio/control/continuation_20261217/terminal_table_update_actions_v1/"
checks = []
def need(condition, label):
    checks.append({"check": label, "passed": bool(condition)})
    if not condition:
        raise ValueError(label)
def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
def read_json(raw):
    return json.loads(raw)

raw = (ROOT / "original_artifact.zip").read_bytes()
need(len(raw) == 1295958 and identity(raw)["sha256"] == ZIP_SHA, "platform archive identity")
with zipfile.ZipFile(ROOT / "original_artifact.zip") as archive:
    infos = archive.infolist()
    need(len(infos) == 295 and len({x.filename for x in infos}) == 295, "295 unique ZIP members")
    need(sum(x.file_size for x in infos) == 5008359, "declared unpacked bytes")
    payload = {}
    for info in infos:
        path = PurePosixPath(info.filename)
        need(not path.is_absolute() and all(p not in ("", ".", "..") for p in path.parts)
             and not stat.S_ISLNK(info.external_attr >> 16), "relative non-link member " + info.filename)
        body = archive.read(info)
        need(len(body) == info.file_size, "complete CRC-checked member " + info.filename)
        payload[info.filename] = body
    need(archive.testzip() is None, "complete ZIP CRC")

manifest = read_json(payload["gate/artifact_manifest.json"])
members = manifest["files"]
gate_names = {p.removeprefix("gate/") for p in payload
              if p.startswith("gate/") and p != "gate/artifact_manifest.json"}
need(set(members) == gate_names and len(members) == 289, "289 exact inner manifest entries")
for name, expected in members.items():
    need(identity(payload["gate/" + name]) == expected, "manifest identity " + name)
outer = {"setup/rustup.stdout", "setup/rustup.stderr", "workflow_context.json",
         "workflow_steps.json", "workflow_metadata.sha256"}
need({p for p in payload if not p.startswith("gate/")} == outer, "five exact outer workflow originals")
checksum_lines = payload["workflow_metadata.sha256"].decode().splitlines()
need(len(checksum_lines) == 2, "two original workflow checksums")
for line in checksum_lines:
    digest, original_path = line.split("  ", 1)
    name = PurePosixPath(original_path).name
    need(name in {"workflow_steps.json", "workflow_context.json"}
         and identity(payload[name])["sha256"] == digest, "outer raw SHA " + name)
context = read_json(payload["workflow_context.json"])
need(context["sha"] == EVENT and str(context["run_id"]) == "50354880829"
     and str(context["run_attempt"]) == "1" and context["source_commit"] == SOURCE
     and context["format_base"] == BASE, "original workflow event and scientific source separated")

run = read_json(payload["gate/engineering/" + GATE + "RUN_ACTIONS.json"])
receipt = read_json(payload["gate/execution_receipt.json"])
need(run["source_commit"] == receipt["source_commit"] == SOURCE
     and run["source_tree"] == receipt["source_tree"] == TREE
     and run["base_commit"] == receipt["format_base"] == BASE
     and receipt["engineering_event_sha"] == EVENT, "frozen original source/tree/base")
need(len(run["pins"]) == 64 and len({p["path"] for p in run["pins"]}) == 64,
     "64 unique source pins")
verified = {p["path"]: {k:p[k] for k in ("bytes","git_blob","sha256")}
            for p in receipt["verified_pins"] if p["scope"] == "source"}
need(set(verified) == {p["path"] for p in run["pins"]}, "receipt source set equals RUN")
for pin in run["pins"]:
    name = pin["path"]
    expected = {k:pin[k] for k in ("bytes","sha256","git_blob")}
    need(verified[name] == expected and identity(payload["gate/source/" + name]) == expected,
         "original pinned source " + name)
    for stage in ("before_test", "final"):
        item = receipt["snapshots"][stage]["files"][name]
        need(item["before"] == item["after"] == expected
             and identity(payload["gate/stages/" + stage + "/files/" + name]) == expected,
             stage + " original pinned source " + name)
for pin in run["engineering_sources"]:
    expected = {k:pin[k] for k in ("bytes","sha256","git_blob")}
    need(identity(payload["gate/engineering/" + pin["path"]]) == expected,
         "original engineering identity " + pin["path"])
need(set(receipt["snapshots"]) == {"before_test", "final"}, "no invented after-test/fix/fmt snapshot")
for stage, data in receipt["snapshots"].items():
    need(read_json(payload["gate/stages/" + stage + "/snapshot.json"]) == data,
         "raw snapshot equals receipt " + stage)
    need(payload["gate/stages/" + stage + "/source.patch"] == b""
         and payload["gate/stages/" + stage + "/status.nul"] == b""
         and data["pinned_bytes_unchanged"] and data["worktree_clean"], "clean snapshot " + stage)

commands = receipt["commands"]
need(len(commands) == 29, "29 original supervised commands")
for index, command in enumerate(commands):
    key = "gate/logs/%02d_%s" % (index, command["label"])
    need(read_json(payload[key + ".json"]) == command, "raw command JSON " + key)
    for stream in ("stdout", "stderr"):
        info = command[stream]
        need(identity(payload["gate/" + info["path"]])
             == {k:info[k] for k in ("bytes","sha256","git_blob")}, "raw command stream " + key + stream)
    need(command["group_absent"] is True, "original final group observation " + key)
test = receipt["phases"]["just_test"]
need(commands[23] == test and test["state"] == "timed_out" and test["timed_out"]
     and test["exit_code"] == 143 and test["timeout_seconds"] == 1200
     and 1200 <= test["elapsed_seconds"] < 1202, "actual 1200-second compilation/test command timeout")
need(all(c["exit_code"] == 0 and c["state"] == "completed"
         for i,c in enumerate(commands) if i != 23), "all other recorded command exits")
need(receipt["phases"]["just_fix"] == {"exit_code":None,"state":"not_started"}
     and receipt["phases"]["just_fmt"] == {"exit_code":None,"state":"not_started"},
     "fix and fmt were not started")
stderr = payload["gate/" + test["stderr"]["path"]].decode("utf-8")
need(not any("junit" in p.lower() and p.endswith(".xml") for p in payload), "no original JUnit exists")
need(not re.search(r"(?m)^\s*(Finished|Starting|Summary)\b",stderr), "no completed build or nextest start/summary line")
need(not re.search(r"(?m)^\s*error(?:\[|:)",stderr), "no explicit Rust compiler error diagnostic in retained stderr")
need(receipt["gate_passed"] is False and receipt["tests_passed"] is False
     and receipt["postprocessed_content_tested"] is False
     and receipt["final_capture_complete"] is True and receipt["final_worktree_clean"] is True,
     "failed gate retained without success promotion")
report = {"schema":"private-v1-complete-original-data-review-v1",
          "passed":True,"run_id":50354880829,"artifact_id":17260824629,
          "source_commit":SOURCE,"source_tree":TREE,"event_commit":EVENT,"base_commit":BASE,
          "archive":identity(raw),"member_count":len(payload),"unpacked_bytes":sum(map(len,payload.values())),
          "inner_manifest_count":len(members),"outer_file_count":len(outer),
          "source_pin_count":64,"source_pin_bytes":sum(p["bytes"] for p in run["pins"]),
          "original_commands":29,"actual_test_phase":test,
          "junit_present":False,"test_cases_observed":None,
          "build_completion_observed":False,"compiler_error_diagnostic_observed":False,
          "observed_failure":"1200-second command deadline reached while retained log remained in compilation",
          "fix_started":False,"fmt_started":False,"source_bytes_changed":False,
          "postprocessed_content_tested":False,"scientific_or_candidate_execution_by_reader":False,
          "no_h_or_ref_operations":True,"cost_scope":"original self/reaped-child snapshots; not all descendants or exclusive fit CPU/RSS",
          "checks":checks}
result=json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
(ROOT/"COMPLETE_RECEPTION_REVIEW.json").write_text(result,encoding="utf-8")
print(json.dumps({"passed":True,"checks":len(checks),"report_identity":identity(result.encode())},sort_keys=True))
