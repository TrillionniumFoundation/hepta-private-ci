#!/usr/bin/env python3
"""Replay both wire formats against the complete unchanged original Rust answers."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import time
import traceback

from ndu_fixed_cases import cases
from ndu_fixed_support import record, require, save
from ndu_fixed_types6_compare import compare_types_fixed
from test_ndu_fixed_abi import CORPUS_SHA, decode_answers

ROOT = Path(__file__).resolve().parents[2]


def run(args, report):
    from test_network_host_abi import native_inputs, recheck_inputs

    legacy_proof = record(args.legacy_report)
    require(legacy_proof["sha256"] == args.legacy_report_sha256,
            "the explicitly selected original legacy report differs")
    legacy = json.loads(args.legacy_report.read_bytes())
    require(legacy["schema"] == "codex.hia.ndu-fixed-abi.v1"
            and legacy["passed"] is True and legacy["inputs_unchanged"] is True
            and legacy["actual_original_rust_executed"] is True
            and legacy["original_cases"] == 17697 and legacy["native_calls"] == 36338
            and legacy["skipped"] == legacy["retries"] == 0,
            "an actually successful complete original Rust/legacy32 gate is required")
    require(len(legacy["native_symbols"]) == 2
            and {(row["filename"], row["symbol"]) for row in legacy["native_symbols"]} == {
                ("ndu_fixed.so", "f0"),
                ("libcodex_hia_ndu_fixed.so", "codex_hia_ndu_fixed")}
            and all(row["counts"] == {"original-rust": 17697, "capacity": 28,
                    "malformed": 168, "workspace": 20, "concurrent": 256}
                    for row in legacy["native_symbols"]), "legacy32 selection differs")
    require(recheck_inputs(legacy), "original oracle or legacy native inputs changed")
    directory = args.library_dir.resolve(strict=True)
    build = record(directory / "build.json")
    require(legacy["inputs"].get(str(directory / "build.json")) == build["sha256"],
            "the two ABI gates must use the same actual current full build")
    report["legacy_reference"] = {"report": legacy_proof,
        "actual_original_rust_executed": True, "original_cases": 17697,
        "native_calls": 36338, "executed_again_by_this_command": False}
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                  "current-locked", report)
    for name, expected in legacy["inputs"].items():
        require(name not in report["inputs"] or report["inputs"][name] == expected,
                "legacy/current native input identity differs")
        report["inputs"][name] = expected
    report["inputs"][str(args.legacy_report)] = legacy_proof["sha256"]
    report["inputs"][str(Path(__file__).resolve())] = record(__file__)["sha256"]
    rows = cases()
    raw = b"".join(struct.pack("<qq", *pair) for pair in rows)
    require(len(rows) == 17697 and len(raw) == 283152
            and hashlib.sha256(raw).hexdigest() == CORPUS_SHA,
            "the complete retained operand corpus differs")
    old_input = Path(legacy["oracle_input"]["path"])
    old_output = Path(legacy["oracle_output"]["path"])
    require(record(old_input) == legacy["oracle_input"] and old_input.read_bytes() == raw
            and record(old_output) == legacy["oracle_output"],
            "actual compiled Rust input/output evidence differs")
    answers = decode_answers(old_output.read_bytes(), len(rows))
    work = args.report.with_suffix(".originals")
    work.mkdir(parents=True, exist_ok=False)
    compare_types_fixed(directory, rows, answers, work, report)
    require(recheck_inputs(report), "current/original inputs changed during convergence")
    report["inputs_unchanged"] = True
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--legacy-report", type=Path, required=True)
    parser.add_argument("--legacy-report-sha256", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.legacy_report = args.legacy_report.resolve(strict=True)
    args.report = args.report.resolve()
    require(not args.report.exists() and not args.report.is_relative_to(ROOT.resolve())
            and args.report != args.legacy_report,
            "preserve original reports and keep new output outside source")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    began = time.monotonic()
    report = {"schema": "codex.hia.ndu-fixed-convergence.v1", "passed": False,
              "original_Rust_executed_this_command": False,
              "legacy32_calls_executed_this_command": 0, "native_calls": 0,
              "types_fixed_native_calls": 0, "inputs": {}, "skipped": 0,
              "retries": 0, "product_consumer_tests_executed": 0,
              "whole_product_qualified": False}
    try:
        run(args, report)
    except BaseException as error:
        report.update(passed=False, error=repr(error), traceback=traceback.format_exc())
    finally:
        report["native_calls"] = (report["legacy32_calls_executed_this_command"]
                                  + report["types_fixed_native_calls"])
        report["elapsed_seconds"] = time.monotonic() - began
        save(args.report, report)
    print(json.dumps({key: report[key] for key in ("passed", "native_calls")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
