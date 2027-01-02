#!/usr/bin/env python3
"""Read original source-pair CI evidence; no candidate imports or subprocesses."""
import argparse
import collections
import difflib
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import stat
import sys
import time
import traceback
import xml.etree.ElementTree as ET
import zipfile

MIB = 1024 ** 2
GIB = 1024 ** 3
P = ""
CHECKS = 0
CONTROL = "3f5d53f69a584709cfc268a554e249d1ee4c7c1c"
BASE = "f9357e12607725ac29e957b7dc683a20b9009025"
CODEX_TREE = "09685eb4dd9406292e68cfda8b061de6a141f94c"
RUN = 53288079198
JOB = 165025987336
KEY = "a77714-gaussian-live-source-pair-github-r1"
PROTOCOL_SHA = "63852675dab447b2dab0e07ae9a91a0f82052d0f112f715e0703a224904c4745"
CAPSULE_SHA = "37102e5eb7d7f4c5c4668aac18c1876a0dbe11025fd92e1a5196f4a5fa652b42"
MANIFEST_SHA = "63500939abf9ae3de4f1d36f9641d6c778a887cd56f236c55783b7965f03f1ad"
WORKFLOW_SHA = "d402fcb17b514e56bd9d8b148bab2c3a72257834b0427e4b8fe653dcc479753e"
QUALIFIER_SHA = "4e0219b0c32f23e83fb0fe99c46a1731d75859465b9cb89bbd871e4971a5ad02"
FIELDS = ("path", "mode", "bytes", "sha256", "git_blob")
PHASES = ("fmt_initial", "scoped_fix", "fmt_final")
COMMANDS = ("rustc_version", "cargo_version", "just_version", "nextest_version",
            "fmt_initial", "metadata", "scoped_fix", "fmt_final", "fmt_check",
            "scoped_clippy", "build_library", "list_selected", "selected_tests")


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(why)



def sha(raw):
    return hashlib.sha256(raw).hexdigest()



def strict(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))



def signature(path):
    state = path.lstat()
    need(stat.S_ISREG(state.st_mode), "regular original file")
    return (state.st_dev, state.st_ino, stat.S_IMODE(state.st_mode), state.st_size,
            state.st_mtime_ns)



def identity(path):
    path = Path(path)
    before = signature(path)
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(MIB), b""):
            h.update(block)
            size += len(block)
    need(signature(path) == before, "original stable during full hash")
    return {"bytes": size, "sha256": h.hexdigest()}



def read_member(archive, name, maximum=64 * MIB):
    info = archive.getinfo(name)
    need(info.file_size <= maximum, "bounded original member " + name)
    raw = archive.read(name)
    need(len(raw) == info.file_size, "complete original member " + name)
    return raw



def j(archive, name):
    return strict(read_member(archive, P + name))



def digest(rows):
    return sha(json.dumps(rows, sort_keys=True).encode())



def source_identity(path, content, mode="100644"):
    raw = content.encode("utf-8")
    header = b"blob " + str(len(raw)).encode() + b"\0"
    return dict(path=path, mode=mode, bytes=len(raw), sha256=sha(raw),
                git_blob=hashlib.sha1(header + raw).hexdigest())



def rows_map(rows):
    paths = [row["path"] for row in rows]
    need(paths == sorted(set(paths)), "ordered unique full source rows")
    for path in paths:
        need(not path.startswith("/") and ".." not in PurePosixPath(path).parts,
             "relative full source path")
    return {row["path"]: dict(row) for row in rows}



def cost_observation(properties, key):
    raw = properties.get(key)
    value = int(raw) if isinstance(raw, str) and raw.isdecimal() else None
    return dict(original_value=raw, measured_value=value)


def safe_names(archive, expanded_cap=2 * GIB + MIB):
    names = archive.namelist()
    need(len(names) == len(set(names)) <= 20000, "bounded unique archive namespace")
    need(sum(info.file_size for info in archive.infolist()) <= expanded_cap,
         "bounded expanded original archive")
    for name in names:
        path = PurePosixPath(name)
        need(name and not name.startswith("/") and ".." not in path.parts and "\\" not in name,
             "safe original archive member")
        need(not stat.S_ISLNK(archive.getinfo(name).external_attr >> 16), "no archive symlink")
    return names


def stream_identity(stream):
    h, size = hashlib.sha256(), 0
    for block in iter(lambda: stream.read(MIB), b""):
        h.update(block)
        size += len(block)
    return dict(bytes=size, sha256=h.hexdigest())


def pin_shape(row, cap, target=None):
    need(type(row["bytes"]) is int and 0 < row["bytes"] <= cap
         and isinstance(row["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
         "complete bounded product pin")
    sig = row["signature"]
    need(sig["bytes"] == row["bytes"] and type(sig["mode"]) is int
         and set(sig) == {"dev", "ino", "mode", "bytes", "mtime_ns"}, "complete product stat pin")
    path = PurePosixPath(row["path"])
    need(path.is_absolute() and ".." not in path.parts, "absolute original product location")
    if target is not None:
        need(path.is_relative_to(PurePosixPath(target)), "product belongs to original private target")


def audit_controls(controls, binding, original):
    run, jobs, artifacts = controls["run"], controls["jobs"], controls["artifacts"]
    need(run["id"] == RUN and run["head_sha"] == CONTROL and run["run_attempt"] == 1
         and run["event"] == "push" and run["status"] == "completed"
         and run["conclusion"] == "success", "original first successful push attempt")
    need(run["path"] == ".github/workflows/gaussian-live-source-pair-gate-r1.yml",
         "exact source-pair workflow")
    need(len(jobs) == 1 and jobs[0]["id"] == JOB and jobs[0]["run_id"] == RUN
         and jobs[0]["name"] == "fixed-source" and jobs[0]["status"] == "completed"
         and jobs[0]["conclusion"] == "success", "original complete job")
    steps = jobs[0]["steps"]
    need(steps and all(s["status"] == "completed" and s["conclusion"] == "success" for s in steps),
         "all original job steps successful")
    need(sum(s["name"] == "Upload all original successful and failed gate evidence" for s in steps) == 1,
         "original artifact upload succeeded")
    matches = [a for a in artifacts if a["id"] == binding["artifact_id"]]
    need(len(matches) == 1, "one original artifact identity")
    artifact = matches[0]
    need(artifact["name"] == f"gaussian-source-pair-{CONTROL}-{RUN}-1"
         and artifact["workflow_run"]["id"] == RUN
         and artifact["workflow_run"]["head_sha"] == CONTROL
         and artifact["size_in_bytes"] == original["bytes"], "original artifact metadata")
    if artifact.get("digest") is not None:
        need(artifact["digest"] == "sha256:" + original["sha256"], "GitHub original archive digest")
    return dict(run_id=RUN, job_id=JOB, head_sha=CONTROL, attempt=1,
                artifact_id=artifact["id"], conclusion="success", expired_at_observation=artifact["expired"])


def audit_sources(archive, result, plan):
    raw = read_member(archive, P + "INPUT_SOURCE_CAPSULE.json", 4 * MIB)
    need(sha(raw) == CAPSULE_SHA == plan["source_capsule_sha256"], "exact original six-source capsule")
    cap = strict(raw)
    need(cap["schema"] == "hepta.gaussian.source-pair.complete-overlay.r0"
         and cap["base_revision"] == BASE and len(cap["files"]) == 6
         and len(cap["before_files"]) == 4, "complete six candidates and four parents")
    base = rows_map(j(archive, "SOURCE_BASELINE.json"))
    need(0 < len(base) <= 250000, "bounded original complete source inventory")
    current = {path: dict(row) for path, row in base.items()}
    parents, candidates = rows_map(cap["before_files"]), rows_map(cap["files"])
    paths = sorted(candidates)
    need(paths == plan["allowed_overlay_paths"] == plan["source_mutations"]["allowed"],
         "exact reviewed mutable paths")
    text, added = {}, []
    for path, row in candidates.items():
        value = source_identity(path, row["content"], row["mode"])
        need(row["mode"] == "100644" and all(value[k] == row[k] for k in FIELDS),
             "complete candidate bytes " + path)
        if path in parents:
            old = parents[path]
            old_id = source_identity(path, old["content"], old["mode"])
            need(all(old_id[k] == old[k] for k in FIELDS) and path in base and old_id == base[path],
                 "complete parent bytes and original baseline " + path)
        else:
            need(path not in base, "new candidate absent in fixed baseline")
            added.append(path)
        current[path], text[path] = value, row["content"]
    need(len(added) == 2 and set(parents) == set(paths) - set(added), "two exact additions")
    initial = [current[path] for path in sorted(current)]
    need(len(initial) == len(base) + 2 and initial == j(archive, "SOURCE_EXPECTED.json"),
         "full initial source composition")
    source_binding = j(archive, "SOURCE_BINDING.json")
    need(source_binding == dict(schema="hepta.gaussian.source-pair.github-source-binding.r0",
         capsule_sha256=CAPSULE_SHA, fixed_commit=BASE, fixed_codex_tree=CODEX_TREE,
         source_file_count=len(initial), initial_overlay_count=6, full_parent_count=4,
         source_bytes=sum(row["bytes"] for row in initial), all_unlisted_tracked_paths_preserved=True,
         Rust_builds=0, tests=0, HIA_compile_VM_native=0), "complete original source binding")
    states, reports = {"PRE": initial}, []
    need([r["label"] for r in result["formatted_states"]] == list(PHASES), "three actual source mutation stages")
    for phase, declared in zip(PHASES, result["formatted_states"]):
        phase_raw = read_member(archive, P + "gate/" + phase + ".source-capsule.json", 8 * MIB)
        state = strict(phase_raw)
        need(state["schema"] == "hepta.gaussian.source-pair.formatted-source.r0"
             and state["stage"] == phase and state["fixed_source_commit"] == BASE
             and state["input_capsule_sha256"] == CAPSULE_SHA
             and state["original_four_before_files"] == cap["before_files"], "original phase provenance")
        filemap = rows_map(state["files"])
        need(sorted(filemap) == paths, "six complete files in every phase")
        changes, patch, next_text = [], [], {}
        for path in paths:
            row = filemap[path]
            value = source_identity(path, row["content"], current[path]["mode"])
            need(all(value[k] == row[k] for k in FIELDS), "complete actual phase file " + path)
            if current[path] != value:
                changes.append(dict(path=path, before=current[path], after=value))
                patch.extend(difflib.unified_diff(text[path].splitlines(True), row["content"].splitlines(True),
                                                fromfile="a/" + path, tofile="b/" + path))
            current[path], next_text[path] = value, row["content"]
        text = next_text
        encoded_patch = "".join(patch).encode()
        need(encoded_patch == read_member(archive, P + "gate/" + phase + ".source.patch", 8 * MIB)
             and changes == state["changed_paths_this_phase"], "exact whole phase diff and changed identities")
        rows = [current[path] for path in sorted(current)]
        need(rows == j(archive, "gate/" + phase + ".complete-source.json"), "full phase inventory composition")
        report = dict(label=phase, changed_paths=changes, final_overlay_paths=paths,
                      source_file_count=len(rows), capsule_sha256=sha(phase_raw), capsule_bytes=len(phase_raw),
                      patch_sha256=sha(encoded_patch), patch_bytes=len(encoded_patch))
        need(report == declared == j(archive, "gate/" + phase + ".mutation.json"), "actual mutation receipts")
        states[phase] = rows
        reports.append(report)
    source_labels = {"PRE", "METADATA", "FORMATTED", "CLIPPY", "LIBRARY_BUILD", "LISTING",
                     "BEFORE_TEST_CUSTODY", "FINAL", "CUSTODY"}
    actual = {PurePosixPath(name).name[:-12] for name in archive.namelist()
              if name.startswith(P + "gate/") and name.endswith(".source.json")}
    need(actual == source_labels, "exact nine full source observations")
    guards = []
    for label in sorted(actual):
        phase = "PRE" if label == "PRE" else "fmt_initial" if label == "METADATA" else "fmt_final"
        expected = states[phase]
        record = j(archive, "gate/" + label + ".source.json")
        need(record == dict(files=len(expected), sha256=digest(expected), all_source_bytes_checked=True),
             "complete original source guard " + label)
        guards.append(dict(label=label, phase=phase, **record))
    need(not any(name.startswith(P + "gate/") and name.endswith(".compiler.json") for name in archive.namelist()),
         "no added HIA compiler qualification in structural gate")
    unchanged = set(base) - set(paths)
    need(all(current[path] == base[path] for path in unchanged), "all other source and lock rows unchanged")
    final_capsule = dict(schema="hepta.gaussian.source-pair.complete-overlay.r0", base_revision=BASE,
         source_revision="original-ci-r1-fmt-final", before_files=cap["before_files"],
         files=[dict(current[path], content=text[path]) for path in paths])
    return dict(baseline_files=len(base), initial_files=len(initial), final_files=len(current),
                overlay=6, parents=4, added=added, source_records=guards, phases=reports,
                final_capsule_sha256=reports[-1]["capsule_sha256"],
                unchanged_nonoverlay_rows=len(unchanged),
                baseline_rows_not_reacquired_checkout=True,
                actual_checkout_byte_checks_are_original_runner_observations=True), current, final_capsule


def audit_commands(archive, plan, environment):
    calls = j(archive, "gate/CALLS.json")
    need([c["label"] for c in calls] == list(COMMANDS) and set(plan["commands"]) == set(COMMANDS),
         "thirteen exact original commands in order")
    evidence = environment["GAUSSIAN_OWNER_EVIDENCE"] + "/gate"
    cwd = environment["GAUSSIAN_OWNER_BASE"] + "/codex-rs"
    records = []
    for call in calls:
        label = call["label"]
        planned = plan["commands"][label]
        argv = [value.replace("@EVIDENCE@", evidence) for value in planned["argv"]]
        need(call["argv"] == argv and call["cwd"] == cwd
             and call["timeout_seconds"] == planned["timeout_seconds"], "exact original command " + label)
        need(call["returncode"] == 0 and call["failure"] is None and call["cleanup"] is None
             and call["automatic_retries"] == 0 and call["reaped"] and call["held_original_leader"]
             and call["complete_original_group_closed"] and call["start_new_session"], "command terminal " + label)
        need(call["descendant_escape_isolation_qualified"] is False, "original group observation scope")
        need(type(call["elapsed_seconds"]) in (int, float) and math.isfinite(call["elapsed_seconds"])
             and call["elapsed_seconds"] >= 0, "finite original wall observation")
        need(j(archive, "gate/" + label + ".receipt.private.json") == call, "complete original command receipt")
        intent = j(archive, "gate/" + label + ".intent.private.json")
        need(all(call[key] == value for key, value in intent.items()), "original intent/receipt equality")
        leader = call["child"]
        need(j(archive, "gate/" + label + ".child.private.json") == leader
             and leader["pid"] == leader["pgid"] == leader["sid"], "original held child identity")
        observations = call["group_observations"]
        need(len(observations) >= 2, "two terminal observations before reap")
        for observation in observations[-2:]:
            members = observation["members"]
            need(len(members) == 1 and members[0]["state"] == "Z"
                 and all(members[0][key] == leader[key] for key in ("pid", "pgid", "sid", "start_ticks")),
                 "same held zombie and no other observed group member")
        logs = {}
        for kind in ("stdout", "stderr"):
            raw = read_member(archive, P + "gate/" + label + "." + kind, 32 * MIB)
            logs[kind] = dict(bytes=len(raw), sha256=sha(raw))
            need(logs[kind] == call[kind], "complete original stream")
        records.append(dict(label=label, returncode=0, elapsed_seconds=call["elapsed_seconds"],
                            held_original_leader=True, original_group_closed=True, reaped=True, logs=logs))
    for label, version in (("rustc_version", "rustc 1.96.0"), ("cargo_version", "cargo 1.96.0"),
                           ("just_version", "just 1.58.0"), ("nextest_version", "cargo-nextest 0.9.143")):
        need(version in read_member(archive, P + "gate/" + label + ".stdout", MIB).decode(),
             "original command tool version " + label)
    return records


def audit_tests(archive, result, plan):
    raw = read_member(archive, P + "gate/list_selected.stdout", 32 * MIB)
    listing = strict(raw)
    required = sorted((row["binary_id"], row["name"]) for row in plan["required_tests"])
    need(len(required) == len(set(required)) == 4
         and {binary for binary, _ in required} == {"codex-hepta-neuron"}, "four exact Neuron cases")
    need(set(listing["rust-suites"]) == {"codex-hepta-neuron"}, "one complete library listing")
    suite = listing["rust-suites"]["codex-hepta-neuron"]
    need(suite["binary-id"] == "codex-hepta-neuron" and suite["kind"] == "lib"
         and suite["status"] == "listed", "original actual library target")
    selected, ignored, excluded = [], [], []
    for name, test in suite["testcases"].items():
        row = dict(binary_id="codex-hepta-neuron", name=name)
        need(type(test["ignored"]) is bool and test["filter-match"]["status"] in ("matches", "mismatch"),
             "original explicit filter flags")
        if test["ignored"]:
            ignored.append(row)
        elif test["filter-match"]["status"] == "matches":
            selected.append(row)
        else:
            excluded.append(row)
    key = lambda row: (row["binary_id"], row["name"])
    need(sorted(map(key, selected)) == required, "four actual discovered selected names")
    inventory = j(archive, "gate/list_selected.inventory.private.json")
    total = len(selected) + len(ignored) + len(excluded)
    need(total == listing["test-count"] == inventory["complete_inventory_count"]
         == result["actual_complete_library_inventory"], "complete inventory separate from selected count")
    need(inventory["selected_count"] == 4 and inventory["summary_skipped_count"] == len(ignored) + len(excluded)
         and inventory["listing_bytes"] == len(raw) and inventory["listing_sha256"] == sha(raw)
         and inventory["not_test_execution"] is True, "complete original listing receipt")
    for field, rows in (("cases", selected), ("ignored_by_nextest", ignored), ("excluded_by_expression", excluded)):
        need(sorted(inventory[field], key=key) == sorted(rows, key=key), "complete original inventory partition")
    need(len(inventory["products"]) == 1 and inventory["products"][0]["path"] == suite["binary-path"],
         "one consumed original test executable")
    xml_raw = read_member(archive, P + "gate/selected_tests.junit.xml", 16 * MIB)
    tree = ET.fromstring(xml_raw)
    cases = list(tree.iter("testcase"))
    need(len(cases) == 4 and sorted((c.attrib["classname"], c.attrib["name"]) for c in cases) == required,
         "four exact JUnit results")
    forbidden = {"failure", "error", "skipped", "rerunFailure", "rerunError", "flakyFailure", "flakyError"}
    need(all(not any(node.tag in forbidden for node in case.iter()) for case in cases), "four single passes")
    need(tree.attrib.get("tests") == "4" and all(tree.attrib.get(k) == "0" for k in ("errors", "failures", "skipped")),
         "original complete JUnit counts")
    verification = j(archive, "gate/selected_tests.verification.private.json")
    need(verification["accepted"] and verification["command_exit"] == 0 and verification["retry_option"] == 0
         and verification["junit_case_count"] == verification["passed_case_count"] == 4
         and verification["failures"] == [] and verification["complete_listing_accounted"], "original verifier result")
    need(verification["junit"]["bytes"] == len(xml_raw) and verification["junit"]["sha256"] == sha(xml_raw),
         "complete JUnit identity")
    need(sorted(tuple(row) for row in verification["actual_case_identities"]) == required
         and result["tests"] == [verification]
         and j(archive, "gate/ACTUAL_TEST_RESULTS_selected_tests.private.json") == [verification],
         "all result representations agree")
    need(verification["ignored_by_nextest"] == inventory["ignored_by_nextest"]
         and verification["explicit_filtered_cases"] == inventory["excluded_by_expression"],
         "unexecuted inventory remains explicit")
    logs = b"\n".join(read_member(archive, P + "gate/selected_tests." + kind, 32 * MIB)
                      for kind in ("stdout", "stderr"))
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", logs.decode(errors="replace"))
    passes = [line for line in text.splitlines() if re.search(r"^\s*PASS\s+\[", line)]
    skipped = len(ignored) + len(excluded)
    pattern = (r"^\s*Summary\s+\[[^\]\r\n]+\]\s+4 tests? run:\s*4 passed"
               r"(?: \((?P<slow>[0-9]+) slow\))?" + (rf", {skipped} skipped" if skipped else r"(?:, 0 skipped)?") + r"\s*$")
    matched = [m for line in text.splitlines() if (m := re.search(pattern, line)) is not None]
    need(len(passes) == verification["log_PASS_lines"] == 4
         and any(m.group("slow") is None or int(m.group("slow")) <= 4 for m in matched),
         "independent original PASS and complete summary")
    need(result["actual_selected_passes"] == result["required_selected_tests"] == 4, "actual result selected count")
    return dict(required=[dict(binary_id=binary, name=name) for binary, name in required], selected_pass=4,
                complete_inventory=total, ignored=ignored, filtered=excluded,
                new_native_calls=0, four_structural_tests_not_migration_install=True), inventory


def audit_library(archive, result, environment):
    raw = read_member(archive, P + "gate/build_library.stdout", 32 * MIB)
    records = [strict(line) for line in raw.splitlines() if line]
    need(records and records[-1].get("reason") == "build-finished"
         and records[-1].get("success") is True, "original ordinary Cargo build completion")
    source = environment["GAUSSIAN_OWNER_BASE"] + "/codex-rs/hepta-neuron/src/lib.rs"
    selected = [r for r in records if r.get("reason") == "compiler-artifact"
                and r["target"]["name"] == "codex_hepta_neuron" and "lib" in r["target"]["kind"]
                and r["target"]["src_path"] == source]
    need(len(selected) == 1 and selected[0]["features"] == [] and selected[0]["profile"]["test"] is False,
         "same-source feature-free ordinary library")
    need(not any(r.get("reason") == "compiler-artifact" and r["target"]["name"] == "codex_utils_hia_native"
                 for r in records), "no HIA native library artifact in this build")
    binding = j(archive, "gate/LIBRARY_ARTIFACT_BINDING.json")
    need(binding["record"] == selected[0] and binding["products"] == result["ordinary_library_build_stage_products"],
         "original library-stage binding")
    products = binding["products"]
    need(products and [p["path"] for p in products] == selected[0]["filenames"], "all library-stage products")
    for row in products:
        pin_shape(row, 2 * GIB, environment["CARGO_TARGET_DIR"])
    return dict(features=[], ordinary_build_succeeded=True,
                products=[{k: p[k] for k in ("bytes", "sha256")} for p in products],
                full_library_product_bytes_retained=False,
                stage_identity_not_claimed_unchanged_after_later_test_compilation=True)


def audit_products(archive, products_path, result, inventory, environment):
    closed = j(archive, "gate/CLOSED_TEST_PRODUCT.json")
    observed = identity(products_path)
    pin = closed["archive"]
    pin_shape(pin, 256 * MIB)
    need(observed == {k: pin[k] for k in ("bytes", "sha256")}
         and result["test_product_archive"] == pin and closed["payload_members"] == 1
         and closed["member_count"] == 2 and closed["all_members_readback_and_crc"] is True,
         "complete original test-product archive binding")
    with archive.open(P + "gate/CLOSED_TEST_PRODUCT.zip") as stream:
        need(stream_identity(stream) == observed, "separate product archive equals original nested bytes")
    before = j(archive, "gate/PRODUCTS_BEFORE_TESTS.json")
    need(before == inventory["products"] and len(before) == 1, "same original pre-test executable pin")
    executable = before[0]
    pin_shape(executable, 2 * GIB, environment["CARGO_TARGET_DIR"])
    with zipfile.ZipFile(products_path) as products:
        names = safe_names(products)
        need(set(names) == {"test/neuron-lib", "MANIFEST.json"} and len(names) == 2,
             "exact complete test-product namespace")
        manifest = strict(read_member(products, "MANIFEST.json", MIB))
        need(manifest == dict(members={"test/neuron-lib": executable}, new_HIA_native_calls=0),
             "complete original test-product manifest")
        with products.open("test/neuron-lib") as stream:
            need(stream_identity(stream) == {k: executable[k] for k in ("bytes", "sha256")},
                 "full exact consumed test executable bytes and CRC")
    return dict(archive=observed, members=2, complete_payloads_hashed=1, crc_complete=True,
                executable={k: executable[k] for k in ("bytes", "sha256")},
                full_test_executable_bytes_retained=True,
                original_runner_full_pin_checks_before_custody_after_custody_and_after_tests=True)


def audit_outer_and_environment(archive, outer, plan, source):
    need(outer["accepted"] and outer["returncode"] == 0 and outer["failure"] is None
         and outer["unit_query_returncode"] == 0 and outer["cgroup_closed"]
         and outer["cgroup_observed_empty"], "original complete outer terminal")
    properties = dict(line.split("=", 1) for line in read_member(archive, P + "UNIT.stdout", MIB).decode().splitlines()
                      if "=" in line)
    need(properties == outer["unit_properties"] and properties["Result"] == "success"
         and properties["ExecMainStatus"] == "0" and properties["ActiveState"] in ("inactive", "failed")
         and properties["SubState"] in ("dead", "failed"), "original unit closure")
    env = j(archive, "QUALIFICATION_ENVIRONMENT.json")
    need(env["GITHUB_SHA"] == env["EXPECTED_CONTROL_SHA"] == CONTROL
         and env["GITHUB_RUN_ID"] == str(RUN) and env["GITHUB_RUN_ATTEMPT"] == "1"
         and env["QUALIFICATION_KEY"] == KEY and env["CARGO_NET_OFFLINE"] == "true"
         and env["CARGO_NET_RETRY"] == "0" and env["CARGO_BUILD_JOBS"] == "2"
         and env["RUSTUP_TOOLCHAIN"] == "1.96.0" and env["LANG"] == env["LC_ALL"] == "C.UTF-8",
         "exact control and offline qualification environment")
    planned_environment = j(archive, "ENVIRONMENT_PLAN.json")
    need(all(env[key] == value for key, value in planned_environment.items()), "all planned environment values preserved")
    outer_intent = j(archive, "OUTER_INTENT.json")
    unit = f"hepta-gaussian-source-pair-{RUN}-1"
    argv = outer_intent["argv"]
    need(outer_intent["unit"] == unit and outer_intent["retry"] == 0
         and outer_intent["wall_trigger_seconds"] == 7200 and outer_intent["outer_wait_seconds"] == 7240,
         "original exact bounded systemd request")
    marker = argv.index("/usr/bin/env")
    prefix = argv[:marker]
    expected_prefix = ["sudo", "-n", "systemd-run", "--wait", "--pipe", "--unit=" + unit,
                       "--slice=system.slice"]
    need(prefix[:len(expected_prefix)] == expected_prefix
         and re.fullmatch(r"--uid=[0-9]+", prefix[7]) and re.fullmatch(r"--gid=[0-9]+", prefix[8])
         and prefix[9:] == ["--working-directory=" + env["GAUSSIAN_OWNER_BASE"] + "/codex-rs",
             "--property=MemoryMax=12884901888", "--property=MemorySwapMax=0", "--property=CPUQuota=200%",
             "--property=TasksMax=4096", "--property=RuntimeMaxSec=7200", "--property=TimeoutStopSec=15",
             "--property=KillMode=control-group", "--property=OOMPolicy=stop"], "exact original aggregate limits")
    assignments = [key + "=" + value for key, value in sorted(env.items())]
    need(argv[marker:marker + 2] == ["/usr/bin/env", "-i"]
         and argv[marker + 2:-2] == assignments and argv[-1].endswith("/qualify_ci.py"),
         "empty-environment exact original handoff")
    runner = j(archive, "RUNNER.json")
    need(argv[-2] == runner["python_executable"] and runner["source_revision"] == BASE
         and runner["workflow_commit"] == CONTROL and runner["run_id"] == str(RUN)
         and runner["run_attempt"] == "1" and runner["old_remote_task_reused"] is False
         and runner["memory_total_bytes"] >= 14 * GIB and len(runner["available_cpus"]) >= 2,
         "actual original runner observation")
    group = "/system.slice/" + unit + ".service"
    need(properties.get("ControlGroup", "") in ("", group), "original cgroup identity")
    if P + "CGROUP.events" in archive.namelist():
        need("populated 0" in read_member(archive, P + "CGROUP.events", MIB).decode().splitlines(),
             "saved original cgroup empty observation")
    initial_disk = j(archive, "INITIAL_DISK.json")
    need(set(initial_disk) == {"workspace", "resources"}
         and all(row["free"] >= plan["resources"]["initial_min_free_bytes"] for row in initial_disk.values()),
         "original cold free capacity")
    fetch = j(archive, "CARGO_FETCH_RESULT.json")
    need(fetch["status"] == "completed" and fetch["tests"] == 0
         and fetch["files"] <= 500000 and fetch["installed_bytes"] <= 6 * GIB
         and fetch["lock_sha256"] == source["codex-rs/Cargo.lock"]["sha256"], "original locked cold cache preparation")
    need(j(archive, "PREPARE_RESULT.json") == dict(status="prepared", Cargo=0, tests=0, HIA_compile_VM_native=0),
         "original preparation result")
    path_binding = j(archive, "TOOL_PATH_BINDINGS.json")
    tools = path_binding["tools"]
    additional = j(archive, "ADDITIONAL_TOOL_BINDINGS.json")
    need([r["name"] for r in tools] == ["just", "cargo-nextest", "cargo", "rustc"]
         and [r["name"] for r in additional] == ["python3", "ld", "ar", "cc", "dotslash"], "original exact tool identities")
    need(path_binding["qualified_path"] == env["PATH"]
         == env["CARGO_HOME"] + "/bin:" + path_binding["original_path"], "original isolated command path")
    for row in tools + additional:
        need(type(row["bytes"]) is int and row["bytes"] > 0
             and re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
             and PurePosixPath(row["selected_path"]).is_absolute()
             and PurePosixPath(row["resolved_path"]).is_absolute(), "complete recorded tool pin")
    return env, dict(outer_returncode=0, unit_query_returncode=0, cgroup_closed=True,
         cgroup_observed_empty=True, elapsed_seconds=outer["elapsed_before_publication_seconds"],
         aggregate_cpu_usage_nsec=cost_observation(properties, "CPUUsageNSec"),
         aggregate_peak_memory_bytes=cost_observation(properties, "MemoryPeak"),
         tool_count=len(tools) + len(additional), tool_bytes_not_reacquired=True,
         stat_bytes_and_log_bytes_are_not_rss=True)


def write_json(directory, name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    if len(raw) > 16 * MIB:
        raise ValueError("bounded reader sidecar")
    with (directory / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    global P
    parser = argparse.ArgumentParser()
    for name in ("archive", "products", "controls", "binding", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (90, 100))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("readonly wall 120 seconds")))
    signal.alarm(120)
    started = time.monotonic()
    paths = {name: Path(getattr(args, name)) for name in ("archive", "products", "controls", "binding")}
    paths["reader"] = Path(__file__)
    write_json(out, "INTENT.json", dict(schema="hepta.gaussian.source-pair.saved-review-intent.r0",
        run_id=RUN, job_id=JOB, head_sha=CONTROL, qualification_key=KEY,
        read_only=True, inputs={name: str(path) for name, path in paths.items()},
        new_build_test_native_calls=0, limits=dict(wall_seconds=120, cpu_soft=90, cpu_hard=100,
        address_bytes=512 * MIB, sidecar_each_max_bytes=16 * MIB)))
    try:
        need(paths["binding"].stat().st_size <= MIB and paths["controls"].stat().st_size <= 4 * MIB
             and paths["archive"].stat().st_size <= 512 * MIB and paths["products"].stat().st_size <= 256 * MIB,
             "bounded immutable input sizes")
        before = {name: identity(path) for name, path in paths.items()}
        write_json(out, "INPUT_IDENTITIES.json", before)
        binding = strict(paths["binding"].read_bytes())
        need(binding["status"] == "frozen_originals" and binding["run_id"] == RUN
             and binding["job_id"] == JOB and binding["head_sha"] == CONTROL
             and binding["automatic_retries"] == 0, "frozen original saved-review execution binding")
        for name in ("archive", "products", "controls", "reader"):
            need(before[name] == binding[name], "frozen exact original input " + name)
        controls = strict(paths["controls"].read_bytes())
        control_result = audit_controls(controls, binding, before["archive"])
        with zipfile.ZipFile(paths["archive"]) as archive:
            names = safe_names(archive)
            prefixes = [name[:-len("gate/RESULT.json")] for name in names if name.endswith("/evidence/gate/RESULT.json")]
            need(len(prefixes) == 1, "one original accepted evidence namespace")
            P = prefixes[0]
            need(not any(PurePosixPath(name).name in {"FAILURE.json", "CUSTODY_FAILURE.json", "PREPARE_FAILURE.json"}
                         for name in names), "no original failure sidecar")
            for name in names:
                with archive.open(name) as stream:
                    while stream.read(MIB):
                        pass
            protocol_raw = read_member(archive, P + "PROTOCOL.json", MIB)
            need(sha(protocol_raw) == PROTOCOL_SHA, "exact executed protocol bytes")
            plan = strict(protocol_raw)
            need(plan["fixed_source_commit"] == BASE and plan["fixed_codex_tree"] == CODEX_TREE
                 and plan["qualification_key"] == KEY and plan["initial_overlay_count"] == 6
                 and plan["required_selected_count"] == 4, "fixed actual source and qualification scope")
            need(sha(read_member(archive, P + "DELIVERY_MANIFEST.json", MIB)) == MANIFEST_SHA
                 and sha(read_member(archive, P + "EXECUTED_WORKFLOW.yml", MIB)) == WORKFLOW_SHA,
                 "original exact published control manifest and workflow")
            result, outer = j(archive, "gate/RESULT.json"), j(archive, "OUTER_RESULT.json")
            intent = j(archive, "gate/INTENT.json")
            need(intent["commit"] == CONTROL and intent["run_id"] == str(RUN) and intent["attempt"] == "1"
                 and intent["qualification_key"] == KEY and intent["source"] == BASE
                 and intent["protocol_sha256"] == PROTOCOL_SHA and intent["runner_sha256"] == QUALIFIER_SHA,
                 "original causal gate identity")
            need(result["schema"] == "hepta.gaussian.source-pair.github-result.r0"
                 and result["status"] == "passed" and result["main_modified"] is False
                 and result["old_result_reused"] is False and result["final_source_and_products_unchanged"]
                 and result["initial_overlay_count"] == 6 and result["fixed_source_commit"] == BASE
                 and result["semantic_fmt_fix_review_still_required_before_promotion"] is True,
                 "original limited structural gate result")
            need(all(result[key] == 0 for key in ("new_HIA_compile_calls", "new_HIA_VM_calls", "new_HIA_native_calls",
                                                 "worker_dispatches", "migration_installs")), "no new numerical or owner-install execution")
            source_result, source, final_capsule = audit_sources(archive, result, plan)
            environment, outer_result = audit_outer_and_environment(archive, outer, plan, source)
            command_result = audit_commands(archive, plan, environment)
            test_result, inventory = audit_tests(archive, result, plan)
            library_result = audit_library(archive, result, environment)
            product_result = audit_products(archive, paths["products"], result, inventory, environment)
            answer = dict(schema="hepta.gaussian.source-pair.independent-saved-review.r0", status="passed",
                original_control=control_result, source=source_result, commands=command_result,
                tests=test_result, ordinary_library=library_result, products=product_result, outer=outer_result,
                original_archive=before["archive"], original_archive_members=len(names), crc_all_members=True,
                new_build_test_native_calls=0, semantic_mutation_review_required_before_promotion=True,
                no_live_Gaussian_migration_install_qualification=True, reader_source=before["reader"])
        for name, path in paths.items():
            need(identity(path) == before[name], "read-only original unchanged after " + name)
        need(time.monotonic() - started < 120, "bounded complete read-only audit")
        count = CHECKS
        answer.update(checks=count, elapsed_seconds=time.monotonic() - started)
        write_json(out, "FINAL_SOURCE_CAPSULE.json", final_capsule)
        write_json(out, "RESULT.json", answer)
        write_json(out, "OUTER.json", dict(returncode=0, checks=count, elapsed_seconds=time.monotonic() - started,
            source_unchanged=True, originals_unchanged=True, new_build_test_native_calls=0))
        if time.monotonic() - started >= 120:
            raise TimeoutError("final read-only custody deadline")
        print(json.dumps(dict(status="passed", checks=count, elapsed_seconds=time.monotonic() - started), sort_keys=True), flush=True)
        signal.alarm(0)
        return 0
    except BaseException as error:
        write_json(out, "FAILURE.json", dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc(),
            checks=CHECKS, elapsed_seconds=time.monotonic() - started, new_build_test_native_calls=0))
        if not (out / "OUTER.json").exists():
            write_json(out, "OUTER.json", dict(returncode=1, checks=CHECKS,
                elapsed_seconds=time.monotonic() - started, new_build_test_native_calls=0))
        signal.alarm(0)
        raise


if __name__ == "__main__":
    sys.exit(main())



