"""Finite full-byte differential and rejection checks, not a backend proof."""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import mmap
import os
import random
import resource
import signal
import struct
import time
from pathlib import Path

from cell_v9_oracle import Request, S, decode, encode, evaluate
from native_runner import NativeLearner


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def valid_cases():
    for mode in range(5):
        yield f"mode_{mode}_one", Request(mode, S // 4, S, -S, ((S, -S, 8 * S, 1),))
        rows = tuple((S if i % 2 else -S, -S if i % 3 else S, 8 * S if i % 2 else -8 * S, int(i % 19 == 0)) for i in range(128))
        yield f"mode_{mode}_maximum", Request(mode, S // 4, S, -S, rows)
        yield f"mode_{mode}_eta_zero", Request(mode, 0, -S, S, ((-S, S, 0, 0),) * 8)
    rng = random.Random(0xC311F805)
    for index in range(240):
        size = rng.choice((1, 2, 3, 8, 31, 96, 128))
        rows = tuple((rng.randint(-S, S), rng.randint(-S, S), rng.randint(-8 * S, 8 * S), int(rng.randrange(4) == 0)) for _ in range(size))
        yield f"random_{index:03d}", Request(index % 5, rng.randrange(S // 4 + 1), rng.randint(-S, S), rng.randint(-S, S), rows)


def changed_word(blob: bytes, index: int, value: int) -> bytes:
    altered = bytearray(blob)
    struct.pack_into("<q", altered, index * 8, value)
    return bytes(altered)


def invalid_cases():
    base = encode(Request(1, S // 4, 0, 0, ((S // 2, -S // 2, 0, 1),) * 4))
    for length in (0, 1, 47, 48, len(base) - 1, len(base) - 8):
        yield f"short_{length}", base[:length], 112, "trap", False
    yield "extra_byte", base + b"x", 112, "trap", False
    yield "extra_word", base + bytes(8), 112, "trap", False
    for index, values in ((0, (0, 2)), (1, (-1, 0, 129)), (2, (-1, 5)), (3, (-1, S // 4 + 1)),
                          (4, (-S - 1, S + 1, -(1 << 63))), (5, (-S - 1, S + 1)),
                          (6, (-S - 1, S + 1)), (7, (-S - 1, S + 1)),
                          (8, (-8 * S - 1, 8 * S + 1)), (9, (-1, 2))):
        for value in values:
            yield f"word_{index}_{value}", changed_word(base, index, value), 112, "trap", False
    yield "late_invalid_row", changed_word(base, 6 + 3 * 4 + 2, 8 * S + 1), 112, "trap", False
    for extent in (0, 111, 113):
        yield f"output_length_{extent}", base, extent, "trap", False
    yield "wrapper_input_extent", base + bytes(8193 - len(base)), 112, "abi_1", False
    yield "wrapper_output_extent", base, 8193, "abi_1", False
    yield "wrapper_alias", base, 112, "abi_4", True


def isolated_rejection(native: NativeLearner, blob: bytes, output_length: int, alias: bool) -> dict:
    source_map = mmap.mmap(-1, max(len(blob), 1), flags=mmap.MAP_SHARED | mmap.MAP_ANONYMOUS)
    source_map[:len(blob)] = blob
    output_map = mmap.mmap(-1, max(output_length, 1), flags=mmap.MAP_SHARED | mmap.MAP_ANONYMOUS)
    output_map[:] = b"\xa5" * len(output_map)
    source = (ctypes.c_ubyte * len(source_map)).from_buffer(source_map)
    output = (ctypes.c_ubyte * len(output_map)).from_buffer(output_map)
    read_fd, write_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(read_fd)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        try:
            status = native.function(source, len(blob), source if alias else output, output_length)
            os.write(write_fd, str(status).encode("ascii"))
            os._exit(0)
        except BaseException:
            os._exit(71)
    os.close(write_fd)
    limit = time.monotonic() + 3
    while True:
        waited, status = os.waitpid(pid, os.WNOHANG)
        if waited:
            break
        if time.monotonic() >= limit:
            os.kill(pid, signal.SIGKILL)
            _, status = os.waitpid(pid, 0)
            break
        time.sleep(0.002)
    returned = os.read(read_fd, 128)
    os.close(read_fd)
    result = {
        "input_unchanged": source_map[:len(blob)] == blob,
        "output_unchanged": output_map[:] == b"\xa5" * len(output_map),
        "signal": os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,
        "exit_code": os.WEXITSTATUS(status) if os.WIFEXITED(status) else None,
        "packed_status": int(returned) if returned else None,
    }
    del source, output
    source_map.close()
    output_map.close()
    return result


def qualify(artifact: Path) -> dict:
    native = NativeLearner(artifact)
    success, rejection = [], []
    try:
        for name, request in valid_cases():
            blob = encode(request)
            expected = struct.pack("<14q", *evaluate(decode(blob)))
            actual, cost = native.call_bytes(blob)
            if actual != expected:
                raise AssertionError((name, list(struct.unpack("<14q", actual)), list(struct.unpack("<14q", expected))))
            success.append({"id": name, "input_sha256": digest(blob), "output_sha256": digest(actual), "rows": len(request.rows), **cost})
        for name, blob, output_length, expected, alias in invalid_cases():
            observed = isolated_rejection(native, blob, output_length, alias)
            correct = observed["signal"] == signal.SIGABRT if expected == "trap" else (
                observed["signal"] is None and observed["exit_code"] == 0 and observed["packed_status"] == int(expected[4:]) << 32
            )
            if not (correct and observed["input_unchanged"] and observed["output_unchanged"]):
                raise AssertionError((name, expected, observed))
            rejection.append({"id": name, "input_sha256": digest(blob), "output_length": output_length, "expected": expected, **observed})
        rows = ((S // 2, -S // 2, 0, 0), (0, S // 2, 0, 0))
        plain = Request(1, 0, S // 3, -S // 4, rows)
        reset = Request(1, 0, S // 3, -S // 4, (rows[0], (*rows[1][:3], 1)))
        before, _ = native.call_bytes(encode(plain))
        after, _ = native.call_bytes(encode(reset))
        before_words, after_words = struct.unpack("<14q", before), struct.unpack("<14q", after)
        if before_words[:2] == after_words[:2] or before_words[2:6] == after_words[2:6]:
            raise AssertionError("reset mutation did not change forward state and sensitivity")
        if after != struct.pack("<14q", *evaluate(reset)):
            raise AssertionError("reset oracle mismatch")
        return {
            "schema": "hepta.cell.native-temporal-credit.qualification.v1", "passed": True,
            "artifact_sha256": native.sha256, "valid_cases": success, "rejection_cases": rejection,
            "valid_case_count": len(success), "rejection_case_count": len(rejection),
            "reset_mutation_calls": 2, "native_call_count": len(success) + len(rejection) + 2,
            "comparison": "all 112 output bytes and complete read-only input; rejection output bytes remain unchanged",
            "scope": "finite differential observations plus Core admission; not universal compiler refinement, termination or arbitrary-pointer safety",
        }
    finally:
        native.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.artifact)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("passed", "artifact_sha256", "valid_case_count", "rejection_case_count", "native_call_count")}))


if __name__ == "__main__":
    main()
