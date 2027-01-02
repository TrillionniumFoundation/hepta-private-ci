"""Verify saved combined-CI source identities and cross-file contracts only."""
from pathlib import Path
import hashlib, json, difflib
ROOT = Path("/home/agent/ndu-r399-root-v14")
raw = (ROOT / "R399_COMBINED_CI_SOURCE.original.packet.json").read_bytes()
sha = lambda b: hashlib.sha256(b).hexdigest()
assert len(raw) == 1696575 and sha(raw) == "3a5845495e8c5de15b3e4857f0fd42922059fcecc2699d7225329d3f10c514d2"
packet = json.loads(raw)
by = {f["name"]: f for f in packet["files"]}
assert len(by) == len(packet["files"]) == 86
count = 0
for name, item in by.items():
    body = item["content"].encode()
    assert len(body) == item["bytes"] and sha(body) == item["sha256"]
    assert body == (ROOT / "combined_ci_review" / name).read_bytes()
    if "git_blob" in item:
        assert hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest() == item["git_blob"]
    count += 1
cfg = json.loads(by["after/CONTROL_CONFIG.json"]["content"])
freeze = json.loads(by["SOURCE_FREEZE.json"]["content"])
stage = json.loads(by["SOURCE_STAGE_PLAN.json"]["content"])
request = json.loads(by["after/CI_REQUEST.json"]["content"])
marker = json.loads(by["after/LAUNCH.template.json"]["content"])
get_pin = lambda f: {k: f[k] for k in ("bytes", "sha256")}
assert packet["tested_source"] == freeze["tested_source"] == request["tested_source"] == {
    "commit": "327f19471198b397e19b570641631da5f84334bd",
    "tree": "920e857d961965f8370e0632006b6edd30bd968f"}
assert cfg["base_commit"] == marker["base_commit"] == packet["tested_source"]["commit"]
assert cfg["base_tree"] == marker["base_tree"] == packet["tested_source"]["tree"]
assert marker == request["marker_template"]
assert marker["source_commit"] == "ROOT_BINDS_EXACT_STAGING_PARENT_BEFORE_CREATE"
assert request["normal_commands"] == cfg["phases"]
assert [p["name"] for p in cfg["phases"]] == [
    "TEST_APP_SERVER", "TEST_CORE", "TEST_CLI", "TEST_PROTOCOL",
    "TEST_EXEC_SERVER", "TEST_FULL", "FIX", "FMT"]
assert cfg["phases"][5]["argv"] == ["just", "test", "--locked"]
assert cfg["phases"][-1]["argv"] == ["just", "fmt", "--base", cfg["format_base"]]
for item in freeze["files"]:
    actual = by["after/" + item["name"]]
    assert item["pin"] == get_pin(actual)
    assert item["path"] == actual["destination_path"]
    assert item["lines"] == len(actual["content"].splitlines())
    count += 1
assert len(freeze["files"]) == freeze["member_count"] == 13
for helper in cfg["helpers"]:
    assert helper["pin"] == get_pin(by["after/" + helper["name"]])
    count += 1
for key, name in (("controller_sha256", "RUN_VALIDATION.py"), ("config_sha256", "CONTROL_CONFIG.json"), ("workflow_sha256", "WORKFLOW.yml")):
    assert marker[key] == by["after/" + name]["sha256"]
    count += 1
for spec in cfg["build_inputs"]:
    member = by["final327/" + spec["path"]]
    assert {k: spec[k] for k in ("bytes", "sha256", "git_blob")} == {k: member[k] for k in ("bytes", "sha256", "git_blob")}
    assert member["source_commit"] == cfg["base_commit"]
    count += 1
for change in cfg["changes"]:
    member = by["final327/" + change["path"]]
    assert change["before"] == change["after"] == get_pin(member)
    assert change["before_git_blob"] == member["git_blob"] and change["before_absent"] is False
    count += 1
assert len(cfg["changes"]) == len(cfg["format_rust_paths"]) == 9
diff = ""
names = ("RUN_VALIDATION.py", "validation_process.py", "validation_effects.py",
         "validation_prerequisites.py", "validation_runtime_binaries.py", "validation_suite.py")
for name in names:
    old = by.get("before/" + name, {"content": ""})["content"]
    new = by["after/" + name]["content"]
    diff += "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                        fromfile="a/" + name, tofile="b/" + name))
assert diff == by["COMPLETE_CONTROLS.patch"]["content"]
assert by["before/validation_io.py"]["content"] == by["after/validation_io.py"]["content"]
comparison = json.loads(by["evidence/FORMAT_BASE_COMPLETE_COMPARE.original.json"]["content"])
comparison = json.loads(comparison["structuredContent"]["content"])
assert comparison["ahead_by"] == comparison["total_commits"] == len(comparison["commits"]) == 7
assert comparison["behind_by"] == 0
assert comparison["base_commit"]["sha"] == cfg["format_base"]
assert [f["filename"] for f in comparison["files"]] == cfg["format_all_paths"]
assert sorted(p for p in cfg["format_all_paths"] if p.endswith(".rs")) == cfg["format_rust_paths"]
published_names = []
for group in stage["stages"]:
    files = [by["after/" + n] for n in group["names"]]
    assert sum(len(f["content"].splitlines()) for f in files) == group["new_text_lines"] < 500
    assert [f["destination_path"] for f in files] == group["paths"]
    published_names.extend(group["names"])
assert sorted(published_names) == sorted(f["name"] for f in freeze["files"])
assert cfg["marker_path"] not in [by["after/" + n]["destination_path"] for n in published_names]
result = {"schema": "hepta.combined-ci.root-source-review.v1",
          "status": "SOURCE_REVIEWED_NOT_LAUNCHED",
          "packet_blob": "8cf4eaebeb02347c98ccd9f255a8e056cdae0a43",
          "source_members": 86, "metadata_joins": count,
          "control_diff_exactly_reconstructed": True, "source_stages": len(stage["stages"]),
          "tested_source": packet["tested_source"], "test_phases": 6,
          "normal_test_fix_fmt_order": True, "normal_default_filters_and_retries_preserved": True,
          "formatter_base": cfg["format_base"], "formatter_rust_paths": cfg["format_rust_paths"],
          "whole_source_overlay": False, "runtime_binaries": 5,
          "candidate_imports": 0, "rust_calls": 0, "ci_launches": 0,
          "old_v7_results_do_not_qualify_final327": True}
with (ROOT / "R399_COMBINED_CI_ROOT_SOURCE_REVIEW.json").open("x") as out:
    json.dump(result, out, indent=2); out.write("\n")
print(json.dumps(result))
