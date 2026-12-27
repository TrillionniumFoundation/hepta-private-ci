"""Qualify exact HIA ELF bytes in bounded children against the integer oracle."""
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
import random
import resource
import signal
import struct
import sys
import time
from prepare import MIN, MAX, S, outcome, plasticity_delta, q32_mul

SEED, EXTRA_CALLS = 2026122601, 10_000
ORACLES = {"q32_mul": q32_mul, "plasticity_delta": plasticity_delta}
# Linux UAPI: linux/fcntl.h and asm-generic/fcntl.h (also glibc fcntl-linux.h).
# F_LINUX_SPECIFIC_BASE=1024; SEAL, SHRINK, GROW, WRITE have bits 1, 2, 4, 8.
ADD_SEALS = getattr(fcntl, "F_ADD_SEALS", 1033)
GET_SEALS = getattr(fcntl, "F_GET_SEALS", 1034)
REQUIRED_SEALS = 0x000F


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def sealed_image(path, expected):
    if sys.platform != "linux" or platform.machine() not in ("x86_64", "AMD64"):
        raise ValueError("Linux x86-64 host required")
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("expected image SHA256 must be 64 lowercase hexadecimal characters")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW), "rb") as source:
        data = source.read(32 * 1024 * 1024 + 1)
    if not 64 <= len(data) <= 32 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("image size or exact SHA256 differs")
    if data[:7] != b"\x7fELF\x02\x01\x01" or struct.unpack_from("<HH", data, 16) != (3, 62):
        raise ValueError("ELF64 little-endian x86-64 shared image required")
    fd = os.memfd_create("q32-qualified-image", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    with os.fdopen(os.dup(fd), "wb") as target:
        target.write(data)
    try:
        fcntl.fcntl(fd, ADD_SEALS, REQUIRED_SEALS)
        if fcntl.fcntl(fd, GET_SEALS) & REQUIRED_SEALS != REQUIRED_SEALS:
            raise RuntimeError("kernel did not retain every required image seal")
    except BaseException:
        os.close(fd)
        raise
    return fd


def supplemental():
    rng, records = random.Random(SEED), []
    for index in range(EXTRA_CALLS):
        for _ in range(32):
            large = rng.choice((MIN, MAX)) if index % 64 == 0 else rng.randint(MIN, MAX)
            if index % 2 == 0:
                small = rng.choice((-S, -1, 0, 1, S)) if index % 32 == 0 else rng.randint(-S, S)
                name, label = "q32_mul", "full_range_by_q32_small"
                arguments = [large, small] if index % 4 == 0 else [small, large]
            else:
                slot = (index // 2) % 4
                name, label = "plasticity_delta", f"large_factor_at_{slot}"
                arguments = [rng.randint(-S, S) for _ in range(4)]
                arguments[slot] = large
                arguments += sorted((rng.randint(MIN, MAX), rng.randint(MIN, MAX)))
            expected, _ = outcome(ORACLES[name], arguments)
            if expected["status"] == "returned":
                records.append(dict(function=name, arguments=arguments, expected=expected, label=label))
                break
        else:
            raise RuntimeError("supplemental rejection budget exhausted")
    return records


def native_child(fd, records, trap, connection):
    try:
        faulthandler.disable()
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
        signal.signal(signal.SIGABRT, signal.SIG_DFL)
        library = ctypes.CDLL(f"/proc/self/fd/{fd}", mode=os.RTLD_LOCAL | os.RTLD_NOW)
        functions = {}
        for name, arity in (("q32_mul", 2), ("plasticity_delta", 6)):
            function = getattr(library, name)
            function.argtypes, function.restype = [ctypes.c_int64] * arity, ctypes.c_int64
            functions[name] = function
        connection.send({"stage": "invoking"})
        trace, counts, ranges = hashlib.sha256(), Counter(), {}
        for index, case in enumerate(records):
            observed = int(functions[case["function"]](*case["arguments"]))
            if trap:
                raise AssertionError(f"expected abort, returned {observed}")
            if [observed] != case["expected"]["values"]:
                raise AssertionError(str(dict(index=index, case=case, observed=observed)))
            trace.update(encoded(dict(index=index, function=case["function"],
                                      arguments=case["arguments"], observed=observed, label=case["label"])))
            counts[case["label"]] += 1
            previous = ranges.get(case["function"], [observed, observed])
            ranges[case["function"]] = [min(previous[0], observed), max(previous[1], observed)]
        connection.send(dict(stage="complete", calls=len(records), trace_sha256=trace.hexdigest(),
                             label_counts=dict(counts), observed_ranges=ranges, mismatches=0))
    except BaseException as error:
        connection.send(dict(stage="error", message=repr(error)[:2000]))
        raise SystemExit(2)
    finally:
        connection.close()


def run_child(context, fd, records, trap, deadline):
    receive, send = context.Pipe(duplex=False)
    child = context.Process(target=native_child, args=(fd, records, trap, send))
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("whole qualification wall budget exhausted")
    child.start()
    send.close()
    child.join(min(10, remaining))
    if child.is_alive():
        child.kill()
        child.join()
        receive.close()
        raise TimeoutError("task-owned native child exceeded wall budget")
    messages = []
    try:
        while receive.poll():
            messages.append(receive.recv())
    except EOFError:
        pass
    finally:
        receive.close()
    if trap:
        if child.exitcode != -signal.SIGABRT or messages != [{"stage": "invoking"}]:
            raise RuntimeError(str(dict(exitcode=child.exitcode, messages=messages)))
        return dict(status="aborted", signal="SIGABRT")
    if child.exitcode != 0 or len(messages) != 2 or messages[-1].get("stage") != "complete":
        raise RuntimeError(str(dict(exitcode=child.exitcode, messages=messages)))
    return messages[-1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--workload", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="new JSON report path")
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError("output report already exists")
    fd = sealed_image(args.image, args.expected_sha256)
    workload_bytes = args.workload.read_bytes()
    workload = json.loads(workload_bytes)
    if workload.get("schema") != "hepta.hia.agent.workload.v1" or not 1 <= len(workload["cases"]) <= 512:
        raise ValueError("bounded frozen HIA workload required")
    returning, trapping = [], []
    for index, case in enumerate(workload["cases"]):
        name, arguments = case["function"], case["arguments"]
        if name not in ORACLES or len(arguments) != (2 if name == "q32_mul" else 6):
            raise ValueError("unexpected scalar function or arity")
        expected, code = outcome(ORACLES[name], arguments)
        if expected != case["expected"]:
            raise ValueError(f"frozen expectation disagrees with oracle at {index}")
        record = dict(case, label="frozen", case_index=index, oracle_trap=code)
        (returning if code is None else trapping).append(record)
    extra, context = supplemental(), multiprocessing.get_context("fork")
    report = dict(schema="hepta.cells.q32.native-qualification.v1", status="running", complete=False,
                  image_sha256=args.expected_sha256, workload_sha256=hashlib.sha256(workload_bytes).hexdigest(),
                  qualifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  oracle_sha256=hashlib.sha256(Path(__file__).with_name("prepare.py").read_bytes()).hexdigest(),
                  host=dict(platform=platform.platform(), python=sys.version), random_seed=SEED,
                  supplemental_input_sha256=hashlib.sha256(encoded(extra)).hexdigest(),
                  workload_cases=len(workload["cases"]), supplemental_calls=EXTRA_CALLS,
                  native_code_executed=None, returned=None, trap_cases=[],
                  trap_observation="SIGABRT after export invocation; distinct native trap codes not observable",
                  frozen_image="sealed memfd copied from SHA256-verified ELF bytes",
                  required_image_seals=REQUIRED_SEALS, image_seals_readback=fcntl.fcntl(fd, GET_SEALS),
                  wall_budget_seconds=90,
                  native_refinement_proved=False, performance_comparison=False, training=False, adoption=False)
    deadline = time.monotonic() + 90
    try:
        report["returned"] = run_child(context, fd, returning + extra, False, deadline)
        report["native_code_executed"] = True
        for case in trapping:
            observation = run_child(context, fd, [case], True, deadline)
            report["trap_cases"].append(dict(case_index=case["case_index"],
                                               oracle_trap=case["oracle_trap"], **observation))
        report.update(status="passed", complete=True, frozen_cases_passed=len(workload["cases"]),
                      returned_cases_passed=len(returning), trap_cases_passed=len(trapping))
    except Exception as error:
        report.update(status="failed", failure=repr(error))
    finally:
        os.close(fd)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("xb") as output:
        output.write(encoded(report))
    print(json.dumps(dict(status=report["status"], complete=report["complete"], report=str(args.out))))
    if not report["complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
