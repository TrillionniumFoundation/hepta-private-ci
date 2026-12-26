"""Compare HIA replies with bytes returned by the actual original Rust oracle.

The caller must first admit the compiled Rust ELF, original source/dependency
closure, and native library. This module supplies no substitute expected decoder
and does not qualify a production Rust caller or the four original Rust tests.
"""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct

from exec_noise_framing_cases import cases, metadata

WINDOW = 1 << 20
HEADER = 48
CAPACITY = HEADER + 16 * 64
GUARD = bytes(range(1, 34))
ERRORS = {
    1: b"Noise relay JSON-RPC message exceeds maximum length",
    2: b"Noise relay plaintext record exceeds maximum length",
    3: b"Noise relay JSON-RPC message has invalid length",
    4: b"Noise relay JSON-RPC reassembly buffer exceeds maximum length",
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_bytes(path, data):
    with Path(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(data), "sha256": sha(data)}


def word(value):
    return struct.pack("<Q", value)


def byte_field(data):
    return word(len(data)) + data


def encode_case(case):
    """The original CLI receives one complete input per actual invocation."""
    if case.operation == 0:
        return word(1) + word(0) + word(case.length)
    if case.operation == 1:
        return word(1) + word(1) + byte_field(case.initial) + byte_field(case.record)
    require(case.operation == 2, "unknown input operation")
    return word(1) + word(2) + byte_field(case.payload)


def encode_answer(status, error, messages, remaining):
    result = bytearray(word(0) + word(status) + byte_field(error) + word(len(messages)))
    for message in messages:
        result.extend(byte_field(message))
    result.extend(byte_field(remaining))
    return bytes(result)


def inspect_original_answer(raw):
    """Check the real Rust output framing; do not calculate a domain answer."""
    cursor = 0

    def take_word():
        nonlocal cursor
        require(cursor + 8 <= len(raw), "truncated original Rust answer word")
        value = struct.unpack_from("<Q", raw, cursor)[0]
        cursor += 8
        return value

    def take_bytes():
        nonlocal cursor
        length = take_word()
        require(cursor + length <= len(raw), "truncated original Rust answer bytes")
        view = memoryview(raw)[cursor:cursor + length]
        cursor += length
        return {"bytes": length, "sha256": hashlib.sha256(view).hexdigest()}

    require(take_word() == 0, "original oracle returned a different case index")
    status = take_word()
    require(status in (0, 1, 2), "invalid original Rust answer status")
    error = take_bytes()
    count = take_word()
    require(count <= len(raw) // 8, "unbounded original Rust message count")
    messages = [take_bytes() for _ in range(count)]
    remaining = take_bytes()
    require(cursor == len(raw), "original Rust answer has a trailing suffix")
    require((status == 0 and error["bytes"] == 0)
            or (status != 0 and error["bytes"] > 0 and count == 0),
            "original Rust success/error framing differs")
    return {"status": status, "error": error, "messages": messages, "remaining": remaining}


class NativeProjection:
    """Project actual HIA descriptors into bytes, as the Rust caller will do."""

    def __init__(self, library_path, journal):
        self.library = ctypes.CDLL(str(library_path))
        self.function = self.library.codex_hia_exec_noise_framing
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.journal = journal
        self.calls = 0

    def invoke(self, identity, operation, logical_length, source):
        require(len(source) <= WINDOW, "native source view exceeds the existing bridge cap")
        control = struct.pack("<4Q", 1, operation, logical_length, 0)
        bodies = [bytearray(GUARD + raw + GUARD)
                  for raw in (source, b"\xa5" * CAPACITY, control)]
        before = [bytes(raw) for raw in bodies]
        arrays = [(ctypes.c_ubyte * len(raw)).from_buffer(raw) for raw in bodies]
        pointers = [ctypes.cast(ctypes.byref(array, len(GUARD)), ctypes.c_void_p)
                    for array in arrays]
        returned = self.function(pointers[0], len(source), pointers[1], CAPACITY,
                                 pointers[2], len(control))
        self.calls += 1
        output = bytes(bodies[1][len(GUARD):len(GUARD) + CAPACITY])
        row = {"case": identity, "call": self.calls, "operation": operation,
               "logical_length": logical_length, "source_bytes": len(source),
               "source_sha256": sha(source), "workspace_hex": control.hex(),
               "returned": returned, "output_hex": output.hex(),
               "source_unchanged": bodies[0] == before[0],
               "workspace_unchanged": bodies[2] == before[2],
               "output_guards_unchanged": bodies[1][:len(GUARD)] == GUARD
               and bodies[1][-len(GUARD):] == GUARD}
        self.journal.write((json.dumps(row, sort_keys=True) + "\n").encode())
        require(row["source_unchanged"] and row["workspace_unchanged"]
                and row["output_guards_unchanged"], "native modified borrowed input or a guard")
        require(HEADER <= returned <= CAPACITY and (returned - HEADER) % 16 == 0,
                "native returned an invalid used length")
        require(output[returned:] == b"\xa5" * (CAPACITY - returned),
                "native modified the unused output tail")
        version, actual_operation, status, consumed, count, reserved = struct.unpack_from("<6Q", output)
        require(version == 1 and actual_operation == operation and count <= 64
                and returned == HEADER + 16 * count and consumed <= logical_length,
                "native reply header differs")
        descriptors = [struct.unpack_from("<2Q", output, HEADER + 16 * index)
                       for index in range(count)]
        if operation in (0, 1):
            require(consumed == count == 0, "scalar operation returned frame consumption")
        if operation == 0:
            require(status in (0, 1) and output[44:48] == bytes(4), "invalid encode reply")
            if status == 1:
                require(reserved == 0, "rejected encode returned prefix bytes")
        elif operation == 1:
            require(status in (0, 2) and reserved == 0, "invalid admission reply")
        else:
            require(status in (0, 3, 4, 5) and reserved == 0, "invalid scan reply")
        return status, consumed, descriptors, output[40:44]

    def answer(self, case):
        if case.operation in (0, 2):
            length = case.length if case.operation == 0 else len(case.payload)
            status, _, _, prefix = self.invoke(case.identity, 0, length, b"")
            if status:
                return encode_answer(1, ERRORS[status], [], b"")
            message = prefix if case.operation == 0 else prefix + case.payload
            return encode_answer(0, b"", [message], b"")

        require(case.operation == 1, "unknown projection operation")
        status, _, _, _ = self.invoke(case.identity, 1, len(case.record), b"")
        if status:
            return encode_answer(1, ERRORS[status], [], case.initial)
        buffered = bytearray(case.initial)
        buffered.extend(case.record)
        messages = []
        # This is a termination bound, not an expected decoder. Every MORE
        # reply must consume at least one actual frame before another call.
        maximum_iterations = len(buffered) // 5 + 1
        for _ in range(maximum_iterations):
            status, consumed, descriptors, _ = self.invoke(
                case.identity, 2, len(buffered), bytes(buffered[:WINDOW]))
            cursor = 0
            for start, length in descriptors:
                require(start == cursor + 4 and 0 < length <= 64 * 1024 * 1024
                        and start + length <= len(buffered), "native frame descriptor outside actual buffer")
                cursor = start + length
            require(cursor == consumed and (status != 5 or descriptors),
                    "native scan did not conserve consumption or make progress")
            for start, length in descriptors:
                messages.append(bytes(buffered[start:start + length]))
            del buffered[:consumed]
            if status == 0:
                return encode_answer(0, b"", messages, buffered)
            if status in (3, 4):
                # Original Rust drops the current return Vec on an error,
                # after retaining the exact consumption of earlier frames.
                return encode_answer(1, ERRORS[status], [], buffered)
        raise AssertionError("native MORE responses exhausted their positive-consumption bound")


def exercise_original(library, oracle, work, report, env, execute):
    """Run each actual original-Rust process and compare its complete bytes.

    `execute` is the admitted command runner that preserves original streams,
    return code, timeout, cleanup and exact argv. It is not a fake oracle.
    """
    work = Path(work)
    work.mkdir(exist_ok=False)
    report["original_rust_calls"] = 0
    report["original_rust_attempts"] = 0
    report["original_rust_completed_successfully"] = 0
    report["original_rust_start_accounting_incomplete"] = False
    report["differential_cases_passed"] = 0
    report["original_four_tests_executed"] = 0
    report["production_rust_candidate_caller_executed"] = False
    report["candidate_reply_projection"] = "actual HIA descriptors projected by Python; Rust caller qualification remains separate"
    report["case_generation"] = metadata()
    results = []
    seen = set()
    journal_path = work / "native-calls.original.jsonl"
    native = None
    with journal_path.open("xb") as journal:
        try:
            native = NativeProjection(library, journal)
            for index, case in enumerate(cases()):
                require(case.identity not in seen, "duplicate input case identity")
                seen.add(case.identity)
                case_root = work / f"{index:04d}"
                case_root.mkdir()
                raw = encode_case(case)
                input_proof = write_bytes(case_root / "input.bin", raw)
                del raw
                row = {"identity": case.identity, "source_test_mapping_only": case.source_test,
                       "operation": case.operation, "input": input_proof, "passed": False}
                results.append(row)
                report["original_rust_attempts"] += 1
                first_command = len(report["commands"])
                try:
                    command = execute("original-rust", [str(oracle)], case_root, report, env,
                                      stdin=case_root / "input.bin", timeout=60)
                finally:
                    actual_commands = report["commands"][first_command:]
                    if (len(actual_commands) == 1
                            and actual_commands[0].get("label") == "original-rust"
                            and actual_commands[0].get("command") == [str(oracle)]
                            and isinstance(actual_commands[0].get("pid"), int)
                            and actual_commands[0]["pid"] > 0):
                        row["original_rust_started"] = True
                        row["original_rust_pid"] = actual_commands[0]["pid"]
                        if report["original_rust_calls"] is not None:
                            report["original_rust_calls"] += 1
                    else:
                        row["original_rust_started"] = None
                        report["original_rust_calls"] = None
                        report["original_rust_start_accounting_incomplete"] = True
                report["original_rust_completed_successfully"] += 1
                original_path = Path(command["stdout"]["path"])
                original = original_path.read_bytes()
                require(len(original) == command["stdout"]["bytes"]
                        and sha(original) == command["stdout"]["sha256"],
                        "original Rust output changed after its command")
                row["original_rust_result"] = inspect_original_answer(original)
                first_call = native.calls
                actual = native.answer(case)
                row["native_call_count"] = native.calls - first_call
                row["native_answer"] = write_bytes(case_root / "native-answer.bin", actual)
                row["original_answer"] = command["stdout"]
                require(actual == original, "HIA framing differs from original Rust: " + case.identity)
                row["passed"] = True
                report["differential_cases_passed"] += 1
                del original, actual
                journal.flush()
        finally:
            if native is not None:
                report["differential_native_calls"] = native.calls
            journal.flush()
            os.fsync(journal.fileno())
            report["differential_case_results"] = results
            data = journal_path.read_bytes()
            report["native_call_transcript"] = {"path": str(journal_path), "bytes": len(data), "sha256": sha(data)}
    require(len(results) == report["differential_cases_passed"] > 0
            and report["original_rust_calls"] == len(results)
            and report["original_rust_completed_successfully"] == len(results)
            and not report["original_rust_start_accounting_incomplete"],
            "incomplete original Rust differential set")
    return {"cases": len(results), "native_calls": native.calls,
            "identities_sha256": sha(("\n".join(row["identity"] for row in results) + "\n").encode())}
