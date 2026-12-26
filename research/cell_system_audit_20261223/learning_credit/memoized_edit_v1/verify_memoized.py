"""Frozen cache equivalence qualification using the original B3 native library."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback

SOURCES = ("PROTOCOL.json", "REFERENCE_PINS.json", "THEORY_ZH.md", "memoized_edit.py",
           "qualify_memoized.py", "verify_memoized.py")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_reference(source, qualification, pins):
    for name, expected in pins["finite_edit_source_files"].items():
        if sha(source / name) != expected:
            raise ValueError(f"frozen finite-edit source changed: {name}")
    if sha(qualification) != pins["qualification_sha256"]:
        raise ValueError("previous native qualification identity changed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference-source", type=Path, required=True)
    parser.add_argument("--reference-qualification", type=Path, required=True)
    parser.add_argument("--kernel-source", type=Path, required=True)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    start, cpu, kernel = time.perf_counter_ns(), time.process_time_ns(), None
    report = dict(schema="hepta.cell-credit.memoized-edit.qualification.v1", status="FAIL", episodes=[],
                  argv=sys.argv, python=sys.version, platform=platform.platform(), training_updates=0,
                  T_D_E_reads=0, production_commits=0, new_hia_builds=0,
                  scope="Pure numeric replay reuse only; no additional task-loss gain, production authority or causal timing speedup claim")
    try:
        frozen = {name: sha(source / name) for name in SOURCES}
        snapshot = args.output / "source_snapshot"
        snapshot.mkdir()
        for name in SOURCES:
            shutil.copyfile(source / name, snapshot / name)
        shutil.copyfile(source / "PROTOCOL.json", args.output / "PROTOCOL_AT_START.json")
        protocol = json.loads((source / "PROTOCOL.json").read_bytes())
        pins = json.loads((source / "REFERENCE_PINS.json").read_bytes())
        check_reference(args.reference_source, args.reference_qualification, pins)
        reference_snapshot = args.output / "reference_snapshot"
        reference_snapshot.mkdir()
        for name in pins["finite_edit_source_files"]:
            shutil.copyfile(args.reference_source / name, reference_snapshot / name)
        shutil.copyfile(args.reference_qualification, reference_snapshot / "QUALIFICATION.json")
        sys.path.insert(0, str(args.reference_source.resolve()))
        from memoized_edit import MemoizedReplay
        from native_client import Kernel, require
        from qualify_memoized import boundaries, core
        for name in ("finite_edit", "native_client", "reference"):
            require(Path(sys.modules[name].__file__).resolve().parent == args.reference_source.resolve(), "pinned imported module")
        original_protocol = json.loads((args.reference_source / "PROTOCOL.json").read_bytes())
        expected = json.loads(args.reference_qualification.read_bytes())
        reference = json.loads((args.reference_source / "KERNEL_REFERENCE.json").read_bytes())
        with (args.output / "NATIVE_TRACE.jsonl").open("x") as native_trace, (args.output / "CACHE_TRACE.jsonl").open("x") as cache_trace:
            kernel = Kernel(args.kernel_source, args.kernel_build, reference, native_trace, protocol["total_native_budget"])
            kernel.snapshot(args.output / "kernel_snapshot")
            cache = MemoizedReplay(kernel, cache_trace, capacity=protocol["capacity"], max_lookups=protocol["max_lookups"])
            core(cache, original_protocol, expected, report)
            boundaries(cache, original_protocol, report)
            require(sum(kernel.calls.values()) == protocol["total_native_budget"] == 102, "exact frozen native budget")
            kernel.guard_identity()
            check_reference(args.reference_source, args.reference_qualification, pins)
            require(frozen == {name: sha(source / name) for name in SOURCES}, "memoized source changed")
            report.update(status="PASS", source_files=frozen, reference_pins=pins,
                          kernel_library_sha256=reference["library_sha256"], original_compiler_sha256=reference["compiler_sha256"])
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if kernel is not None:
            report.update(native_calls=sum(kernel.calls.values()), native_calls_by_low_level_phase=dict(kernel.calls),
                          ctypes_call_wall_ns_by_low_level_phase=dict(kernel.call_wall_ns),
                          kernel_identity_checks=kernel.identity_checks, kernel_identity_wall_ns=kernel.identity_wall_ns)
        report.update(wall_ns=time.perf_counter_ns() - start, process_cpu_ns=time.process_time_ns() - cpu)
        for filename, value in (("QUALIFICATION.json", report), ("SUMMARY.json", {
                key: value for key, value in report.items() if key not in ("episodes", "boundary_checks", "argv", "source_files", "reference_pins")})):
            with (args.output / filename).open("x") as stream:
                json.dump(value, stream, indent=2)
                stream.write("\n")
        print(json.dumps({key: report[key] for key in ("status", "core_native_calls", "saved_core_native_calls",
                         "native_calls", "policy_selections", "wall_ns", "error") if key in report}))


if __name__ == "__main__":
    main()
