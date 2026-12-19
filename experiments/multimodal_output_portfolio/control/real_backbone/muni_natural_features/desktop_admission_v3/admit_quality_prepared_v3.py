"""One parent-authoritative 120s admission; original 42 science/source files stay unchanged."""
import time
START = time.monotonic()

import argparse
import ctypes
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import traceback
import types

GUARD_SHA = "6397a269220e82a96c13f3370e44069345d9cbfd84180a582790134e68622779"
COMMON_SHA = "b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"
MANIFEST_SHA = "f7ca905a8426dfb62a4c67bd3c53350f7204048815bade98263ffa2d0075b00d"
SCIENCE_PINS = {
    "quality_contract.py": {
        "bytes": 5229,
        "sha256": "6b9c18660259272c0e3827f477b4c436e47bb923248ffdb75cafd00edae1a785",
        "git_blob": "3483f8f79bc9b66949f51962c85ebb1925ed2df7"
    },
    "quality_precision.py": {
        "bytes": 2143,
        "sha256": "72071aa8379a5b1c248a4a1a205a2f9261efc0e539baa04d54b0da6009cba8e0",
        "git_blob": "a922cbaa49f378fe6b356014df1ff012eab676c6"
    },
    "admit_quality.py": {
        "bytes": 9117,
        "sha256": "63bba8d04fa9d963be2349a9d5e4e2d8c88948283d985e57c0c43083d0c53efd",
        "git_blob": "d65f4da0313e9fc0fdf241923ed7e4c2cc5001d4"
    }
}
WALL, RESERVE, MIB = 120.0, 6.0, 1024 ** 2
OUTPUT_CAP, FINAL_CAP = 8 * MIB, 512 * 1024


def need(ok, message):
    if not ok:
        raise ValueError(message)


def raw_source(path, expected, cap=64 * 1024):
    path = Path(path)
    info = path.lstat()
    need(path.resolve() == path and stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
         and info.st_nlink == 1 and info.st_size <= cap, "Ordinary frozen admission source")
    with path.open("rb") as handle:
        raw = handle.read(cap + 1)
    after = path.lstat()
    need(len(raw) == info.st_size and (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
         and hashlib.sha256(raw).hexdigest() == expected, "Frozen admission source identity")
    return raw


def module_from_raw(name, path, raw, register=False):
    need(name not in sys.modules, "No preloaded replacement for frozen module")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    if register:
        sys.modules[name] = module
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


def load_modules(args):
    here = Path(__file__).resolve().parent
    own = raw_source(Path(__file__).resolve(), args.wrapper_sha256)
    guard_raw = raw_source(here / "preparation_guard_v3.py", GUARD_SHA)
    common_raw = raw_source(here / "preparation_runtime.py", COMMON_SHA)
    G = module_from_raw("natural_preparation_guard_v3", here / "preparation_guard_v3.py", guard_raw)
    R = module_from_raw("natural_preparation_runtime_v3", here / "preparation_runtime.py", common_raw)
    manifest = raw_source(here / "portable_manifest.json", MANIFEST_SHA)
    return G, R, {"admit_quality_prepared_v3.py": own, "preparation_guard_v3.py": guard_raw,
                  "preparation_runtime.py": common_raw, "portable_manifest.json": manifest}


def actual_host(R):
    need(sys.flags.isolated == 1 and sys.flags.optimize == 0 and sys.dont_write_bytecode,
         "Require -I -B optimization0")
    need(sys.platform == "linux" and platform.python_version() == "3.12.3"
         and Path(sys.prefix) == R.ROOT / "venv", "Actual admitted desktop Python/venv")
    observed = R.host(4 * 1024 ** 3)
    need(observed["memory_max"] == str(4 * 1024 ** 3)
         and observed["cpu_max"][0] == observed["cpu_max"][1], "Exact existing 4GiB/one-CPU cgroup")
    observed.update(python=platform.python_version(), prefix=sys.prefix,
                    isolated=sys.flags.isolated, optimize=sys.flags.optimize,
                    bytecode_writes_disabled=sys.dont_write_bytecode,
                    rlimit_cpu=list(resource.getrlimit(resource.RLIMIT_CPU)),
                    no_new_address_space_cap=True)
    return observed


def current_versions(G, legacy):
    actual = {name: importlib.metadata.version(name) for name in G.VERSIONS}
    need(actual == G.VERSIONS, "Current 14 installed distributions changed")
    prefix = G.ROOT / "venv"
    for name in G.VERSIONS:
        location = Path(importlib.metadata.distribution(name).locate_file("")).resolve()
        need(location.is_relative_to(prefix), "Distribution outside ordinary venv")
    packages = {}
    for key, module_name, legacy_key in (("torch", "torch", "torch"), ("torchvision", "torchvision", "torchvision"),
            ("numpy", "numpy", "numpy"), ("pillow", "PIL", "Pillow"), ("einops", "einops", "einops")):
        module = sys.modules[module_name]
        path = Path(module.__file__).resolve()
        need(path.is_relative_to(prefix) and str(path) == legacy["package_module_paths"][legacy_key]
             and legacy["package_versions"][legacy_key] == G.VERSIONS[key], "Current real import identity")
        packages[key] = {"version": actual[key], "path": str(path)}
    torch = sys.modules["torch"]
    need(torch.version.cuda is None and torch.get_num_threads() == torch.get_num_interop_threads() == 1,
         "Current CPU-only single-thread Torch")
    return {"versions": actual, "packages": packages, "torch_threads": 1, "torch_interop_threads": 1,
            "model_forwards": 0, "all_package_code_bytes_independently_rehashed": False}


def child(args, G, R):
    need(args.expected_parent > 1 and os.getppid() == args.expected_parent, "Expected live parent")
    libc = ctypes.CDLL(None, use_errno=True)
    need(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0 and os.getppid() == args.expected_parent,
         "Linux parent-death guardian")
    need(0 < args.remaining_seconds <= WALL - RESERVE, "Remaining admission duration")
    deadline = START + args.remaining_seconds
    out = G.ROOT / "admission_prepared_v3"
    state = {"schema": "muni-prepared-admission-child-v3", "complete": False,
             "original_admission_calls": 0, "model_forwards": 0, "errors": [],
             "remaining_seconds": args.remaining_seconds, "clock_scope": "child_local_duration_parent_authoritative"}
    try:
        state["host"] = actual_host(R)
        G.read(args.config, {"bytes": Path(args.config).stat().st_size, "sha256": args.config_sha256})
        modules = {}
        for name in ("quality_contract.py", "quality_precision.py", "admit_quality.py"):
            path = G.ROOT / "sources" / name
            modules[name] = G.read(path, SCIENCE_PINS[name])
        for name in ("quality_contract.py", "quality_precision.py"):
            module_from_raw(name[:-3], G.ROOT / "sources" / name, modules[name], register=True)
        admission = module_from_raw("frozen_original_admission_v3", G.ROOT / "sources/admit_quality.py",
                                    modules["admit_quality.py"])
        import torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        G.remaining(deadline)
        state["original_admission_calls"] = 1
        state["original_returncode"] = admission.main(types.SimpleNamespace(
            config=args.config, output=str(out / "original_admission.json")))
        need(state["original_returncode"] == 0, "Original frozen admission failed")
        legacy = G.strict_json(G.read(out / "original_admission.json"))
        state["actual_dependencies"] = current_versions(G, legacy)
        state["original_admission"] = G.identity(G.read(out / "original_admission.json"))
        G.remaining(deadline)
        state["complete"] = True
    except BaseException:
        state["errors"].append(traceback.format_exc())
    state["elapsed_seconds"] = time.monotonic() - START
    state["complete"] = state["complete"] and time.monotonic() <= deadline
    R.new_bytes(out / "child_runtime.json", R.json_bytes(state), FINAL_CAP)
    if time.monotonic() > deadline:
        state.update(complete=False, late_publication=True)
        raw = R.json_bytes(state)
        need(len(raw) <= FINAL_CAP, "Failed child receipt cap")
        (out / "child_runtime.json").write_bytes(raw)
    return 0 if state["complete"] else 4


def parent(args, G, R, sources):
    deadline, command_deadline = START + WALL, START + WALL - RESERVE
    here = Path(__file__).resolve().parent
    need(here == G.ROOT / "admission_inputs_v3", "New explicit preparation-input directory")
    need(Path(args.config) == here / "config.json", "Frozen explicit config path")
    out = G.ROOT / "admission_prepared_v3"
    out.mkdir(mode=0o700, parents=False)
    state = {"schema": "muni-prepared-admission-wrapper-v3", "complete": False, "errors": [],
             "whole_admission_seconds": 120, "child_cutoff_seconds": 114,
             "cleanup_within_reserved_seconds": 2, "publication_reserve_seconds": 4,
             "commands": [], "automatic_retry": False, "model_forwards": 0,
             "scientific_plan_count": 36, "original_sources_modified": False}
    report = {"schema": "muni-natural-feature-admission-v1", "complete": False,
              "quality_output_observed": False, "errors": []}
    evidence, config_raw = None, None
    try:
        state["host"] = actual_host(R)
        state["wrapper_source"] = R.identity(sources["admit_quality_prepared_v3.py"])
        state["original_admission_source"] = SCIENCE_PINS["admit_quality.py"]
        snapshot = out / "source_snapshot"
        snapshot.mkdir()
        for name, raw in sources.items():
            R.new_bytes(snapshot / name, raw)
        config_raw = G.read(args.config)
        need(G.identity(config_raw)["sha256"] == args.config_sha256, "Final config SHA")
        R.new_bytes(snapshot / "config.json", config_raw)
        evidence = G.verify(Path(args.config), args.config_sha256, here / "portable_manifest.json", command_deadline)
        R.new_bytes(out / "preparation_checks.json", R.json_bytes(evidence), FINAL_CAP)
        for name in ("tmp", "cache"):
            (out / name).mkdir()
        duration = command_deadline - time.monotonic()
        need(duration > 0, "No time remains for original admission")
        argv = [sys.executable, "-I", "-B", str(snapshot / "admit_quality_prepared_v3.py"),
                "--child", "--config", args.config, "--config-sha256", args.config_sha256,
                "--wrapper-sha256", args.wrapper_sha256, "--expected-parent", str(os.getpid()),
                "--remaining-seconds", str(duration)]
        R.command(argv, "original_admission", out, R.public_environment(out / "tmp", out / "cache"),
                  command_deadline, [out], state["commands"])
        child_report = G.strict_json(G.read(out / "child_runtime.json"))
        need(child_report["complete"] is True and child_report["errors"] == []
             and child_report["original_admission_calls"] == 1 and child_report["original_returncode"] == 0,
             "Exactly one successful original admission and current dependency check")
        report = G.strict_json(G.read(out / "original_admission.json"))
        need(G.identity(G.read(out / "original_admission.json")) == child_report["original_admission"],
             "Original child receipt identity")
        G.check_after(evidence, report, deadline)
        state["child_runtime"] = child_report
        state["preparation_checks"] = G.identity(G.read(out / "preparation_checks.json"))
        state["current_preparation_sources"] = {name: R.identity(raw) for name, raw in sources.items()}
        descriptors = list(report["source_files"]) + evidence["checked_files"]
        descriptors += [G.descriptor(here / name, raw) for name, raw in sources.items()]
        descriptors += [G.descriptor(out / name, G.read(out / name))
                        for name in ("preparation_checks.json", "child_runtime.json", "original_admission.json")]
        unique = {}
        for row in descriptors:
            if row["path"] in unique:
                need(all(unique[row["path"]][k] == row[k] for k in ("bytes", "sha256")), "Conflicting source descriptor")
            else:
                unique[row["path"]] = row
        report["source_files"] = list(unique.values())
        report["admission_compatibility"] = "Original schema retained; V3 wrapper is the actual final admission producer"
        state["complete"] = True
    except BaseException:
        state["errors"].append(traceback.format_exc())
    try:
        for name, raw in sources.items():
            need(G.read(here / name) == raw, "Admission source changed")
            copied = out / "source_snapshot" / name
            if copied.exists():
                need(G.read(copied) == raw, "Admission source snapshot changed")
        if config_raw is not None:
            need(G.read(out / "source_snapshot/config.json") == config_raw, "Frozen config snapshot changed")
        state["retained_bytes_before_final"] = R.tree_bytes([out])
        need(state["retained_bytes_before_final"] <= OUTPUT_CAP - FINAL_CAP, "Final admission space reservation")
    except BaseException:
        state["complete"] = False
        state["errors"].append(traceback.format_exc())
    state["elapsed_before_final_seconds"] = time.monotonic() - START
    state["parent_cpu_seconds"] = time.process_time()
    state["parent_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    state["complete"] = state["complete"] and time.monotonic() <= deadline
    report["complete"] = state["complete"]
    report["errors"] = list(report.get("errors", [])) + state["errors"]
    report["admission_wrapper"] = state
    final = out / "admission.json"
    raw = R.json_bytes(report)
    R.new_bytes(final, raw, FINAL_CAP)
    print(json.dumps({"complete": report["complete"], "admission": str(final),
                      "identity": G.identity(raw), "elapsed_seconds": time.monotonic() - START}), flush=True)
    final_retained_bytes = R.tree_bytes([out])
    if final_retained_bytes > OUTPUT_CAP or time.monotonic() > deadline:
        state.update(complete=False, late_publication_or_space_failure=True)
        report["complete"] = False
        raw = R.json_bytes(report)
        need(len(raw) <= FINAL_CAP, "Failure-only final admission cap")
        final.write_bytes(raw)
    return 0 if report["complete"] else 4


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--config-sha256", required=True)
    parser.add_argument("--wrapper-sha256", required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--expected-parent", type=int, default=0)
    parser.add_argument("--remaining-seconds", type=float, default=0)
    args = parser.parse_args()
    G, R, sources = load_modules(args)
    return child(args, G, R) if args.child else parent(args, G, R, sources)


if __name__ == "__main__":
    raise SystemExit(main())
