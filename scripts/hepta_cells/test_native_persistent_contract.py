"""Host codec/registry boundaries only; native lifecycle has a separate real-library harness."""

from dataclasses import replace
import struct
import unittest

from .component_types import CellError, digest
from .native_persistent_memory import KERNEL, NativePersistentMemoryComponent
from .native_persistent_runtime import HEADER, LIMIT, MAX, decode_checkpoint, initial_checkpoint
from .population import CellSpec


class PersistentContractTests(unittest.TestCase):
    def test_exact_q24_endpoint_bits_and_counters(self):
        values = [LIMIT, -LIMIT, 1, -1, 0]
        raw = HEADER.pack(1, 5, MAX, MAX, MAX - 1, MAX - 1, 1, 0) + struct.pack("<5i", *values)
        result = decode_checkpoint(raw)
        self.assertEqual(result["values_q24"], values)
        self.assertEqual(result["generation"], MAX)
        self.assertEqual(result["memory_epoch"], MAX)

    def test_empty_checkpoint_and_finite_bounds(self):
        for width in (1, 64):
            raw = initial_checkpoint(width, 7)
            self.assertEqual(decode_checkpoint(raw)["values_q24"], [0] * width)
        for width, generation in ((0, 1), (65, 1), (True, 1), (1, 0), (1, MAX + 1)):
            with self.assertRaises(CellError):
                initial_checkpoint(width, generation)
        valid = initial_checkpoint(1, 1)
        malformed = [valid[:-1], valid + b"x", valid[:-4] + struct.pack("<i", 1),
                     HEADER.pack(1, 1, 1, 3, 1, 1, 0, 0) + bytes(4),
                     HEADER.pack(1, 1, 1, 1, 1, 0, 0, 0) + bytes(4)]
        for raw in malformed:
            with self.assertRaises(CellError):
                decode_checkpoint(raw)

    def test_distinct_registry_type_is_mem_frozen_only(self):
        spec = CellSpec("mem", "MEM", "persistent_memory", KERNEL, digest("initial"), "first-cue")
        self.assertEqual(CellSpec.from_record(spec.record()), spec)
        for changes in ({"lineage": "PRED"}, {"family": "stateful_temporal"},
                        {"trainable": "kernel_and_heads"}, {"kernel": "hia_rot2_be"}):
            with self.assertRaises(CellError):
                replace(spec, **changes)

    def test_no_host_oracle_as_native_runtime(self):
        with self.assertRaises(CellError):
            NativePersistentMemoryComponent(object(), "mem", "run", 5)
