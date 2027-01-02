#!/usr/bin/env python3
"""Normalize two reader limit signals, retain the observation, then exec the frozen reader."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
import time

READER_BYTES = 39859
READER_SHA256 = "0e0c4c726b6cdd5f7ab126aa25cd3622bb9412fa62535d002836826e20eb2549"
EXPECTED_FLAGS = ("--archive", "--products", "--controls", "--binding", "--output")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--reader", required=True)
    parser.add_argument("--receipt", required=True)
    parser.add_argument("reader_arguments", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    arguments = args.reader_arguments
    if arguments and arguments[0] == "--":
        arguments = arguments[1:]
    require(len(arguments) == 10 and tuple(arguments[::2]) == EXPECTED_FLAGS,
            "the unchanged reader has exactly five ordered input/output options")
    require(all(arguments[i] and "\0" not in arguments[i] for i in range(1, 10, 2)),
            "complete unchanged reader arguments")
    reader = Path(args.reader).absolute()
    before = reader.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_size == READER_BYTES,
            "frozen reader is one complete regular source")
    raw = reader.read_bytes()
    after = reader.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
            "frozen reader remains stable during its full read")
    require(len(raw) == READER_BYTES and hashlib.sha256(raw).hexdigest() == READER_SHA256,
            "exact previously reviewed reader; no source patch")
    require(hasattr(signal, "pthread_sigmask") and hasattr(signal, "SIGXCPU"),
            "POSIX signal-mask observation is required")
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0),
            "no inherited real timer may be silently cleared")
    signals = {signal.SIGALRM, signal.SIGXCPU}
    old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, set())
    old_dispositions = {
        str(int(number)): int(signal.getsignal(number))
        if signal.getsignal(number) in (signal.SIG_DFL, signal.SIG_IGN)
        else "python_handler"
        for number in signals
    }
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, signals)
    actual_mask = signal.pthread_sigmask(signal.SIG_BLOCK, set())
    require(actual_mask == old_mask - signals and not (actual_mask & signals),
            "both limit signals are actually unblocked and other mask bits retained")
    require(signal.getsignal(signal.SIGXCPU) == signal.SIG_DFL and
            signal.getsignal(signal.SIGALRM) == signal.SIG_DFL,
            "default dispositions are actually installed before exec")
    argv = [sys.executable, "-I", "-S", "-B", str(reader), *arguments]
    receipt = Path(args.receipt).absolute()
    require(receipt.parent.is_dir() and not receipt.exists() and not receipt.is_symlink(),
            "create-only preflight receipt outside the reader output directory")
    require(receipt.parent.resolve() != Path(arguments[-1]).absolute().resolve(),
            "the reader retains its own create-only output directory")
    record = {
        "schema": "hepta.gaussian.source-pair.reader-signal-preflight.r0",
        "status": "preflight_complete_before_exec_not_reader_success",
        "pid": os.getpid(), "exec_argv": argv,
        "reader_bytes": READER_BYTES, "reader_sha256": READER_SHA256,
        "mask_before": sorted(map(int, old_mask)), "mask_after": sorted(map(int, actual_mask)),
        "observed_dispositions_before": old_dispositions,
        "observed_dispositions_after": {str(int(n)): int(signal.getsignal(n)) for n in signals},
        "unblocked_signals": sorted(map(int, signals)),
        "real_timer_observed_before": [0.0, 0.0],
        "preflight_elapsed_seconds": time.monotonic() - started,
        "reader_executed_at_this_receipt": False,
        "external_whole_invocation_wall_limit_seconds": 120,
        "reader_limits_unchanged": {"wall_seconds": 120, "cpu_soft_seconds": 90,
                                    "cpu_hard_seconds": 100, "address_space_bytes": 536870912},
        "reader_acceptance_requires_original_process_exit_and_reader_RESULT_OUTER": True,
    }
    encoded = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
    require(len(encoded) <= 16384, "bounded preflight observation")
    with receipt.open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(receipt.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    os.execv(sys.executable, argv)

if __name__ == "__main__":
    main()
