"""Saved-only join of the original poll23 artifact; imports no candidate source."""
import hashlib
import json
import re
import zipfile
from fractions import Fraction
from pathlib import Path

ROOT = Path("/home/agent/ndu-r399-poll23-original-53263857037")
ARCHIVE = ROOT / "POLL23_CI_ORIGINAL_53263857037.zip"
PREFIX = "task/actual/"
checks = []


def need(name, condition):
    checks.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def wire(value):
    if isinstance(value, list):
        return [wire(v) for v in value]
    if not isinstance(value, dict):
        return value
    kind = value.get("type")
    if kind == "int":
        return int(value["decimal"])
    if kind == "Fraction":
        return Fraction(int(value["numerator_hex"], 16), int(value["denominator_hex"], 16))
    if kind == "bytes":
        return bytes.fromhex(value["hex"])
    if kind in ("list", "tuple"):
        result = [wire(v) for v in value["items"]]
        return tuple(result) if kind == "tuple" else result
    return {k: wire(v) for k, v in value.items()}


with zipfile.ZipFile(ARCHIVE) as archive:
    raw = {i.filename: archive.read(i) for i in archive.infolist() if not i.is_dir()}
need("complete original archive identity", pin(ARCHIVE.read_bytes()) == {
    "bytes": 14149989, "sha256": "e98ddd7118611a2786f6a5daafd9ad899a725b98e6ca2bcaefde2ed620b955cd"})
need("300 original archive members", len(raw) == 300)
def read(name):
    return json.loads(raw[name])

final = read("metadata/CI_FINAL_RESULT.json")
transport = read("metadata/TRANSPORT_RESULT.json")
prepared = read("metadata/PREPARED.json")
launcher = read(PREFIX + "LAUNCHER_RESULT.json")
worker = read(PREFIX + "WORKER_RESULT.json")
qualification = wire(worker["qualification"])
request = read("inputs/CI_REQUEST.json")
expected = request["exact_method_menu"]["totals_if_all_original_assertions_complete"]
for name, result in (("prepare", prepared), ("transport", transport), ("launcher", launcher),
                     ("worker", worker), ("final", final)):
    need(name + " accepted original completion", result["passed"] is True)
    need(name + " primary and secondary errors empty",
         result["first_error"] is None and result["secondary_errors"] == [])
for value in (worker["counts"], launcher["worker_counts"], final["counts"], qualification["totals"]):
    need("same frozen 23/48 count vector", value == expected)
need("complete qualification status", worker["qualification_status"] == qualification["status"] == "COMPLETE")
need("no physical/model activation", qualification["physical_owner_verified"] is False
     and qualification["policy_activation"] is False and qualification["model_calls"] == 0
     and qualification["H_calls"] == 0 and qualification["Rust_calls"] == 0)
need("no qualification retention error", qualification["retention_errors"] == [])
need("original owner and worker known zero exits",
     transport["owner"]["terminal_known"] and transport["owner"]["exit_code"] == 0
     and launcher["child"]["terminal_known"] and launcher["child"]["exit_code"] == 0)
need("transport observed quiescence", transport["quiescent"] is True)
for result, base, observed_key, written_key in (
        (transport, "metadata/", "observed", "written"),
        (launcher, PREFIX, "observed_bytes", "written_bytes")):
    for stream in result["streams"]:
        original = raw[base + stream["name"]]
        need("original EOF " + base + stream["name"], stream["eof"] and stream["pending_chunk"] is None)
        need("raw stream length and hash " + base + stream["name"],
             len(original) == stream[observed_key] == stream[written_key]
             and hashlib.sha256(original).hexdigest() == stream["observed_sha256"])
need("source runtime full before/after identity",
     read(PREFIX+"SOURCES.before.json") == read(PREFIX+"SOURCES.after.json"))
need("Python full before/after identity",
     read(PREFIX+"PYTHON.before.json") == read(PREFIX+"PYTHON.after.json"))
need("eight CI source before/after identities", prepared["source_before"] == final["source_after"])
need("original marker-only parent", prepared["event_binding"] == {
    "after":"2e79f8cad6d62affbb1c4f23e4dc02b9dcc209d7",
    "before":"1cfbaa6df01ff3dab9c51d14e79efe372c623959",
    "created":False,"deleted":False,"forced":False,
    "ref":"refs/heads/research/ndu-reference-policy-282018-r386-v1"})
need("original run and attempt", prepared["context"]["GITHUB_RUN_ID"] == "53263857037"
     and prepared["context"]["GITHUB_RUN_ATTEMPT"] == "1")
owner = read("inputs/SOURCE_ONLY.local-owner.packet.json")
for item in owner["files"]:
    if item["path"].startswith("runtime/"):
        name = item["path"].removeprefix("runtime/")
        content = item["content"].encode()
        need("runtime original before execution " + name, raw["task/"+name] == content)
        need("runtime copied original " + name, raw[PREFIX+"sources/"+name] == content)
        need("runtime source pin " + name, pin(content) == read(PREFIX+"SOURCES.before.json")[name]["pin"])
for item in read("inputs/CI_SOURCE_FREEZE.json")["files"]:
    name = item["path"].rsplit("/", 1)[1]
    need("frozen CI input " + name, pin(raw["inputs/"+name]) == {
        "bytes":item["bytes"],"sha256":item["sha256"]})
need("exact marker original", pin(raw["inputs/RUN_ONCE.json"]) == {
    "bytes":293,"sha256":"46c099ac71167a8a5871cd31362aa7b2fe53213f6eeabc0441488d2f635ac29e"})
actual_names = {name.removeprefix(PREFIX) for name in raw if name.startswith(PREFIX)}
need("254 complete original files", len(actual_names) == 254)
for result in (launcher, worker):
    for receipt in result["writes_before_result"]:
        need("original write retained " + receipt["name"],
             receipt["complete"] and receipt["first_error"] is None and receipt["secondary_errors"] == []
             and receipt["requested"] == receipt["written"] == receipt["bytes"]
             and pin(raw[PREFIX+receipt["name"]]) == {"bytes":receipt["bytes"],"sha256":receipt["sha256"]})
local_census = launcher["census_before_launcher_result"]
need("launcher census has only its own result excluded",
     {f["name"] for f in local_census["files"]} == actual_names-{"LAUNCHER_RESULT.json"})
for item in local_census["files"]:
    need("launcher original census " + item["name"], pin(raw[PREFIX+item["name"]]) == {
        "bytes":item["bytes"],"sha256":item["sha256"]})
census = read("metadata/CENSUS_BEFORE_FINAL.json")
need("outer census two explicit self exclusions",
     {f["path"] for f in census["files"]} == set(raw)-{
         "metadata/CENSUS_BEFORE_FINAL.json","metadata/CI_FINAL_RESULT.json"})
for item in census["files"]:
    need("CI original census " + item["path"], pin(raw[item["path"]]) == {
        "bytes":item["bytes"],"sha256":item["sha256"]})
need("all census bytes preserved", sum(f["bytes"] for f in census["files"]) == census["bytes"])
need("common artifact bound", sum(map(len, raw.values())) < 128 << 20)
need("CI extra file bound", sum(len(data) for name,data in raw.items() if not name.startswith(PREFIX)) < 4063232)
methods = request["exact_method_menu"]["methods"]
for row in methods:
    method = wire(read(PREFIX+"methods/%02d.json" % row["index"]))
    need("one original method " + row["name"], method["name"] == row["name"] and method["tests_run"] == 1)
    need("original method assertions passed " + row["name"], all(method[k] == [] for k in
         ("errors","failures","skipped","expected_failures","unexpected_successes")))
    need("original method adapter entries " + row["name"],
         method["adapter_entries"] == method["calls_recorded"] == row["expected_adapter_entries"])
calls = qualification["calls"]
need("48 distinct original call records", len(calls) == 48 and [c["index"] for c in calls] == list(range(48)))
need("45 core returns", sum(c["core_returned"] for c in calls) == 45)
need("one original unknown hold", sum(c["unknown_hold"] for c in calls) == 1)
need("two original adapter refusals", sum(c["raised"] is not None for c in calls) == 2)
for collection in (qualification["calls"], qualification["controllers"], qualification["owners"], qualification["methods"]):
    for entry in collection:
        for key,value in entry.items():
            if key.endswith("_artifact"):
                need("typed original artifact link " + value["name"], value["complete"]
                     and pin(raw[PREFIX+value["name"]]) == {"bytes":value["bytes"],"sha256":value["sha256"]})
for index in range(33):
    name = PREFIX+"controllers/%02d.FINAL.json" % index
    cap = (5 << 18) if index == 0 else ((4 << 20) if index == 32 else (1 << 20))
    need("complete FINAL within reviewed cap " + str(index), len(raw[name]) <= cap)
    value = read(name)
    need("synthetic boundary explicit " + str(index), value["physical_owner_verified"] is False)
need("original r8 journal needed corrected cap", len(raw[PREFIX+"controllers/32.FINAL.json"]) > 1 << 20)
owners = qualification["owners"]
need("five original synthetic CAS", sum(o["kind"] == "commit_once" for o in owners) == 5)
need("one original read-only reconcile", sum(o["kind"] == "observe_original" for o in owners) == 1)
need("no physical owner invocation", all(o["physical_owner"] is False for o in owners))
report = {"schema":"hepta.poll23.saved-original-join.v1","passed":True,
          "run_id":53263857037,"job_id":164948726050,"artifact_id":18452087911,
          "archive":pin(ARCHIVE.read_bytes()),"original_member_count":len(raw),
          "original_actual_files":len(actual_names),"expanded_bytes":sum(map(len,raw.values())),
          "counts":expected,"controller00_FINAL_bytes":len(raw[PREFIX+"controllers/00.FINAL.json"]),
          "controller32_FINAL_bytes":len(raw[PREFIX+"controllers/32.FINAL.json"]),
          "checks":checks,"candidate_executions":0,"model_executions":0}
data=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
with (ROOT/"POLL23_SAVED_ORIGINAL_JOIN.json").open("xb") as stream:
    stream.write(data)
print(json.dumps({k:v for k,v in report.items() if k!="checks"}|{"checks_passed":len(checks)},sort_keys=True))
