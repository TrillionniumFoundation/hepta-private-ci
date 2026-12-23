#!/usr/bin/env python3
"""Original-workspace native controls only; never invoke a data-study wrapper."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import time
import traceback

BASE = "30d4f13e517ffad9e72efd46b8f63c6517e74250"
ROOT = Path(__file__).resolve().parents[2]
EXPECTED = (
    'cell_edge::tests::real_cold_upstream_relu_feeds_the_original_downstream_head',
    'cell_edge::tests::direct_path_does_not_call_the_upstream_that_would_refuse',
    'cell_edge::tests::absent_mismatched_and_oversized_sources_refuse_before_encoding',
    'cell_edge::tests::wrong_base_width_and_abstaining_upstream_retain_failed_call_costs',
    'cell_edge_objective::tests::exact_objective_uses_declared_sum_units_without_hidden_normalization',
    'cell_edge_objective::tests::zero_extra_work_and_declared_coefficient_boundaries_are_exact',
    'cell_edge_objective::tests::unrepresentable_objective_and_out_of_budget_rows_are_refused',
    'cell_edge::tests::selection::original_ridge_and_integer_heads_choose_both_structures_under_declared_prices',
    'cell_edge::tests::selection::an_unused_real_edge_is_removed_by_the_declared_exact_tie_rule',
    'cell_edge::tests::selection::missing_source_and_failed_fits_keep_all_attempts_and_never_select_partial_success',
    'cell_edge::tests::selection::original_row_budget_and_exact_ridge_coefficient_are_checked_before_factory_work',
    'cell_edge::tests::selection::flat::feature_matched_flat_fits_and_cold_outputs_match_original_structures_and_priors',
    'cell_edge::tests::selection::flat::flat_controls_keep_refused_fits_and_unused_upstream_value_refusal',
)
EXPECTED_TEST_COUNT = 259
PATHS = (
    "codex-rs/hepta-neuron", "codex-rs/hepta-infer-core", "codex-rs/hepta-types",
    "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/.cargo",
    "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml",
    "codex-rs/rustfmt.toml", "justfile", "scripts/run-nextest.py",
    "scripts/format.py", "scripts/just-shell.py", "AGENTS.md",
    "qualification/cell-edge-native-20261201-fadf",
    "qualification/cell-edge-selection-20261201-fadf",
    "qualification/cell-edge-flat-20261201-fadf",
    ".github/workflows/hepta-cell-edge-native.yml",
)


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def native_elfs():
    groups = {}
    for prefix in ("codex_hepta_neuron", "digits_kernel_router"):
        paths = []
        for directory in ("deps", "examples"):
            for path in sorted((ROOT / "codex-rs/target/debug" / directory).glob(prefix + "-*")):
                if path.is_file():
                    with path.open("rb") as stream:
                        if stream.read(4) == b"\x7fELF":
                            paths.append(path)
        groups[prefix] = paths
    return groups


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    out = parser.parse_args().output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    own_cpu = time.process_time_ns()
    cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = {"status": "incomplete", "base": BASE, "commands": [],
              "scope": "native synthetic mechanism controls; no data-study execution"}

    def command(name, argv, *, required=True):
        wall = time.perf_counter_ns()
        own_before = time.process_time_ns()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        log = out / (name + ".log")
        with log.open("wb") as stream:
            process = subprocess.run(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["commands"].append({
            "name": name, "argv": argv, "cwd": str(ROOT), "exit_code": process.returncode,
            "wall_nanos": time.perf_counter_ns() - wall,
            "own_cpu_nanos": time.process_time_ns() - own_before,
            "children_cpu_seconds": (after.ru_utime + after.ru_stime
                                     - before.ru_utime - before.ru_stime),
            "log": log.name, **identity(log),
        })
        output = log.read_text(errors="replace")
        print(f"NATIVE_COMMAND_OUTPUT {name}\n{output}", flush=True)
        if required and process.returncode != 0:
            raise RuntimeError(f"{name}: exit {process.returncode}; original log retained")
        return output

    def snapshot(destination):
        listing = subprocess.check_output(["git", "ls-files", "-z", "--", *PATHS], cwd=ROOT)
        result = {}
        for raw in listing.split(b"\0"):
            if not raw:
                continue
            relative = os.fsdecode(raw)
            source = ROOT / relative
            target = out / destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            result[relative] = identity(source)
        write_json(out / (destination + ".json"), result)
        return result

    try:
        head = command("head", ["git", "rev-parse", "HEAD"]).strip()
        report["head"] = head
        assert head == os.environ["EXPECTED_SOURCE"], "checkout differs from exact PR head"
        report["tree"] = command("tree", ["git", "rev-parse", "HEAD^{tree}"]).strip()
        command("ancestry", ["git", "merge-base", "--is-ancestor", BASE, head])
        assert not command("initial-status", ["git", "status", "--porcelain=v1"]).strip()
        before = snapshot("SOURCE_BEFORE")
        for name, argv in (
            ("rustc", ["rustc", "-vV"]), ("cargo", ["cargo", "--version"]),
            ("just", ["just", "--version"]), ("nextest", ["cargo", "nextest", "--version"]),
        ):
            command(name, argv)
        tests = command("all-crate-tests", [
            "just", "test", "-p", "codex-hepta-neuron", "--all-targets", "--locked", "--retries", "0",
        ])
        plain = re.sub(r"\x1b\[[0-9;]*m", "", tests)
        summaries = re.findall(r"Summary[^\n]*?(\d+) tests run: (\d+) passed, 0 skipped", plain)
        assert len(summaries) == 1 and summaries[0][0] == summaries[0][1]
        passed = re.findall(
            r"^\s*PASS[^\n]* (codex-hepta-neuron(?:::\S+)?) (\S+)\s*$", plain, re.MULTILINE
        )
        assert len(passed) == int(summaries[0][0]) == EXPECTED_TEST_COUNT
        assert len(set(passed)) == len(passed)
        assert all(("codex-hepta-neuron", name) in passed for name in EXPECTED)
        assert {binary for binary, _ in passed} == {
            "codex-hepta-neuron", "codex-hepta-neuron::example/digits_kernel_router",
        }
        report["tests"] = {"passed": len(passed), "skipped": 0, "retries": 0,
                           "required": list(EXPECTED), "actual": passed}
        executable_groups = native_elfs()
        assert all(len(paths) == 1 for paths in executable_groups.values()), "ambiguous or missing test ELF"
        report["tested_executables"] = {
            p.name: identity(p) for paths in executable_groups.values() for p in paths
        }
        command("scoped-fix", ["just", "fix", "-p", "codex-hepta-neuron"])
        command("final-fmt", ["just", "fmt", "--base", BASE])
        # No tests or numerical executions follow fix/fmt.
        command("diff-check", ["git", "diff", "--check"])
        assert snapshot("SOURCE_AFTER") == before, "fix/fmt changed qualified source bytes"
        assert not command("final-status", ["git", "status", "--porcelain=v1"]).strip()
        report["status"] = "passed"
    except Exception:
        report["status"] = "failed"
        report["failure"] = traceback.format_exc()
        (out / "FAILURE.txt").write_text(report["failure"])
    finally:
        # Preserve the actual compiler/fixer output even when a prior gate failed.
        command("final-source-diff", ["git", "diff", "--binary", "HEAD"], required=False)
        snapshot("FINAL_SOURCE")
        binaries = {}
        for paths in native_elfs().values():
            for binary in paths:
                target = out / "EXECUTABLES" / binary.name
                target.parent.mkdir(exist_ok=True)
                shutil.copyfile(binary, target)
                binaries[binary.name] = identity(binary)
        report["executables"] = binaries
        if report["status"] == "passed" and binaries != report["tested_executables"]:
            report["status"] = "failed"
            report["failure"] = "test executable bytes changed after test execution"
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["runner_wall_nanos_through_receipt"] = time.perf_counter_ns() - started
        report["runner_own_cpu_nanos"] = time.process_time_ns() - own_cpu
        report["runner_children_cpu_seconds"] = (after.ru_utime + after.ru_stime
                                                 - cpu.ru_utime - cpu.ru_stime)
        report["source_snapshot_files"] = {
            p.name: identity(p) for p in sorted(out.glob("*SOURCE*.json"))
        }
        write_json(out / "RESULT.json", report)
        write_json(out / "MANIFEST.json", {
            str(p.relative_to(out)): identity(p) for p in sorted(out.rglob("*")) if p.is_file()
        })
    print("NATIVE_RESULT_JSON " + json.dumps(report), flush=True)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
