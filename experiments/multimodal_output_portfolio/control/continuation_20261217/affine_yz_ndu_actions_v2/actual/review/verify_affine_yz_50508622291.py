#!/usr/bin/env python3
"""Read-only CI original verification. No source import, AST, build or test execution."""
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import xml.etree.ElementTree as ET
import zipfile

BASE = Path("/tmp/hepta_ndu_20261217")
ZIP = BASE / "affine_yz_ndu_50508622291.zip"
ROOT = BASE / "affine_yz_ndu_50508622291_originals"
OUT = BASE / "affine_yz_ndu_50508622291_review"
OUT.mkdir(exist_ok=False)
SOURCE = "0a263443d951ba28eb2f989f0dc9767625af5423"
TREE = "83d6357c137b7c63753484de8c49229f63d07ef3"
EVENT = "81aa71dbec842a6f50cfba07221619cc55edb293"
FORMAT_BASE = "85399b21ad734277bd969a55d9e6491fc4c35b84"
ENG = "gate/engineering/experiments/multimodal_output_portfolio/control/continuation_20261217/affine_yz_ndu_actions_v2/"
CHECKS = []

def check(label, condition, detail=None):
    CHECKS.append({"check": label, "passed": bool(condition), "detail": detail})

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def pin_check(label, raw, pin):
    got = identity(raw)
    check(label, all(got[k] == pin[k] for k in got), {"expected": pin, "actual": got})
    return got

def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result

def js(raw):
    return json.loads(raw, object_pairs_hook=no_duplicate_keys)

def saved_json(name, obj):
    data = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()
    (OUT / name).write_bytes(data)
    return identity(data)

def protected(raw):
    return [line.strip() for line in raw.decode().splitlines()
            if "DENY_ALL" in line or "grants_any" in line
            or line.lstrip().startswith(("#[cfg(", "#[cfg_attr("))]

zip_raw = ZIP.read_bytes()
pin_check("archive externally bound original", zip_raw, {
    "bytes": 2235703,
    "sha256": "90c20c6a04a7c452c91a31028d6f4c65c34f0fb9eb5bc4f62d37a779ba1924c8",
    "git_blob": "4b21475b9d264a409d480458a112ce8261b7b07b"})
data = {}
archive_rows = []
with zipfile.ZipFile(ZIP) as zf:
    infos = zf.infolist()
    check("620 ZIP members", len(infos) == 620)
    check("ZIP complete CRC", zf.testzip() is None)
    check("expanded byte total", sum(x.file_size for x in infos) == 8829907)
    for info in infos:
        name = info.filename
        p = PurePosixPath(name)
        check("safe ZIP path " + name, not p.is_absolute() and ".." not in p.parts
              and "\\" not in name and not name.endswith("/") and name not in data)
        mode = info.external_attr >> 16
        check("regular original " + name, not stat.S_ISLNK(mode) and not info.flag_bits & 1
              and info.file_size <= 8 * 1024**2)
        raw = zf.read(info)
        check("ZIP/local raw equality " + name, (ROOT / name).read_bytes() == raw)
        data[name] = raw
        archive_rows.append({"path": name, **identity(raw), "crc32": info.CRC})
check("local exact file inventory", {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file()} == set(data))

manifest = js(data["gate/artifact_manifest.json"])
receipt = js(data["gate/execution_receipt.json"])
cfg = js(data[ENG + "RUN_ACTIONS.json"])
check("614 artifact manifest members", len(manifest["files"]) == 614)
for name, pin in manifest["files"].items():
    pin_check("artifact manifest " + name, data["gate/" + name], pin)
outside = sorted(set(data) - {"gate/" + p for p in manifest["files"]})
check("exact six outer members", outside == [
    "gate/artifact_manifest.json", "setup/rustup.stderr", "setup/rustup.stdout",
    "workflow_context.json", "workflow_metadata.sha256", "workflow_steps.json"])
for line in data["workflow_metadata.sha256"].decode().splitlines():
    digest, name = line.split(None, 1)
    name = name.lstrip("*")
    prefix = "/home/runner/work/_temp/ndu-affine-yz-engineering-v2/"
    check("fixed workflow metadata absolute prefix", name.startswith(prefix))
    name = name.removeprefix(prefix)
    check("workflow metadata known member", name in ("workflow_steps.json", "workflow_context.json"))
    check("workflow metadata " + name, hashlib.sha256(data[name]).hexdigest() == digest)
context = js(data["workflow_context.json"])
check("original event and source binding",
      context == {"sha": EVENT, "run_id": "50508622291", "run_attempt": "1",
                  "source_commit": SOURCE, "format_base": FORMAT_BASE, "history_base": FORMAT_BASE})
check("receipt source/tree/event/base",
      receipt["source_commit"] == SOURCE and receipt["source_tree"] == TREE
      and receipt["engineering_event_sha"] == EVENT and receipt["format_base"] == FORMAT_BASE
      and receipt["history_base"] == FORMAT_BASE)
check("RUN source/tree/base", cfg["source_commit"] == SOURCE and cfg["source_tree"] == TREE
      and cfg["base_commit"] == FORMAT_BASE and cfg["history_base_commit"] == FORMAT_BASE)
check("whole NDU scope", cfg["packages"] == ["codex-hepta-ndu"]
      and cfg["reviewed_contract"]["test_filter"] is None)
pins = cfg["pins"]
check("74 unique source pins", len(pins) == len({p["path"] for p in pins}) == 74)
check("source pinned total", sum(p["bytes"] for p in pins) == 1102362)
for p in pins:
    pin_check("source pin " + p["path"], data["gate/source/" + p["path"]], p)
for p in cfg["engineering_sources"]:
    pin_check("engineering pin " + p["path"], data["gate/engineering/" + p["path"]], p)
expected_verified = [{"scope": "source", **p} for p in pins]
expected_verified += [{"scope": "engineering", **p} for p in cfg["engineering_sources"]]
key = lambda p: (p["scope"], p["path"])
check("76 admitted source/engineering pins exact",
      sorted(receipt["verified_pins"], key=key) == sorted(expected_verified, key=key))
check("RUST allowance only actual three paths", sorted(cfg["format_rust_pins"]) == sorted(cfg["changed_rust"]))
check("limits preserved", receipt["limits"] == {
    "cleanup": 2, "command_deadline": 2040, "final_capture": 90,
    "fix": 600, "fmt": 120, "short": 30, "test": 1200})
check("commands 50 unique labels", len(receipt["commands"]) == 50
      and len({r["label"] for r in receipt["commands"]}) == 50)
commands = {r["label"]: r for r in receipt["commands"]}
for row in receipt["commands"]:
    check("command terminal " + row["label"], row["exit_code"] == 0 and row["group_absent"] is True
          and row["state"] == "completed")
    for stream in ("stdout", "stderr"):
        p = row[stream]
        pin_check("command stream " + row["label"] + " " + stream, data["gate/" + p["path"]], p)
for phase, limit in (("just_test",1200), ("just_fix",600), ("just_fmt",120)):
    check("phase original " + phase, receipt["phases"][phase] == commands[phase]
          and commands[phase]["timeout_seconds"] == limit)
check("normal command test", commands["just_test"]["argv"][1:] == ["test","--locked","-p","codex-hepta-ndu"])
check("normal command fix", commands["just_fix"]["argv"][1:] == ["fix","-p","codex-hepta-ndu"])
check("normal command fmt", commands["just_fmt"]["argv"][1:] == ["fmt","--base",FORMAT_BASE])
for label, expected in (("event_head", EVENT), ("source_head",SOURCE), ("source_tree",TREE)):
    check("Git observed " + label, data["gate/"+commands[label]["stdout"]["path"]].decode().strip() == expected)

snapshot_summary = {}
for stage in ("before_test","after_test","after_fix","after_fmt","final"):
    snap = receipt["snapshots"][stage]
    check("snapshot original JSON " + stage, js(data["gate/stages/"+stage+"/snapshot.json"]) == snap)
    check("snapshot 74 pinned paths " + stage, set(snap["files"]) == {p["path"] for p in pins})
    changed, protected_failures = [], []
    for name, row in snap["files"].items():
        original = data["gate/source/"+name]
        post = data["gate/stages/"+stage+"/files/"+name]
        pin_check("snapshot before " + stage + "/" + name, original, row["before"])
        pin_check("snapshot after " + stage + "/" + name, post, row["after"])
        if original != post:
            changed.append(name)
        if name in cfg["format_rust_pins"]:
            same = protected(original) == protected(post)
            check("original protected predicate " + stage + "/" + name, same == row["protected_lines_unchanged"])
            if not same:
                protected_failures.append({"path":name,"before":protected(original),"after":protected(post)})
    check("snapshot exact changed set " + stage, sorted(changed) == sorted(snap["tracked_changed"]))
    check("snapshot untracked absent " + stage, snap["untracked"] == [])
    check("snapshot clean bool " + stage, snap["worktree_clean"] == (not changed))
    check("snapshot pinned unchanged bool " + stage, snap["pinned_bytes_unchanged"] == (not changed))
    calculated = not snap["untracked"] and set(changed) <= set(cfg["format_rust_pins"]) and not protected_failures
    check("snapshot scope predicate " + stage, snap["allowed_fix_scope"] == calculated)
    pin_check("snapshot patch " + stage, data["gate/stages/"+stage+"/source.patch"], snap["patch"])
    snapshot_summary[stage] = {"changed":changed,"allowed_fix_scope":calculated,"protected_failures":protected_failures}
check("first three snapshots exact clean", all(not snapshot_summary[s]["changed"] for s in ("before_test","after_test","after_fix")))
check("format/final exact same patch", data["gate/stages/after_fmt/source.patch"] == data["gate/stages/final/source.patch"])
check("first three patches empty", all(data["gate/stages/"+s+"/source.patch"] == b"" for s in ("before_test","after_test","after_fix")))
check("no archived Rust copied to any snapshot",
      all(not any("/files/"+name == p[p.find("/files/"):] for p in data if "/files/" in p)
          for name in cfg["archived_rust"]))

xml_raw = data["gate/junit.xml"]
check("XML has no DTD/entity declaration", b"<!DOCTYPE" not in xml_raw and b"<!ENTITY" not in xml_raw)
xml = ET.fromstring(xml_raw)
cases = xml.findall(".//testcase")
case_keys = [(c.attrib.get("classname"),c.attrib.get("name")) for c in cases]
failed = [k for k,c in zip(case_keys,cases) if c.find("failure") is not None or c.find("error") is not None]
skipped = [k for k,c in zip(case_keys,cases) if c.find("skipped") is not None]
check("actual JUnit 176 unique/zero fail/skip", len(cases) == len(set(case_keys)) == 176 and not failed and not skipped)
check("actual XML totals", all(xml.attrib[k] == str(v) for k,v in {"tests":176,"skipped":0,"failures":0,"errors":0}.items()))
pin_check("original junit receipt identity", xml_raw, receipt["junit"])
check("receipt actual testcase count", receipt["junit"]["observed_testcases"] == 176)
required = cfg["required_tests"]
check("37 unique required keys", len(required) == len(set(required)) == 37)
check("same required report keys", set(required) == set(receipt["junit"]["required_tests"]))
for name in required:
    hits = [c for c in cases if c.attrib["name"] == name or c.attrib["name"].endswith("::"+name)]
    check("required original XML " + name, len(hits) == 1)
    if len(hits) == 1:
        actual = {"attributes":dict(hits[0].attrib),"child_tags":[c.tag for c in hits[0]]}
        check("required original attributes " + name, actual == receipt["junit"]["required_tests"][name])
for row in cfg["required_test_source_bindings"]:
    raw = data["gate/source/"+row["path"]]
    leaf = row["test"].split("::")[-1]
    count = len(re.findall(rb"\bfn\s+"+re.escape(leaf.encode())+rb"\s*\(", raw))
    check("required source definition " + leaf, count == row["definition_occurrences"] == 1
          and identity(raw)["git_blob"] == row["source_git"])
stderr = data["gate/"+commands["just_test"]["stderr"]["path"]].decode()
check("nextest original full summary", "176 tests run: 176 passed, 0 skipped" in stderr)
check("nextest PASS records", len(re.findall(r"(?m)^\s*PASS \[",stderr)) == 176)
check("nextest SKIP records zero", not re.search(r"(?m)^\s*SKIP ",stderr))

patch = data["gate/stages/final/source.patch"].decode()
blocks = re.split(r"(?m)(?=^diff --git )", patch)
delta = []
for block in blocks:
    if not block:
        continue
    lines = block.splitlines(keepends=True)
    header = re.fullmatch(r"diff --git a/(\S+) b/(\S+)\n", lines[0])
    if header is None or header.group(1) != header.group(2):
        raise ValueError("unexpected patch file header")
    path = header.group(1)
    index = re.fullmatch(r"index ([0-9a-f]{40})\.\.([0-9a-f]{40}) 100644\n", lines[1])
    if index is None or lines[2] != "--- a/"+path+"\n" or lines[3] != "+++ b/"+path+"\n":
        raise ValueError("unexpected patch identity/mode")
    original = data["gate/source/"+path].decode().splitlines(keepends=True)
    post = data["gate/stages/final/files/"+path].decode().splitlines(keepends=True)
    old_cursor = new_cursor = 0
    forward, reverse, hunks = [], [], []
    i = 4
    while i < len(lines):
        match = re.fullmatch(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\n]*\n",lines[i])
        if match is None:
            raise ValueError("unexpected hunk")
        os,oc,ns,nc = int(match[1])-1,int(match[2] or 1),int(match[3])-1,int(match[4] or 1)
        i += 1
        old_part,new_part = [],[]
        while i < len(lines) and not lines[i].startswith("@@ "):
            line = lines[i]
            if line[0] not in " +-":
                raise ValueError("unexpected hunk line")
            if line[0] in " -": old_part.append(line[1:])
            if line[0] in " +": new_part.append(line[1:])
            i += 1
        check("hunk lengths "+path+"#"+str(len(hunks)), len(old_part)==oc and len(new_part)==nc)
        check("hunk before exact "+path+"#"+str(len(hunks)), original[os:os+oc]==old_part and os>=old_cursor)
        check("hunk after exact "+path+"#"+str(len(hunks)), post[ns:ns+nc]==new_part and ns>=new_cursor)
        forward += original[old_cursor:os] + new_part
        reverse += post[new_cursor:ns] + old_part
        old_cursor,new_cursor = os+oc,ns+nc
        hunks.append({"old_start":os+1,"old_count":oc,"new_start":ns+1,"new_count":nc,
                      "before":"".join(old_part),"after":"".join(new_part)})
    forward += original[old_cursor:]
    reverse += post[new_cursor:]
    before,after = "".join(original).encode(), "".join(post).encode()
    check("full patch forward "+path, "".join(forward).encode()==after)
    check("full patch reverse "+path, "".join(reverse).encode()==before)
    check("patch Git blob pair "+path, identity(before)["git_blob"]==index[1] and identity(after)["git_blob"]==index[2])
    delta.append({"path":path,"before":identity(before),"after":identity(after),"hunks":hunks})
check("exact zero changed postimages", sorted(x["path"] for x in delta)==sorted(snapshot_summary["final"]["changed"]))
check("lib unchanged all snapshots", all(receipt["snapshots"][s]["files"]["codex-rs/hepta-ndu/src/lib.rs"]["before"]
      == receipt["snapshots"][s]["files"]["codex-rs/hepta-ndu/src/lib.rs"]["after"] for s in receipt["snapshots"]))
for key in ("tests_passed","test_source_unchanged","fix_exit_zero","fmt_exit_zero","final_capture_complete","junit_original_complete"):
    check("stage truth "+key, receipt[key] is True)
check("new original gate passed without relaxing protected lines", receipt["gate_passed"] is True
      and receipt["allowed_fix_scope"] is True and receipt["postprocessed_content_tested"] is False
      and receipt["patch_requires_review"] is False and receipt["final_worktree_clean"] is True)
check("no original gate exception", "error" not in receipt)
check("all five snapshots preserve all protected lines", all(not x["protected_failures"] for x in snapshot_summary.values()))
check("all five snapshots are exact tested source", all(not x["changed"] for x in snapshot_summary.values()))
check("all five patches empty", all(data["gate/stages/"+s+"/source.patch"] == b"" for s in snapshot_summary))
check("no semantic or formatting postimage exists", not delta)
for stage in snapshot_summary:
    check("complete worktree raw status empty " + stage, data["gate/stages/"+stage+"/status.nul"] == b""
          and data["gate/"+commands[stage+"_status"]["stdout"]["path"]] == b""
          and data["gate/"+commands[stage+"_names"]["stdout"]["path"]] == b""
          and data["gate/"+commands[stage+"_untracked"]["stdout"]["path"]] == b"")
    check("snapshot fixed HEAD " + stage, data["gate/"+commands[stage+"_head"]["stdout"]["path"]].decode().strip() == SOURCE)
    check("archived paths explicitly absent " + stage, receipt["snapshots"][stage]["archived_paths_absent"] is True)
helper = data[ENG+"run_affine_yz_ndu_ci.py"]
old_helper = (BASE / "affine_yz_ndu_50501371957_originals/gate/engineering/experiments/multimodal_output_portfolio/control/continuation_20261217/affine_yz_ndu_actions_v1/run_affine_yz_ndu_ci.py").read_bytes()
def protected_body(raw):
    start = raw.index(b"def protected_lines(raw):")
    end = raw.index(b"\ndef ", start+1)
    return raw[start:end]
check("protected_lines complete function unchanged from original failed gate", protected_body(helper) == protected_body(old_helper))
check("externally fetched event helper exact", identity(helper) == {"bytes":31524,"sha256":"edc1900ee775cc46be853daeafdfa4afea4c34864b32f96feee93c7e6fb5bfa7","git_blob":"cdcf495e621c9fd7f9cd064a4c8cae42f84c1051"})
check("externally fetched event RUN exact", identity(data[ENG+"RUN_ACTIONS.json"]) == {"bytes":87503,"sha256":"789ead8561fd05001fe40ea2ad238edf68b26cef6f30a6247913b33820bef896","git_blob":"c8824a7dedd85065b69b27c0ed8870f5b92dbf68"})
check("externally fetched event workflow exact", identity(data["gate/engineering/.github/workflows/ndu-affine-yz-engineering-v2.yml"]) == {"bytes":4657,"sha256":"e0bfb70a0a365b5d81bb4c98a8cfa10d3638f9e1e3bbe3411db97e73701b13d9","git_blob":"28bf1d242fc393406f8fbe0f8eafbbf5661f0297"})
computed_gate = all(receipt.get(k) for k in ("tests_passed","test_source_unchanged","fix_exit_zero","fmt_exit_zero","final_capture_complete","allowed_fix_scope","junit_original_complete")) and "junit" in receipt and not any(k in receipt for k in ("error","final_observation_error","junit_retention_error")) and all(x["group_absent"] for x in receipt["commands"])
check("full final gate predicate independently reproduced", computed_gate is True and computed_gate == receipt["gate_passed"])
check("production and scientific authority stay false", receipt["production_authority"] is False and receipt["scientific_trial"] is False)
check("no extra final or JUnit error", not any(k in receipt for k in ("final_observation_error","junit_retention_error")))

delta_id = saved_json("EXACT_POSTIMAGE_DELTA.json", {
    "schema":"hepta.affine-ci-actual-format-delta.v2",
    "source":SOURCE,"event":EVENT,"patch":identity(data["gate/stages/final/source.patch"]),
    "postprocessed_content_tested":False,"helper_unchanged":True,"files":delta})
summary = {
    "schema":"hepta.affine-ci-original-data-verification.v2",
    "archive":identity(zip_raw),"members":len(data),"expanded_bytes":sum(map(len,data.values())),
    "manifest_members":len(manifest["files"]),"outside_manifest":outside,
    "source_commit":SOURCE,"source_tree":TREE,"event":EVENT,"format_base":FORMAT_BASE,
    "source_pins":len(pins),"source_bytes":sum(p["bytes"] for p in pins),
    "source_and_engineering_pins":len(receipt["verified_pins"]),
    "commands":len(receipt["commands"]),"snapshot_files_each":74,"snapshot_count":5,
    "junit":{"cases":len(cases),"passed":len(cases)-len(failed)-len(skipped),"failures":failed,
             "skipped":skipped,"required":len(required),"nextest_skipped":0,
             "by_binary":dict(collections.Counter(c.attrib["classname"] for c in cases))},
    "source_tested":True,"original_gate_passed":True,"postprocessed_content_tested":False,"final_bytes_equal_tested_source":True,"new_postimages":False,
    "snapshots":snapshot_summary,"delta":delta_id,
    "actual_phases":receipt["phases"],
    "usage_before_publication":receipt["usage_before_publication"],
    "pre_publication_elapsed_seconds":receipt["pre_publication_elapsed_seconds"],
    "aggregate_reaped_cpu_seconds":receipt["aggregate_reaped_cpu_seconds"],
    "checks":len(CHECKS),"failed_checks":[c for c in CHECKS if not c["passed"]],
    "candidate_executed_here":False,"AST_or_compiler_used":False,"normal_H_called":False,
    "scope":"ZIP/raw bytes/hash/XML/JSON/original logs/exact textual patch only; no rerun or retroactive gate pass"}
check_id = saved_json("CHECKS.json", {"schema":"hepta.affine-ci-independent-data-checks.v2","checks":CHECKS,
    "count":len(CHECKS),"failed":sum(not c["passed"] for c in CHECKS),"candidate_executed":False})
summary["checks_identity"] = check_id
summary_id = saved_json("VERIFICATION.json",summary)
saved_json("MEMBERS.json", {"archive":identity(zip_raw),"members":archive_rows})
print(json.dumps({"summary":summary_id,"checks":len(CHECKS),"failed":len(summary["failed_checks"]),
                  "delta":delta_id,"junit":summary["junit"],"hunks":sum(len(x["hunks"]) for x in delta)}))
if summary["failed_checks"]:
    raise SystemExit(1)

