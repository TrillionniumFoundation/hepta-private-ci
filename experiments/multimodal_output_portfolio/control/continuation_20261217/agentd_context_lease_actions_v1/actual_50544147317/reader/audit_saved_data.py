#!/usr/bin/env python3
"""Local saved bytes only. No network, archive-code import, AST, model, compiler or tests.
Pure reader helpers copied as text from the unexecuted receiver draft; its network,
workflow and main entry are absent. This independently checks the existing artifact.
"""
import base64, hashlib, json, os, re, stat, time, zipfile, zlib
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
MIB = 1024 * 1024
ARCHIVE = Path("/workspace/scratch/722d298732ac/.audit_tmp/Hepta_Agentd_Context_Lease_50544147317_Originals.zip")
PARENT = Path("/workspace/scratch/722d298732ac/.audit_tmp/agentd_saved_data_audit_50544147317_independent_v1")
OUT = PARENT / "verification"
SOURCE = "3605d2eb725526f64bc37e239706df2ba449bcfa"
TREE = "e0aa9073aac4ec02148263eb6816891c100863c5"
BASE = "529bfacebcf1f6e5f4027675cf5a700294184c20"
EVENT = "732bccb3dcc3454a19b1910c0f706e9094021339"
RUN_ID, JOB_ID, ARTIFACT_ID = 50544147317, 155958411826, 17333249650
ZIP_BYTES = 6760198
ZIP_SHA = "b425292106224859858c9a805522b38c429d4feacfb27ffea623cae7bf252f88"
MEMBERS = 1658
MEMBER_CAP, EXPANDED_CAP, INDEX_CAP = 4*MIB, 64*MIB, 2*MIB
CHECKS = 0
COUNTS = Counter()
START = time.monotonic()
class DataError(Exception):
    pass
def need(ok, code):
    global CHECKS
    CHECKS += 1
    COUNTS[code] += 1
    if not ok:
        raise DataError(code)
def tick(publication=False):
    need(time.monotonic()-START < 120, "local_saved_data_time_bound")

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_json_key")
        result[key] = value
    return result

def parse_json(raw, cap):
    need(len(raw) <= cap, "json_size")
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda _: (_ for _ in ()).throw(DataError("json_nonfinite")))

def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def directory(path):
    need(path.is_absolute(), "absolute_directory")
    for parent in reversed((path, *path.parents)):
        s = parent.lstat()
        need(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode), "ordinary_directory")
    return path

def read_regular(path, cap):
    directory(path.parent)
    a = path.lstat()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stamp(a) == stamp(before) and stat.S_ISREG(before.st_mode)
             and before.st_nlink == 1 and 0 <= before.st_size <= cap, "bounded_regular_file")
        parts, count = [], 0
        while True:
            tick(publication=True)
            part = os.read(fd, min(65536, cap - count + 1))
            if not part:
                break
            parts.append(part)
            count += len(part)
            need(count <= cap, "read_cap")
        need(count == before.st_size and stamp(before) == stamp(os.fstat(fd))
             and stamp(before) == stamp(path.lstat()), "same_fd_full_read")
        return b"".join(parts)
    finally:
        os.close(fd)

def safe_name(name):
    need(type(name) is str and 0 < len(name.encode("utf-8")) <= 1024
         and not name.startswith("/") and "\\" not in name and "\0" not in name,
         "safe_member_name")
    need(all(p not in ("", ".", "..") for p in name.split("/")), "safe_member_components")
    return name

def save(name, raw, cap):
    need(OUT is not None and len(raw) <= cap, "output_cap")
    path = OUT / safe_name(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    directory(path.parent)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    need(read_regular(path, cap) == raw, "saved_raw_readback")
    return identity(raw)

def pin(raw, expected, code):
    actual = identity(raw)
    need(all(actual.get(k) == expected[k] for k in ("bytes", "sha256", "git_blob")
             if k in expected), code)
    return actual

def load_archive():
    raw = read_regular(ARCHIVE, ZIP_BYTES)
    pin(raw, {"bytes": ZIP_BYTES, "sha256": ZIP_SHA}, "downloaded_zip_recheck")
    del raw
    entries, objects, total = {}, {}, 0
    with zipfile.ZipFile(ARCHIVE, "r") as archive:
        infos = archive.infolist()
        need(len(infos) == MEMBERS, "original_member_count")
        for info in infos:
            tick()
            name = safe_name(info.filename)
            mode = info.external_attr >> 16
            need(name not in entries and not info.is_dir() and not (info.flag_bits & 1)
                 and stat.S_IFMT(mode) in (0, stat.S_IFREG), "unique_plain_zip_member")
            need(info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and 0 <= info.file_size <= MEMBER_CAP, "supported_bounded_zip_member")
            total += info.file_size
            need(total <= EXPANDED_CAP, "aggregate_expanded_cap")
            with archive.open(info, "r") as stream:
                body = stream.read(info.file_size + 1)
                need(len(body) == info.file_size and stream.read(1) == b"", "complete_member_eof")
            need((zlib.crc32(body) & 0xffffffff) == info.CRC, "independent_member_crc")
            ident = identity(body)
            object_name = "objects/" + ident["sha256"] + ".bin"
            if object_name in objects:
                need(objects[object_name] == ident
                     and read_regular(OUT / object_name, MEMBER_CAP) == body, "exact_duplicate_bytes")
            else:
                save(object_name, body, MEMBER_CAP)
                objects[object_name] = ident
            entries[name] = {**ident, "object": object_name, "crc32": info.CRC,
                             "compress_type": info.compress_type, "compressed_bytes": info.compress_size,
                             "flag_bits": info.flag_bits, "date_time": list(info.date_time),
                             "external_attr": info.external_attr, "internal_attr": info.internal_attr,
                             "create_system": info.create_system, "create_version": info.create_version,
                             "extract_version": info.extract_version, "header_offset": info.header_offset,
                             "extra_base64": base64.b64encode(info.extra).decode("ascii"),
                             "comment_base64": base64.b64encode(info.comment).decode("ascii")}
        comment = base64.b64encode(archive.comment).decode("ascii")
    index = {"schema": "hepta.agentd-original-members.lossless.v1",
             "original_zip": {"bytes": ZIP_BYTES, "sha256": ZIP_SHA},
             "members": entries, "member_count": len(entries), "expanded_bytes": total,
             "objects": objects, "unique_count": len(objects),
             "unique_bytes": sum(p["bytes"] for p in objects.values()),
             "archive_comment_base64": comment,
             "reconstructs_member_bytes": True, "reconstructs_identical_deflate_zip": False}
    save("ORIGINAL_INDEX.json", canonical(index), INDEX_CAP)
    return entries, index

def member(entries, name):
    need(name in entries, "required_original_member")
    entry = entries[name]
    raw = read_regular(OUT / entry["object"], MEMBER_CAP)
    pin(raw, entry, "member_object_identity")
    return raw

def parsed(entries, name, cap=MEMBER_CAP):
    return parse_json(member(entries, name), cap)

def lf_lines(raw):
    pieces = raw.split(b"\n")
    return [p + b"\n" for p in pieces[:-1]] + ([pieces[-1]] if pieces[-1] else [])

def patch_files(raw):
    lines, files, i = lf_lines(raw), {}, 0
    while i < len(lines):
        header = re.fullmatch(rb"diff --git a/(.+) b/(.+)\n", lines[i])
        need(header is not None and header[1] == header[2], "plain_same_path_patch")
        name = safe_name(header[1].decode("utf-8"))
        need(name not in files, "unique_patch_path")
        i += 1
        idx = re.fullmatch(rb"index ([0-9a-f]{40})\.\.([0-9a-f]{40})(?: [0-7]{6})?\n", lines[i])
        need(idx is not None, "full_index_patch")
        i += 1
        need(lines[i] == b"--- a/" + header[1] + b"\n"
             and lines[i + 1] == b"+++ b/" + header[1] + b"\n", "unchanged_patch_file_role")
        i += 2
        hunks = []
        while i < len(lines) and not lines[i].startswith(b"diff --git "):
            match = re.fullmatch(rb"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\n]*\n", lines[i])
            need(match is not None, "unified_hunk_header")
            old_start, old_count = int(match[1]), int(match[2] or b"1")
            new_start, new_count = int(match[3]), int(match[4] or b"1")
            i += 1
            items = []
            while i < len(lines) and not lines[i].startswith((b"@@ ", b"diff --git ")):
                line = lines[i]
                if line == b"\\ No newline at end of file\n":
                    need(items and items[-1][1].endswith(b"\n"), "newline_marker_position")
                    items[-1] = (items[-1][0], items[-1][1][:-1])
                else:
                    need(line[:1] in (b" ", b"+", b"-"), "unified_hunk_item")
                    items.append((line[:1], line[1:]))
                i += 1
            need(sum(t != b"+" for t, _ in items) == old_count
                 and sum(t != b"-" for t, _ in items) == new_count, "hunk_line_counts")
            hunks.append((old_start, old_count, new_start, new_count, items))
        files[name] = {"before_blob": idx[1].decode(), "after_blob": idx[2].decode(), "hunks": hunks}
    return files

def rebuild(original, hunks, reverse=False):
    lines, result, cursor = lf_lines(original), [], 0
    for old_start, old_count, new_start, new_count, items in hunks:
        start = new_start if reverse else old_start
        count = new_count if reverse else old_count
        at = start if count == 0 else start - 1
        need(cursor <= at <= len(lines), "ordered_hunk_position")
        result.extend(lines[cursor:at])
        cursor = at
        for tag, value in items:
            if reverse:
                tag = {b"+": b"-", b"-": b"+", b" ": b" "}[tag]
            if tag != b"+":
                need(cursor < len(lines) and lines[cursor] == value, "original_hunk_content")
                cursor += 1
            if tag != b"-":
                result.append(value)
    result.extend(lines[cursor:])
    return b"".join(result)

def command_labels():
    labels = ["python", "just", "rustc", "cargo", "nextest", "clippy", "rustfmt", "git",
              "event_head", "source_head", "source_tree", "base_ancestor", "base_distance",
              "sparse_scope", "complete_source_tree", "source_pinned_tree",
              "engineering_pinned_tree", "full_tree_diff"]
    def snap(stage):
        return [stage + "_" + suffix for suffix in ("head", "patch", "status", "names", "untracked")]
    labels += snap("before_build") + ["build_codex", "codex_version"] + snap("before_test")
    labels += ["just_test"] + snap("after_test") + ["just_fix"] + snap("after_fix")
    labels += ["just_fmt"] + snap("after_fmt") + snap("final")
    return labels

def audit_originals(entries, cfg):
    gate = cfg["original_gate_directory"]
    run_name = "gate/engineering/" + gate + "/RUN_ACTIONS.json"
    run_raw = member(entries, run_name)
    pin(run_raw, cfg["original_RUN"], "original_RUN_identity")
    run = parse_json(run_raw, 128 * 1024)
    need(run["schema"] == "hepta.agentd-context-lease.actions.run.v1"
         and (run["source_commit"], run["source_tree"], run["base_commit"]) == (SOURCE, TREE, BASE),
         "fixed_original_source_contract")
    pins = {p["path"]: p for p in run["pins"]}
    need(len(run["pins"]) == len(pins) == 210 and sum(p["bytes"] for p in pins.values()) == 3425691,
         "complete_210_pin_catalog")
    need(run["required_test_count"] == sum(map(len, run["required_tests"].values())) == 30,
         "complete_30_required_catalog")
    need(run["engineering_sources"] == cfg["original_engineering_sources"], "original_engineering_pins")
    for name, p in pins.items():
        safe_name(name)
        pin(member(entries, "gate/source/" + name), p, "complete_original_source_pin")
    for p in run["engineering_sources"]:
        pin(member(entries, "gate/engineering/" + p["path"]), p, "original_engineering_identity")
    manifest = parsed(entries, "gate/artifact_manifest.json", 2 * MIB)
    declared = manifest["files"]
    need(type(declared) is dict and "artifact_manifest.json" not in declared, "original_manifest_shape")
    for name, p in declared.items():
        safe_name(name)
        need(set(p) == {"bytes", "sha256", "git_blob"}, "original_manifest_identity_fields")
        pin(member(entries, "gate/" + name), p, "original_manifest_full_identity")
    outer = {"setup/rustup.stdout", "setup/rustup.stderr", "workflow_steps.json",
             "workflow_context.json", "workflow_metadata.sha256"}
    need(set(entries) == {"gate/" + n for n in declared} | {"gate/artifact_manifest.json"} | outer,
         "manifest_plus_exact_outer_namespace")
    stages = ("before_build", "before_test", "after_test", "after_fix", "after_fmt", "final")
    labels = command_labels()
    expected = {"source/" + p for p in pins}
    expected |= {"engineering/" + p["path"] for p in run["engineering_sources"]}
    expected.add("engineering/" + gate + "/RUN_ACTIONS.json")
    for stage in stages:
        expected |= {"stages/" + stage + "/files/" + p for p in pins}
        expected |= {"stages/" + stage + "/" + p for p in ("source.patch", "status.nul", "snapshot.json")}
    for index, label in enumerate(labels):
        expected |= {"logs/%02d_%s.%s" % (index, label, suffix)
                     for suffix in ("stdout", "stderr", "json")}
    expected |= {"execution_receipt.json", "junit.xml"}
    need(set(declared) == expected and len(expected) == 1652 and len(labels) == 53,
         "exact_full_artifact_namespace_from_original_helper")
    receipt = parsed(entries, "gate/execution_receipt.json", 2 * MIB)
    need(receipt["schema"] == "hepta.agentd-context-lease.actions.v1"
         and (receipt["source_commit"], receipt["source_tree"], receipt["format_base"],
              receipt["engineering_event_sha"]) == (SOURCE, TREE, BASE, EVENT), "actual_source_event_binding")
    required_flags = ("codex_build_passed", "codex_binary_unchanged", "tests_passed",
                      "test_source_unchanged", "fix_exit_zero", "fmt_exit_zero",
                      "final_capture_complete", "allowed_fix_scope", "gate_passed")
    need(all(receipt.get(k) is True for k in required_flags)
         and not any(k in receipt for k in ("error", "final_observation_error")), "saved_complete_gate_result")
    need(receipt["production_authority"] is False and receipt["postprocessed_content_tested"] is False
         and receipt["gate_command_replays"] == 0 and receipt["scientific_trial"] is False,
         "original_scope_not_upgraded")
    need(receipt["limits"] == {"command_deadline": 4500, "build_codex": 1800, "test": 1800,
         "fix": 600, "fmt": 120, "short": 30, "cleanup": 2, "final_capture": 90}, "original_limits_unchanged")
    verified = {(x["scope"], x["path"]): {k: x[k] for k in ("bytes", "sha256", "git_blob")}
                for x in receipt["verified_pins"]}
    expected_verified = {("source", p): {k: q[k] for k in ("bytes", "sha256", "git_blob")}
                         for p, q in pins.items()}
    expected_verified.update({("engineering", p["path"]): {k: p[k] for k in ("bytes", "sha256", "git_blob")}
                              for p in run["engineering_sources"]})
    need(len(verified) == len(receipt["verified_pins"]) == 212
         and verified == expected_verified, "all_recorded_verified_pins")
    rows = receipt["commands"]
    need(len(rows) == len(labels) and [r["label"] for r in rows] == labels, "all_original_commands_in_order")
    for index, row in enumerate(rows):
        need(row["state"] == "completed" and row["exit_code"] == 0 and row["group_absent"] is True
             and not row.get("timed_out", False), "command_completed_without_timeout")
        name = "logs/%02d_%s" % (index, row["label"])
        need(parsed(entries, "gate/" + name + ".json") == row, "original_command_record")
        for suffix in ("stdout", "stderr"):
            p = row[suffix]
            need(p["path"] == name + "." + suffix, "command_stream_name")
            pin(member(entries, "gate/" + p["path"]), p, "complete_command_stream")
    phase_tails = {"build_codex": ["build", "--locked", "-p", "codex-cli", "--bin", "codex"],
                   "just_test": ["test", "--locked", "-p", "codex-hepta-agentd", "--success-output", "immediate"],
                   "just_fix": ["fix", "-p", "codex-hepta-agentd"],
                   "just_fmt": ["fmt", "--base", BASE]}
    for phase, tail in phase_tails.items():
        row = rows[labels.index(phase)]
        need(receipt["phases"][phase] == row and row["argv"][1:] == tail, "real_original_phase_command")
    binary = receipt["codex_binary"]
    need(binary["before_test"] == binary["final"]
         and (binary["source_commit"], binary["source_tree"]) == (SOURCE, TREE)
         and receipt["environment"]["CARGO_BIN_EXE_codex"] == binary["path"]
         and receipt["environment"]["HEPTA_COGNITIVE_TEST_CODEX_EXE"] == binary["path"],
         "recorded_same_source_CLI_binding")
    context = parsed(entries, "workflow_context.json", 16384)
    need(context == {"sha": EVENT, "run_id": str(RUN_ID), "run_attempt": "1",
                     "source_commit": SOURCE, "format_base": BASE}, "original_workflow_context")
    steps = parsed(entries, "workflow_steps.json", 65536)
    need(all(steps[k]["outcome"] == "success" for k in ("engineering", "source", "python", "tools", "rust", "gate")),
         "original_workflow_step_outcomes")
    meta_lines = member(entries, "workflow_metadata.sha256").decode("ascii").splitlines()
    need(len(meta_lines) == 2, "workflow_metadata_two_hashes")
    observed_metadata = {}
    for line in meta_lines:
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        need(match is not None, "workflow_metadata_hash_line")
        name = match[2].rsplit("/", 1)[-1]
        need(name in ("workflow_steps.json", "workflow_context.json") and name not in observed_metadata,
             "workflow_metadata_basename")
        need(entries[name]["sha256"] == match[1], "workflow_metadata_whole_hash")
        observed_metadata[name] = match[1]
    return run, receipt, stages

def audit_snapshots(entries, run, receipt, stages):
    pins = {p["path"]: p for p in run["pins"]}
    results, changed_union = {}, set()
    for stage in stages:
        snap = parsed(entries, "gate/stages/" + stage + "/snapshot.json", 2 * MIB)
        need(snap == receipt["snapshots"][stage] and set(snap["files"]) == set(pins),
             "complete_snapshot_catalog")
        computed_changes = []
        for name, row in snap["files"].items():
            original = {k: pins[name][k] for k in ("bytes", "sha256", "git_blob")}
            need(row["before"] == original and row["after"] is not None, "snapshot_before_identity")
            body = member(entries, "gate/stages/" + stage + "/files/" + name)
            pin(body, row["after"], "snapshot_after_original_bytes")
            if row["before"] != row["after"]:
                computed_changes.append(name)
        dirty = sorted(computed_changes)
        need(sorted(snap["tracked_changed"]) == dirty and not snap["untracked"], "snapshot_actual_changed_set")
        allowed = all(n.endswith(".rs") and n.startswith(
            ("codex-rs/hepta-agentd/src/", "codex-rs/hepta-agentd/tests/")) for n in dirty)
        need(snap["allowed_fix_scope"] is allowed and allowed
             and snap["pinned_bytes_unchanged"] is (not dirty), "original_write_scope_recomputed")
        status = member(entries, "gate/stages/" + stage + "/status.nul")
        need(snap["worktree_clean"] is (not status) and bool(status) == bool(dirty),
             "snapshot_clean_state")
        patch = member(entries, "gate/stages/" + stage + "/source.patch")
        pin(patch, snap["patch"], "snapshot_patch_identity")
        files = patch_files(patch)
        need(set(files) == set(dirty), "patch_exact_changed_paths")
        proof = {}
        for name, item in files.items():
            before = member(entries, "gate/source/" + name)
            after = member(entries, "gate/stages/" + stage + "/files/" + name)
            need(identity(before)["git_blob"] == item["before_blob"]
                 and identity(after)["git_blob"] == item["after_blob"], "patch_full_index_identities")
            need(rebuild(before, item["hunks"]) == after
                 and rebuild(after, item["hunks"], reverse=True) == before, "patch_exact_forward_reverse")
            proof[name] = {"before": identity(before), "after": identity(after),
                           "hunks": len(item["hunks"]), "forward_reverse_exact": True}
        if stage in ("before_build", "before_test", "after_test"):
            need(not dirty and not patch and not status, "tested_source_exactly_original")
        changed_union.update(dirty)
        results[stage] = {"changed": proof, "pinned_unchanged": not dirty,
                          "worktree_clean": not status, "patch": identity(patch)}
    need(receipt["snapshots"]["after_fmt"]["files"] == receipt["snapshots"]["final"]["files"]
         and member(entries, "gate/stages/after_fmt/source.patch") ==
             member(entries, "gate/stages/final/source.patch"), "no_post_fmt_byte_change")
    for name in sorted(changed_union):
        save("review/preimages/" + name, member(entries, "gate/source/" + name), MEMBER_CAP)
        for stage in ("after_fix", "after_fmt", "final"):
            save("review/" + stage + "/" + name,
                 member(entries, "gate/stages/" + stage + "/files/" + name), MEMBER_CAP)
    for stage in ("after_fix", "after_fmt", "final"):
        save("review/" + stage + ".patch", member(entries, "gate/stages/" + stage + "/source.patch"), MEMBER_CAP)
    return results

def audit_junit(entries, run, receipt):
    raw = member(entries, "gate/junit.xml")
    need(len(raw) <= 8 * MIB and b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw, "plain_bounded_XML")
    root = ET.fromstring(raw)
    cases = list(root.iter("testcase"))
    need(0 < len(cases) <= 50000, "nonempty_bounded_actual_case_count")
    counts = {"cases": len(cases), "failure": 0, "error": 0, "skipped": 0}
    by_binary = {}
    for case in cases:
        tick()
        for tag in ("failure", "error", "skipped"):
            counts[tag] += int(case.find(tag) is not None)
        binary = case.get("classname", "")
        by_binary[binary] = by_binary.get(binary, 0) + 1
    need(not any(counts[k] for k in ("failure", "error", "skipped")), "all_reported_XML_cases_pass")
    required = {}
    for binary, names in run["required_tests"].items():
        for name in names:
            found = [c for c in cases if c.get("classname") == binary
                     and c.get("name", "").split("::")[-1] == name.split("::")[-1]]
            need(len(found) == 1, "unique_required_testcase")
            required[binary + "::" + name] = dict(found[0].attrib)
    j = receipt["junit"]
    pin(raw, j, "original_junit_identity")
    need(j["observed_testcases"] == len(cases) and j["observed_by_binary"] == by_binary
         and j["required_tests"] == required and len(required) == 30, "receipt_actual_JUnit_counts")
    test_row = receipt["phases"]["just_test"]
    stderr = member(entries, "gate/" + test_row["stderr"]["path"]).decode("utf-8", errors="replace")
    plain = re.sub(r"\x1b\[[0-9;]*m", "", stderr)
    summaries = [line for line in plain.splitlines() if "Summary [" in line or "tests run:" in line]
    need(sum(len(s) for s in summaries) <= 16384, "bounded_nextest_summary")
    skipped = None
    matches = [re.search(r"(\d+) skipped", line) for line in summaries]
    found = [int(m[1]) for m in matches if m]
    if len(found) == 1:
        skipped = found[0]
    return {**counts, "by_binary": by_binary, "required": required,
            "nextest_summary_lines": summaries, "nextest_additional_skipped": skipped,
            "skipped_names_claimed": None, "unreported_tests_executed_claimed": False}


def local_audit():
    OUT.mkdir(mode=0o700)
    original_stat = stamp(ARCHIVE.lstat())
    config_raw = read_regular(PARENT / "LOCAL_BINDINGS.json", 65536)
    need(hashlib.sha256(config_raw).hexdigest()=="c2969090c785a301cab2e2f7d39a1f7a02bb2dc1f2485c7e1b206663dd215935", "local_binding_identity")
    cfg = parse_json(config_raw, 65536)
    entries, index = load_archive()
    run, receipt, stages = audit_originals(entries, cfg)
    snapshots = audit_snapshots(entries, run, receipt, stages)
    junit = audit_junit(entries, run, receipt)
    full_after_fmt = {}
    for p in run["pins"]:
        name = p["path"]
        full_after_fmt[name] = save("after_fmt_full/" + name,
            member(entries, "gate/stages/after_fmt/files/" + name), MEMBER_CAP)
    save("AFTER_FMT_FULL_IDENTITIES.json", canonical(full_after_fmt), 131072)
    original_copies = ["gate/execution_receipt.json","gate/artifact_manifest.json","gate/junit.xml",
        "gate/" + receipt["phases"]["just_test"]["stderr"]["path"],
        "gate/" + receipt["phases"]["just_fix"]["stderr"]["path"],
        "gate/" + receipt["phases"]["build_codex"]["stderr"]["path"],
        "gate/stages/after_fix/source.patch","gate/stages/after_fmt/source.patch",
        "gate/stages/final/source.patch","workflow_steps.json","workflow_context.json",
        "workflow_metadata.sha256"]
    raw_pins = {}
    for name in original_copies:
        raw_pins[name] = save("originals/" + name, member(entries,name), MEMBER_CAP)
    binary=receipt["codex_binary"]
    stderr=member(entries,"gate/"+receipt["phases"]["just_test"]["stderr"]["path"]).decode("utf-8")
    skip_lines=[line for line in stderr.splitlines() if re.search(r"\bSKIP\b|\bskipped\b",line)]
    report={"schema":"hepta.agentd-context-lease.independent-saved-data-audit.v1",
        "passed":True,"network":False,"H":False,"payload_import_or_execution":False,
        "AST_or_compiler":False,"test_fix_fmt_rerun":False,"ref_changes":False,
        "original":{"run_id":RUN_ID,"job_id":JOB_ID,"artifact_id":ARTIFACT_ID,"event":EVENT,
            "source":SOURCE,"tree":TREE,"format_base":BASE,"archive_path":str(ARCHIVE),
            "ZIP":identity(read_regular(ARCHIVE,ZIP_BYTES))},
        "archive":{"members":index["member_count"],"expanded_bytes":index["expanded_bytes"],
            "unique_bytes":index["unique_bytes"],"unique_contents":index["unique_count"],
            "all_CRC_SHA_Git_verified":True,"manifest_entries":len(parsed(entries,"gate/artifact_manifest.json")["files"]),
            "directories":0,"compression_types":sorted({x["compress_type"] for x in entries.values()}),
            "largest_member":max(x["bytes"] for x in entries.values())},
        "source_pins":{"count":len(run["pins"]),"bytes":sum(p["bytes"] for p in run["pins"]),
            "complete_after_fmt_copies":len(full_after_fmt),"full_semantic_review_claimed":False},
        "original_commands":len(receipt["commands"]),"original_gate_passed":receipt["gate_passed"],
        "original_phases":{k:{"argv":v["argv"],"state":v["state"],"exit_code":v["exit_code"],
            "group_absent":v["group_absent"],"elapsed_seconds":v["elapsed_seconds"]}
            for k,v in receipt["phases"].items()},
        "junit":junit,"nextest_skip_lines":skip_lines,"snapshots":snapshots,
        "CLI":{"recorded":binary,"CARGO_BIN_EXE_codex":receipt["environment"]["CARGO_BIN_EXE_codex"],
            "HEPTA_COGNITIVE_TEST_CODEX_EXE":receipt["environment"]["HEPTA_COGNITIVE_TEST_CODEX_EXE"],
            "both_paths_same_source_built_binary":True,"executable_not_in_archive":True,
            "executable_rehashed_by_this_reader":False},
        "postprocessed_content_tested":False,"protected_lines_function_in_original_gate":False,
        "raw_originals":raw_pins,
        "schema_reuse":"Only pure reader helpers copied as text from unexecuted866; no network/main/publisher imported or run",
        "original_limits":receipt["limits"],"original_usage":receipt["usage_before_publication"],
        "original_prepublication_seconds":receipt["pre_publication_elapsed_seconds"]}
    need(stamp(ARCHIVE.lstat())==original_stat,"original_ZIP_unchanged_after_all_reads")
    report["data_checks"]=CHECKS
    report["elapsed_data_audit_seconds"]=time.monotonic()-START
    save("DATA_REPORT.json",canonical(report),MIB)
    save("DATA_CHECKS.json",canonical({"passed":True,"checks":CHECKS,
        "counts_by_predicate":dict(COUNTS),"scope":"local hashes/CRC/JSON/XML/byte exact diff, no payload execution"}),131072)
    print(json.dumps({"passed":True,"checks":CHECKS,"files":index["member_count"],
        "manifest":report["archive"]["manifest_entries"],"JUnit":junit["cases"],
        "failures":junit["failure"],"errors":junit["error"],"XML_skipped":junit["skipped"],
        "nextest_additional_skipped":junit["nextest_additional_skipped"],
        "changed_after_fix":list(snapshots["after_fix"]["changed"]),
        "changed_after_fmt":list(snapshots["after_fmt"]["changed"]),
        "output":str(OUT)},sort_keys=True))
if __name__=="__main__":
    local_audit()
