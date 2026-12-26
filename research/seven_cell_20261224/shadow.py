"""Single-call, fixed N=64 research counterexample. No general adoption semantics."""
import ctypes
import hashlib
from pathlib import Path
import signal
import sys
import time

from bridge import retain

PIN = "169f909760f60e5020d2ed6d3f07c090b090deec32983dedfef5e2ee9197427f"


def shadow(binary, root, parent, total):
    signal.alarm(10)
    if hashlib.sha256(binary.read_bytes()).hexdigest() != PIN:
        raise ValueError("unexpected shadow object")
    if len(bytes.fromhex(parent)) != 32 or total != 1 << 24:
        raise ValueError("expected exact N=64 source")
    entry = ctypes.CDLL(str(binary.resolve(strict=True))).mem_credit_step
    entry.argtypes = [ctypes.c_uint64] * 6
    entry.restype = ctypes.c_uint64
    offset = 1 << 22
    row = [offset, 64, total + 64 * offset, 0, 0, 2 * offset]
    header = {"parent": parent, "row": row, "library": PIN}
    retain(root, "step.begin", header)
    started = time.perf_counter_ns()
    result = int(entry(*row))
    elapsed = time.perf_counter_ns() - started
    retain(root, "step.return", {**header, "result": result, "duration_ns": elapsed})
    if result != offset + total // 64 or hashlib.sha256(binary.read_bytes()).hexdigest() != PIN:
        raise ValueError("shadow mismatch")
    print(4 * (result - offset))


if __name__ == "__main__":
    shadow(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
