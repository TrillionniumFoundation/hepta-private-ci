"""Pure codec/preflight checks. These do not construct owner or load a library."""

from dataclasses import replace
import importlib.util
import struct
import unittest

from owner_fixture import CAPACITY, GENERATION, LAG, MAIN_VALUES, NUMERIC
from scripts.hepta_cells.component_types import Budget, CellError, digest
from scripts.hepta_cells.native_ring_delay import (COMMAND_SCHEMA, KERNEL, RingRejection,
    initial_ring_state, plan_ring_event, state_digest, validate_ring_state)
from scripts.hepta_cells.native_ring_runtime import HEADER, MAGIC, MAX, decode_checkpoint, validate_completed_frame
from scripts.hepta_cells.population import CellSpec

spec = importlib.util.spec_from_file_location("ring_contract_independent_specification", NUMERIC / "reference.py")
oracle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)


class RingContractTests(unittest.TestCase):
    def setUp(self):
        self.initial = initial_ring_state(digest(["pure-contract-check"]), "mem", "unit", CAPACITY, GENERATION)

    def command(self, state, **changes):
        return dict(dict(schema=COMMAND_SCHEMA, operation="push_read", owner_epoch=0,
                         source_state_digest=state_digest(state), macro_sequence=state["macro_sequence"] + 1,
                         value_q24=0), **changes)

    def advance_specification(self, state, **changes):
        raw, decoded = validate_ring_state(state, self.initial)
        plan = plan_ring_event(state, decoded, self.command(state, **changes), 0, Budget(), LAG)
        outputs = []
        for step in plan.steps:
            status, output = oracle.transition(raw, b"\x6d" * 104, step.workspace)
            self.assertEqual(status, 104)
            next_raw = validate_completed_frame(raw, step.workspace, output)
            self.assertEqual(next_raw, oracle.next_checkpoint(output))
            raw = next_raw
            outputs.append(output)
        target = dict(state, checkpoint_hex=raw.hex(), macro_revision=plan.macro_revision, macro_sequence=plan.macro_sequence)
        validate_ring_state(target, self.initial)
        return target, outputs

    def test_history_zero_and_wrap(self):
        state, readouts = self.initial, []
        for cue in MAIN_VALUES:
            state, outputs = self.advance_specification(state, value_q24=cue)
            readouts.append(oracle.readout(outputs[-1]))
        self.assertEqual(readouts, [(0, 1, 0)] * 4 + [(1, 1, 0), (1, 1, 1 << 24)])

    def test_reset_and_refill(self):
        state, _ = self.advance_specification(self.initial, value_q24=3 << 24)
        state, outputs = self.advance_specification(state, operation="reset")
        self.assertEqual(oracle.readout(outputs[-1]), (0, 0, 0))
        self.assertEqual(decode_checkpoint(bytes.fromhex(state["checkpoint_hex"]))["count"], 0)
        _, outputs = self.advance_specification(state, value_q24=8 << 24)
        self.assertEqual(oracle.readout(outputs[-1]), (0, 2, 0))

    def test_partial_push_is_not_a_completed_macro(self):
        raw, decoded = validate_ring_state(self.initial, self.initial)
        plan = plan_ring_event(self.initial, decoded, self.command(self.initial), 0, Budget(), LAG)
        _, output = oracle.transition(raw, b"\x6d" * 104, plan.steps[0].workspace)
        partial = dict(self.initial, checkpoint_hex=oracle.next_checkpoint(output).hex(), macro_revision=1, macro_sequence=1)
        with self.assertRaises(CellError):
            validate_ring_state(partial, self.initial)

    def test_reserve_two_counters_before_first_call(self):
        macro, revision = (MAX - 1) // 2, MAX - 1
        raw = HEADER.pack(MAGIC, CAPACITY, GENERATION, 1, revision, revision, macro % CAPACITY, CAPACITY) + bytes(4 * CAPACITY)
        state = dict(self.initial, checkpoint_hex=raw.hex(), macro_revision=macro, macro_sequence=macro)
        _, decoded = validate_ring_state(state, self.initial)
        with self.assertRaisesRegex(RingRejection, "kernel_counter_exhausted"):
            plan_ring_event(state, decoded, self.command(state), 0, Budget(), LAG)
        plan = plan_ring_event(state, decoded, self.command(state, operation="reset"), 0, Budget(), LAG)
        self.assertEqual(len(plan.steps), 1)

    def test_macro_push_count_rejects_unreachable_history(self):
        for epoch, revision, count in ((2, 3, 2), (1, 4, 1)):
            raw = HEADER.pack(MAGIC, CAPACITY, GENERATION, epoch, revision, revision, count, count) + bytes(4 * CAPACITY)
            decode_checkpoint(raw)  # Structurally valid at the wider numerical ABI.
            state = dict(self.initial, checkpoint_hex=raw.hex(), macro_revision=2, macro_sequence=2)
            with self.subTest(epoch=epoch), self.assertRaisesRegex(CellError, "macro PUSH count"):
                validate_ring_state(state, self.initial)

    def test_full_work_and_serialization_preflight(self):
        _, decoded = validate_ring_state(self.initial, self.initial)
        for budget in (Budget(max_work_units=12), Budget(max_input_bytes=1),
                       Budget(max_state_bytes=1), Budget(max_output_bytes=1)):
            with self.subTest(budget=budget), self.assertRaises(RingRejection):
                plan_ring_event(self.initial, decoded, self.command(self.initial), 0, budget, LAG)
        accepted = plan_ring_event(self.initial, decoded, self.command(self.initial), 0, Budget(max_work_units=13), LAG)
        self.assertEqual(accepted.work_units, 13)

    def test_stale_binding_and_noncanonical_scalar(self):
        _, decoded = validate_ring_state(self.initial, self.initial)
        for changes, reason in ((dict(owner_epoch=1), "stale_owner_epoch"),
                                (dict(source_state_digest=digest(["other"])), "stale_state"),
                                (dict(value_q24=True), "invalid_macro_frame"),
                                (dict(operation="reset", value_q24=1), "invalid_macro_frame")):
            with self.subTest(changes=changes), self.assertRaisesRegex(RingRejection, reason):
                plan_ring_event(self.initial, decoded, self.command(self.initial, **changes), 0, Budget(), LAG)

    def test_actual_completed_frame_parser_rejects_false_validity(self):
        raw, decoded = validate_ring_state(self.initial, self.initial)
        plan = plan_ring_event(self.initial, decoded, self.command(self.initial), 0, Budget(), LAG)
        _, pushed = oracle.transition(raw, b"\x6d" * 104, plan.steps[0].workspace)
        pushed = oracle.next_checkpoint(pushed)
        _, output = oracle.transition(pushed, b"\x6d" * 104, plan.steps[1].workspace)
        malformed = bytearray(output)
        struct.pack_into("<Q", malformed, 0, 1)
        with self.assertRaises(CellError):
            validate_completed_frame(pushed, plan.steps[1].workspace, bytes(malformed))

    def test_population_scope_stays_mem_frozen(self):
        record = CellSpec("mem", "MEM", "persistent_memory", KERNEL, digest(["scope"]), "pure-scope")
        for changes in (dict(lineage="PRED"), dict(trainable="heads")):
            with self.subTest(changes=changes), self.assertRaises(CellError):
                replace(record, **changes)


if __name__ == "__main__":
    unittest.main()
