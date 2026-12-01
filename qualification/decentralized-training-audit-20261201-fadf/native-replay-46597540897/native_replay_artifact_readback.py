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
    require(re.fullmatch(r"[0-9a-f]{40}", args.source), "exact source SHA required")
    raw = args.archive.read_bytes()
    require(len(raw) == args.bytes and digest(raw) == args.sha256, "original artifact identity")
    prefix = "native-turn-replay/"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "duplicate archive member")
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
    require(source["commit"] == args.source, "artifact source head")
    require(source["tree"] == git("rev-parse", args.source + "^{tree}").decode().strip(),
            "artifact source tree")
    runner_path = "qualification/native-turn-replay-20261201-fadf/run.py"
    report_path = "qualification/native-turn-replay-20261201-fadf/report.py"
    runner = git("show", args.source + ":" + runner_path)
    packages = literal(runner, "PACKAGES")
    required = literal(git("show", args.source + ":" + report_path), "REQUIRED")
    require(source["product_source"] == literal(runner, "PRODUCT"), "product source binding")
    require(source["packages"] == packages, "complete package identities")
    require(source["retries"] == 0 and source["test_threads"] == 2,
            "original concurrency and retries")
    paths = ["AGENTS.md", "justfile", "scripts/just-shell.py", "scripts/run-nextest.py",
             "scripts/format.py", "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "MODULE.bazel",
             "MODULE.bazel.lock", "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml",
             *packages.values(), "qualification/native-turn-replay-20261201-fadf",
             ".github/workflows/hepta-native-turn-replay-qualification.yml",
             "qualification/native-cell-integration-20261201/run_ci.py"]
    expected_paths = git("ls-tree", "-r", "--name-only", args.source, "--", *paths).decode().splitlines()
    require(set(expected_paths) == set(source["files"]), "selected source coverage")
    queries = "".join(args.source + ":" + name + "\n" for name in expected_paths)
    blobs = io.BytesIO(git("cat-file", "--batch", input=queries.encode()))
    pins = source["source_pins"]["files"]
    for name in expected_paths:
        fields = blobs.readline().decode().strip().split()
        require(len(fields) == 3 and fields[1] == "blob", "source blob absent: " + name)
        size = int(fields[2])
        body = blobs.read(size)
        require(blobs.read(1) == b"\n" and digest(body) == source["files"][name],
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

    execution = value("EXECUTION.json")
    commands = execution["commands"]
    order = ["preflight-format", "fixture-binaries", "cargo-metadata", "all-seven-original-packages",
             "scoped-fix", "final-format", "diff-check"]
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
    if qualified:
        require(execution["status"] == "completed" and execution["original_exception"] is None,
                "qualification contradicts execution")
        require(len(commands) == len(order) and all(row["exit_code"] == 0 for row in commands),
                "qualification command failure")
        require(len(summaries) == 1 and cases, "missing original outcomes")
        counts = {key: int(n) for n, key in re.findall(r"(\d+)\s+(passed|failed|skipped)\b", summaries[0][1])}
        counts.setdefault("failed", 0)
        require(counts["failed"] == 0 and int(summaries[0][0]) == counts["passed"], "package outcomes")
        require(sum(row["status"] == "passed" for row in cases) == counts["passed"], "JUnit passed count")
        require(all(row["status"] in {"passed", "skipped"} for row in cases), "JUnit failure")
        require(len({(row["package"], row["name"]) for row in cases}) == len(cases), "duplicate JUnit identity")
        for package in packages:
            require(any(row["status"] == "passed" and (row["package"] == package
                        or row["package"].startswith(package + "::")) for row in cases),
                    "requested package absent from JUnit: " + package)
        require(len(native_cases) == len(required) and all(row["status"] == "passed" for row in native_cases),
                "required native case missing or failed")
        claim = value("QUALIFICATION.json")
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
                cleanup=temporary, binary_receipts=value("FIXTURE_BINARIES.json"),
                scope="Original artifact bytes and exact Git source only; binaries are retained hash receipts, "
                      "not independently retained executables. No native test, model or qualifier was executed.")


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
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))
