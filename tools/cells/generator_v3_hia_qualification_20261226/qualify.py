#!/usr/bin/env python3
"""Compare actual Rust output with a host generator invoking the exact HIA ELF."""
import argparse
from collections import Counter
import ctypes
import faulthandler
import fcntl
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
from canonical import scalar_oracle
from host_generator import empty_result, error, run_case


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sealed_image(path, expected):
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("qualification requires Linux x86_64")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW), "rb") as source:
        data = source.read(32 * 1024 * 1024 + 1)
    if not 64 <= len(data) <= 32 * 1024 * 1024 or sha(data) != expected:
        raise ValueError("image digest/size mismatch")
    if data[:7] != b"\x7fELF\x02\x01\x01" or struct.unpack_from("<HH", data, 16) != (3, 62):
        raise ValueError("expected ELF64 little-endian x86_64 shared object")
    fd = os.memfd_create("generator-q32-image", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    with os.fdopen(os.dup(fd), "wb") as target:
        target.write(data)
    fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
    seals = fcntl.fcntl(fd, getattr(fcntl, "F_GET_SEALS", 1034))
    if seals & 15 != 15:
        os.close(fd)
        raise RuntimeError("image seals not retained")
    return fd, seals


def native_child(fd, case, result_path, trace_path, connection):
    try:
        faulthandler.disable()
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024,) * 2)
        signal.signal(signal.SIGABRT, signal.SIG_DFL)
        library = ctypes.CDLL(f"/proc/self/fd/{fd}", mode=os.RTLD_LOCAL | os.RTLD_NOW)
        delta = library.plasticity_delta
        delta.argtypes, delta.restype = [ctypes.c_int64] * 6, ctypes.c_int64
        connection.send({"stage": "ready"})
        with trace_path.open("xb", buffering=0) as trace:
            count = 0

            def invoke(arguments):
                nonlocal count
                trace.write(encoded({"stage": "invoking", "index": count, "arguments": list(map(str, arguments))}))
                observed = int(delta(*arguments))
                trace.write(encoded({"stage": "returned", "index": count, "value": str(observed)}))
                count += 1
                return observed

            result = run_case(case, invoke)
        result_path.write_bytes(encoded(result))
        connection.send({"stage": "complete", "native_calls_returned": count})
    except BaseException as exc:
        connection.send({"stage": "error", "message": repr(exc)[:1600]})
        raise SystemExit(2)
    finally:
        connection.close()


def run_native(context, fd, case, directory, index, deadline):
    result_path, trace_path = directory / f"{index:03}.json", directory / f"{index:03}.jsonl"
    receive, send = context.Pipe(duplex=False)
    child = context.Process(target=native_child, args=(fd, case, result_path, trace_path, send))
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("whole qualification exceeded 120 second wall budget")
    child.start(); send.close()
    child.join(min(12, remaining))
    if child.is_alive():
        child.kill(); child.join()
        receive.close()
        raise TimeoutError("task-owned profile child exceeded wall budget")
    messages = []
    try:
        while receive.poll():
            messages.append(receive.recv())
    except EOFError:
        pass
    finally:
        receive.close()
    trace_bytes = trace_path.read_bytes() if trace_path.exists() else b""
    events = [json.loads(line) for line in trace_bytes.splitlines()]
    pending, returns, traps = None, 0, 0
    for event in events:
        if event["stage"] == "invoking":
            if pending is not None or event["index"] != returns:
                raise RuntimeError("invalid native invocation trace")
            pending = list(map(int, event["arguments"]))
        elif event["stage"] == "returned":
            if pending is None or event["index"] != returns or int(event["value"]) != scalar_oracle(pending):
                raise RuntimeError("native value/trace differs from exact scalar diagnostic")
            pending, returns = None, returns + 1
        else:
            raise RuntimeError("unknown native trace stage")
    if child.exitcode == -signal.SIGABRT and messages == [{"stage": "ready"}] and pending is not None:
        try:
            scalar_oracle(pending)
        except OverflowError:
            traps = 1
        else:
            raise RuntimeError("native SIGABRT without an expected sequential overflow")
        result = {**empty_result(case["name"]), "generation": error("Arithmetic")}
    elif child.exitcode == 0 and pending is None and messages == [{"stage": "ready"}, {"stage": "complete", "native_calls_returned": returns}]:
        result = json.loads(result_path.read_bytes())
    else:
        raise RuntimeError(str(dict(exit_code=child.exitcode, messages=messages, pending=pending)))
    return result, dict(child_exit_code=child.exitcode, native_returns=returns, native_sigabrt=traps,
                        trace_sha256=sha(trace_bytes), trace_bytes=len(trace_bytes))


def main():
    parser = argparse.ArgumentParser()
    for argument in ["image", "profiles", "reference", "out"]:
        parser.add_argument("--" + argument, type=Path, required=True)
    for argument in ["image-sha256", "reference-sha256", "rust-executable-sha256"]:
        parser.add_argument("--" + argument, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("report path must be new")
    source, reference_bytes = args.profiles.read_bytes(), args.reference.read_bytes()
    if len(source) > 16 * 1024 * 1024 or len(reference_bytes) > 32 * 1024 * 1024:
        raise ValueError("input size budget exceeded")
    workload, reference = json.loads(source), json.loads(reference_bytes)
    if workload["schema"] != "hepta.generator-v3.profiles.v1" or not 1 <= len(workload["cases"]) <= 256:
        raise ValueError("bounded semantic profiles required")
    if (sha(reference_bytes) != args.reference_sha256 or reference["schema"] != "hepta.generator-v3.rust-reference.v1"
            or reference["input_sha256"] != sha(source) or reference["executable_sha256"] != args.rust_executable_sha256
            or reference["actual_rust_generator_invoked"] is not True):
        raise ValueError("reference identity mismatch")
    if [c["name"] for c in workload["cases"]] != [c["name"] for c in reference["cases"]]:
        raise ValueError("reference cases differ")
    fd, seals = sealed_image(args.image, args.image_sha256)
    directory = args.out.parent / (args.out.stem + "_traces")
    directory.mkdir(exist_ok=False)
    results, summaries = [], []
    totals = Counter(native_returns=0, native_sigabrt=0)
    context, deadline = multiprocessing.get_context("fork"), time.monotonic() + 120
    try:
        for index, (case, expected) in enumerate(zip(workload["cases"], reference["cases"], strict=True)):
            try:
                actual, native = run_native(context, fd, case, directory, index, deadline)
                matched = actual == expected
                summary = dict(name=case["name"], matched=matched, **native,
                               actual_sha256=sha(encoded(actual)), expected_sha256=sha(encoded(expected)),
                               generation=actual["generation"]["status"], coverage=actual["coverage"]["status"])
                totals.update({key: native[key] for key in ["native_returns", "native_sigabrt"]})
                if not matched:
                    summary["mismatch_fields"] = [key for key in actual.keys() | expected.keys() if actual.get(key) != expected.get(key)]
                results.append(actual)
            except Exception as exc:
                summary = dict(name=case["name"], matched=False, infrastructure_error=repr(exc))
                results.append(None)
            summaries.append(summary)
    finally:
        os.close(fd)
    by_name = {r["name"]: r for r in results if r is not None}
    relations = []
    for group in workload.get("metamorphic_equal_except_name", []):
        comparable = [{k: v for k, v in by_name[name].items() if k != "name"} for name in group if name in by_name]
        relations.append(dict(cases=group, matched=len(comparable) == len(group) and all(x == comparable[0] for x in comparable)))
    status = "passed" if all(s["matched"] for s in summaries) and all(r["matched"] for r in relations) else "failed"
    root = Path(__file__).resolve().parent
    host_path = args.out.with_name(args.out.stem + "_host_results.json")
    host_path.write_bytes(encoded({"schema": "hepta.generator-v3.host-hia-results.v1", "cases": results}))
    report = dict(schema="hepta.generator-v3.differential-qualification.v1", status=status,
                  profiles_sha256=sha(source), rust_reference_sha256=sha(reference_bytes),
                  rust_executable_sha256=args.rust_executable_sha256, image_sha256=args.image_sha256,
                  seals_required=15, seals_observed=seals, profile_count=len(summaries),
                  matched_profiles=sum(s["matched"] for s in summaries), **totals,
                  host_source_sha256={name: sha((root / name).read_bytes()) for name in ["canonical.py", "host_generator.py", "qualify.py"]},
                  host_results_sha256=sha(host_path.read_bytes()), cases=summaries, metamorphic_relations=relations,
                  scope="Host policy/canonicalization/trust/hashes/coverage + actual HIA delta vs actual Rust public APIs.",
                  limitations=["Finite profile qualification, not all-input generator equivalence.",
                               "SIGABRT identifies a native abort; it does not identify an internal trap cause.",
                               "No production integration, learning, performance, selection or RSI authority is established."])
    with args.out.open("xb") as output:
        output.write(json.dumps(report, indent=2).encode() + b"\n")
    print(json.dumps({key: report[key] for key in ["status", "profile_count", "matched_profiles", "native_returns", "native_sigabrt"]}))
    raise SystemExit(0 if status == "passed" else 1)


if __name__ == "__main__":
    main()
