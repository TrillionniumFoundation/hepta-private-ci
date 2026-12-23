"""Fault-injected native returns must not become committed memory proposals."""

import ctypes
import struct
import unittest

from .component_types import CellError
from .native_persistent_runtime import (
    HEADER,
    LIMIT,
    MAX,
    NativePersistentRuntime,
    initial_checkpoint,
)


def frame(values, epoch=1, revision=1, sequence=1, present=1):
    return HEADER.pack(
        1, len(values), 7, epoch, revision, sequence, present, 0
    ) + struct.pack("<" + "i" * len(values), *values)


def command(source, operation, values=None, sequence=None, target=None):
    _, width, generation, epoch, revision, old_sequence, _, _ = HEADER.unpack_from(
        source
    )
    return HEADER.pack(
        1,
        operation,
        generation,
        epoch,
        revision,
        old_sequence + 1 if sequence is None else sequence,
        epoch + (operation == 4) if target is None else target,
        0,
    ) + struct.pack("<" + "i" * width, *([0] * width if values is None else values))


def completed(state, read_valid=0, read_epoch=0, read_values=None):
    width = HEADER.unpack_from(state)[1]
    return (
        struct.pack("<QQ", read_valid, read_epoch)
        + state
        + struct.pack(
            "<" + "i" * width, *([0] * width if read_values is None else read_values)
        )
    )


def injected_runtime(output):
    # Deliberately injected return bytes test the transport validator. This is
    # neither a substitute native qualification nor a production component.
    def native_return(_source, _source_len, destination, length, _work, _work_len):
        if length != len(output):
            raise AssertionError("test returned an incorrectly sized fixture")
        ctypes.memmove(destination, output, length)
        return length

    runtime = object.__new__(NativePersistentRuntime)
    runtime._function = native_return
    runtime.calls = runtime.native_ns = 0
    return runtime


class PersistentCompletedSemanticsTests(unittest.TestCase):
    def test_corrupted_success_cannot_publish_memory_or_readout(self):
        empty, occupied = initial_checkpoint(1, 7), frame([17])
        read_state = frame([17], revision=2, sequence=2)
        cases = [
            ("write_value", empty, command(empty, 1, [17]), completed(frame([18]))),
            (
                "write_present",
                empty,
                command(empty, 1, [0]),
                completed(frame([0], present=0)),
            ),
            (
                "hold_value",
                occupied,
                command(occupied, 2),
                completed(frame([18], revision=2, sequence=2)),
            ),
            (
                "hold_cleared",
                occupied,
                command(occupied, 2),
                completed(frame([0], revision=2, sequence=2, present=0)),
            ),
            (
                "read_valid",
                occupied,
                command(occupied, 3),
                completed(read_state, 0, 1, [17]),
            ),
            (
                "read_invalid_boolean",
                occupied,
                command(occupied, 3),
                completed(read_state, 2, 1, [17]),
            ),
            (
                "read_epoch",
                occupied,
                command(occupied, 3),
                completed(read_state, 1, 2, [17]),
            ),
            (
                "read_value",
                occupied,
                command(occupied, 3),
                completed(read_state, 1, 1, [18]),
            ),
            (
                "hold_read_prefix",
                occupied,
                command(occupied, 2),
                completed(read_state, 1, 1, [17]),
            ),
            (
                "write_read_suffix",
                empty,
                command(empty, 1, [17]),
                completed(frame([17]), read_values=[17]),
            ),
            (
                "reset_retained",
                occupied,
                command(occupied, 4),
                completed(frame([17], epoch=2, revision=2, sequence=2)),
            ),
            (
                "reset_present",
                occupied,
                command(occupied, 4),
                completed(frame([0], epoch=2, revision=2, sequence=2)),
            ),
        ]
        for name, source, workspace, output in cases:
            with self.subTest(name=name):
                runtime = injected_runtime(output)
                with self.assertRaises(CellError):
                    runtime.transition(source, workspace)
                self.assertEqual(runtime.calls, 1)

    def test_success_for_rejected_command_is_refused(self):
        source = frame([17])
        cases = [
            (command(source, 1, [20]), frame([20], revision=2, sequence=2)),
            (command(source, 2, [1]), frame([17], revision=2, sequence=2)),
            (command(source, 2, sequence=1), frame([17], revision=2, sequence=1)),
            (
                command(source, 2, target=2),
                frame([17], epoch=2, revision=2, sequence=2),
            ),
            (command(source, 5), frame([17], revision=2, sequence=2)),
        ]
        for workspace, state in cases:
            with self.subTest(command=workspace.hex()):
                with self.assertRaises(CellError):
                    injected_runtime(completed(state)).transition(source, workspace)

    def test_exact_operations_and_sequence_jumps_remain_accepted(self):
        for width in (1, 5, 64):
            values = ([LIMIT, -LIMIT, 1, -1, 0] * 13)[:width]
            empty = initial_checkpoint(width, 7)
            states = [
                empty,
                frame(values, sequence=9),
                frame(values, revision=2, sequence=11),
                frame(values, revision=3, sequence=MAX - 1),
                frame([0] * width, epoch=2, revision=4, sequence=MAX, present=0),
            ]
            for index, op in enumerate((1, 2, 3, 4)):
                output = completed(
                    states[index + 1],
                    1 if op == 3 else 0,
                    1 if op == 3 else 0,
                    values if op == 3 else None,
                )
                workspace = command(
                    states[index],
                    op,
                    values if op == 1 else None,
                    sequence=HEADER.unpack_from(states[index + 1])[5],
                )
                self.assertEqual(
                    injected_runtime(output).transition(states[index], workspace),
                    (len(output), output),
                )
            empty_read = completed(frame([0] * width, present=0), read_epoch=1)
            self.assertEqual(
                injected_runtime(empty_read).transition(empty, command(empty, 3)),
                (len(empty_read), empty_read),
            )


if __name__ == "__main__":
    unittest.main()
