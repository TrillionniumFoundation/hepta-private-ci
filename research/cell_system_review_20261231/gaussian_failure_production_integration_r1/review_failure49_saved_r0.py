#!/usr/bin/env python3
"""Read frozen original failure49 evidence. No candidate imports or subprocesses."""
import argparse
import collections
import difflib
import hashlib
import json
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
P = ""
CHECKS = 0
CONTROL = "09c20fd3eb39a3ad547df581594abcb3d72dcfc2"
BASE = "256a033050fbd04d9d1f5143819140c8757b4ec8"
RUN = 53272484401
JOB = 164976212182
KEY = "a77714-gaussian-owner-failure49-main-r1"
PROTOCOL_SHA = "1629475102b3ba95e494026335eafc4a58a5ccb4c83006305cdceaaa3004832c"
CAPSULE_SHA = "f520f2c559bf9a0353d0b3d7e2f202d98a24ad35f22e888afa815619124883d1"
BOOTSTRAP_SHA = "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a"
FIELDS = ("path", "mode", "bytes", "sha256", "git_blob")
PHASES = ("fmt_initial", "bazel_lock_update", "scoped_fix", "fmt_final")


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


def audit_controls(controls, binding, original):
    run, jobs, artifacts = controls["run"], controls["jobs"], controls["artifacts"]
    need(run["id"] == RUN and run["head_sha"] == CONTROL and run["run_attempt"] == 1
         and run["event"] == "push" and run["status"] == "completed"
         and run["conclusion"] == "success", "unique original successful control")
    need(len(jobs) == 1 and jobs[0]["id"] == JOB and jobs[0]["run_id"] == RUN
         and jobs[0]["status"] == "completed" and jobs[0]["conclusion"] == "success",
         "original complete job")
    steps = jobs[0]["steps"]
    need(all(s["status"] == "completed" and s["conclusion"] == "success" for s in steps),
         "all original job steps successful")
    uploads = [s for s in steps if s["name"] == "Upload all original successful and failed gate evidence"]
    need(len(uploads) == 1, "original artifact upload step")
    matches = [a for a in artifacts if a["id"] == binding["artifact_id"]]
    need(len(matches) == 1, "original artifact identity")
    artifact = matches[0]
    need(not artifact["expired"] and artifact["workflow_run"]["id"] == RUN
         and artifact["workflow_run"]["head_sha"] == CONTROL
         and artifact["size_in_bytes"] == original["bytes"], "original artifact metadata")
    if artifact.get("digest") is not None:
        need(artifact["digest"] == "sha256:" + original["sha256"], "GitHub original archive digest")
    return dict(run_id=RUN, job_id=JOB, head_sha=CONTROL, attempt=1,
                original_artifact_id=artifact["id"], conclusion="success")


def audit_sources(archive, result, plan, formal_labels):
    raw = read_member(archive, P + "INPUT_SOURCE_CAPSULE.json")
    need(sha(raw) == CAPSULE_SHA == plan["source_capsule_sha256"], "frozen 49 source capsule")
    cap = strict(raw)
    need(cap["base_revision"] == BASE and len(cap["files"]) == 49
         and len(cap["before_files"]) == 43, "49 complete candidate /43 original parent")
    base = rows_map(j(archive, "SOURCE_BASELINE.json"))
    current = {path: dict(row) for path, row in base.items()}
    parents = rows_map(cap["before_files"])
    text, paths, added = {}, set(), []
    for row in cap["files"]:
        path = row["path"]
        need(path not in paths, "unique overlay path")
        paths.add(path)
        value = source_identity(path, row["content"])
        need(all(value[k] == v for k, v in row["candidate"].items()), "candidate complete bytes " + path)
        if row["before"] is None:
            need(path not in base and path not in parents, "new path absent in original source")
            added.append(path)
        else:
            need(path in base and path in parents, "original parent present")
            need(all(base[path][k] == v for k, v in row["before"].items()), "original baseline row")
            old = parents[path]
            old_id = source_identity(path, old["content"], base[path]["mode"])
            need(all(old_id[k] == old[k] for k in ("bytes", "sha256", "git_blob")), "full parent text")
            need(all(old_id[k] == base[path][k] for k in FIELDS), "parent text/baseline identity")
        current[path], text[path] = value, row["content"]
    need(len(added) == 6 and set(parents) == paths - set(added), "six additions and full parent closure")
    need(len(current) == len(base) + 6, "derived complete source inventory count")
    initial = [current[p] for p in sorted(current)]
    need(initial == j(archive, "SOURCE_EXPECTED.json"), "complete initial expected source")
    states = {"PRE": initial}
    reports = []
    original_lock = None
    declared_phases = {row["label"]: row for row in result["formatted_states"]}
    need(len(declared_phases) == len(PHASES) and set(declared_phases) == set(PHASES), "four source phases")
    for phase in PHASES:
        raw = read_member(archive, P + "gate/" + phase + ".source-capsule.json", 8 * MIB)
        state = strict(raw)
        need(state["original_43_before_files"] == cap["before_files"], "unchanged full parents")
        if original_lock is None:
            original_lock = state["module_lock_original"]
            text["MODULE.bazel.lock"] = original_lock
        need(state["module_lock_original"] == original_lock, "original module lock preimage")
        lock = source_identity("MODULE.bazel.lock", original_lock, base["MODULE.bazel.lock"]["mode"])
        need(lock == base["MODULE.bazel.lock"], "complete original lock text")
        need(state["fixed_source_commit"] == BASE and state["input_capsule_sha256"] == CAPSULE_SHA,
             "phase source identity")
        filemap = rows_map(state["files"])
        need(set(filemap) in (paths, paths | {"MODULE.bazel.lock"}), "exact permitted source closure")
        next_text = {p: filemap[p]["content"] for p in paths}
        next_text["MODULE.bazel.lock"] = filemap.get("MODULE.bazel.lock", {}).get("content", original_lock)
        need(("MODULE.bazel.lock" in filemap) == (next_text["MODULE.bazel.lock"] != original_lock),
             "lock included exactly when different from original")
        changes, patch = [], []
        for path in sorted(paths | {"MODULE.bazel.lock"}):
            mode = current[path]["mode"]
            value = source_identity(path, next_text[path], mode)
            if path in filemap:
                need(all(value[k] == filemap[path][k] for k in FIELDS), "phase complete source " + path)
            if current[path] != value:
                changes.append(dict(path=path, before=current[path], after=value))
                patch.extend(difflib.unified_diff(text[path].splitlines(True), next_text[path].splitlines(True),
                                                fromfile="a/" + path, tofile="b/" + path))
            current[path] = value
        text = next_text
        encoded_patch = "".join(patch).encode()
        need(encoded_patch == read_member(archive, P + "gate/" + phase + ".source.patch", 8 * MIB),
             "complete exact source diff " + phase)
        need(changes == state["changed_paths_this_phase"], "exact old/new identities " + phase)
        rows = [current[p] for p in sorted(current)]
        need(rows == j(archive, "gate/" + phase + ".complete-source.json"), "complete phase rows")
        report = dict(label=phase, changed_paths=changes, final_overlay_paths=sorted(filemap),
                      source_file_count=len(rows), capsule_sha256=sha(raw), capsule_bytes=len(raw),
                      patch_sha256=sha(encoded_patch), patch_bytes=len(encoded_patch))
        need(report == declared_phases[phase] == j(archive, "gate/" + phase + ".mutation.json"),
             "original source mutation receipts")
        states[phase] = rows
        reports.append(report)
    source_labels = {"PRE", "LOCK_CHECKED", "build_hia_initial", "METADATA", "FORMATTED", "CLIPPY",
                     "REGISTRATION", "WORKER_BUILD", "LISTING", "BEFORE_TEST_CUSTODY", "FINAL", "CUSTODY"}
    source_labels.update(set(formal_labels) - {"build_hia_initial"})
    actual_source = {PurePosixPath(n).name[:-12] for n in archive.namelist()
                     if n.startswith(P + "gate/") and n.endswith(".source.json")}
    need(actual_source == source_labels, "complete actual source guard namespace")
    guards = []
    for label in sorted(source_labels):
        phase = "PRE" if label == "PRE" else "bazel_lock_update" if label in {
            "LOCK_CHECKED", "build_hia_initial", "METADATA"} else "fmt_final"
        expected = states[phase]
        record = j(archive, "gate/" + label + ".source.json")
        need(record == dict(all_source_bytes_checked=True, files=len(expected), sha256=digest(expected)),
             "full source guard " + label)
        guards.append(dict(label=label, phase=phase, **record))
    compiler = j(archive, "COMPILER_SOURCE_BASELINE.json")
    rows_map(compiler)
    need(len(compiler) == 3546, "fixed official compiler source count")
    compiler_labels = {"PRE", "build_hia_initial", "BEFORE_TEST_CUSTODY", "FINAL", "CUSTODY"}
    compiler_labels.update(set(formal_labels) - {"build_hia_initial"})
    actual_compiler = {PurePosixPath(n).name[:-14] for n in archive.namelist()
                       if n.startswith(P + "gate/") and n.endswith(".compiler.json")}
    need(actual_compiler == compiler_labels, "complete actual compiler guards")
    for label in sorted(compiler_labels):
        need(j(archive, "gate/" + label + ".compiler.json") == dict(
            complete_bytes_checked=True, files=len(compiler), sha256=digest(compiler)), "compiler source guard")
    return dict(baseline_files=len(base), final_files=len(current), overlay=49, parents=43,
                added=added, phases=reports, source_records=guards, compiler_records=sorted(compiler_labels),
                compiler_files=len(compiler), compiler_digest=digest(compiler),
                final_capsule_sha256=reports[-1]["capsule_sha256"],
                semantic_review_of_actual_mutations_not_substituted_by_hash_checks=True), states, current


def audit_commands(archive, plan, formal_labels):
    calls = j(archive, "gate/CALLS.json")
    by_label = {row["label"]: row for row in calls}
    expected_order = ["rustc_version", "cargo_version", "just_version", "nextest_version", "bazel_version",
                      "fmt_initial", "bazel_lock_update", "bazel_lock_check", "build_hia_initial", "metadata",
                      "scoped_fix", "fmt_final", "fmt_check"]
    if "build_hia_final" in formal_labels:
        expected_order.append("build_hia_final")
    expected_order += ["scoped_clippy", "registration_tests", "build_worker", "build_fault_fixture",
                       "list_selected", "selected_tests"]
    need([row["label"] for row in calls] == expected_order and len(by_label) == len(calls),
         "one original ordered command sequence")
    need(set(by_label) == set(plan["commands"]) - ({"build_hia_final"} - set(formal_labels)),
         "complete frozen command set")
    build = by_label["build_hia_initial"]["argv"]
    source = str(PurePosixPath(by_label["fmt_initial"]["cwd"]).parent)
    evidence = str(PurePosixPath(j(archive, "gate/CLOSED_PRODUCTS.json")["archive"]["path"]).parent)
    summary = []
    for call in calls:
        label = call["label"]
        planned = plan["commands"][label]
        native_label = label if label in formal_labels else formal_labels[-1]
        native = j(archive, "gate/" + native_label + ".formal-binding.json")["native_directory"]
        replacements = {"@SOURCE@": source, "@COMPILER@": build[build.index("--hepta-root") + 1],
                        "@EVIDENCE@": evidence, "@NATIVE@": native}
        argv = list(planned["argv"])
        for old, new in replacements.items():
            argv = [value.replace(old, new) for value in argv]
        expected_cwd = source if label in {"bazel_lock_update", "bazel_lock_check", "registration_tests"} else source + "/codex-rs"
        need(call["argv"] == argv and call["cwd"] == expected_cwd
             and call["timeout_seconds"] == planned["timeout_seconds"], "frozen exact command " + label)
        need(call["returncode"] == 0 and call["failure"] is None and call["automatic_retries"] == 0
             and call["reaped"] and call["held_original_leader"] and call["complete_original_group_closed"],
             "original command terminal " + label)
        need(call["descendant_escape_isolation_qualified"] is False, "bounded original group scope")
        need(j(archive, "gate/" + label + ".receipt.private.json") == call, "complete original receipt")
        intent = j(archive, "gate/" + label + ".intent.private.json")
        need(all(call[k] == value for k, value in intent.items()), "original intent/receipt identity")
        leader = call["child"]
        need(j(archive, "gate/" + label + ".child.private.json") == leader, "original held child")
        need(leader["pid"] == leader["pgid"] == leader["sid"], "original leader session")
        observations = call["group_observations"]
        need(len(observations) >= 2, "terminal observed twice before reap")
        for observation in observations[-2:]:
            members = observation["members"]
            need(len(members) == 1 and members[0]["state"] == "Z"
                 and all(members[0][k] == leader[k] for k in ("pid", "pgid", "sid", "start_ticks")),
                 "held same original zombie, no other observed member")
        logs = {}
        for suffix in ("stdout", "stderr"):
            raw = read_member(archive, P + "gate/" + label + "." + suffix, 32 * MIB)
            logs[suffix] = dict(bytes=len(raw), sha256=sha(raw))
            need(logs[suffix] == call[suffix], "complete original command log")
        summary.append(dict(label=label, returncode=0, elapsed_seconds=call["elapsed_seconds"],
                            held_original_leader=True, original_group_closed=True, reaped=True, logs=logs))
    return summary


def audit_tests(archive, result, plan):
    raw = read_member(archive, P + "gate/list_selected.stdout", 32 * MIB)
    listing = strict(raw)
    required = sorted((row["binary_id"], row["name"]) for row in plan["required_tests"])
    need(len(required) == len(set(required)) == 34, "34 frozen distinct required tests")
    need(collections.Counter(binary for binary, _ in required) == {
        "codex-hepta-neuron": 23, "codex-hepta-infer-worker-host": 11}, "exact 23/11 test split")
    need(set(listing["rust-suites"]) == {binary for binary, _ in required}, "exact selected library packages")
    selected, ignored, excluded = [], [], []
    total = 0
    for binary_id, suite in listing["rust-suites"].items():
        need(suite["binary-id"] == binary_id and suite["kind"] == "lib" and suite["status"] == "listed",
             "actual complete library target")
        for name, test in suite["testcases"].items():
            total += 1
            row = dict(binary_id=binary_id, name=name)
            need(type(test["ignored"]) is bool and test["filter-match"]["status"] in ("matches", "mismatch"),
                 "actual original test/filter flags")
            if test["ignored"]:
                ignored.append(row)
            elif test["filter-match"]["status"] == "matches":
                selected.append(row)
            else:
                excluded.append(row)
    key = lambda row: (row["binary_id"], row["name"])
    need(sorted(map(key, selected)) == required, "every required test discovered exactly")
    inventory = j(archive, "gate/list_selected.inventory.private.json")
    need(total == listing["test-count"] == inventory["complete_inventory_count"]
         == result["actual_complete_library_inventory"], "complete actual inventory, not a target count")
    need(total == len(selected) + len(ignored) + len(excluded), "complete inventory partition")
    need(inventory["selected_count"] == 34 and inventory["summary_skipped_count"] == len(ignored) + len(excluded)
         and inventory["listing_bytes"] == len(raw) and inventory["listing_sha256"] == sha(raw),
         "original complete listing receipt")
    need(sorted(inventory["cases"], key=key) == sorted(selected, key=key)
         and sorted(inventory["ignored_by_nextest"], key=key) == sorted(ignored, key=key)
         and sorted(inventory["excluded_by_expression"], key=key) == sorted(excluded, key=key),
         "all actual selected/ignored/filtered identities")
    xml_raw = read_member(archive, P + "gate/selected_tests.junit.xml", 16 * MIB)
    xml = ET.fromstring(xml_raw)
    cases = list(xml.iter("testcase"))
    need(len(cases) == 34 and sorted((case.attrib["classname"], case.attrib["name"]) for case in cases) == required,
         "34 exact actual JUnit identities")
    forbidden = {"failure", "error", "skipped", "rerunFailure", "rerunError", "flakyFailure", "flakyError"}
    need(all(not any(node.tag in forbidden for node in case.iter()) for case in cases), "all selected cases passed once")
    need(xml.attrib.get("tests") == "34" and all(xml.attrib.get(k) == "0" for k in ("errors", "failures", "skipped")),
         "complete original JUnit totals")
    verification = j(archive, "gate/selected_tests.verification.private.json")
    need(verification["accepted"] and verification["command_exit"] == 0 and verification["retry_option"] == 0
         and verification["junit_case_count"] == verification["passed_case_count"] == 34
         and verification["failures"] == [] and verification["complete_listing_accounted"], "original selected verifier")
    need(verification["junit"]["bytes"] == len(xml_raw) and verification["junit"]["sha256"] == sha(xml_raw),
         "original complete JUnit bytes")
    need(sorted(tuple(row) for row in verification["actual_case_identities"]) == required
         and result["tests"] == [verification]
         and j(archive, "gate/ACTUAL_TEST_RESULTS_selected_tests.private.json") == [verification], "result/verification identities")
    logs = b"\n".join(read_member(archive, P + "gate/selected_tests." + kind, 32 * MIB) for kind in ("stdout", "stderr"))
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", logs.decode(errors="replace"))
    pass_lines = [line for line in text.splitlines() if re.search(r"^\s*PASS\s+\[", line)]
    skipped = len(ignored) + len(excluded)
    pattern = (r"^\s*Summary\s+\[[^\]\r\n]+\]\s+34 tests? run:\s*34 passed"
               r"(?: \((?P<slow>[0-9]+) slow\))?" + (rf", {skipped} skipped" if skipped else r"(?:, 0 skipped)?") + r"\s*$")
    summaries = [line for line in text.splitlines() if re.search(pattern, line)]
    need(len(pass_lines) == verification["log_PASS_lines"] == 34 and summaries,
         "complete independent PASS/summary comparison")
    need(result["actual_selected_passes"] == result["required_selected_tests"] == 34,
         "actual result selected count")
    registration = b"\n".join(read_member(archive, P + "gate/registration_tests." + kind, 32 * MIB)
                                for kind in ("stdout", "stderr")).decode(errors="replace")
    need(re.search(r"Ran 4 tests in", registration) is not None and "OK" in registration.splitlines()
         and result["registration_tests"] == 4, "four actual registration cases")
    return dict(required=[dict(binary_id=binary, name=name) for binary, name in required],
                selected_pass=34, library_split=dict(collections.Counter(binary for binary, _ in required)),
                complete_inventory=total, ignored=ignored, filtered=excluded, registration_tests=4,
                native_call_counts_not_inferred_from_Rust_cases=True)


def audit_formal(archive, result, states, formal_labels):
    records = []
    for label in formal_labels:
        raw = read_member(archive, P + "gate/" + label + ".produced-build-report.original.json", 32 * MIB)
        need(raw == read_member(archive, P + "gate/" + label + ".build.json", 32 * MIB), "complete original formal report")
        report = strict(raw)
        binding = j(archive, "gate/" + label + ".formal-binding.json")
        need(binding == next(row for row in result["formal_builds"] if row["label"] == label), "result formal identity")
        need(sha(raw) == binding["report_sha256"] and binding["module_count"] == 193
             and binding["platform_count"] == 2 and len(report["modules"]) == 193
             and set(report["platform_components"]) == {"fd_transfer", "fd_sync"}, "193 modules +2 platforms")
        need(report["status"] == "built" and report["build_mode"] == "native-selfhost"
             and report["compiler_fixed_point"] is True and report["compiler_sha256"] == BOOTSTRAP_SHA,
             "actual same-run native B3 fixed point")
        need(report["whole_codex_rewritten"] is False and report["production_dispatch_migrated"] is False,
             "original limited compiler claim")
        generations = report["bootstrap_generations"]
        need([row["case"] for row in generations] == ["B1", "B2", "B3"], "three original compiler generations")
        for row in generations:
            need(row["status"] == "returned" and row["abi_status"] == 0
                 and row["result_u64"] == row["produced_bytes"] == 627843
                 and row["produced_sha256"] == BOOTSTRAP_SHA and row["source_unchanged"]
                 and not row["forbidden_compiler_modules_loaded"], "original compiler generation " + row["case"])
        rows = states["bazel_lock_update" if label == "build_hia_initial" else "fmt_final"]
        source = {row["path"]: row for row in rows}
        for field, path in {
            "toolchain_lock_sha256": "hia/toolchain.json", "build_driver_sha256": "hia/build.py",
            "owned_build_helper_sha256": "hia/owned_allocator_backend.py",
            "owned_cargo_helper_sha256": "hia/cargo_owned_build.rs", "owned_object_helper_sha256": "hia/cargo_owned_object.rs"
        }.items():
            need(report[field] == source[path]["sha256"], "formal source binding " + path)
        hia_rows = [row for row in rows if row["path"].startswith("hia/")]
        need(binding["source_binding"] == dict(files=len(hia_rows), sha256=digest(hia_rows)), "complete HIA source binding")
        need(report["gaussian_pairwise_allocator_profile"] == "libc-calloc-free-v1", "explicit original allocator profile")
        need(set(binding["archives"]) == {"gaussian_pairwise_frame", "gaussian_pairwise_forecast"}, "two exact linked Gaussian modules")
        archives = {}
        for name in sorted(binding["archives"]):
            module = report["modules"][name]
            abi = module["codex_link_abi"]
            need(module["allocator_profile"] == "libc-calloc-free-v1"
                 and module["source_sha256"] == source["hia/" + name + ".hepta"]["sha256"]
                 and abi["symbol"] == "codex_hia_" + name and abi["archive"] == "libcodex_hia_" + name + ".a"
                 and abi["archive_member"] == "hia.o" and abi["defined_symbols"] == ["codex_hia_" + name]
                 and sorted(abi["undefined_symbols"]) == ["calloc", "free"], "exact formal ABI and import set")
            pin = binding["archives"][name]
            need(pin["bytes"] == abi["archive_bytes"] and pin["sha256"] == abi["archive_sha256"], "formal archive identity")
            archives[name] = {key: pin[key] for key in ("bytes", "sha256")}
        records.append(dict(label=label, report_sha256=sha(raw), module_count=193, platform_count=2,
                            bootstrap_sha256=BOOTSTRAP_SHA, bootstrap_bytes=627843,
                            source_binding=binding["source_binding"], archives=archives))
    old_hia = [row for row in states["bazel_lock_update"] if row["path"].startswith("hia/")]
    final_hia = [row for row in states["fmt_final"] if row["path"].startswith("hia/")]
    need((old_hia != final_hia) == (formal_labels == ["build_hia_initial", "build_hia_final"]),
         "second formal build if and only if complete HIA source changed")
    if len(formal_labels) == 1:
        need(j(archive, "gate/FINAL_FORMAL_REUSE.json") == dict(
            formal_report_sha256=records[0]["report_sha256"], not_prior_CI_or_remote_qualification=True,
            same_current_hia_bytes=True), "same-run exact formal reuse")
    else:
        need(P + "gate/FINAL_FORMAL_REUSE.json" not in archive.namelist(), "new final build, no old reuse record")
    return records


def safe_names(archive):
    names = archive.namelist()
    need(len(names) == len(set(names)) <= 20000, "bounded unique archive namespace")
    need(sum(info.file_size for info in archive.infolist()) <= 2 * 1024 ** 3, "bounded expanded original archive")
    for name in names:
        path = PurePosixPath(name)
        need(not name.startswith("/") and ".." not in path.parts and "\\" not in name,
             "safe original archive member")
        need(not stat.S_ISLNK(archive.getinfo(name).external_attr >> 16), "no archive symlink")
    return names


def audit_products(archive, product_path, formal_records, result):
    closed = j(archive, "gate/CLOSED_PRODUCTS.json")
    product_identity = identity(product_path)
    need(product_identity == {k: closed["archive"][k] for k in ("bytes", "sha256")}
         and product_identity["bytes"] <= 256 * MIB, "original bounded product archive")
    need(closed["archive"] == result["products_archive"] and closed["all_members_readback_and_crc"]
         and closed["test_ELF_bytes_retained"] is False and closed["test_ELF_identity_in_listing"] is True,
         "original product custody scope")
    raw_product = archive.getinfo(P + "gate/CLOSED_PRODUCTS.zip")
    need(raw_product.file_size == product_identity["bytes"], "nested original product length")
    h = hashlib.sha256()
    with archive.open(raw_product) as stream:
        for block in iter(lambda: stream.read(MIB), b""):
            h.update(block)
    need(h.hexdigest() == product_identity["sha256"], "separate products are exact original nested bytes")
    expected_members = {}
    for formal in formal_records:
        label = formal["label"]
        directory = PurePosixPath(j(archive, "gate/" + label + ".formal-binding.json")["native_directory"])
        rows = j(archive, "gate/" + label + ".native-inventory.json")
        names = []
        for row in rows:
            path = PurePosixPath(row["path"])
            relative = path.relative_to(directory.parent)
            name = "native/" + relative.as_posix()
            need(name not in expected_members, "unique full native product")
            expected_members[name] = row
            names.append(name)
        need(names == sorted(names), "ordered complete native inventory")
    worker = j(archive, "gate/WORKER_PRODUCT.json")
    products_before = j(archive, "gate/PRODUCTS_BEFORE_TESTS.json")
    need(products_before[0] == worker and worker["bytes"] <= 512 * MIB, "original standard worker product bound")
    fault = products_before[1]
    fault_raw = read_member(archive, P + "gate/gaussian_calloc_null.so", MIB)
    need(fault["bytes"] == len(fault_raw) and fault["sha256"] == sha(fault_raw), "actual original fault SO bytes")
    final_binding = j(archive, "gate/" + formal_records[-1]["label"] + ".formal-binding.json")
    inventory = j(archive, "gate/list_selected.inventory.private.json")
    need(products_before == [worker, fault, final_binding["archives"]["gaussian_pairwise_frame"], *inventory["products"]],
         "all pre-test consumed product identities")
    expected_members["worker/hepta-infer-worker"] = worker
    expected_members["fault/gaussian_calloc_null.so"] = fault
    with zipfile.ZipFile(product_path) as products:
        names = safe_names(products)
        manifest = strict(read_member(products, "MANIFEST.json", 8 * MIB))
        need(manifest["test_binary_full_bytes_included"] is False and manifest["members"] == expected_members,
             "full products exact original manifest")
        need(set(names) == set(expected_members) | {"MANIFEST.json"}
             and len(names) == closed["member_count"] and len(expected_members) == closed["payload_members"],
             "complete actual product namespace")
        hashed = {}
        for name, row in expected_members.items():
            h, size = hashlib.sha256(), 0
            with products.open(name) as stream:
                for block in iter(lambda: stream.read(MIB), b""):
                    h.update(block)
                    size += len(block)
            observed = dict(bytes=size, sha256=h.hexdigest())
            need(observed == {k: row[k] for k in observed}, "full product bytes/hash/CRC " + name)
            hashed[name] = observed
        for formal in formal_records:
            stage = "initial" if formal["label"] == "build_hia_initial" else "final"
            for name, pin in formal["archives"].items():
                need(hashed["native/" + stage + "/libcodex_hia_" + name + ".a"] == pin,
                     "namespaced complete admitted archive")
            for case in ("B1", "B2", "B3"):
                need(hashed["native/" + stage + "/bootstrap/" + case + ".image.bin"] == dict(
                    bytes=627843, sha256=BOOTSTRAP_SHA), "complete original fixed-point machine bytes")
    test_environment = j(archive, "gate/TEST_PRODUCT_ENVIRONMENT.private.json")
    need(test_environment["HEPTA_TEST_GAUSSIAN_WORKER_EXE"] == worker["path"]
         and test_environment["HEPTA_TEST_GAUSSIAN_WORKER_SHA256"] == worker["sha256"]
         and test_environment["HEPTA_TEST_GAUSSIAN_ARCHIVE_SHA256"] == final_binding["archives"]["gaussian_pairwise_frame"]["sha256"]
         and test_environment["HEPTA_TEST_GAUSSIAN_FAULT_SO"] == fault["path"]
         and test_environment["HEPTA_TEST_GAUSSIAN_FAULT_SHA256"] == fault["sha256"]
         and test_environment["CODEX_HIA_NATIVE_LIB_DIR"] == final_binding["native_directory"],
         "actual test product/environment binding")
    return dict(archive=product_identity, members=len(names), fully_hashed_payloads=len(expected_members),
                crc_complete=True, worker={k: worker[k] for k in ("bytes", "sha256")},
                fault={k: fault[k] for k in ("bytes", "sha256")},
                actual_fault_so_identity_not_inferred_from_source=True, full_test_ELFs_retained=False,
                complete_test_ELF_identities_retained=len(inventory["products"]))


def cost_observation(properties, key):
    raw = properties.get(key)
    value = int(raw) if isinstance(raw, str) and raw.isdecimal() else None
    return dict(original_value=raw, measured_value=value)


def save(directory, name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    need(len(raw) <= 16 * MIB, "bounded reader sidecar")
    with (directory / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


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
    before = {name: identity(path) for name, path in paths.items()}
    save(out, "INTENT.json", dict(schema="hepta.gaussian.failure49.saved-review-intent.r0", inputs=before,
         new_candidate_execution=0, read_only=True,
         limits=dict(wall_seconds=120, cpu_soft=90, cpu_hard=100, address_bytes=512 * MIB)))
    try:
        need(paths["binding"].stat().st_size <= MIB and paths["controls"].stat().st_size <= 4 * MIB,
             "bounded fixed reader binding/control inputs")
        binding = strict(paths["binding"].read_bytes())
        need(binding["status"] == "frozen_originals" and binding["run_id"] == RUN
             and binding["job_id"] == JOB and binding["head_sha"] == CONTROL
             and binding["automatic_retries"] == 0, "original reader execution binding")
        for name in ("archive", "products", "controls", "reader"):
            need(before[name] == binding[name], "frozen complete reader input " + name)
        need(before["archive"]["bytes"] <= 512 * MIB, "bounded full original artifact")
        controls = strict(paths["controls"].read_bytes())
        original_control = audit_controls(controls, binding, before["archive"])
        with zipfile.ZipFile(paths["archive"]) as archive:
            names = safe_names(archive)
            prefixes = [name[:-len("gate/RESULT.json")] for name in names if name.endswith("/evidence/gate/RESULT.json")]
            need(len(prefixes) == 1, "one original accepted evidence namespace")
            P = prefixes[0]
            need(not any(PurePosixPath(name).name in {"FAILURE.json", "CUSTODY_FAILURE.json"} for name in names),
                 "no original failure sidecar")
            for name in names:
                with archive.open(name) as stream:
                    while stream.read(MIB):
                        pass
            result, outer = j(archive, "gate/RESULT.json"), j(archive, "OUTER_RESULT.json")
            protocol_raw = read_member(archive, P + "PROTOCOL.json", MIB)
            need(sha(protocol_raw) == PROTOCOL_SHA, "frozen exact executed protocol")
            plan = strict(protocol_raw)
            need(plan["fixed_source_commit"] == BASE and plan["qualification_key"] == KEY
                 and plan["required_selected_count"] == 34 and plan["initial_overlay_count"] == 49,
                 "original fixed source and scope")
            intent = j(archive, "gate/INTENT.json")
            need(intent["commit"] == CONTROL and intent["run_id"] == str(RUN) and intent["attempt"] == "1"
                 and intent["qualification_key"] == KEY and intent["source"] == BASE
                 and intent["protocol_sha256"] == PROTOCOL_SHA, "original gate causal control identity")
            need(result["status"] == "passed" and result["main_modified"] is False
                 and result["old_CI_or_remote_result_reused"] is False
                 and result["final_source_and_products_unchanged"] and result["initial_overlay_count"] == 49
                 and result["fixed_source_commit"] == BASE and result["all_native_call_counts_not_inferred_from_test_count"],
                 "original gate result")
            need(outer["accepted"] and outer["returncode"] == 0 and outer["failure"] is None
                 and outer["unit_query_returncode"] == 0 and outer["cgroup_closed"]
                 and outer["cgroup_observed_empty"] and outer["unit_properties"]["Result"] == "success"
                 and outer["unit_properties"]["ExecMainStatus"] == "0", "original complete unit/cgroup terminal")
            formal_labels = [row["label"] for row in result["formal_builds"]]
            need(formal_labels in (["build_hia_initial"], ["build_hia_initial", "build_hia_final"]),
                 "one initial plus only conditionally necessary final formal build")
            source_result, states, final_source = audit_sources(archive, result, plan, formal_labels)
            command_result = audit_commands(archive, plan, formal_labels)
            test_result = audit_tests(archive, result, plan)
            formal_result = audit_formal(archive, result, states, formal_labels)
            product_result = audit_products(archive, paths["products"], formal_result, result)
            answer = dict(schema="hepta.gaussian.failure49.independent-saved-review.r0", status="passed",
                original_control=original_control, source=source_result, commands=command_result,
                tests=test_result, formal=formal_result, products=product_result,
                original_archive=before["archive"], original_archive_members=len(names),
                original_outer_exit=0, original_cgroup_closed=True,
                aggregate_cpu_usage_nsec=cost_observation(outer["unit_properties"], "CPUUsageNSec"),
                aggregate_peak_memory_bytes=cost_observation(outer["unit_properties"], "MemoryPeak"),
                stat_bytes_and_log_bytes_are_not_rss=True,
                baseline_rows_not_reacquired_checkout=True, new_build_test_native_calls=0,
                semantic_mutation_review_required_for_production_promotion=True,
                reader_source=before["reader"])
        for name, path in paths.items():
            need(identity(path) == before[name], "read-only original identity after " + name)
        answer.update(checks=CHECKS, elapsed_seconds=time.monotonic() - started)
        need(answer["elapsed_seconds"] < 120, "reader bounded wall")
        save(out, "RESULT.json", answer)
        save(out, "OUTER.json", dict(returncode=0, checks=CHECKS, elapsed_seconds=time.monotonic() - started,
             source_unchanged=True, originals_unchanged=True, new_candidate_execution=0))
        need(time.monotonic() - started < 120, "reader final custody within deadline")
        print(json.dumps(dict(status="passed", checks=CHECKS, elapsed_seconds=time.monotonic() - started), sort_keys=True), flush=True)
        signal.alarm(0)
        return 0
    except BaseException as error:
        save(out, "FAILURE.json", dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc(),
             checks=CHECKS, elapsed_seconds=time.monotonic() - started, new_candidate_execution=0))
        if not (out / "OUTER.json").exists():
            save(out, "OUTER.json", dict(returncode=1, checks=CHECKS, elapsed_seconds=time.monotonic() - started,
                 new_candidate_execution=0))
        signal.alarm(0)
        raise


if __name__ == "__main__":
    sys.exit(main())


