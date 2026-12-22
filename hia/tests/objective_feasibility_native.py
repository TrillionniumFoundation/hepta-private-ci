"""Guarded native ABI calls, with no Python domain solver."""
import ctypes
import struct

from objective_feasibility_codec import OUTPUT_BYTES, WORKSPACE_BYTES, decode, encode, words

INVALID = (1 << 32) - 1
SHORT_OUTPUT = INVALID - 1


class Native:
    def __init__(self, library, report=None):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.codex_hia_objective_feasibility
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint64
        self.calls = 0
        self.report = report

    def call(self, source, output, workspace):
        def guard(data, marker):
            array = (ctypes.c_ubyte * (len(data) + 16))()
            array[:] = bytes([marker]) * len(array)
            array[8:8 + len(data)] = data
            return array
        src, out, work = guard(source, 0xD1), guard(output, 0xA7), guard(workspace, 0xE3)
        width = self.function(ctypes.byref(src, 8), len(source),
                              ctypes.byref(out, 8), len(output),
                              ctypes.byref(work, 8), len(workspace))
        self.calls += 1
        if self.report is not None:
            self.report.update(native_calls=self.calls, checks=self.calls)
        assert bytes(src) == bytes([0xD1]) * 8 + source + bytes([0xD1]) * 8, "source mutation"
        assert bytes(out[:8]) == bytes(out[-8:]) == bytes([0xA7]) * 8, "output canary"
        assert bytes(work[:8]) == bytes(work[-8:]) == bytes([0xE3]) * 8, "workspace canary"
        next_output, next_workspace = bytes(out[8:-8]), bytes(work[8:-8])
        if width in (INVALID, SHORT_OUTPUT):
            assert next_output == output and next_workspace == workspace, "failure wrote a buffer"
        else:
            assert width <= len(output), ("invalid result width", width)
            assert next_output[width:] == output[width:], "output tail mutation"
        return width, next_output, next_workspace

    def evaluate(self, case):
        source = encode(case)
        output = bytes([0xA5]) * OUTPUT_BYTES
        workspace = bytes(8) + bytes([0xC3]) * (WORKSPACE_BYTES - 8)
        calls = 0

        def invoke():
            nonlocal output, workspace
            width, output, workspace = self.call(source, output, workspace)
            assert width not in (INVALID, SHORT_OUTPUT), ("valid fixture rejected", width)
            status, outcome = decode(case, source, output[:width], calls)
            expected_phase = 1 if status == 0 else 2 if status == 1 else 3
            assert struct.unpack_from("<Q", workspace)[0] == expected_phase
            return status, outcome

        status, outcome = invoke()
        if status == 4:
            return {"outcome": outcome, "oracle_calls": 0}, len(source)
        assert status == 0
        maximum = min(case.get("max_calls", 257), 257)
        while True:
            if calls >= maximum or case.get("wall_zero"):
                return {"outcome": {"status": "exhausted"}, "oracle_calls": calls}, len(source)
            calls += 1
            status, _ = invoke()
            assert status == 1
            status, outcome = invoke()
            if status in (2, 3):
                return {"outcome": outcome, "oracle_calls": calls}, len(source)
            assert status == 0


def invalid_checks(native):
    from objective_feasibility_cases import case, atom
    fixture = case(atoms=[atom(identity="a"), atom(identity="b")])
    source = encode(fixture)
    output = bytes([0xA5]) * OUTPUT_BYTES
    initial = bytes(8) + bytes([0xC3]) * (WORKSPACE_BYTES - 8)
    checks = []

    def reject(name, raw=source, out=output, work=initial, expected=INVALID):
        width, _, _ = native.call(raw, out, work)
        assert width == expected, (name, width, expected)
        checks.append(name)

    for size in (0, 1, 7, 127, len(source) - 1):
        reject(f"source-length-{size}", raw=source[:size])
    reject("source-capacity", raw=source + bytes(446849 - len(source)))
    for offset, value in ((0, 0), (0, 2), (8, 257), (16, 257), (24, 257), (48, 1), (56, 1), (96, 1),
                          (32, 0), (32, 67841), (40, 65537), (128 + 16, 5), (128 + 56, 1)):
        changed = bytearray(source)
        changed[offset:offset + 8] = words([value])
        reject(f"frame-word-{offset}-{value}", raw=bytes(changed))
    from objective_feasibility_cases import axis
    enum_frame = encode(case(axes=[axis("enum", values=["a", "b"])],
                             atoms=[atom("include", values=["a", "b"])]))
    identifier_count = struct.unpack_from("<Q", enum_frame, 32)[0]
    values_start = 128 + 64 + 128 + 8 + ((identifier_count + 7) // 8) * 8
    changed = bytearray(enum_frame)
    first_value = struct.unpack_from("<I", changed, values_start)[0]
    struct.pack_into("<I", changed, values_start + 4, first_value)
    reject("duplicate-set-member", raw=bytes(changed))
    changed = bytearray(enum_frame)
    struct.pack_into("<I", changed, values_start, identifier_count)
    reject("enum-handle-outside-table", raw=bytes(changed))
    changed = bytearray(enum_frame)
    changed[-1] = 1
    reject("nonzero-lexical-padding", raw=bytes(changed))
    for size in (0, 7, WORKSPACE_BYTES - 1, WORKSPACE_BYTES + 1):
        reject(f"workspace-length-{size}", work=bytes(size))
    for size in (0, 1, 63, OUTPUT_BYTES - 1):
        reject(f"output-length-{size}", out=bytes([0xA5]) * size, expected=SHORT_OUTPUT)
    reject("framing-before-capacity", raw=source[:127], out=b"")

    width, next_output, ready = native.call(source, output, initial)
    assert width == 64 and struct.unpack_from("<Q", ready)[0] == 1
    for offset, value in ((0, 3), (8, 0), (16, 1), (24, 257), (32, 257),
                          (40, 257), (48, 257), (56, 257), (64, 257),
                          (64, 1), (72, 2), (80, 2), (128, 0),
                          (8448, 256), (16640, 256)):
        changed = bytearray(ready)
        changed[offset:offset + 8] = words([value])
        reject(f"ready-word-{offset}-{value}", out=next_output, work=bytes(changed))
    width, next_output, completed = native.call(source, next_output, ready)
    assert width == 64 and struct.unpack_from("<Q", completed)[0] == 2
    for offset, value in ((64, 0), (80, 2), (56, 257), (16640, 256)):
        changed = bytearray(completed)
        changed[offset:offset + 8] = words([value])
        reject(f"completed-word-{offset}-{value}", out=next_output, work=bytes(changed))
    width, next_output, done = native.call(source, next_output, completed)
    assert width == 96 and struct.unpack_from("<Q", done)[0] == 3
    reject("done-cannot-resume", out=next_output, work=done)
    return checks
