"""Verify immutable MCP CI controls and their source joins without importing them."""
import ast
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path("/home/agent/ndu-r399-root-v14")
ORIGIN = Path("/home/agent/ndu-mcp-ci-f7c5-source-v1/FINAL_SOURCE_PACKET.json")
EXPECTED_BLOB = "342d357a1a15a9d23ec48c708076a26decb1044f"
EXPECTED_SHA = "bcdcc69fb54322178585537230ff9535b5da956ea4581ded8f8d060b2763bf3c"
checks = []
def check(condition, label):
    if not condition:
        raise AssertionError(label)
    checks.append(label)
def pin(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}
def git_blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
raw = ORIGIN.read_bytes()
check(len(raw) == 1526704 and pin(raw)["sha256"] == EXPECTED_SHA
      and git_blob(raw) == EXPECTED_BLOB, "whole Git blob identity")
packet = json.loads(raw)
members = {r["name"]:r for r in packet["files"]}
check(len(members) == len(packet["files"]) == 97, "97 unique complete members")
for name, row in members.items():
    data = row["content"].encode("utf-8")
    check(pin(data) == {k:row[k] for k in ("bytes","sha256")}, "member "+name)
    check(not Path(name).is_absolute() and ".." not in Path(name).parts, "safe member "+name)
def text(name):
    return members[name]["content"]
def document(name):
    return json.loads(text(name))
parent_packet = json.loads((ROOT/"R399_COMBINED_CI_SOURCE.original.packet.json").read_bytes())
parents = {r["name"]:r for r in parent_packet["files"]}
after_names = sorted(n[6:] for n in members if n.startswith("after/"))
check(len(after_names) == 13, "13 complete controller materials")
python_deltas = {}
for name in after_names:
    check(text("before/"+name) == parents["after/"+name]["content"], "reviewed parent "+name)
    if name.endswith(".py"):
        ast.parse(text("before/"+name), filename="before/"+name)
        ast.parse(text("after/"+name), filename="after/"+name)
        delta = list(difflib.unified_diff(text("before/"+name).splitlines(),
                     text("after/"+name).splitlines()))
        python_deltas[name] = sum(line[:1] in ("+","-") and not line.startswith(("+++","---"))
                                 for line in delta)
check(sum(python_deltas.values()) == 33, "33 Python changed lines")
check({n for n,v in python_deltas.items() if v} ==
      {"RUN_VALIDATION.py","validation_effects.py","validation_prerequisites.py",
       "validation_process.py","validation_runtime_binaries.py"}, "five changed Python controls")
cfg, old = document("after/CONTROL_CONFIG.json"), document("before/CONTROL_CONFIG.json")
check(cfg["limits"] == old["limits"], "all owner limits unchanged")
check(cfg["tool_versions"] == old["tool_versions"], "all tool versions unchanged")
check(cfg["base_commit"] == "f7c5e634e53093a3ef98ea9855291c8f8da553fa"
      and cfg["base_tree"] == "2685631298fe848b03121e57314f82887ae5c41c", "exact tested source")
check(cfg["format_base"] == "997f0df8c5ac31682e6be14da39af9f1e38ecbcb"
      and cfg["format_base_tree"] == "88ca725229f9dd5d0584e2b2a9853d356c217d89", "exact formatter base")
check(cfg["build_inputs"][:44] == old["build_inputs"], "original 44 source guards unchanged")
check(len(cfg["build_inputs"]) == 48, "48 fresh source guards")
for row in cfg["build_inputs"]:
    data = text("fixed_head/"+row["path"]).encode()
    check(pin(data) == {k:row[k] for k in ("bytes","sha256")}
          and git_blob(data) == row["git_blob"], "fixed build source "+row["path"])
for row in cfg["changes"]:
    data = text("fixed_head/"+row["path"]).encode()
    check(not row["before_absent"] and row["before"] == row["after"] == pin(data)
          and row["before_git_blob"] == git_blob(data), "exact actual target "+row["path"])
check(sorted(r["path"] for r in cfg["changes"]) == cfg["format_all_paths"] ==
      cfg["format_rust_paths"] and len(cfg["changes"]) == 8, "exact eight formatting paths")
check(cfg["phases"] == [
 {"argv":["just","test","--locked","-p","codex-mcp-server","-p","mcp_test_support"],
  "name":"TEST_MCP","timeout_seconds":3600},
 {"argv":["just","fix","--locked","-p","codex-mcp-server","-p","mcp_test_support"],
  "name":"FIX","timeout_seconds":2400},
 {"argv":["just","fmt","--base",cfg["format_base"]],"name":"FMT","timeout_seconds":600}
], "exact three normal phases")
for h in cfg["helpers"]:
    check(h["pin"] == pin(text("after/"+h["name"]).encode()), "helper pin "+h["name"])
allowed_prereq_changes = {"schema","clock_scope","scope","runtime_binary_plan","sources"}
for k,v in old["prerequisites"].items():
    if k not in allowed_prereq_changes:
        check(cfg["prerequisites"][k] == v, "unchanged prerequisite "+k)
check(cfg["prerequisites"]["runtime_binary_plan"][:-1] ==
      old["prerequisites"]["runtime_binary_plan"], "original real binary plans")
check(cfg["prerequisites"]["runtime_binary_plan"][-1] ==
      {"binaries":["codex-mcp-server"],"manifest":"mcp-server/Cargo.toml","package":"codex-mcp-server"},
      "new real MCP binary plan")
for row in cfg["prerequisites"]["sources"]:
    data = text("fixed_head/"+row["path"]).encode()
    check(row["pin"] == pin(data) and row["git_blob"] == git_blob(data), "prerequisite source "+row["path"])
check(cfg["postprocess"]["fix_packages"] == ["codex-mcp-server","mcp_test_support"]
      and cfg["postprocess"]["fix_tracked_rust_prefixes"] == ["codex-rs/mcp-server/"],
      "precise scoped FIX ownership")
for k in ("catalog_entries_max","extra_files_max","extra_bytes_per_snapshot_max","stdin_scope"):
    check(cfg["postprocess"][k] == old["postprocess"][k], "postprocess retained "+k)
head, base = document("git/head.commit.original.json"), document("git/parent.commit.original.json")
check(head["sha"] == cfg["base_commit"] and head["tree"]["sha"] == cfg["base_tree"]
      and [p["sha"] for p in head["parents"]] == [cfg["format_base"]], "actual source parent")
check(base["sha"] == cfg["format_base"] and base["tree"]["sha"] == cfg["format_base_tree"], "actual base tree")
freeze = document("SOURCE_FREEZE.json")
manifest = []
for row in freeze["files"]:
    data = text(row["source_path"]).encode()
    check(pin(data) == {k:row[k] for k in ("bytes","sha256")} and
          len(data.splitlines()) == row["lines"], "frozen material "+row["source_path"])
    manifest.append({"path":row["destination_path"],"git_blob":git_blob(data),
                     "before_git_blob":None,**pin(data)})
check(len(manifest) == 13 and len({r["path"] for r in manifest}) == 13, "13 publication materials")
launch = document("after/LAUNCH.template.json")
for field,name in (("controller_sha256","RUN_VALIDATION.py"),("config_sha256","CONTROL_CONFIG.json"),
                   ("workflow_sha256","WORKFLOW.yml")):
    check(launch[field] == pin(text("after/"+name).encode())["sha256"], "launch pin "+field)
check(launch["source_commit"] == "ROOT_BINDS_EXACT_STAGING_PARENT_BEFORE_CREATE", "marker remains unbound")
plan = document("SOURCE_STAGE_PLAN.json")
staged = []
for stage in plan["source_commits"]:
    check(stage["added_lines"] == sum(len(text("after/"+n).splitlines()) for n in stage["names"])
          and stage["added_lines"] < 500, "bounded stage "+str(stage["stage"]))
    staged.extend(stage["paths"])
check(sorted(staged) == sorted(r["path"] for r in manifest), "stage population exact")
report = {"schema":"hepta.mcp-rust-ci.root-source-review.v1",
          "status":"SOURCE_REVIEW_PASS_NOT_CI_EXECUTION","packet_blob":EXPECTED_BLOB,
          "packet":pin(raw),"complete_members":97,"checks":checks,"check_count":len(checks),
          "review_method":"Complete byte joins against the already reviewed parent; full changed control blocks, workflow, new real-binary contract and semantic configuration review.",
          "python_changed_lines":python_deltas,"test_source":head["sha"],
          "test_tree":head["tree"]["sha"],"normal_phases":cfg["phases"],
          "control_imports":0,"fixture_calls":0,"cargo_calls":0,"scientific_calls":0,
          "ci_dispatches":0,"canonical_audit_credit":0,"publication_manifest":{"files":manifest}}
destination = ROOT/"mcp_ci_review"
destination.mkdir(mode=0o700)
for name,row in members.items():
    target = destination/name
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open("xb") as out:
        out.write(row["content"].encode())
    check(target.read_bytes() == row["content"].encode(), "saved material "+name)
(ROOT/"R399_MCP_CI_SOURCE.original.packet.json").write_bytes(raw)
(ROOT/"R399_MCP_CI_ROOT_SOURCE_REVIEW.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
(ROOT/"R399_MCP_CI_PUBLICATION_MANIFEST.json").write_text(json.dumps({"files":manifest},indent=2)+"\n")
print(json.dumps({"status":report["status"],"checks_before_materialization":report["check_count"],
                  "saved_members":97,"all_checks":len(checks),"python_changed_lines":python_deltas,
                  "packet":pin(raw)},ensure_ascii=False))
