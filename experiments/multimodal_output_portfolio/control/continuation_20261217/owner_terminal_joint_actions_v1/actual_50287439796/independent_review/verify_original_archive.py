#!/usr/bin/env python3
"""Read one already-downloaded CI archive; never invoke tests or repository code."""
import hashlib, json, pathlib, re, stat, time, zipfile, zlib
from xml.etree import ElementTree as ET

ARCHIVE = pathlib.Path("/workspace/hepta-ndu-research/publication_queue/owner_crate_actual_50287439796/original_artifact.zip")
OUT = pathlib.Path("/workspace/hepta-ndu-research/publication_queue/repo_audit_v2/owner_actual_peer_50287439796")
SOURCE = "bc450909458a68e53d38d0dfb5d0023eb1411456"
EVENT = "2cdf545726dc38f81e572c9be0cb5ba79e2f62af"
TREE = "0e642cf1ad8d380185fccc7bc4794b7ee0ece056"
BASE = "e8732f21ade84a250128a8cf9a8cb3cf168d1da7"
GATE = "experiments/multimodal_output_portfolio/control/continuation_20261217/owner_terminal_joint_actions_v1"
CHANGED = ["codex-rs/hepta-bellman-operator/src/" + n for n in
           ("lib.rs", "loaded_tests.rs", "owner_terminal_joint.rs", "owner_terminal_joint_tests.rs")]
REQUIRED = [
 "action_coverage_and_original_unit_raw_bounds_are_not_weakened",
 "actual_freeze_units_and_new_fit_use_clocks_cancellation_and_support_are_enforced",
 "actual_owner_pairs_survive_reverse_outcome_order_and_change_risk_ranking",
 "new_rows_do_not_enter_old_cut_but_real_correction_invalidates_fit_and_use",
 "distinct_process_load_changes_prediction_and_rolls_back_without_retraining",
]
checks = []
def need(value, message):
    if not value:
        raise ValueError(message)
    checks.append(message)
def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
def write(name, raw):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        need(not path.is_symlink() and path.read_bytes() == raw, "existing output exact: " + name)
    else:
        with path.open("xb") as stream:
            stream.write(raw)
    need(path.read_bytes() == raw, "output readback: " + name)
def emit(name, value):
    write(name, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())
def protected(raw):
    return [x.strip() for x in raw.decode().splitlines()
            if "DENY_ALL" in x or "grants_any" in x or x.lstrip().startswith(("#[cfg(", "#[cfg_attr("))]
def apply_text_patch(raw, originals):
    lines = raw.decode("utf-8").splitlines(keepends=True)
    pos, reconstructed, counts = 0, {}, {}
    while pos < len(lines):
        m = re.fullmatch(r"diff --git a/(.+) b/(.+)\n", lines[pos])
        need(m is not None and m[1] == m[2], "ordinary exact patch paths")
        name = m[1]
        need(name in originals and name not in reconstructed, "patch preimage exists once: " + name)
        before, out, cursor = originals[name].decode().splitlines(keepends=True), [], 0
        pos += 1
        need(re.fullmatch(r"index [0-9a-f]{40}\.\.[0-9a-f]{40} 100644\n", lines[pos]) is not None, "full index patch")
        old_sha, new_sha = lines[pos].split()[1].split("..")
        need(ident(originals[name])["git_blob"] == old_sha, "patch old Git: " + name)
        pos += 1
        need(lines[pos] == "--- a/" + name + "\n" and lines[pos+1] == "+++ b/" + name + "\n", "patch file headers")
        pos += 2
        hunks = adds = removes = 0
        while pos < len(lines) and not lines[pos].startswith("diff --git "):
            m = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", lines[pos])
            need(m is not None, "patch hunk header")
            old_start, old_count = int(m[1])-1, int(m[2] or 1)
            new_start, new_count = int(m[3])-1, int(m[4] or 1)
            need(old_start >= cursor, "ordered patch hunks")
            out.extend(before[cursor:old_start]); cursor = old_start
            need(len(out) == new_start, "patch new hunk position")
            pos += 1; used_old = used_new = 0; hunks += 1
            while pos < len(lines) and not lines[pos].startswith(("@@ ", "diff --git ")):
                line = lines[pos]; prefix = line[:1]
                need(prefix in (" ", "+", "-"), "ordinary text hunk only")
                if prefix in (" ", "-"):
                    need(cursor < len(before) and before[cursor] == line[1:], "patch exact context/deletion")
                    cursor += 1; used_old += 1
                if prefix in (" ", "+"):
                    out.append(line[1:]); used_new += 1
                adds += prefix == "+"; removes += prefix == "-"
                pos += 1
            need((used_old, used_new) == (old_count, new_count), "patch hunk counts")
        out.extend(before[cursor:]); after = "".join(out).encode()
        need(ident(after)["git_blob"] == new_sha, "patch new Git: " + name)
        reconstructed[name] = after
        counts[name] = {"hunks": hunks, "added_lines": adds, "removed_lines": removes}
    return reconstructed, counts

started = time.monotonic()
archive = ARCHIVE.read_bytes()
need(len(archive) == 1466256 and hashlib.sha256(archive).hexdigest() == "a1d30f2a0978c9dc94b7f14c06fabe212f022ee4e39b744fa8d4e6de48dff929", "exact original ZIP")
with zipfile.ZipFile(ARCHIVE) as z:
    info = z.infolist()
    need(len(info) == 332 and len({x.filename for x in info}) == 332, "332 unique members")
    need(sum(x.file_size for x in info) == 5576957, "exact complete unpacked bytes")
    data, inventory = {}, {}
    for x in info:
        p = pathlib.PurePosixPath(x.filename)
        need(not x.is_dir() and not p.is_absolute() and ".." not in p.parts and "\\" not in x.filename, "safe regular member path")
        need(not stat.S_ISLNK(x.external_attr >> 16) and not (x.flag_bits & 1), "no symlink/encrypted member")
        b = z.read(x)
        need(len(b) == x.file_size and zlib.crc32(b) & 0xffffffff == x.CRC, "member size and CRC: " + x.filename)
        data[x.filename], inventory[x.filename] = b, {**ident(b), "crc32": format(x.CRC, "08x")}
manifest = json.loads(data["gate/artifact_manifest.json"])
need(len(manifest["files"]) == 326, "326 manifest rows")
for name, item in manifest["files"].items():
    need(ident(data["gate/" + name]) == item, "manifest exact identity: " + name)
outside = sorted(set(data) - {"gate/" + n for n in manifest["files"]})
need(outside == sorted(["gate/artifact_manifest.json", "setup/rustup.stderr", "setup/rustup.stdout",
                        "workflow_context.json", "workflow_metadata.sha256", "workflow_steps.json"]), "six explicitly outside manifest members")
for line in data["workflow_metadata.sha256"].decode().splitlines():
    checksum, name = line.split(maxsplit=1)
    need(hashlib.sha256(data[pathlib.PurePosixPath(name).name]).hexdigest() == checksum, "outer workflow SHA")
receipt = json.loads(data["gate/execution_receipt.json"])
context = json.loads(data["workflow_context.json"])
steps = json.loads(data["workflow_steps.json"])
cfg_name = "gate/engineering/" + GATE + "/RUN_ACTIONS.json"
cfg = json.loads(data[cfg_name])
need((receipt["source_commit"], receipt["source_tree"], receipt["format_base"], receipt["engineering_event_sha"]) == (SOURCE, TREE, BASE, EVENT), "receipt fixed identities")
need((cfg["source_commit"], cfg["source_tree"], cfg["base_commit"]) == (SOURCE, TREE, BASE), "original RUN identities")
need((context["sha"], context["source_commit"], context["format_base"], context["run_id"], context["run_attempt"]) == (EVENT, SOURCE, BASE, "50287439796", "1"), "platform context")
need(all(v["outcome"] == v["conclusion"] == "success" for v in steps.values()), "saved platform steps success")
need(len(cfg["pins"]) == 28 and len({p["path"] for p in cfg["pins"]}) == 28, "28 distinct source pins")
for scope, pins in (("source", cfg["pins"]), ("engineering", cfg["engineering_sources"])):
    for pin in pins:
        actual = ident(data["gate/" + scope + "/" + pin["path"]])
        need(all(actual[k] == v for k, v in pin.items() if k != "path"), "original pinned bytes: " + pin["path"])
need(ident(data["gate/engineering/" + GATE + "/run_owner_terminal_joint_ci.py"])["git_blob"] == "ebc2f220ab1c1df7d21bfd4be126a7afc4a8a8a9", "actual frozen helper")
need(ident(data["gate/engineering/.github/workflows/ndu-joint-crate-engineering.yml"])["git_blob"] == "4da845e5a6e9819984e1b0b2d8b13dea7ad12612", "actual frozen workflow")
for scope, pins, index in (("source", cfg["pins"], 15), ("engineering", cfg["engineering_sources"] + [{"path": GATE + "/RUN_ACTIONS.json", **ident(data[cfg_name])}], 16)):
    entries = data["gate/logs/%02d_%s_pinned_tree.stdout" % (index, scope)].split(b"\0")
    observed = {row.split(b"\t", 1)[1].decode(): row.split(b"\t", 1)[0].split()[2].decode() for row in entries if row}
    need(observed == {p["path"]: p["git_blob"] for p in pins}, "pinned Git tree observation: " + scope)
need(data["gate/logs/08_event_head.stdout"].strip().decode() == EVENT, "actual event HEAD stdout")
need(data["gate/logs/09_source_head.stdout"].strip().decode() == SOURCE, "actual source HEAD stdout")
need(data["gate/logs/10_source_tree.stdout"].strip().decode() == TREE, "actual source tree stdout")
need(data["gate/logs/12_base_distance.stdout"].strip() == b"19", "actual ancestor distance19")
commands = receipt["commands"]
need(len(commands) == 46 and len({x["label"] for x in commands}) == 46, "46 original unique command records")
for index, row in enumerate(commands):
    prefix = "gate/logs/%02d_%s" % (index, row["label"])
    need(json.loads(data[prefix + ".json"]) == row, "raw command record matches final receipt")
    need(row["exit_code"] == 0 and row["state"] == "completed" and row["group_absent"] is True, "command successful with absent group: " + row["label"])
    need(not any(k in row for k in ("error", "cleanup_error", "timed_out")), "no unknown command error")
    for suffix in ("stdout", "stderr"):
        raw_identity = ident(data[prefix + "." + suffix])
        need(row[suffix] == {**raw_identity, "path": prefix[len("gate/"):] + "." + suffix}, "whole command log identity")
    need(0 <= row["elapsed_seconds"] <= row["timeout_seconds"] + 2, "command time within recorded allowance")
phase_argv = {
 "just_test": ["test", "--locked", "-p", "codex-hepta-bellman-operator"],
 "just_fix": ["fix", "-p", "codex-hepta-bellman-operator"],
 "just_fmt": ["fmt", "--base", BASE],
}
for name, argv in phase_argv.items():
    row = next(x for x in commands if x["label"] == name)
    need(row == receipt["phases"][name] and row["argv"][1:] == argv and row["argv"][0].endswith("/just"), "actual phase command: " + name)
    need(row["cwd"].endswith("/source/codex-rs"), "actual original cwd")
    need(row["timeout_seconds"] == {"just_test": 1200, "just_fix": 600, "just_fmt": 120}[name], "unchanged phase allowance")
need([x["label"] for x in commands if x["label"] in phase_argv] == list(phase_argv), "one test then fix then fmt; no postprocessed test")
need(receipt["postprocessed_content_tested"] is False and receipt["production_authority"] is False and receipt["scientific_trial"] is False, "scope false fields preserved")

xml = ET.fromstring(data["gate/junit.xml"])
cases = list(xml.iter("testcase"))
need(len(cases) == 59 and xml.get("tests") == "59" and all(xml.get(k) == "0" for k in ("skipped", "failures", "errors")), "complete JUnit 59 results")
need(len({(c.get("classname"), c.get("name")) for c in cases}) == 59, "unique JUnit cases")
need(all(len(c) == 0 for c in cases), "all59 contain no failure/error/skipped/retry child")
suites = list(xml.iter("testsuite"))
need(len(suites) == 1 and suites[0].get("tests") == "59" and all(suites[0].get(k) == "0" for k in ("skipped", "errors", "failures")), "single JUnit suite totals")
for name in REQUIRED:
    matches = [c for c in cases if c.get("name", "").split("::")[-1] == name]
    need(len(matches) == 1 and dict(matches[0].attrib) == receipt["junit"]["required_tests"][name], "required original fixture: " + name)
need(all(receipt["junit"][k] == v for k, v in ident(data["gate/junit.xml"]).items()), "original JUnit complete identity")
stderr = data["gate/logs/23_just_test.stderr"].decode()
passes = re.findall(r"^\s*PASS .*?\(\s*(\d+)/59\)\s+codex-hepta-bellman-operator (.+)$", stderr, re.M)
need([int(i) for i, _ in passes] == list(range(1, 60)), "stderr59 complete sequential PASS lines")
need([n for _, n in passes] == [c.get("name") for c in cases], "all stderr PASS names equal JUnit order")
need(not re.search(r"^\s*(FAIL|RETRY|SKIP|TIMEOUT)\b", stderr, re.M), "no failed/retried/skipped test attempts observed")
need("59 tests run: 59 passed, 0 skipped" in stderr, "nextest summary matches all original results")
originals = {p["path"]: data["gate/source/" + p["path"]] for p in cfg["pins"]}
stage_result, reconstructed_final = {}, {}
for stage in ("before_test", "after_test", "after_fix", "after_fmt", "final"):
    prefix = "gate/stages/" + stage
    snapshot = json.loads(data[prefix + "/snapshot.json"])
    need(snapshot == receipt["snapshots"][stage], "raw snapshot matches receipt: " + stage)
    need(set(snapshot["files"]) == set(originals), "all28 original files in stage")
    changed = []
    for name, row in snapshot["files"].items():
        before, after = originals[name], data[prefix + "/files/" + name]
        need(row["before"] == ident(before) and row["after"] == ident(after), "snapshot before/after exact: " + name)
        if before != after:
            changed.append(name)
    need(sorted(changed) == snapshot["tracked_changed"] and not snapshot["untracked"], "actual stage changed paths and no untracked")
    need(snapshot["worktree_clean"] == (not data[prefix + "/status.nul"]) == (not changed), "actual source cleanliness")
    need(snapshot["pinned_bytes_unchanged"] == (not changed) and snapshot["allowed_fix_scope"] is True, "actual pinned/scope fields")
    patch = data[prefix + "/source.patch"]
    need(ident(patch) == snapshot["patch"], "raw stage patch identity")
    reconstructed, hunks = apply_text_patch(patch, originals)
    need(set(reconstructed) == set(changed), "patch covers exact changed paths")
    for name, after in reconstructed.items():
        need(after == data[prefix + "/files/" + name], "pure text patch reconstructs actual after bytes")
    stage_result[stage] = {"changed": changed, "patch": ident(patch), "hunks": hunks,
        "worktree_clean": not changed, "original_count": len(originals)}
    if stage == "final":
        reconstructed_final = reconstructed
need(not stage_result["before_test"]["changed"] and not stage_result["after_test"]["changed"], "tested original source bytes unchanged")
need(stage_result["after_fix"]["changed"] == [CHANGED[2]], "one actual clippy-fixed source")
need(sorted(stage_result["final"]["changed"]) == CHANGED, "exact four actual postprocessed source files")
need(data["gate/stages/after_fmt/source.patch"] == data["gate/stages/final/source.patch"], "post-format final patch unchanged")
for name in CHANGED:
    need(data["gate/stages/after_fmt/files/" + name] == data["gate/stages/final/files/" + name], "post-format final bytes unchanged")
full_diff = data["gate/logs/17_full_tree_diff.stdout"]
need(full_diff.endswith(b"\0"), "complete observed base diff NUL")
diff_names = [x.decode() for x in full_diff.split(b"\0") if x]
need({x for x in diff_names if x.endswith(".rs")} == set(cfg["changed_rust"]), "observed original five Rust source diff")
need(receipt["gate_passed"] is True and receipt["test_source_unchanged"] is True
     and receipt["tests_passed"] is True and receipt["fix_exit_zero"] is True and receipt["fmt_exit_zero"] is True, "gate boolean claims match independently checked records")
need(not any(k in receipt for k in ("error", "final_observation_error", "junit_retention_error")), "no final recorded gate errors")
post = {n: {"before": ident(originals[n]), "after": ident(reconstructed_final[n]),
            "protected_line_lists_equal": protected(originals[n]) == protected(reconstructed_final[n]),
            "postprocessed_content_tested": False} for n in CHANGED}
selected = [
 "gate/execution_receipt.json", "gate/artifact_manifest.json", "gate/junit.xml",
 "workflow_context.json", "workflow_steps.json", "workflow_metadata.sha256",
 "gate/logs/23_just_test.json", "gate/logs/23_just_test.stdout", "gate/logs/23_just_test.stderr",
 "gate/logs/29_just_fix.json", "gate/logs/29_just_fix.stdout", "gate/logs/29_just_fix.stderr",
 "gate/logs/35_just_fmt.json", "gate/logs/35_just_fmt.stdout", "gate/logs/35_just_fmt.stderr",
 "gate/stages/after_fix/source.patch", "gate/stages/final/source.patch", cfg_name,
]
for name in selected:
    write("originals/" + name, data[name])
for name in CHANGED:
    write("preimages/" + name, originals[name])
    write("postprocessed/" + name, reconstructed_final[name])
emit("JUNIT_VERIFICATION.json", {"root": xml.attrib, "suites": [s.attrib for s in suites],
     "testcases": [{"attributes": c.attrib, "child_tags": [x.tag for x in c]} for c in cases],
     "stderr_PASS_rows": passes, "required_leafs": REQUIRED, "all59_passed": True, "reruns_observed": 0})
emit("PATCH_IDENTITIES.json", {"source": SOURCE, "postprocessed_content_tested": False, "files": post,
     "application_requires_current_preimage_match": True, "final_patch": ident(data["gate/stages/final/source.patch"])})
emit("ACTUAL_PHASES.json", {"phases": receipt["phases"], "all_commands": commands,
     "limits": receipt["limits"], "pre_publication_elapsed_seconds": receipt["pre_publication_elapsed_seconds"],
     "usage_before_publication": receipt["usage_before_publication"],
     "aggregate_reaped_cpu_seconds": receipt["aggregate_reaped_cpu_seconds"],
     "peak_RSS_values_not_additive": True, "physical_memory_or_aggregate_cpu_limit_claimed": False})
verification = {
 "schema": "hepta.owner-rust.actual-independent-reception.v1", "passed": True,
 "activity": "bounded local archive/JSON/XML/hash/text-patch verification only; no compiler, AST, model, RNG, tests, fix, fmt, H or refs",
 "archive": {**ident(archive), "artifact_id": "17228462456", "run_id": "50287439796", "job_id": "155108820359"},
 "members": 332, "total_uncompressed_bytes": 5576957, "all_member_CRC_verified": True,
 "manifest_rows": 326, "all_manifest_identities_match": True, "outside_manifest": outside,
 "inventory": inventory, "source": SOURCE, "source_tree": TREE, "event": EVENT, "format_base": BASE,
 "source_pin_count": len(cfg["pins"]), "engineering_pin_count": len(cfg["engineering_sources"]),
 "whole_source_tree_observation": ident(data["gate/logs/14_complete_source_tree.stdout"]),
 "original_base_diff_count": len(diff_names), "original_base_diff_Rust_paths": cfg["changed_rust"],
 "commands": len(commands), "all_exit_zero": True, "all_groups_absent_recorded": True,
 "JUnit_testcases": 59, "JUnit_failures": 0, "JUnit_errors": 0, "JUnit_skipped": 0,
 "required_fixtures": REQUIRED, "all_required_fixtures_pass": True,
 "stage_verification": stage_result, "postprocessed": post, "postprocessed_content_tested": False,
 "prior_256_member_receiver_limit": "archive receipt limitation reported by ROOT; does not alter these 332 original CI files",
 "check_count_before_report_publication": len(checks), "all_completed_checks": checks,
 "reception_seconds_before_publication": time.monotonic() - started,
 "scope": "engineering result and exact artifact reception; not natural quality, population guarantee, numerical interval, or production authority"
}
emit("RECEPTION_VERIFICATION.json", verification)
print(json.dumps({"passed": True, "members": 332, "manifest_rows": 326, "tests": 59,
 "required_fixtures": 5, "original_source_unchanged_by_tests": True,
 "postprocessed_files": CHANGED, "postprocessed_content_tested": False,
 "out": str(OUT), "seconds_before_publication": verification["reception_seconds_before_publication"]}, sort_keys=True))
