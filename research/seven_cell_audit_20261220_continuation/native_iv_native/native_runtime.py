"""Actual Linux x86_64 IV-W ABI call; source carries separate drive/instrument."""

import ctypes
import hashlib
import json
import os
import platform
import struct
import time
from pathlib import Path

OUTPUT_BYTES = 240


def decode_candidate(raw):
    if len(raw) != OUTPUT_BYTES:
        raise ValueError("IV candidate payload must be exactly 240 bytes")
    version, status, lam, omg, count = struct.unpack_from("<IIHhI", raw)
    if (version, status) != (1, 1) or not 1 <= count <= 512:
        raise ValueError("IV candidate header")
    if not 64 <= lam <= 512 or not -768 <= omg <= 768:
        raise ValueError("IV candidate deployment box")
    moments = {}
    for name, sign_offset, bits in (
        ("A", 16, 67),
        ("B", 48, 67),
        ("C", 80, 75),
        ("E", 112, 75),
        ("N_lambda", 176, 142),
        ("N_omega", 208, 142),
    ):
        sign = struct.unpack_from("<q", raw, sign_offset)[0]
        magnitude = int.from_bytes(raw[sign_offset + 8 : sign_offset + 32], "little")
        if sign not in (-1, 0, 1) or (sign == 0) != (magnitude == 0):
            raise ValueError("noncanonical signed IV magnitude")
        if magnitude >= 1 << bits:
            raise ValueError("IV statistic exceeds its full-ABI proof")
        moments[name] = str(sign * magnitude)
    energy = struct.unpack_from("<Q", raw, 144)[0]
    denominator = int.from_bytes(raw[152:176], "little")
    if not 0 < energy <= 1 << 52 or not 0 < denominator <= 1 << 133:
        raise ValueError("IV positive energy/determinant bounds")
    return dict(
        version=version,
        status=status,
        coefficients=[lam, omg],
        count=count,
        Q=str(energy),
        D=str(denominator),
        **moments,
    )


class NativeInstrumentalVariables:
    """Independent owned buffers; all payload and adjacent-canary bytes retained."""

    def __init__(self, library, expected_sha256, trace_path=None):
        library = Path(library).resolve()
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise ValueError("this frozen IV profile is Linux x86_64")
        if hashlib.sha256(library.read_bytes()).hexdigest() != expected_sha256:
            raise ValueError("native IV library identity")
        self.library_sha256, self.library = expected_sha256, library
        self.handle = ctypes.CDLL(str(library))
        self.function = self.handle.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint64
        self.trace = (
            Path(trace_path).open("x", encoding="utf-8")  # noqa: SIM115 -- lifecycle ends in close(), including verifier finally
            if trace_path is not None
            else None
        )
        self.calls = self.native_ns = 0
        self.returned_calls = 0
        self.returned_statuses = dict.fromkeys(
            ("candidate", "hold", "reject", "other"), 0
        )
        self.validated_statuses = dict.fromkeys(("candidate", "hold", "reject"), 0)
        self.completed_input_rows = self.candidate_fold_rows = 0

    def cost(self):
        return {
            "attempted_calls": self.calls,
            "returned_calls": self.returned_calls,
            "returned_statuses": dict(self.returned_statuses),
            "validated_abi_calls": sum(self.validated_statuses.values()),
            "validated_statuses": dict(self.validated_statuses),
            "completed_input_rows": self.completed_input_rows,
            "candidate_fold_rows": self.candidate_fold_rows,
            "native_ns": self.native_ns,
        }

    def close(self):
        if self.trace is not None:
            self.trace.close()

    def _record(self, item):
        if self.trace is not None:
            self.trace.write(json.dumps(item, sort_keys=True, allow_nan=False) + "\n")
            self.trace.flush()
            os.fsync(self.trace.fileno())

    def call(self, source, workspace, output=b"\xa5" * OUTPUT_BYTES, *, label=""):
        before = (source, output, workspace)
        if any(type(raw) is not bytes for raw in before):
            raise TypeError("raw immutable bytes required")
        guards = [(bytes([0x90 + i]) * 16, bytes([0xD0 + i]) * 16) for i in range(3)]
        buffers = [
            ctypes.create_string_buffer(left + raw + right, len(raw) + 32)
            for raw, (left, right) in zip(before, guards, strict=True)
        ]
        arguments = [
            value
            for buffer, raw in zip(buffers, before, strict=True)
            for value in (ctypes.addressof(buffer) + 16, len(raw))
        ]
        pre = {
            "event": "before",
            "call": self.calls + 1,
            "label": label,
            "buffers_hex": [raw.hex() for raw in before],
            "guards_hex": [[left.hex(), right.hex()] for left, right in guards],
        }
        self._record(pre)
        self.calls += 1
        status, failure, candidate = None, None, None
        returned = False
        started = time.perf_counter_ns()
        try:
            raw_status = self.function(*arguments)
            returned = True
            self.returned_calls += 1
            status = int(raw_status)
        except BaseException as exc:  # noqa: BLE001 -- retain original call failure and timing, then re-raise
            failure = exc
        finally:
            elapsed = time.perf_counter_ns() - started
            self.native_ns += elapsed
        memory = [bytes(buffer) for buffer in buffers]
        after = tuple(
            raw[16 : 16 + len(initial)]
            for raw, initial in zip(memory, before, strict=True)
        )
        after_guards = [
            (raw[:16], raw[16 + len(initial) :])
            for raw, initial in zip(memory, before, strict=True)
        ]
        post = {
            "event": "after",
            "call": self.calls,
            "label": label,
            "status": status,
            "buffers_hex": [raw.hex() for raw in after],
            "guards_hex": [[left.hex(), right.hex()] for left, right in after_guards],
            "native_ns": elapsed,
            "returned": returned,
            "abi_checks_passed": False,
        }
        kind = {240: "candidate", 0: "hold", 0xFFFFFFFF: "reject"}.get(status, "other")
        if returned:
            self.returned_statuses[kind] += 1
        if failure is None:
            try:
                if (
                    after_guards != guards
                    or after[0] != source
                    or after[2] != workspace
                ):
                    raise ArithmeticError(
                        "IV native input or adjacent guard bytes changed"
                    )
                if kind == "other":
                    raise ArithmeticError("IV native return code outside ABI")
                if status in (0, 0xFFFFFFFF) and after != before:
                    raise ArithmeticError("IV HOLD/reject must preserve every byte")
                if status in (0, OUTPUT_BYTES):
                    if len(workspace) != 16:
                        raise ArithmeticError(
                            "non-reject returned on invalid workspace length"
                        )
                    count, prior_lam, prior_omega, version = struct.unpack(
                        "<QHhI", workspace
                    )
                    if (
                        count > 512
                        or len(source) != 26 * count
                        or version != 1
                        or not 64 <= prior_lam <= 512
                        or not -768 <= prior_omega <= 768
                    ):
                        raise ArithmeticError(
                            "non-reject returned on invalid header/length"
                        )
                    if status == OUTPUT_BYTES:
                        candidate = decode_candidate(after[1])
                        if candidate["count"] != count:
                            raise ArithmeticError("native candidate row count differs")
                        self.candidate_fold_rows += count
                    self.completed_input_rows += count
                self.validated_statuses[kind] += 1
                post["abi_checks_passed"] = True
            except BaseException as exc:  # noqa: BLE001 -- retain raw completion on ABI/decode failure
                failure = exc
        if failure is not None:
            post["error"] = f"{type(failure).__name__}: {failure}"
        try:
            self._record(post)
        except BaseException as retention_error:
            if failure is not None:
                raise BaseExceptionGroup(
                    "native call and trace retention failed", [failure, retention_error]
                ) from None
            raise
        if failure is not None:
            raise failure
        result = {"status": status, "before": pre, "after": post}
        if status == OUTPUT_BYTES:
            result["candidate"] = candidate
        return result
