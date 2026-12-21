"""Pure codec/planning tests; no library, owner execution or scientific rerun."""

from dataclasses import replace
import importlib.util
from pathlib import Path
import struct
import sys
import unittest

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[3]
sys.path.insert(0, str(REPOSITORY))
sys.path.insert(0, str(REPOSITORY / "scripts"))

from scripts.hepta_cells.component_types import Budget, CellError, digest
from scripts.hepta_cells.native_persistent_pair import (
    COMMAND_SCHEMA, KERNEL, NativePersistentPairComponent, PairRejection,
    SLOTS, initial_pair_state, pair_digest, plan_pair_event, validate_pair_state,
)
from scripts.hepta_cells.native_persistent_runtime import HEADER, LIMIT, MAX
from scripts.hepta_cells.population import CellSpec

spec = importlib.util.spec_from_file_location("independent_register_oracle", HERE.parent / "persistent_memory/reference.py")
oracle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)
BUDGET = Budget(max_work_units=16, max_elapsed_ms=60000)


def initial():
    return initial_pair_state(digest(["pure-codec-fixture"]), "mem", "test", (7, 11))


def command(state, **changes):
    value = dict(schema=COMMAND_SCHEMA, owner_epoch=0, source_pair_digest=pair_digest(state),
                 macro_sequence=state["macro_sequence"] + 1, global_reset=False,
                 write=False, value_q24=0, read_first=True, read_latest=True)
    return dict(value, **changes)


def simulate(state, payload):
    raw, decoded = validate_pair_state(state, initial())
    plan = plan_pair_event(state, decoded, payload, 0, BUDGET)
    for item in plan.steps:
        status, output = oracle.transition(raw[item.slot], b"\x6d" * 88, item.workspace)
        if status != 88:
            raise AssertionError("pure plan was rejected by the independent integer specification")
        raw[item.slot] = output[16:84]
    result = dict(state, macro_revision=plan.macro_revision, macro_sequence=plan.macro_sequence,
                  **{f"{slot}_checkpoint_hex": raw[slot].hex() for slot in SLOTS})
    validate_pair_state(result, initial())
    return result, plan


class PairContractTests(unittest.TestCase):
    def test_event_index_oracle_preserves_first_and_updates_latest(self):
        state, segment, calls = initial(), [], 0
        events = [(False, False, 7), (False, True, LIMIT), (False, False, -LIMIT),
                  (False, True, -3), (True, True, 1), (False, True, -1),
                  (True, False, 12), (False, False, -12), (False, True, 0)]
        for index, (reset, write, value) in enumerate(events):
            if reset:
                segment = []
            if write:
                segment.append(value)
            state, plan = simulate(state, command(state, global_reset=reset, write=write, value_q24=value))
            calls += len(plan.steps)
            _, decoded = validate_pair_state(state, initial())
            expected = [segment[0], segment[-1]] if segment else [0, 0]
            self.assertEqual([decoded[slot]["values_q24"][0] for slot in SLOTS], expected)
            self.assertEqual([decoded[slot]["present"] for slot in SLOTS], [int(bool(segment))] * 2)
            self.assertEqual(state["macro_revision"], index + 1)
            self.assertEqual(len(plan.steps), sum(decoded[slot]["revision"] for slot in SLOTS) - (calls - len(plan.steps)))

    def test_coincident_reset_write_is_seven_real_commands(self):
        state, plan = simulate(initial(), command(initial(), global_reset=True, write=True, value_q24=-LIMIT))
        self.assertEqual([(item.slot, item.operation, item.stage) for item in plan.steps], [
            ("first", "reset", "global-reset"), ("latest", "reset", "global-reset"),
            ("first", "write", "first-write"), ("latest", "reset", "latest-reset"),
            ("latest", "write", "latest-write"), ("first", "read", "read"), ("latest", "read", "read")])
        _, decoded = validate_pair_state(state, initial())
        self.assertEqual([(decoded[s]["revision"], decoded[s]["memory_epoch"]) for s in SLOTS], [(3, 2), (4, 3)])
        self.assertEqual(plan.work_units, 15)

    def test_no_gate_event_has_no_native_hold_and_keeps_raw_pair(self):
        state, _ = simulate(initial(), command(initial(), write=True, value_q24=123, read_first=False, read_latest=False))
        new, plan = simulate(state, command(state, value_q24=-456, read_first=False, read_latest=False))
        self.assertEqual(plan.steps, ())
        self.assertEqual([new[f"{s}_checkpoint_hex"] for s in SLOTS], [state[f"{s}_checkpoint_hex"] for s in SLOTS])
        self.assertNotEqual(pair_digest(state), pair_digest(new))

    def test_whole_future_counter_schedule_is_checked_before_plan_returns(self):
        state = dict(initial(), macro_revision=MAX - 1, macro_sequence=MAX - 1)
        for slot, generation, revision in (("first", 7, 1), ("latest", 11, MAX - 1)):
            raw = HEADER.pack(1, 1, generation, 1, revision, revision, 1, 0) + struct.pack("<i", 12)
            state[f"{slot}_checkpoint_hex"] = raw.hex()
        _, decoded = validate_pair_state(state, initial())
        with self.assertRaisesRegex(PairRejection, "kernel_counter_exhausted"):
            plan_pair_event(state, decoded, command(state, write=True, read_first=False, read_latest=False), 0, BUDGET)
        # RESET alone fits; the later WRITE would overflow. There is no partial plan.
        result = plan_pair_event(state, decoded, command(state, read_first=False), 0, BUDGET)
        self.assertEqual(len(result.steps), 1)
        exhausted = dict(state, macro_revision=MAX, macro_sequence=MAX)
        _, decoded = validate_pair_state(exhausted, initial())
        with self.assertRaisesRegex(PairRejection, "stale_macro_sequence"):
            plan_pair_event(exhausted, decoded, command(exhausted, macro_sequence=MAX), 0, BUDGET)

    def test_epoch_capacity_and_stale_bindings_refuse_before_execution(self):
        state = dict(initial(), macro_revision=MAX - 1, macro_sequence=MAX - 1)
        for slot, generation in zip(SLOTS, (7, 11), strict=True):
            state[f"{slot}_checkpoint_hex"] = (HEADER.pack(1, 1, generation, MAX, MAX - 1, MAX - 1, 1, 0) + bytes(4)).hex()
        _, decoded = validate_pair_state(state, initial())
        with self.assertRaisesRegex(PairRejection, "kernel_counter_exhausted"):
            plan_pair_event(state, decoded, command(state, global_reset=True), 0, BUDGET)
        state = initial()
        _, decoded = validate_pair_state(state, initial())
        for changes in ({"owner_epoch": 1}, {"source_pair_digest": digest("other")}, {"macro_sequence": 0},
                        {"macro_sequence": True}, {"write": 1}, {"value_q24": 1.0}, {"value_q24": LIMIT + 1}):
            with self.assertRaises(PairRejection):
                plan_pair_event(state, decoded, command(state, **changes), 0, BUDGET)

    def test_all_serialized_and_work_budgets_are_preflighted(self):
        state = initial()
        _, decoded = validate_pair_state(state, state)
        payload = command(state, global_reset=True, write=True)
        for budget in (replace(BUDGET, max_work_units=14), replace(BUDGET, max_input_bytes=1),
                       replace(BUDGET, max_output_bytes=1), replace(BUDGET, max_state_bytes=1)):
            with self.assertRaises(PairRejection):
                plan_pair_event(state, decoded, payload, 0, budget)

    def test_slot_generation_and_macro_binding_are_not_interchangeable(self):
        state, _ = simulate(initial(), command(initial(), write=True, value_q24=1))
        swapped = dict(state, first_checkpoint_hex=state["latest_checkpoint_hex"], latest_checkpoint_hex=state["first_checkpoint_hex"])
        with self.assertRaises(CellError):
            validate_pair_state(swapped, initial())
        for field, value in (("identity", digest("other")), ("macro_revision", 0), ("macro_sequence", True),
                             ("execution_binding", {"cell_id": "other"})):
            with self.assertRaises(CellError):
                validate_pair_state(dict(state, **{field: value}), initial())

    def test_registry_is_frozen_mem_and_no_oracle_runtime_is_admitted(self):
        spec = CellSpec("mem", "MEM", "persistent_memory", KERNEL, digest("fixture"), "first-latest")
        self.assertEqual(CellSpec.from_record(spec.record()), spec)
        for changes in ({"lineage": "PRED"}, {"trainable": "heads"}, {"family": "stateful_temporal"}):
            with self.assertRaises(CellError):
                replace(spec, **changes)
        with self.assertRaises(CellError):
            NativePersistentPairComponent(object(), "mem", "run")


if __name__ == "__main__":
    unittest.main()
