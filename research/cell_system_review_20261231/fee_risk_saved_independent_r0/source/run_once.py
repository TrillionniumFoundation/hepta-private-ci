"""Single-process, bounded, saved-file-only review runner. No subprocesses."""
import argparse
import encodings.cp437
import fractions
import hashlib
import importlib.util
import json
import locale
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile

MIB = 1 << 20
JSON_CAP, OUTPUT_CAP, ZIP_CAP = 8*MIB, 24*MIB, 48*MIB

def require(ok, message):
    if type(ok) is not bool or not ok:
        raise ValueError(message)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")

def strict_json(raw):
    def pairs(values):
        out = {}
        for k, v in values:
            require(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    def reject(value):
        raise ValueError("nonfinite JSON constant: " + value)
    def finite(value):
        x = float(value)
        require(math.isfinite(x), "nonfinite JSON number")
        return x
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_constant=reject, parse_float=finite)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_regular(path, cap):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and not path.is_symlink() and s.st_nlink == 1 and 0 <= s.st_size <= cap,
            "ordinary exclusive bounded file required: " + path.name)
    with path.open("rb") as f:
        raw = f.read(cap+1)
    require(len(raw) == s.st_size and len(raw) <= cap, "file length changed")
    return raw

def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write_new(path, value, cap=JSON_CAP):
    raw = canonical(value) + b"\n"
    require(len(raw) <= cap, "JSON file cap")
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return identity(raw)

def pin(path, expected, cap=16*MIB):
    raw = read_regular(path, cap)
    require(identity(raw) == expected, "file identity mismatch: " + path.name)
    return raw

def runtime_snapshot(excluded):
    files = {}
    modules = {}
    for name, module in sorted(sys.modules.items()):
        actual = getattr(module, "__file__", None)
        if actual is None:
            continue
        path = Path(actual).resolve()
        if str(path) in excluded:
            continue
        paths = [path]
        cached = getattr(module, "__cached__", None)
        if cached is not None and Path(cached).is_file():
            paths.append(Path(cached).resolve())
        modules[name] = [str(p) for p in paths]
        for p in paths:
            require(p.is_file(), "runtime module missing")
            files[str(p)] = identity(p.read_bytes())
    mapped = {}
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[5].startswith("/"):
            p = Path(fields[5])
            require(p.is_absolute() and p.is_file() and not fields[5].endswith(" (deleted)"), "unavailable mapped file")
            mapped[str(p.resolve())] = identity(p.read_bytes())
    binary = Path(sys.executable).resolve()
    return {"schema": "hepta.fee-risk-independent.runtime.r0",
            "python_version": sys.version, "implementation": platform.python_implementation(),
            "python_binary": {"path": str(binary), **identity(binary.read_bytes())},
            "system": platform.system(), "machine": platform.machine(), "byteorder": sys.byteorder,
            "isolated": sys.flags.isolated, "no_site": sys.flags.no_site, "no_bytecode": sys.dont_write_bytecode,
            "affinity": sorted(os.sched_getaffinity(0)), "runtime_modules": modules,
            "runtime_files": files, "mapped_files": mapped}

def set_limits(cpu_soft, cpu_hard, wall, address_bytes):
    for sig in (signal.SIGALRM, signal.SIGXCPU):
        signal.signal(sig, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_soft, cpu_hard))
    resource.setrlimit(resource.RLIMIT_AS, (address_bytes, address_bytes))
    resource.setrlimit(resource.RLIMIT_FSIZE, (ZIP_CAP, ZIP_CAP))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.setitimer(signal.ITIMER_REAL, wall)

def closed_files(root, expected):
    actual = []
    for p in sorted(root.iterdir()):
        require(p.is_file() and not p.is_symlink(), "unexpected directory or symlink")
        actual.append(p.name)
    require(actual == sorted(expected), "closed file namespace changed")

def verify_source_inputs(root, protocol):
    source_rows = protocol["source_files"]
    input_rows = {**protocol["primary_inputs"], **protocol["transport_inputs"]}
    require(set(source_rows) == {"exact_core.py", "review_saved.py", "run_once.py"}, "three frozen sources")
    require(len(protocol["primary_inputs"]) == 12 and len(protocol["transport_inputs"]) == 3, "frozen input dimensions")
    require(len(input_rows) == 15, "input sets must be disjoint")
    closed_files(root/"source", source_rows)
    closed_files(root/"inputs", input_rows)
    for name, expected in source_rows.items():
        pin(root/"source"/name, expected)
    for name, expected in input_rows.items():
        pin(root/"inputs"/name, expected)

def load_new_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "new module specification")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def package(root, output, protocol, environment_path, output_names):
    rows = {}
    payloads = []
    for directory, mapping in (("source", protocol["source_files"]),
                               ("inputs", {**protocol["primary_inputs"], **protocol["transport_inputs"]})):
        for name, expected in sorted(mapping.items()):
            raw = pin(root/directory/name, expected)
            payloads.append((directory+"/"+name, raw))
    payloads.append(("PROTOCOL_R0.json", read_regular(root/"PROTOCOL_R0.json", MIB)))
    payloads.append(("FROZEN_ENVIRONMENT.private.json", read_regular(environment_path, MIB)))
    for name in sorted(output_names):
        payloads.append(("outputs/"+name, read_regular(output/name, JSON_CAP)))
    require(len(payloads) < 63 and len({name for name, _ in payloads}) == len(payloads), "archive names")
    require(all(len(name.encode()) <= 160 for name, _ in payloads), "archive filename cap")
    require(sum(len(raw) for _, raw in payloads) + MIB <= ZIP_CAP, "uncompressed custody upper bound")
    for name, raw in payloads:
        rows[name] = identity(raw)
    index = canonical({"schema": "hepta.fee-risk-independent.archive-index.r0", "files": rows}) + b"\n"
    archive = output/"CLOSED_RAW.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, raw in payloads:
            z.writestr(name, raw)
        z.writestr("MANIFEST.json", index)
    with archive.open("rb") as f:
        os.fsync(f.fileno())
    require(archive.stat().st_size <= ZIP_CAP, "archive stored-byte cap")
    with zipfile.ZipFile(archive) as z:
        require(z.namelist() == [name for name, _ in payloads]+["MANIFEST.json"] and z.testzip() is None, "archive names/CRC")
        require(z.read("MANIFEST.json") == index, "archive index bytes")
        for name, expected in rows.items():
            require(identity(z.read(name)) == expected, "archive complete payload readback")
    return {"identity": identity(read_regular(archive, ZIP_CAP)), "members": len(rows)+1,
            "hashed_payloads": len(rows), "crc_and_all_payload_hashes": True}

def run(args):
    started = time.monotonic()
    set_limits(60, 65, 90, 512*MIB)
    root = args.root.resolve(strict=True)
    output = args.output.absolute()
    require(output.parent.is_dir() and not output.exists(), "create-only output directory")
    free = os.statvfs(output.parent)
    require(free.f_bavail*free.f_frsize >= 128*MIB, "128 MiB free-space guard")
    output.mkdir(mode=0o700)
    fsync_dir(output.parent)
    stage = "preflight"
    names = []
    try:
        raw_protocol = read_regular(root/"PROTOCOL_R0.json", MIB)
        require(hashlib.sha256(raw_protocol).hexdigest() == args.protocol_sha256, "protocol identity")
        protocol = strict_json(raw_protocol)
        require(protocol["schema"] == "hepta.fee-risk-saved-independent-review.protocol.r0" and
                protocol["scientific_execution_authorized"] is False, "source contract is not execution authorization")
        verify_source_inputs(root, protocol)
        own = {str((root/"source"/n).resolve()) for n in protocol["source_files"]}
        environment_raw = pin(args.environment.resolve(strict=True),
                              {"bytes": args.environment_bytes, "sha256": args.environment_sha256}, MIB)
        environment = strict_json(environment_raw)
        before = runtime_snapshot(own)
        require(canonical(before) == canonical(environment), "exact runtime environment before")
        intent = {"schema": "hepta.fee-risk-independent.intent.r0", "argv": sys.argv,
                  "protocol": identity(raw_protocol), "environment": identity(environment_raw),
                  "resources": {"CPU_soft": 60, "CPU_hard": 65, "wall_alarm": 90, "AS": 512*MIB},
                  "children_created": 0, "no_original_module_imports": True}
        write_new(output/"INTENT.private.json", intent)
        names.append("INTENT.private.json")
        stage = "saved_data_review"
        core = load_new_module("_fee_independent_exact_core", root/"source"/"exact_core.py")
        reviewer = load_new_module("_fee_independent_review_saved", root/"source"/"review_saved.py")
        data = {n: core.strict_json(pin(root/"inputs"/n, expected))
                for n, expected in protocol["primary_inputs"].items() if n.endswith(".json")}
        answers = reviewer.review(data, protocol["primary_inputs"], core)
        require(set(answers) == {"RESULT_R0.json", "ACTION_CERTIFICATES_R0.json",
                                "POLICY_WEALTH_REVIEW_R0.json", "ADJACENT_ROBUSTNESS_R0.json"}, "all four outputs")
        stage = "post_review_guards"
        verify_source_inputs(root, protocol)
        after = runtime_snapshot(own)
        require(canonical(after) == canonical(environment), "exact runtime environment after")
        require(read_regular(root/"PROTOCOL_R0.json", MIB) == raw_protocol and
                read_regular(args.environment.resolve(strict=True), MIB) == environment_raw, "protocol/environment unchanged")
        elapsed = time.monotonic()-started
        use = resource.getrusage(resource.RUSAGE_SELF)
        answers["RESULT_R0.json"]["execution_observation"] = {
            "internal_review_and_preflight_wall_seconds": elapsed,
            "CPU_user_seconds": use.ru_utime, "CPU_system_seconds": use.ru_stime,
            "maxrss_native_unit": use.ru_maxrss, "system": platform.system(),
            "source_and_environment_before_after_equal": True,
            "whole_attempt_success_requires_archive_custody_and_original_outer_exit0": True}
        rendered = {n: canonical(v)+b"\n" for n, v in answers.items()}
        require(all(len(v) <= JSON_CAP for v in rendered.values()) and
                sum(map(len, rendered.values())) <= OUTPUT_CAP, "per-file/combined scientific JSON caps")
        identities = {}
        stage = "write_results"
        for name in sorted(answers):
            identities[name] = write_new(output/name, answers[name])
            names.append(name)
        final = {"schema": "hepta.fee-risk-independent.final.r0", "status": "passed_saved_data_review",
                 "checks": answers["RESULT_R0.json"]["checks"], "result_files": identities,
                 "source_before_after_equal": True, "environment_before_after_equal": True,
                 "new_samples": 0, "new_fits": 0, "HIA_calls": 0, "owner_adoptions": 0,
                 "archive_custody_and_original_outer_exit0_still_required": True}
        write_new(output/"FINAL.json", final)
        names.append("FINAL.json")
        for name in names:
            with (output/name).open("rb") as f:
                os.fsync(f.fileno())
        fsync_dir(output)
        stage = "archive_custody"
        custody = package(root, output, protocol, args.environment.resolve(strict=True), names)
        custody["wall_including_archive_readback_seconds"] = time.monotonic()-started
        custody["original_tool_exit0_still_required"] = True
        write_new(output/"CUSTODY_RESULT.json", custody)
        fsync_dir(output)
        verify_source_inputs(root, protocol)
        require(canonical(runtime_snapshot(own)) == canonical(environment), "post-archive runtime identity")
        require(read_regular(root/"PROTOCOL_R0.json", MIB) == raw_protocol and
                read_regular(args.environment.resolve(strict=True), MIB) == environment_raw, "final input identity")
        require(time.monotonic()-started < 90, "full attempt wall budget")
        print(json.dumps({"status": "passed_saved_data_review", "checks": final["checks"],
                          "archive": custody["identity"], "new_scientific_calls": 0}, sort_keys=True))
        return 0
    except BaseException as error:
        try:
            write_new(output/"FAILURE.json", {"schema": "hepta.fee-risk-independent.failure.r0",
                      "stage": stage, "type": type(error).__name__, "message": str(error),
                      "traceback": traceback.format_exc(), "wall_seconds": time.monotonic()-started,
                      "partial_outputs_preserved": True, "successful_qualification": False})
            fsync_dir(output)
        except BaseException:
            pass
        raise

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", type=Path)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--protocol-sha256")
    parser.add_argument("--environment", type=Path)
    parser.add_argument("--environment-bytes", type=int)
    parser.add_argument("--environment-sha256")
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode is True,
            "fresh -I -S -B Python is required")
    if args.probe is not None:
        require(all(getattr(args, n) is None for n in
                    ("root", "output", "protocol_sha256", "environment", "environment_bytes", "environment_sha256")),
                "probe mode has no candidate or input arguments")
        set_limits(5, 6, 10, 256*MIB)
        value = runtime_snapshot({str(Path(__file__).resolve())})
        observed = write_new(args.probe, value)
        fsync_dir(args.probe.parent)
        print(json.dumps({"probe": observed, "candidate_imports": 0, "scientific_calls": 0}, sort_keys=True))
        return 0
    require(all(getattr(args, n) is not None for n in
                ("root", "output", "protocol_sha256", "environment", "environment_bytes", "environment_sha256")),
            "all explicit review bindings required")
    return run(args)

if __name__ == "__main__":
    raise SystemExit(main())
