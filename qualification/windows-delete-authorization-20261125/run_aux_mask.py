#!/usr/bin/env python3
"""Run one independent diagnostic; never qualify the original deletion matrix."""

import json
import os
import re
import subprocess
import time
import tomllib
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

import run_native as base

CASE = "aux_mask::win32_directory_auxiliary_permissions_are_observed"
BINARY = base.PACKAGE + "::aux_mask"
MASKS = (0, 0x80, 0x100000, 0x100080)
ROWS = [
    (name, mask)
    for name in ("Target", "Parent", "NullParent", "Neither")
    for mask in MASKS
] + [("NullTarget", 0)]
EXTRA_SOURCES = [
    "codex-rs/windows-sandbox-rs/src/token_delete_aux_mask_tests.rs",
    "qualification/windows-delete-authorization-20261125/probe/aux_mask.rs",
    "qualification/windows-delete-authorization-20261125/run_aux_mask.py",
    "qualification/windows-delete-authorization-20261125/test_aux_mask_receipts.py",
    "qualification/windows-delete-authorization-20261125/AUX_MASK_PROTOCOL.md",
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def unique_json(raw):
    def pairs(items):
        result = dict(items)
        require(len(result) == len(items), "duplicate JSON keys")
        return result

    return json.loads(raw, object_pairs_hook=pairs)


def source_identity():
    result = base.identity()
    result["sha256"].update(
        {name: base.sha((base.ROOT / name).read_bytes()) for name in EXTRA_SOURCES}
    )
    return result


def verify_log(log):
    clean = re.sub(r"\x1b\[[0-9;]*m", "", log)
    require("HEPTA_AUX_INCOMPLETE" not in clean, "incomplete auxiliary row")
    passes = re.findall(
        r"^\s*PASS\s+\[[^]]+\]\s+" + re.escape(BINARY) + r"\s+(\S+)\s*$", clean, re.M
    )
    require(
        passes == [CASE]
        and re.search(r"Summary\s+\[[^]]+\] 1 tests? run: 1 passed, 0 skipped", clean),
        "the independent nextest case did not pass exactly once",
    )
    identities = marker_rows(clean, "IDENTITY")
    require(
        len(identities) == 1
        and set(identities[0]) == {"run_id", "compiled_binary_id", "executable_utf16"}
        and identities[0]["compiled_binary_id"] == BINARY,
        "missing test runtime identity",
    )
    run_id = str(uuid.UUID(identities[0]["run_id"]))
    require(run_id == identities[0]["run_id"], "noncanonical nextest run identity")
    encoded = identities[0]["executable_utf16"]
    require(
        re.fullmatch(r"(?:[0-9a-f]{4}){1,32767}", encoded),
        "malformed runtime executable encoding",
    )
    executable = bytes.fromhex(encoded).decode("utf-16-be")
    require("\0" not in executable, "runtime executable contains NUL")
    require(
        marker_rows(clean, "COMPLETE")
        == [
            {"attempts": "17", "completed": "17", "qualifies_original_matrix": "false"}
        ],
        "missing exact auxiliary completion marker",
    )
    opens, rows = marker_rows(clean, "OPEN"), marker_rows(clean, "ROW")
    expected = [(name, f"0x{mask:08x}") for name, mask in ROWS]
    for records in (opens, rows):
        require(
            [(r.get("scenario"), r.get("auxiliary")) for r in records] == expected,
            "missing, reordered, duplicated or extra auxiliary observation",
        )
    raw_results = re.findall(
        r"^\s*HEPTA_AUX_RESULT scenario=(\w+) auxiliary=(0x[0-9a-f]{8}) "
        r"delete_api=RemoveDirectoryW delete_error=Some\((0|5)\) "
        r"target_exists=Ok\((true|false)\) token=.+ objects=.+$",
        clean,
        re.M,
    )
    raw_lines = re.findall(r"^\s*HEPTA_AUX_RESULT\b.*$", clean, re.M)
    require(
        len(raw_lines) == 17 and [(r[0], r[1]) for r in raw_results] == expected,
        "raw RemoveDirectoryW result or namespace was not retained",
    )
    for opened, row, raw in zip(opens, rows, raw_results, strict=True):
        require(
            opened.get("requested") == "0x00010000"
            and opened.get("flags") == "0x42200000",
            "Win32 request changed",
        )
        error = opened.get("error")
        require(error in {"0", "5"}, "unexpected Win32 open failure")
        common = {
            "scenario",
            "auxiliary",
            "requested",
            "flags",
            "error",
            "granted",
            "query_status",
            "query_bytes",
            "closed",
        }
        if error == "0":
            require(
                set(opened) == common | {"close_error"}
                and opened["query_status"] == "0x00000000"
                and opened["query_bytes"] == "56"
                and opened["closed"] == "true"
                and opened["close_error"] == "0"
                and re.fullmatch(r"[0-9]+", opened["granted"])
                and int(opened["granted"]) & 0x10000 == 0x10000,
                "successful open lacks granted-access/query/close evidence",
            )
        else:
            require(
                set(opened) == common
                and opened["granted"] == "unknown"
                and opened["query_status"] == "not_opened"
                and opened["query_bytes"] == "0"
                and opened["closed"] == "not_opened",
                "failed open has invalid evidence",
            )
        invariant_keys = {
            "same_token",
            "parent_descriptor_equal",
            "parent_metadata_equal",
            "surviving_target_unchanged",
            "namespace_exact",
            "no_parent_handle",
            "cleanup_complete",
            "control_ok",
        }
        require(
            set(row)
            == invariant_keys
            | {
                "scenario",
                "auxiliary",
                "open_error",
                "granted",
                "delete_error",
                "target_exists",
                "baseline",
            }
            and all(row[key] == "true" for key in invariant_keys)
            and row["open_error"] == error
            and row["granted"] == opened["granted"]
            and row["delete_error"] == raw[2]
            and row["target_exists"] == raw[3]
            and row["target_exists"] == ("false" if raw[2] == "0" else "true"),
            "token, descriptor, raw result, namespace or cleanup contract failed",
        )
        if row["scenario"] == "Neither":
            require(
                error == "5" and row["delete_error"] == "5", "negative control changed"
            )
        if row["scenario"] == "NullTarget":
            require(
                error == "0" and row["delete_error"] == "0", "positive control changed"
            )
        baseline = "not_applicable"
        if row["auxiliary"] == "0x00000000" and row["scenario"] in {
            "Target",
            "NullParent",
        }:
            baseline = "same" if row["delete_error"] == "5" else "changed"
        require(row["baseline"] == baseline, "incorrect historical-baseline comparison")
    return {
        "run_id": run_id,
        "binary_id": BINARY,
        "test": CASE,
        "executable": executable,
        "rows": rows,
        "diagnostic_complete": True,
        "qualifies_original_matrix": False,
    }


def verify_runtime_binary(observations, binary):
    require(
        observations["binary_id"] == binary["binary_id"]
        and observations["test"] == binary["test"],
        "runtime target differs from the fresh inventory",
    )
    runtime = Path(observations["executable"])
    expected = Path(binary["path"])
    require(
        runtime.is_absolute() and runtime.is_file() and runtime.samefile(expected),
        "runtime process image differs from the fresh inventory",
    )
    raw = runtime.read_bytes()
    require(
        len(raw) == binary["bytes"] and base.sha(raw) == binary["sha256"],
        "runtime process image bytes changed",
    )
    return {"path": str(runtime.resolve(strict=True)), "sha256": base.sha(raw)}


def junit_path(metadata, profile):
    workspace = Path(metadata["workspace_root"]).resolve(strict=True)
    require(
        workspace == (base.HERE / "probe").resolve(strict=True)
        and "store" not in profile
        and profile["profile"]["local"]
        == {"inherits": "default", "junit": {"path": "junit.xml"}}
        and profile["profile"]["default"]["junit"] == {"path": "junit.xml"},
        "unsupported auxiliary nextest store configuration",
    )
    # Pinned 0.9.103 does not inherit the default JUnit path for a custom profile.
    # Its explicit local path uses workspace_root/store.dir/profile.
    return workspace / "target/nextest/local/junit.xml"


def verify_junit(raw, observations):
    root = ET.fromstring(raw)
    require(
        root.tag == "testsuites" and root.get("uuid") == observations["run_id"],
        "JUnit does not identify this nextest run",
    )
    require(
        root.get("tests") == "1"
        and root.get("failures") == "0"
        and root.get("errors") == "0",
        "unexpected JUnit totals",
    )
    cases = root.findall("./testsuite/testcase")
    suites = root.findall("./testsuite")
    require(
        len(suites) == 1
        and suites[0].get("name") == BINARY
        and len(list(root.iter("testcase"))) == 1
        and len(cases) == 1
        and cases[0].get("name") == CASE
        and cases[0].get("classname") == BINARY,
        "JUnit selected another case",
    )
    forbidden = {
        "failure",
        "error",
        "skipped",
        "flakyFailure",
        "flakyError",
        "rerunFailure",
        "rerunError",
    }
    require(
        not any(node.tag in forbidden for node in root.iter()),
        "JUnit contains a failure, skip or repeated attempt",
    )
    return {
        "run_id": observations["run_id"],
        "tests": 1,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "sha256": base.sha(raw),
    }


def binding(metadata, inventory):
    packages = [p for p in metadata["packages"] if p["name"] == base.PACKAGE]
    require(len(packages) == 1, "ambiguous auxiliary Cargo package")
    package = packages[0]
    manifest = base.HERE / "probe/Cargo.toml"
    require(
        Path(package["manifest_path"]).resolve() == manifest.resolve(),
        "auxiliary package has another manifest",
    )
    targets = [t for t in package["targets"] if t["name"] == "aux_mask"]
    require(
        len(targets) == 1
        and targets[0]["kind"] == ["test"]
        and Path(targets[0]["src_path"]).resolve()
        == (base.HERE / "probe/aux_mask.rs").resolve(),
        "auxiliary target is not the declared integration test",
    )
    suites = inventory["rust-suites"]
    require(
        inventory["test-count"] == 1 and set(suites) == {BINARY},
        "auxiliary inventory must contain exactly its one test binary",
    )
    suite = suites[BINARY]
    require(
        suite["binary-id"] == BINARY
        and suite["binary-name"] == "aux_mask"
        and suite["package-name"] == base.PACKAGE
        and suite["package-id"] == package["id"]
        and suite["kind"] == "test"
        and suite["status"] == "listed"
        and suite["build-platform"] == "target"
        and Path(suite["cwd"]).resolve() == manifest.parent.resolve(),
        "nextest inventory does not bind the actual package/target",
    )
    require(
        suite["testcases"]
        == {CASE: {"ignored": False, "filter-match": {"status": "matches"}}},
        "auxiliary case was missing, filtered, ignored or duplicated",
    )
    target = Path(metadata["target_directory"]).resolve(strict=True)
    require(
        target == Path(os.environ["CARGO_TARGET_DIR"]).resolve(strict=True)
        and target
        == Path(inventory["rust-build-meta"]["target-directory"]).resolve(strict=True),
        "Cargo and nextest target roots differ",
    )
    binary = Path(suite["binary-path"])
    require(binary.is_absolute(), "test executable is not absolute")
    binary = binary.resolve(strict=True)
    require(
        binary.is_relative_to(target) and binary.is_file(),
        "test executable is outside the selected Cargo target",
    )
    return {
        "package_id": package["id"],
        "manifest": str(manifest.resolve()),
        "binary_id": BINARY,
        "test": CASE,
        "path": str(binary),
        "bytes": binary.stat().st_size,
        "sha256": base.sha(binary.read_bytes()),
    }


def marker_rows(clean, marker):
    lines = re.findall(r"^\s*HEPTA_AUX_" + marker + r"\s+(.+)$", clean, re.M)
    raw = re.findall(r"^\s*HEPTA_AUX_" + marker + r"\b.*$", clean, re.M)
    require(len(raw) == len(lines), "malformed auxiliary marker line")
    result = []
    for line in lines:
        pairs = [part.split("=", 1) for part in line.split()]
        require(all(len(pair) == 2 for pair in pairs), "malformed auxiliary marker")
        fields = dict(pairs)
        require(len(fields) == len(pairs), "duplicate auxiliary marker fields")
        result.append(fields)
    return result


def capture_json(args, evidence, name, receipt):
    start = time.monotonic()
    environment = dict(os.environ, NEXTEST_PROFILE="local")
    with (
        (evidence / (name + ".json")).open("xb") as output,
        (evidence / (name + ".stderr")).open("xb") as errors,
    ):
        run = subprocess.run(
            args,
            cwd=base.ROOT / "codex-rs",
            env=environment,
            stdout=output,
            stderr=errors,
            check=False,
        )
    raw = (evidence / (name + ".json")).read_bytes()
    receipt["commands"].append(
        {
            "command": args,
            "exit_code": run.returncode,
            "seconds": time.monotonic() - start,
            "output": name + ".json",
            "sha256": base.sha(raw),
        }
    )
    require(run.returncode == 0, "fresh auxiliary metadata failed")
    return unique_json(raw)


def main():
    original = Path(os.environ["RUNNER_TEMP"]) / "hepta-delete-evidence"
    evidence = original / "aux-mask"
    evidence.mkdir(exist_ok=False)
    receipt = {
        "schema": "hepta.windows-delete.auxiliary.v1",
        "commands": [],
        "diagnostic_complete": False,
        "qualifies_original_matrix": False,
    }
    failed = False
    before = None
    original_raw = None
    try:
        require(os.name == "nt", "auxiliary experiment requires native Windows")
        before = source_identity()
        receipt["before"] = before
        require(
            not before["status"] and before["head"] == os.environ["EXPECTED_HEAD"],
            "source is dirty or differs from the selected immutable head",
        )
        original_raw = (original / "receipt.json").read_bytes()
        original_receipt = unique_json(original_raw)
        receipt["original_receipt_sha256"] = base.sha(original_raw)
        receipt["original_qualified"] = original_receipt.get("qualified")
        receipt["original_error"] = original_receipt.get("error")
        require(
            isinstance(receipt["original_qualified"], bool),
            "original qualification result is absent",
        )
        require(
            isinstance(original_receipt.get("before"), dict)
            and isinstance(original_receipt.get("after"), dict),
            "original run lacks complete before/after source receipts",
        )
        require(
            original_receipt["before"] == base.identity()
            and original_receipt["after"] == original_receipt["before"],
            "original run does not bind this unchanged source",
        )
        clippy = [r for r in original_receipt["commands"] if r["log"] == "clippy.log"]
        require(
            len(clippy) == 1
            and clippy[0]["exit_code"] == 0
            and clippy[0]["sha256"] == base.sha((original / "clippy.log").read_bytes()),
            "same-source all-target clippy did not succeed",
        )
        rustc = (original / "rustc.log").read_text()
        require(
            re.search(r"^release: 1\.96\.0$", rustc, re.M)
            and re.search(r"^host: x86_64-pc-windows-msvc$", rustc, re.M),
            "original native compiler identity differs",
        )
        profile = tomllib.loads((base.HERE / "probe/nextest.toml").read_text())
        require(
            profile == original_receipt["effective_nextest_config"],
            "original per-test timeout/retry/JUnit configuration changed",
        )
        receipt["effective_nextest_config"] = profile
        scope = [
            "--manifest-path",
            str(base.HERE / "probe/Cargo.toml"),
            "--locked",
            "--test",
            "aux_mask",
            "-p",
            base.PACKAGE,
            "--config-file",
            str(base.HERE / "probe/nextest.toml"),
        ]
        meta_args = [
            "cargo",
            "metadata",
            "--no-deps",
            "--format-version=1",
            "--locked",
            "--manifest-path",
            str(base.HERE / "probe/Cargo.toml"),
        ]
        list_args = ["cargo", "nextest", "list", *scope, "--message-format", "json"]
        metadata = capture_json(meta_args, evidence, "cargo-before", receipt)
        inventory = capture_json(list_args, evidence, "list-before", receipt)
        receipt["binary_before"] = binding(metadata, inventory)
        junit = junit_path(metadata, profile)
        receipt["junit_path"] = str(junit)
        if junit.exists():
            predecessor = junit.read_bytes()
            (evidence / "previous-junit.xml").write_bytes(predecessor)
            receipt["previous_junit_sha256"] = base.sha(predecessor)
        start_ns = time.time_ns()
        receipt["native_start_ns"] = start_ns
        native = base.command(
            [
                "just",
                "test",
                *scope,
                "--test-threads",
                "1",
                "--retries",
                "0",
                "--success-output",
                "immediate",
                "--failure-output",
                "immediate",
            ],
            evidence,
            "native",
        )
        receipt["commands"].append(native)
        failed = native["exit_code"] != 0
        # Preserve fresh execution output before post-listing can fail.
        receipt["junit_present_after_native"] = junit.is_file()
        if receipt["junit_present_after_native"]:
            raw_junit = junit.read_bytes()
            (evidence / "junit.xml").write_bytes(raw_junit)
            receipt["junit_mtime_ns"] = junit.stat().st_mtime_ns
        after_metadata = capture_json(meta_args, evidence, "cargo-after", receipt)
        after_inventory = capture_json(list_args, evidence, "list-after", receipt)
        receipt["binary_after"] = binding(after_metadata, after_inventory)
        require(
            after_metadata == metadata
            and after_inventory == inventory
            and receipt["binary_after"] == receipt["binary_before"],
            "fresh inventory or executable changed across the diagnostic",
        )
        require(not failed, "auxiliary native case failed")
        observations = verify_log((evidence / "native.log").read_text(errors="replace"))
        receipt["observations"] = observations
        receipt["runtime_binary"] = verify_runtime_binary(
            observations, receipt["binary_before"]
        )
        require(
            receipt["junit_present_after_native"],
            "auxiliary JUnit is missing at the pinned workspace store path",
        )
        require(
            receipt.get("junit_mtime_ns", 0) >= start_ns,
            "auxiliary JUnit was not created by this invocation",
        )
        receipt["junit"] = verify_junit(
            (evidence / "junit.xml").read_bytes(), observations
        )
        require(
            receipt["junit"]["sha256"] != receipt.get("previous_junit_sha256"),
            "auxiliary JUnit reuses a predecessor report",
        )
        receipt["diagnostic_complete"] = True
    except Exception as error:
        failed = True
        receipt["error"] = f"{type(error).__name__}: {error}"
    finally:
        try:
            receipt["after"] = source_identity()
            require(
                before is not None and receipt["after"] == before,
                "auxiliary source identity changed",
            )
            require(
                original_raw is not None
                and (original / "receipt.json").read_bytes() == original_raw,
                "original matrix receipt changed",
            )
        except Exception as error:
            failed = True
            receipt["postflight_error"] = f"{type(error).__name__}: {error}"
        if failed:
            receipt["diagnostic_complete"] = False
        (evidence / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
