#!/usr/bin/env python3
"""Exercise current Supervisor ownership recovery with scripted ABI failures.

This gate compiles the current production Rust continuation and decoder. Native
responses and external I/O are explicit fixtures: it does not execute HIA, qualify
filesystem durability, or replace the original/native ABI equivalence gate.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

from automation_interval_math_oracle import command, identity

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PRODUCTION = ROOT / "codex-rs/hepta-supervisor/src"
MODULES = ("runtime.rs", "lifecycle_transition.rs", "control_admission.rs",
           "tick.rs", "tick_native.rs")
TEMPLATE = HERE / "supervisor_lifecycle_recovery_driver.rs"
CASES = ("terminal-native-refusal", "terminal-malformed-reply",
         "repeated-native-refusal", "terminal-and-finalize-refusal",
         "generation-changed-while-pending", "restart-deadline-uses-current-tick")
COUNTERS = ("scripted_abi_calls", "injected_abi_refusals", "malformed_replies",
            "polls", "signals", "owner_drops", "restart_claims", "lease_finishes",
            "lifecycle_writes", "terminal_logs", "terminal_events", "matrix_ticks",
            "release_continuations", "starts")


def track(report, path):
    path = Path(path).resolve(strict=True)
    row = identity(path)
    previous = report["inputs"].setdefault(str(path), row["sha256"])
    assert previous == row["sha256"], f"input changed: {path}"
    return row


def assemble(work, report):
    for path in (Path(__file__), TEMPLATE, HERE / "automation_interval_math_oracle.py"):
        track(report, path)
    sources = report["production_sources"] = {}
    captured = {}
    for name in (*MODULES, "supervisor.rs"):
        original = PRODUCTION / name
        sources[name] = {"current": track(report, original)}
        captured[name] = original.read_bytes()
        assert hashlib.sha256(captured[name]).hexdigest() == sources[name]["current"]["sha256"]
        if name in MODULES:
            copied = work / name
            copied.write_bytes(captured[name])
            sources[name]["compiled_copy"] = track(report, copied)
            assert sources[name]["current"]["sha256"] == sources[name]["compiled_copy"]["sha256"]
    supervisor = captured["supervisor.rs"].decode("utf-8")
    start_marker = "    fn with_slot<R>("
    end_marker = "    pub(crate) fn transition_without_runtime("
    assert supervisor.count(start_marker) == supervisor.count(end_marker) == 1
    start = supervisor.index(start_marker)
    end = supervisor.index(end_marker, start)
    method = supervisor[start:end]
    extracted = work / "with_slot.rs"
    extracted.write_text(method, encoding="utf-8")
    sources["supervisor.rs"]["compiled_section"] = track(report, extracted)
    template_bytes = TEMPLATE.read_bytes()
    assert hashlib.sha256(template_bytes).hexdigest() == report["inputs"][str(TEMPLATE)]
    template = template_bytes.decode("utf-8")
    marker = "    // CURRENT_WITH_SLOT"
    assert template.count(marker) == 1
    driver = work / "supervisor_lifecycle_recovery.rs"
    driver.write_text(template.replace(marker, method), encoding="utf-8")
    report["assembled_driver"] = track(report, driver)
    return driver


def execute(rustc, work, report):
    rustc = Path(rustc)
    assert rustc.is_absolute() and rustc.is_file(), "explicit Rust compiler required"
    driver = assemble(work, report)
    version = command([rustc, "--version", "--verbose"], work, "rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    report["rustc_version"] = version
    sysroot = Path(command([rustc, "--print", "sysroot"], work,
                           "rustc-sysroot", report).read_text().strip()).resolve(strict=True)
    tools = {rustc.resolve(strict=True), (sysroot / "bin/rustc").resolve(strict=True)}
    tools.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    tools.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in tools), "actual compiler driver missing"
    report["tool_inputs"] = {str(path): track(report, path) for path in sorted(tools)}
    binary = work / "supervisor_lifecycle_recovery"
    command([rustc, "--edition=2024", "--cfg", 'feature="hia-native"',
             "--crate-name", "supervisor_lifecycle_recovery", "-C", "opt-level=0",
             "-C", "debuginfo=2", driver, "-o", binary], work, "recovery-compile", report)
    report["binary"] = track(report, binary)
    transcript = command([binary], work, "recovery-execute", report)
    report["transcript"] = track(report, transcript)
    rows = [json.loads(line) for line in transcript.read_text().splitlines()]
    assert [row["name"] for row in rows] == list(CASES), "missing, duplicate, or unexpected recovery case"
    for row in rows:
        assert row["passed"] is True
        assert set(row) == {"name", "passed", *COUNTERS}
        assert all(type(row[key]) is int and row[key] >= 0 for key in COUNTERS)
        assert [row[key] for key in ("polls", "signals", "owner_drops", "restart_claims",
                                     "terminal_logs", "terminal_events", "starts")] == [1, 0, 1, 1, 1, 1, 0]
    report.update(cases=rows, recovery_cases=len(rows),
                  counters={key: sum(row[key] for row in rows) for key in COUNTERS},
                  passed=True)


def qualify(rustc, report_path):
    report_path = Path(report_path).resolve()
    work = report_path.with_suffix(".sources")
    assert not report_path.exists() and not work.exists(), "fresh recovery evidence paths required"
    work.mkdir(parents=True)
    report = dict(schema="codex.hia.supervisor-lifecycle-recovery.v1", passed=False,
                  inputs={}, recovery_cases=0, counters={}, skipped=0,
                  actual_hia_executed=False, scripted_abi=True, counting_io=True,
                  whole_product_qualified=False, supervisor_owner_migrated=False,
                  scope="Current runtime/transition/control/tick modules and exact with_slot; "
                        "explicit ABI reply frames, single-consumption terminal driver, "
                        "counting registry/lease/restart/release/Matrix effects. "
                        "No real HIA execution, filesystem persistence, or full-crate qualification.")
    started = time.monotonic()
    failure = None
    try:
        execute(rustc, work, report)
    except BaseException as error:
        failure = error
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    finally:
        report["commands"] = report.pop("original_commands", [])
        try:
            for receipt in report["commands"]:
                for stream in ("stdout", "stderr"):
                    if stream in receipt:
                        row = track(report, receipt[stream]["path"])
                        assert row["sha256"] == receipt[stream]["sha256"]
            report["inputs_unchanged"] = all(identity(Path(path))["sha256"] == expected
                                             for path, expected in report["inputs"].items())
            assert report["inputs_unchanged"], "recovery input changed"
        except BaseException as error:
            report.update(passed=False, input_recheck_error=f"{type(error).__name__}: {error}")
            failure = failure or error
        report["elapsed_seconds"] = time.monotonic() - started
        with report_path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
    if failure is not None:
        raise failure
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.rustc, args.report)
    print(json.dumps({key: report[key] for key in ("passed", "recovery_cases", "counters")}))


if __name__ == "__main__":
    main()
