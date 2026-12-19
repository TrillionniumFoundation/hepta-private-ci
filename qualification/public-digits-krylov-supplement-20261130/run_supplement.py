"""Explicit one-shot execution only; this script never builds or schedules work."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import time


HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
ARMS = ["ridge", "cg", "pcg"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def save_once(path, value):
    with path.open("xb") as stream:
        stream.write((json.dumps(value, indent=2, sort_keys=True) + "\n").encode())
        stream.flush()
        os.fsync(stream.fileno())


def sources():
    paths = [WORK / "codex-rs" / name for name in ["Cargo.toml", "Cargo.lock", "rust-toolchain.toml", ".cargo/config.toml"]]
    for name in ["hepta-neuron", "hepta-types", "hepta-infer-core"]:
        root = WORK / "codex-rs" / name
        paths.extend(root.rglob("*.rs"))
        paths.append(root / "Cargo.toml")
    paths.extend(HERE / name for name in ["PROTOCOL.json", "PROTOCOL.sha256", "HELPER_ORIGIN.json", "build_supplement.py", "run_supplement.py", "report_supplement.py"])
    return [{"path": str(path.relative_to(WORK)), "bytes": path.stat().st_size, "sha256": sha(path)} for path in sorted(set(paths))]


def verify_original(original, protocol):
    for entry in protocol["original_input_files"]:
        path = original / entry["path"]
        if path.stat().st_size != entry["bytes"] or sha(path) != entry["sha256"]:
            raise RuntimeError(f"Frozen original input changed: {entry['path']}")
    original_sources = read(original / "NATIVE_SOURCE.json")["sources"]
    for entry in original_sources:
        if entry["path"].endswith("/digits_head_compare.rs"):
            path = original / "native-source" / entry["path"]
        else:
            path = WORK / entry["path"]
        if sha(path) != entry["sha256"]:
            raise RuntimeError(f"Original numerical implementation changed: {entry['path']}")


def verify_bindings(out):
    for entry in read(out / "MEASUREMENT_BINDINGS.json"):
        if sha(out / entry["path"]) != entry["sha256"]:
            raise RuntimeError(f"Frozen qualification changed: {entry['path']}")


def preflight(args):
    protocol = read(HERE / "PROTOCOL.json")
    if sha(HERE / "PROTOCOL.json") != (HERE / "PROTOCOL.sha256").read_text().strip():
        raise RuntimeError("Supplement protocol changed")
    verify_original(args.original, protocol)
    if args.out == args.original or args.original in args.out.parents:
        raise RuntimeError("The supplement must not write within the original experiment")
    if 0 not in os.sched_getaffinity(0):
        raise RuntimeError("Predeclared CPU 0 is unavailable; do not silently select another CPU")
    with args.binary.open("rb") as stream:
        if stream.read(4) != b"\x7fELF":
            raise RuntimeError("Expected the new native ELF")
    build = read(args.build_receipt)
    if build.get("schema") != "hepta.public-digits.krylov-build.v1" or build.get("protocol_sha256") != sha(HERE / "PROTOCOL.json"):
        raise RuntimeError("Require the actual build receipt for this frozen protocol")
    for name in ["stdout.log", "stderr.log"]:
        if sha(args.build_receipt.parent / name) != build.get(name + "_sha256"):
            raise RuntimeError("Actual build log does not match the retained receipt")
    command = build.get("command", [])
    required = ["cargo", "build", "--release", "--locked", "-p", "codex-hepta-neuron", "--example", "digits_head_krylov"]
    if [word for word in command if word != "--offline"] != required or build.get("exit_code") != 0:
        raise RuntimeError("Require a successful original release/locked native build receipt")
    if build.get("profile_overrides") != "none":
        raise RuntimeError("Profile overrides are outside this protocol")
    current_sources = sources()
    if build.get("sources_before") != current_sources or build.get("sources_after") != current_sources:
        raise RuntimeError("Build receipt must bind the exact unchanged source before and after compilation")
    if build.get("binary_sha256") != sha(args.binary) or build.get("binary_bytes") != args.binary.stat().st_size:
        raise RuntimeError("Build receipt does not bind this ELF")
    return protocol


def child(args, mode, directory, phase, parent, kind, *, group=None, position=None, selected=None):
    directory.mkdir(parents=True, exist_ok=False)
    command = [str(args.binary), mode, str(args.original / "frozen_rows.json"), str(parent), str(directory), phase]
    record = {"kind": kind, "mode": mode, "command": command, "directory": str(directory.relative_to(args.out)),
              "phase": phase, "input_artifact_sha256": sha(parent), "binary_sha256": sha(args.binary),
              "group": group, "position": position, "cpu_affinity": [0], "started_at_unix_ns": time.time_ns()}
    if record["binary_sha256"] != read(args.out / "NATIVE_SOURCE.json")["binary_sha256"]:
        raise RuntimeError("ELF changed before child launch")
    started = time.perf_counter_ns()
    with (directory / "stdout.log").open("xb") as stdout, (directory / "stderr.log").open("xb") as stderr:
        try:
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, preexec_fn=lambda: os.sched_setaffinity(0, {0}))
        except (OSError, subprocess.SubprocessError) as error:
            record.update(exit_code=None, spawn_error=str(error), cpu_seconds=None)
        else:
            _, status, usage = os.wait4(process.pid, 0)
            process.returncode = os.waitstatus_to_exitcode(status)
            record.update(exit_code=process.returncode, user_cpu_seconds=usage.ru_utime,
                system_cpu_seconds=usage.ru_stime, cpu_seconds=usage.ru_utime + usage.ru_stime,
                max_rss_kib=usage.ru_maxrss, major_faults=usage.ru_majflt, minor_faults=usage.ru_minflt)
    record["wall_ns"] = time.perf_counter_ns() - started
    for name in ["stdout.log", "stderr.log"]:
        record[name + "_sha256"] = sha(directory / name)
    result_path = directory / "result.json"
    if result_path.exists():
        record["result_sha256"] = sha(result_path)
        try:
            result = read(result_path)
        except (ValueError, UnicodeError) as error:
            record["result_parse_error"] = str(error)
        else:
            if not isinstance(result, dict):
                record["result_parse_error"] = "Native result must be a JSON object"
            else:
                record.update(qualified=result.get("qualified", False), head_digest=result.get("head_digest"))
    artifact = directory / "artifact.json"
    if artifact.exists():
        record["artifact_sha256"] = sha(artifact)
    if selected is not None:
        record["matches_selection"] = (record.get("head_digest") is not None
            and record.get("head_digest") == selected.get("head_digest")
            and record.get("artifact_sha256") == selected.get("artifact_sha256"))
    save_once(directory / "child-cost.json", record)
    with (args.out / "ALL_ATTEMPTS.jsonl").open("a") as ledger:
        ledger.write(json.dumps(record, sort_keys=True) + "\n")
        ledger.flush()
        os.fsync(ledger.fileno())
    print(json.dumps({key: record[key] for key in ["kind", "mode", "exit_code", "wall_ns", "cpu_seconds"]}), flush=True)
    return record


def qualification(args, protocol):
    if args.out.exists():
        raise RuntimeError("Qualification output must be a new directory; preserve every prior attempt")
    args.out.mkdir(parents=True)
    frozen = {"protocol_sha256": sha(HERE / "PROTOCOL.json"), "sources": sources(),
              "binary_sha256": sha(args.binary), "binary_bytes": args.binary.stat().st_size,
              "build_receipt_sha256": sha(args.build_receipt), "build_receipt": read(args.build_receipt),
              "base_commit": protocol["base_commit"], "original_directory": str(args.original),
              "platform": platform.platform(), "cpu_affinity": [0],
              "clock_resolution_seconds": time.get_clock_info("perf_counter").resolution,
              "supplemental_not_blind": True}
    save_once(args.out / "NATIVE_SOURCE.json", frozen)
    parent = args.original / "qualification/parent/artifact.json"
    entries = {}
    records = []
    for mode in ARMS:
        entries[mode] = child(args, mode, args.out / "qualification" / mode, "fit", parent, "qualification-fit")
        records.append(entries[mode])
    # This closes the supplemental selection, not a newly blind heldout dataset.
    save_once(args.out / "SELECTION.json", {"protocol_sha256": frozen["protocol_sha256"],
        "binary_sha256": frozen["binary_sha256"], "entries": entries, "supplemental_not_blind": True})
    records.append(child(args, "eval", args.out / "qualification/parent-evaluation", "all", parent, "shared-parent-evaluation"))
    for mode, entry in entries.items():
        if entry["exit_code"] == 0 and entry.get("qualified"):
            records.append(child(args, "eval", args.out / "qualification" / f"{mode}-evaluation", "all",
                  args.out / "qualification" / mode / "artifact.json", "qualification-evaluation"))
    save_once(args.out / "QUALIFICATION.json", records)
    verify_original(args.original, protocol)
    if sources() != frozen["sources"] or sha(args.binary) != frozen["binary_sha256"]:
        raise RuntimeError("Source or ELF changed during qualification; retained runs are invalid")
    bound_paths = [args.out / name for name in ["NATIVE_SOURCE.json", "SELECTION.json", "QUALIFICATION.json"]]
    bound_paths.extend(path for path in (args.out / "qualification").rglob("*") if path.is_file())
    save_once(args.out / "MEASUREMENT_BINDINGS.json", [{"path": str(path.relative_to(args.out)), "sha256": sha(path)}
        for path in sorted(bound_paths)])


def measurement(args, protocol):
    frozen = read(args.out / "NATIVE_SOURCE.json")
    if frozen["sources"] != sources() or frozen["binary_sha256"] != sha(args.binary) or frozen["build_receipt_sha256"] != sha(args.build_receipt):
        raise RuntimeError("Source, ELF or build receipt changed after qualification")
    verify_bindings(args.out)
    selection = read(args.out / "SELECTION.json")
    for mode, entry in selection["entries"].items():
        if entry.get("artifact_sha256") and sha(args.out / "qualification" / mode / "artifact.json") != entry["artifact_sha256"]:
            raise RuntimeError(f"Frozen {mode} candidate changed")
    series = args.out / "measurements"
    series.mkdir(exist_ok=False)
    parent = args.original / "qualification/parent/artifact.json"
    records = []
    for group, order in enumerate(protocol["timing"]["fixed_orders"], 1):
        for position, mode in enumerate(order, 1):
            record = child(args, mode, series / f"group-{group:02d}-{mode}", "all", parent, "measurement",
                group=group, position=position, selected=selection["entries"][mode])
            records.append(record)
    save_once(args.out / "MEASUREMENTS.json", records)
    verify_original(args.original, protocol)
    if sources() != frozen["sources"] or sha(args.binary) != frozen["binary_sha256"]:
        raise RuntimeError("Source or ELF changed during measurement; retained runs are invalid")
    save_once(args.out / "MEASUREMENT_COMPLETE.json", {"measurements_sha256": sha(args.out / "MEASUREMENTS.json"),
        "sources_unchanged": True, "binary_unchanged": True, "original_inputs_unchanged": True})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["qualification", "measurement"])
    for name in ["original", "binary", "out", "build-receipt"]:
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    for name in ["original", "binary", "out", "build_receipt"]:
        setattr(args, name, getattr(args, name).resolve())
    protocol = preflight(args)
    {"qualification": qualification, "measurement": measurement}[args.phase](args, protocol)


if __name__ == "__main__":
    main()
