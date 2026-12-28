"""Actual native calls, durable raw returns and independent real-value checks."""
import argparse
import ctypes
import fcntl
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess
import sys
import time

import mpmath as mp

from core import INPUT_Q, MAX_WORD, Q, SYMBOL, oracle


def pin(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, item):
    raw = (json.dumps(item, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def load_native(path, expected):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("Linux x86-64 is required")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("native image identity differs")
    fd = os.memfd_create("hcsn-exp-qualified", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        view = memoryview(raw)
        while view:
            count = os.write(fd, view)
            if count <= 0:
                raise OSError("native image write made no progress")
            view = view[count:]
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, 15)
        if fcntl.fcntl(fd, fcntl.F_GET_SEALS) & 15 != 15:
            raise RuntimeError("native image is not sealed")
        library = ctypes.CDLL("/proc/self/fd/" + str(fd))
        function = getattr(library, SYMBOL)
        function.argtypes = [ctypes.c_uint64]
        function.restype = ctypes.c_uint64
        return fd, library, function
    except BaseException:
        os.close(fd)
        raise


def inputs():
    words = {MAX_WORD * i // 4096 for i in range(4097)} | set(range(513))
    words |= {2 ** k + d for k in range(29) for d in (-1, 0, 1)
              if 0 <= 2 ** k + d <= MAX_WORD}
    generator = random.Random(20261228)
    words.update(generator.randrange(MAX_WORD + 1) for _ in range(2048))
    return sorted(words)


def rational_reference(word, degree):
    y = Fraction(word, Q)
    # Independent factorial sum, rather than the kernel's nested arithmetic.
    polynomial = sum(((-y) ** k / math.factorial(k) for k in range(degree + 1)), Fraction())
    return polynomial ** 64


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--native", required=True)
    ap.add_argument("--sha256", required=True)
    ap.add_argument("--out")
    ap.add_argument("--probe", type=int)
    args = ap.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if args.probe is not None:
        fd, library, function = load_native(args.native, args.sha256)
        print(json.dumps(dict(native_loaded=True, word=args.probe)), flush=True)
        result = function(args.probe)
        print(json.dumps(dict(unexpected_return=result)), flush=True)
        os.close(fd)
        return 1
    if not args.out or sys.flags.optimize:
        raise ValueError("new output directory and unoptimized Python are required")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    protocol = json.loads((here / "PROTOCOL.json").read_bytes())
    limits = protocol["qualification_limits"]
    resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_seconds"], limits["cpu_seconds"] + 1))
    resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"], limits["address_space_bytes"]))
    started, cpu = time.perf_counter(), time.process_time()
    words = inputs()
    input_raw = json.dumps(words, separators=(",", ":")).encode()
    (out / "INPUTS.json").write_bytes(input_raw + b"\n")
    freeze = dict(schema="hepta.hcsn.native-exp-freeze.v1", protocol=pin(here / "PROTOCOL.json"),
        sources={n: pin(here / n) for n in ("core.py", "qualify.py", "build.py", "THEORY.md")},
        native=pin(args.native), inputs=pin(out / "INPUTS.json"), cases=len(words),
        python=sys.version, mpmath=mp.__version__, platform=platform.platform(),
        frozen_before_native_calls=True, model_calls=0, dataset_reads=0)
    save(out / "FREEZE.json", freeze)
    mp.mp.dps = 80
    fd, library, function = load_native(args.native, args.sha256)
    records, rational_rows, failures = [], [], []
    with (out / "NATIVE_RETURNS.jsonl").open("xb") as journal:
        def retain(row):
            journal.write((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode())
            journal.flush()
            os.fsync(journal.fileno())
        for index, word in enumerate(words):
            expected = oracle(word)
            retain(dict(sequence=index, kind="request", word=word))
            packed = int(function(word))
            retain(dict(sequence=index, kind="returned", raw_u64=packed))
            lower, upper = packed >> 32, packed & ((1 << 32) - 1)
            exact = mp.exp(-mp.mpf(word) / INPUT_Q)
            midpoint = (lower + upper + 1) // 2
            ok = ((lower, upper) == expected and 0 <= lower <= upper <= Q
                  and upper - lower <= 191 and mp.mpf(lower) / Q <= exact <= mp.mpf(upper) / Q)
            row = dict(word=word, raw_u64=packed, lower=lower, upper=upper,
                reference=mp.nstr(exact, 82), width_words=upper - lower,
                midpoint_error=mp.nstr(abs(mp.mpf(midpoint) / Q - exact), 82), ok=bool(ok))
            records.append(row)
            if not ok:
                failures.append(dict(word=word, failure="native/integer/real enclosure"))
        retain(dict(kind="terminal", completed_calls=len(records), failure_count=len(failures)))
    os.close(fd)
    by_word = {row["word"]: row for row in records}
    for i in range(33):
        word = MAX_WORD * i // 32
        row = by_word[word]
        lower, upper = rational_reference(word, 21), rational_reference(word, 20)
        ok = Fraction(row["lower"], Q) <= lower <= upper <= Fraction(row["upper"], Q)
        rational_rows.append(dict(word=word, integer_encoding="hexadecimal with 0x prefix",
            lower_numerator=hex(lower.numerator), lower_denominator=hex(lower.denominator),
            upper_numerator=hex(upper.numerator), upper_denominator=hex(upper.denominator), ok=ok))
        if not ok:
            failures.append(dict(word=word, failure="exact rational enclosure"))
    invalid = []
    for i, word in enumerate(protocol["invalid_u64_words"]):
        command = [sys.executable, str(Path(__file__).resolve()), "--native", str(Path(args.native).resolve()),
                   "--sha256", args.sha256, "--probe", str(word)]
        child = subprocess.run(command, capture_output=True, timeout=10, check=False)
        (out / ("INVALID_%d.stdout" % i)).write_bytes(child.stdout)
        (out / ("INVALID_%d.stderr" % i)).write_bytes(child.stderr)
        expected_prefix = json.dumps(dict(native_loaded=True, word=word)).encode() + b"\n"
        ok = child.returncode == -signal.SIGABRT and child.stdout == expected_prefix
        invalid.append(dict(word=word, returncode=child.returncode, loaded=child.stdout == expected_prefix, ok=ok))
        if not ok:
            failures.append(dict(word=word, failure="invalid native trap"))
    save(out / "OBSERVATIONS.json", records)
    save(out / "RATIONAL_REFERENCE.json", rational_rows)
    save(out / "INVALID.json", invalid)
    report = dict(schema="hepta.hcsn.native-exp-qualification.v1", all_passed=not failures,
        native_valid_calls=len(records), native_invalid_attempts=len(invalid),
        rational_reference_cases=len(rational_rows), failures=failures,
        max_width_words=max(r["width_words"] for r in records), uniform_proved_width_words=191,
        max_midpoint_absolute_error=max(float(r["midpoint_error"]) for r in records),
        zero_exact=(by_word[0]["lower"] == Q == by_word[0]["upper"]),
        wall_seconds=time.perf_counter() - started, own_cpu_seconds=time.process_time() - cpu,
        children_cpu_seconds=sum((resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime,
                                  resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime)),
        max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        sources_unchanged=all(pin(here / n) == p for n, p in freeze["sources"].items()),
        native_image=pin(args.native), retained_journal=pin(out / "NATIVE_RETURNS.jsonl"),
        model_calls=0, BP_steps=0, dataset_reads=0, independent_machine_refinement_proved=False)
    report["all_passed"] = report["all_passed"] and report["sources_unchanged"]
    save(out / "QUALIFICATION.json", report)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
