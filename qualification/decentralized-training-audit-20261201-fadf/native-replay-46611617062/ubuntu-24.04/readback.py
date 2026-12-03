"""Independently read original Replay artifacts; never execute their source or binaries."""

import argparse
import ast
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def literal(source, name):
    nodes = [n for n in ast.parse(source).body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
    require(len(nodes) == 1, "missing unique source literal: " + name)
    return ast.literal_eval(nodes[0].value)


def read(args):
    require(args.source == "a44195e1607861c9b406a06915d5387dca975fdc"
            and args.bytes == 458395
            and args.sha256 == "b7011bf22405ec34289df727c51f3e21687a06635359f273d8dc6e982a8c0c5b",
            "only the fixed completed Ubuntu artifact may be read")
    metadata = json.loads(args.archive.with_name("ARTIFACTS.json").read_bytes())
    require(len(metadata) == 1 and metadata[0]["id"] == 15469981033
            and metadata[0]["size_in_bytes"] == args.bytes
            and metadata[0]["digest"] == "sha256:" + args.sha256
            and metadata[0]["workflow_run"]["id"] == 46611617062
            and metadata[0]["workflow_run"]["head_sha"] == args.source, "actual artifact metadata")
    jobs = json.loads(args.archive.with_name("JOBS.json").read_bytes())
    require(jobs["total_count"] == 2, "original job metadata coverage")
    by_id = {job["id"]: job for job in jobs["jobs"]}
    require(set(by_id) == {142518018961, 142518019334}
            and by_id[142518018961]["conclusion"] == "success"
            and by_id[142518019334]["conclusion"] == "cancelled"
            and by_id[142518019334]["runner_id"] == 0
            and by_id[142518019334]["steps"] == [], "original platform outcomes")
    raw = args.archive.read_bytes()
    require(len(raw) == args.bytes and digest(raw) == args.sha256, "original artifact identity")
    prefix = "native-turn-replay/"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) == 40, "original archive members")
        require(sum(item.file_size for item in archive.infolist()) <= 32 * 1024 * 1024,
                "expanded original archive bound")
        for name in names:
            path = PurePosixPath(name)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in name,
                    "unexpected archive path")
        files = {name: archive.read(name) for name in names}
    manifest = json.loads(files[prefix + "MANIFEST.json"])
    require(set(files) == {prefix + name for name in manifest}
            | {prefix + "MANIFEST.json", "replay-tmp-controls.log"}, "archive coverage")
    for name, entry in manifest.items():
        data = files[prefix + name]
        require(len(data) == entry["bytes"] and digest(data) == entry["sha256"],
                "manifest byte mismatch: " + name)

    def data(name):
        return files[prefix + name]

    def value(name):
        return json.loads(data(name))

    def git(*argv, input=None):
        return subprocess.check_output(["git", "--no-replace-objects", *argv],
                                       cwd=args.repo, input=input)

    source = value("SOURCE.json")
    require(source["commit"] == args.source
            and source["tree"] == "f4577f34844f37c6f9ccb7d765baa4efc3c118b8", "artifact source head/tree")
    require(source["tree"] == git("rev-parse", args.source + "^{tree}").decode().strip(),
            "artifact source tree")
    runner_path = "qualification/native-turn-replay-20261201-fadf/run.py"
    report_path = "qualification/native-turn-replay-20261201-fadf/report.py"
    runner = git("show", args.source + ":" + runner_path)
    packages = literal(runner, "PACKAGES")
    required = literal(git("show", args.source + ":" + report_path), "REQUIRED")
    require(source["product_source"] == literal(runner, "PRODUCT")
            == "9a80492efa038559d6817d8f428cb0039046f550", "product source binding")
    require(source["source_pins"]["product_source"] == source["product_source"],
            "source pin header must bind the actual product")
    require(source["packages"] == packages, "complete package identities")
    require(source["retries"] == 0 and source["test_threads"] == 2,
            "original concurrency and retries")
    paths = ["AGENTS.md", "justfile", "scripts/just-shell.py", "scripts/run-nextest.py",
             "scripts/format.py", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
             "codex-rs/.cargo/config.toml", "MODULE.bazel",
             "MODULE.bazel.lock", "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml",
             *packages.values(), "qualification/native-turn-replay-20261201-fadf",
             ".github/workflows/hepta-native-turn-replay-qualification.yml",
             "qualification/native-cell-integration-20261201/run_ci.py"]
    expected_paths = git("ls-tree", "-r", "--name-only", args.source, "--", *paths).decode().splitlines()
    require(len(expected_paths) == 502 and set(expected_paths) == set(source["files"]),
            "complete selected source coverage")
    require(len(source["source_pins"]["files"]) == 16, "actual source pin denominator")
    queries = "".join(args.source + ":" + name + "\n" for name in expected_paths)
    blobs = io.BytesIO(git("cat-file", "--batch", input=queries.encode()))
    pins = source["source_pins"]["files"]
    for name in expected_paths:
        fields = blobs.readline().decode().strip().split()
        require(len(fields) == 3 and fields[1] == "blob", "source blob absent: " + name)
        size = int(fields[2])
        body = blobs.read(size)
        actual_blob = hashlib.sha1(b"blob " + str(size).encode() + b"\0" + body).hexdigest()
        require(blobs.read(1) == b"\n" and fields[0] == actual_blob
                and digest(body) == source["files"][name],
                "actual Git source differs: " + name)
        if name in pins:
            require(pins[name] == dict(bytes=size, sha256=digest(body), git_blob=fields[0]),
                    "source pin differs: " + name)
    require(not blobs.read(), "unexpected source batch tail")
    require(source["source_pins"] == json.loads(git("show", args.source + ":qualification/"
            "native-turn-replay-20261201-fadf/SOURCE_PINS.json")), "actual source pin document")
    require(data("TEMP_CONTROLS.log") == files["replay-tmp-controls.log"], "controls copies differ")
    require(b"Ran 8 tests" in data("TEMP_CONTROLS.log")
            and data("TEMP_CONTROLS.log").rstrip().endswith(b"OK"), "original controls")
    require(all(digest(data(name)) == pin for name, pin in literal(runner, "TMP_PINS").items()),
            "temporary helper source pins")
    temporary = value("TEMP_ROOT.json")
    require(temporary["cleaned"] and not temporary["root_exists"]
            and temporary["cleanup_error"] is None, "owned cleanup incomplete")
    require(value("CHANGED_PATHS.json") == [] and not data("FINAL_DIFF.patch")
            and not data("INDEX_DIFF.patch"), "source mutation")

    cargo_config = source["source_pins"]["files"]["codex-rs/.cargo/config.toml"]
    require(cargo_config["git_blob"] == "8a6f2c11ee7afbb11f7033ef3390fb1c57b4cd44",
            "original Cargo configuration identity")
    require(git("diff", "--name-only", source["product_source"], args.source, "--", "codex-rs")
            .decode().splitlines() == ["codex-rs/.config/nextest.toml"], "frozen Rust product delta")
    stages = {name: value(name + ".json") for name in [
        "INITIAL_FIXTURE_BINARIES", "FIXTURE_BINARIES", "AFTER_NATIVE_TESTS",
        "AFTER_SCOPED_FIX", "AFTER_FINAL_FORMAT"]}
    frozen = stages["FIXTURE_BINARIES"]
    require(set(frozen) == {"codex", "test_final_use_issuer"}, "fixture scope")
    require(all(stages[name] == frozen for name in [
        "AFTER_NATIVE_TESTS", "AFTER_SCOPED_FIX", "AFTER_FINAL_FORMAT"]), "post-freeze fixture identity")
    initial = stages["INITIAL_FIXTURE_BINARIES"]
    require(initial["codex"] == frozen["codex"]
            and initial["test_final_use_issuer"]["sha256"] != frozen["test_final_use_issuer"]["sha256"],
            "observed build-only transition")
    issuer = data("FROZEN_test_final_use_issuer.bin")
    require(issuer[:4] == b"\x7fELF" and len(issuer) == frozen["test_final_use_issuer"]["bytes"]
            and digest(issuer) == frozen["test_final_use_issuer"]["sha256"], "actual frozen issuer ELF")
    cargo = value("CARGO_METADATA.json")
    nextest = value("NEXTEST_BINARIES.json")["rust-build-meta"]
    target = PurePosixPath(cargo["target_directory"])
    require(nextest["target-directory"] == str(target), "actual nextest target directory")
    host_ids = [row["id"] for row in cargo["packages"] if row["name"] == "codex-hepta-infer-worker-host"]
    require(len(host_ids) == 1, "actual worker-host package ID")
    entries = [row for row in nextest["non-test-binaries"][host_ids[0]]
               if row["name"] == "test_final_use_issuer" and row["kind"] == "bin-exe"]
    require(len(entries) == 1 and entries[0]["path"] == "debug/test_final_use_issuer",
            "actual nextest issuer entry")
    for name in frozen:
        require(frozen[name]["path"] == str(target / "debug" / name), "actual fixture path")
    binding = value("NEXTEST_ISSUER_BINDING.json")
    require(binding == dict(package_id=host_ids[0], entry=entries[0],
                            binary_metadata_sha256=digest(data("NEXTEST_BINARIES.json"))),
            "nextest package-ID/ELF binding receipt")
    execution = value("EXECUTION.json")
    commands = execution["commands"]
    order = ["preflight-format", "fixture-binaries", "cargo-metadata", "prepare-test-target-binaries",
             "all-seven-original-packages", "scoped-fix", "final-format", "diff-check"]
    require([row["name"] for row in commands] == order[:len(commands)], "command sequence")
    require(not execution["preservation_errors"], "artifact preservation errors")
    for row in commands:
        require(row == value("logs/" + row["name"] + ".json"), "command receipt copies")
        for metric in ["wall_seconds", "child_cpu_seconds"]:
            require(math.isfinite(row[metric]) and row[metric] >= 0, "invalid cost receipt")
    test_rows = [row for row in commands if row["name"] == "all-seven-original-packages"]
    require(len(test_rows) == 1, "original package command absent")
    expected_argv = ["just", "test", "--locked"] + [v for p in packages for v in ("-p", p)]
    expected_argv += ["--test-threads", "2", "--retries", "0"]
    require(test_rows[0]["argv"] == expected_argv, "original package command scope")
    selectors = [v for p in packages for v in ("-p", p)]
    prepared = commands[3]
    require(prepared["argv"][4:8] == ["cargo", "nextest", "list", "--locked"]
            and prepared["argv"][8:8 + len(selectors)] == selectors
            and prepared["argv"][-4:] == ["--list-type", "binaries-only", "--message-format", "json"],
            "same-scope build-only preparation")
    workspace = PurePosixPath(cargo["workspace_root"]).parent
    require(prepared["environment_overrides"] == dict(CODEX_REPO_ROOT=str(workspace),
            JUST_SHELL=str(workspace / "scripts/just-shell.py"),
            NEXTEST_PROFILE="local", RUST_MIN_STACK="8388608"), "original just compile environment")
    require(commands[5]["argv"] == ["just", "fix", *selectors]
            and commands[6]["argv"] == ["just", "fmt", "--base",
                "343cbf11238db2a320bbbe7f34df92bd3614bf98"], "original final tooling scope")
    log = re.sub(rb"\x1b\[[0-9;]*m", b"", data("logs/all-seven-original-packages.log")).decode()
    summaries = re.findall(r"(?m)^\s*Summary\s+\[[^\]]+\]\s+(\d+)\s+tests?\s+run:\s*(.+)$", log)
    cases = []
    if prefix + "ORIGINAL.junit.xml" in files:
        for case in ET.fromstring(data("ORIGINAL.junit.xml")).iter("testcase"):
            status = next((tag for tag in ["failure", "error", "skipped"] if case.find(tag) is not None),
                          "passed")
            cases.append(dict(package=case.get("classname"), name=case.get("name"),
                              status=status, seconds=case.get("time")))
    native_cases = [row for row in cases if row["package"] == "codex-hepta-infer-worker-host"
                    and row["name"] in required]
    qualified = prefix + "QUALIFICATION.json" in files
    require(qualified, "completed Ubuntu qualification receipt absent")
    if qualified:
        require(execution["status"] == "completed" and execution["original_exception"] is None,
                "qualification contradicts execution")
        require(len(commands) == len(order) and all(row["exit_code"] == 0 for row in commands),
                "qualification command failure")
        require(len(summaries) == 1 and cases, "missing original outcomes")
        counts = {key: int(n) for n, key in re.findall(r"(\d+)\s+(passed|failed|skipped)\b", summaries[0][1])}
        counts.setdefault("failed", 0)
        require(counts == dict(passed=1202, failed=0, skipped=13)
                and int(summaries[0][0]) == counts["passed"], "original full-package outcomes")
        require(sum(row["status"] == "passed" for row in cases) == counts["passed"], "JUnit passed count")
        require(all(row["status"] in {"passed", "skipped"} for row in cases), "JUnit failure")
        require(len({(row["package"], row["name"]) for row in cases}) == len(cases), "duplicate JUnit identity")
        for package in packages:
            require(any(row["status"] == "passed" and (row["package"] == package
                        or row["package"].startswith(package + "::")) for row in cases),
                    "requested package absent from JUnit: " + package)
        require(len(native_cases) == len(required) and all(row["status"] == "passed" for row in native_cases),
                "required native case missing or failed")
        recorded = value("ORIGINAL_TEST_RESULT.json")
        require(recorded["cases"] == cases and recorded["counts"] == counts
                and recorded["required"] == list(required) and recorded["no_test_filters"] is True
                and recorded["retries"] == 0 and recorded["junit_skipped"] == 0,
                "independent JUnit/report comparison")
        claim = value("QUALIFICATION.json")
        require(claim["complete_packages"] == list(packages)
                and claim["fixture_binary_identity_stable_after_freeze"] is True
                and claim["freeze_after_same_scope_build_before_native_tests"] is True
                and claim["original_prebuild_identities_retained"] is True, "freeze qualification scope")
        require(claim["counts"] == counts and claim["status"] == "passed" and claim["authority"] == "DENY_ALL",
                "qualification counts or authority")
        for field in ["tests_after_fix_or_fmt", "semantic_encoder_adapter", "teacher_correctness",
                      "training", "cold_rehydrate", "adoption", "reward"]:
            require(claim[field] is False, "qualification scope expanded: " + field)
    return dict(status="artifact_readback_passed", qualification_present=qualified,
                original_execution_status=execution["status"], original_exception=execution["original_exception"],
                zip_bytes=len(raw), zip_sha256=digest(raw), archive_members=len(files), manifest_entries=len(manifest),
                exact_source=args.source, tree=source["tree"], selected_source_files_verified=len(expected_paths),
                source_pins_verified=len(pins), complete_packages=list(packages), commands=commands,
                original_summaries=summaries, junit_cases=len(cases), native_cases=native_cases,
                original_compile_errors=re.findall(r"(?m)^error\[([^\]]+)\]: (.+)$", log),
                cleanup=temporary, binary_stages=stages, nextest_issuer_binding=binding,
                actual_frozen_issuer=dict(bytes=len(issuer), sha256=digest(issuer)),
                complete_wrapper_wall_seconds=execution["complete_wall_seconds"],
                archive_git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
                original_macos=dict(job_id=142518019334, conclusion="cancelled",
                                    runner_id=0, steps=[], cancellation_reason="UNKNOWN"),
                scope="Original artifact bytes and exact Git source only. The frozen issuer ELF is retained "
                      "and independently verified; the 560146344-byte CLI remains a hash receipt only. "
                      "No native test, model, archived source, or original qualifier was executed.",
                new_native_tests=0, new_model_executions=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--bytes", required=True, type=int)
    parser.add_argument("--source", required=True)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = read(args)
    reader = Path(__file__).read_bytes()
    result["reader"] = dict(bytes=len(reader), sha256=digest(reader),
        git_blob=hashlib.sha1(b"blob " + str(len(reader)).encode() + b"\0" + reader).hexdigest())
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))
