#!/usr/bin/env python3
"""Read immutable original artifacts without compiling or running a model."""

import hashlib
import json
from pathlib import Path
import re
import time
import zipfile

ROOT = Path(__file__).resolve().parent
PINS = {
    "FIRST": (3356219, "998c7aa4d84fc77722c8327a9649a8f680d407be7e7794acdc75e6aa9a8850f9",
              "4fbd0c7df98d5ad355d89fd9907a705db296947f", "failed", 331),
    "PASSED": (3866203, "2ee2d12effcc12652fe59df33ab0f44b1f95ad5adcaf0ac61c3b9e232e25170c",
               "38fdaae86f96694426e83d61187a93a6c4c5de21", "passed", 496),
}
NUMERIC = {
    "cell_edge.rs": "d13a14b19f6b29942ffb1916131de400ef8f52d5",
    "cell_edge_tests.rs": "0749276ce033f4d31fa5369d2c93b6ac804eebff",
    "lib.rs": "11f364fd346d73be2666a556c32f253ba7d4fd06",
}
REQUIRED = {
    "real_cold_upstream_relu_feeds_the_original_downstream_head",
    "direct_path_does_not_call_the_upstream_that_would_refuse",
    "absent_mismatched_and_oversized_sources_refuse_before_encoding",
    "wrong_base_width_and_abstaining_upstream_retain_failed_call_costs",
}


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def read(phase):
    length, digest, head, status, members = PINS[phase]
    archive = ROOT / (phase + "_ORIGINAL.zip")
    assert identity(archive.read_bytes()) == {"bytes": length, "sha256": digest}
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read("MANIFEST.json"))
        assert len(manifest) == members
        assert len(z.namelist()) == len(set(z.namelist()))
        assert set(z.namelist()) == set(manifest) | {"MANIFEST.json"}
        for name, expected in manifest.items():
            assert identity(z.read(name)) == expected, name
        report = json.loads(z.read("RESULT.json"))
        assert report["head"] == head and report["status"] == status
        source = json.loads(z.read("SOURCE_BEFORE.json"))
        assert source == json.loads(z.read("FINAL_SOURCE.json"))
        for filename, blob in NUMERIC.items():
            path = "codex-rs/hepta-neuron/src/" + filename
            assert git_blob(z.read("SOURCE_BEFORE/" + path)) == blob
        log = re.sub(r"\x1b\[[0-9;]*m", "", z.read("all-crate-tests.log").decode())
        pairs = re.findall(
            r"^\s*PASS[^\n]* (codex-hepta-neuron(?:::\S+)?) (\S+)\s*$", log, re.MULTILINE
        )
        assert len(pairs) == len(set(pairs)) == 250
        assert "250 tests run: 250 passed, 0 skipped" in log
        assert {n.removeprefix("cell_edge::tests::") for b, n in pairs
                if b == "codex-hepta-neuron" and n.startswith("cell_edge::tests::")} == REQUIRED
        assert sum(b == "codex-hepta-neuron" for b, _ in pairs) == 243
        assert {b for b, _ in pairs} == {
            "codex-hepta-neuron", "codex-hepta-neuron::example/digits_kernel_router"
        }
        commands = [c["name"] for c in report["commands"]]
        assert all(c["exit_code"] == 0 for c in report["commands"])
        for c in report["commands"]:
            assert identity(z.read(c["log"])) == {k: c[k] for k in ("bytes", "sha256")}
        assert z.read("final-source-diff.log") == b""
        for name, expected in report["executables"].items():
            assert identity(z.read("EXECUTABLES/" + name)) == expected
        shell = ROOT / "FIRST_SOURCE_RECOVERY_JUST_SHELL.py"
        shell_bytes = shell.read_bytes()
        assert len(shell_bytes) == 2030
        assert git_blob(shell_bytes) == "bb2db6ebc4312a301ee39d2793fde16289d046d8"
        shell_path = "scripts/just-shell.py"
        if phase == "FIRST":
            assert shell_path not in source
            assert "AssertionError" in report["failure"]
            assert "scoped-fix" not in commands and "final-fmt" not in commands
            assert "tests" not in report
        else:
            assert source == json.loads(z.read("SOURCE_AFTER.json"))
            assert z.read("SOURCE_BEFORE/" + shell_path) == shell_bytes
            assert report["tested_executables"] == report["executables"]
            assert set(map(tuple, report["tests"]["actual"])) == set(pairs)
            assert report["tests"]["passed"] == 250
            assert report["tests"]["skipped"] == report["tests"]["retries"] == 0
            assert commands.index("all-crate-tests") < commands.index("scoped-fix")
            assert commands.index("scoped-fix") < commands.index("final-fmt")
            assert commands.index("final-fmt") < commands.index("final-status")
        return {
            "head": head, "tree": report["tree"], "qualification_status": status,
            "archive": identity(archive.read_bytes()), "manifest_members_verified": members,
            "source_paths": len(source), "tests_passed": 250, "tests_skipped": 0,
            "library_tests": 243, "example_harness_tests": 7,
            "required_edge_controls": sorted(REQUIRED), "commands": commands,
            "library_test_executables_retained": report["executables"],
            "example_test_executable_retained": False,
            "runner_wall_nanos": report["runner_wall_nanos_through_receipt"],
            "runner_children_cpu_seconds": report["runner_children_cpu_seconds"],
            "runner_own_cpu_nanos": report["runner_own_cpu_nanos"],
        }


if __name__ == "__main__":
    started = time.perf_counter_ns()
    for run in json.loads((ROOT / "PROVENANCE.json").read_text())["runs"]:
        for filename, expected in run["files"].items():
            raw = (ROOT / filename).read_bytes()
            assert identity(raw) == {k: expected[k] for k in ("bytes", "sha256")}
            assert git_blob(raw) == expected["git_blob"]
    results = {phase: read(phase) for phase in PINS}
    assert results["FIRST"]["library_test_executables_retained"] == results["PASSED"]["library_test_executables_retained"]
    result = {"status": "verified", "phases": results, "model_execution": False,
              "reader_wall_nanos": time.perf_counter_ns() - started}
    (ROOT / "READBACK.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
