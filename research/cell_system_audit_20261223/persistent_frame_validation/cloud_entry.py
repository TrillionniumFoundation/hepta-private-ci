"""Bounded CPU-only qualification of the patched actual native transport."""

import argparse
import ctypes
import hashlib
import io
import json
from pathlib import Path
import platform
import struct
import time
import unittest

from hepta_cells.component_types import CellError
from hepta_cells.native_persistent_runtime import (
    HEADER,
    LIMIT,
    NativePersistentRuntime,
    initial_checkpoint,
)
from hepta_cells.test_native_persistent_semantics import command, completed, frame

LIBRARY_SHA = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent
    started, trace = time.perf_counter_ns(), []
    manifest = json.loads((root / "MANIFEST.json").read_bytes())
    for name, expected in manifest["files"].items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise AssertionError("payload differs from its frozen manifest: " + name)
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromName(
        "hepta_cells.test_native_persistent_semantics"
    )
    tests = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    (args.output / "UNITTEST.txt").write_text(stream.getvalue())
    if not tests.wasSuccessful():
        raise AssertionError("fault-injected semantic tests failed")
    native = NativePersistentRuntime(
        root / "libcell_persistent_register_q24.so", LIBRARY_SHA
    )

    def call(source, workspace, expected_status, expected_output):
        status, output = native.transition(source, workspace)
        assert status == expected_status and output == expected_output
        trace.append(
            dict(
                status=status,
                source_hex=source.hex(),
                command_hex=workspace.hex(),
                actual_output_hex=output.hex(),
            )
        )
        return output[16 : 16 + len(source)]

    for width in (1, 5, 64):
        values = ([LIMIT, -LIMIT, 1, -1, 0] * 13)[:width]
        source = initial_checkpoint(width, 7)
        size = 80 + 8 * width
        source = call(
            source, command(source, 1, values), size, completed(frame(values))
        )
        source = call(
            source,
            command(source, 2, sequence=3),
            size,
            completed(frame(values, revision=2, sequence=3)),
        )
        source = call(
            source,
            command(source, 3),
            size,
            completed(frame(values, revision=3, sequence=4), 1, 1, values),
        )
        call(source, command(source, 1, values), 0xFFFFFFFD, b"\x6d" * size)
        source = call(
            source,
            command(source, 4),
            size,
            completed(frame([0] * width, epoch=2, revision=4, sequence=5, present=0)),
        )
        source = call(
            source,
            command(source, 3),
            size,
            completed(
                frame([0] * width, epoch=2, revision=5, sequence=6, present=0),
                read_epoch=2,
            ),
        )
        stale = bytearray(command(source, 2))
        struct.pack_into("<Q", stale, 16, 8)
        call(source, bytes(stale), 0xFFFFFFFE, b"\x6d" * size)
    real_function = native._function

    def corrupt_value(source, source_len, destination, length, work, work_len):
        status = real_function(source, source_len, destination, length, work, work_len)
        assert status == length
        before = ctypes.string_at(destination, length)
        ctypes.c_int32.from_address(destination + 80).value = 42
        trace.append(
            dict(
                injection="post-native retained value",
                status=status,
                original_output_hex=before.hex(),
                corrupted_output_hex=ctypes.string_at(destination, length).hex(),
            )
        )
        return status

    native._function = corrupt_value
    empty = initial_checkpoint(5, 7)
    try:
        native.transition(empty, command(empty, 1, [LIMIT, -LIMIT, 1, -1, 0]))
    except CellError as error:
        refusal = str(error)
    else:
        raise AssertionError("corrupted actual native return was accepted")
    assert native.calls == len(trace) == 22
    (args.output / "TRACE.json").write_text(json.dumps(trace, indent=2) + "\n")
    result = dict(
        status="PASS",
        injected_unit_tests=tests.testsRun,
        actual_native_calls=native.calls,
        native_ns=native.native_ns,
        corruption_refusal=refusal,
        library_sha256=LIBRARY_SHA,
        manifest_sha256=hashlib.sha256(
            (root / "MANIFEST.json").read_bytes()
        ).hexdigest(),
        wall_ns=time.perf_counter_ns() - started,
        python=platform.python_version(),
        platform=platform.platform(),
        scope="bounded transport/functionality only; no cloud build, owner, learning or RSI claim",
    )
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
