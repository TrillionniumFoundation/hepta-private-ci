"""Optional observation conformance. All forward callables are counters, never models."""

from pathlib import Path
import tempfile
import unittest

import torch

from .baseline_preserving_memory_20261229.controller import (
    ControlState, InstrumentedFast, OptionalMemoryController,
)
from .forward_process_interface_20261229.budget_types import Binding, Cost, action_set_digest, digest_json
from .forward_process_interface_20261229.shared_budget import BudgetOwner
from .forward_meter import ForwardMeter, Source, check_owner


STUB = Source("test_stub")
TRACE = dict(baseline=STUB, constructor=STUB, optional=STUB)


def tokens(n):
    return torch.zeros((1, n), dtype=torch.long, device="cpu")


class CounterCalls:
    def __init__(self, ledger, fail=None):
        self.ledger = ledger
        self.calls = []
        self.fail = fail
        self.original = None

    def record(self, stage, count):
        self.calls.append((stage, count, self.ledger.remaining))
        if self.fail == stage:
            raise RuntimeError("fixture detail must stay private")

    def base(self, x, cache):
        self.record("baseline", x.shape[1])
        self.original = {"state": (), "logits": torch.zeros((1, x.shape[1], 2), device="cpu")}
        return self.original

    def create(self):
        self.record("optional_init", None)
        return self.extra

    def extra(self, x, cache):
        self.record("optional_forward", x.shape[1])
        z = torch.zeros((1, 16), device="cpu")
        return {"state": () if self.fail == "cache" else ((z, z), (z, z)),
                "logits": torch.zeros((1, x.shape[1], 2), device="cpu")}


def create_fixture(n, budget, fail=None, **owner):
    state = ControlState(n, budget)
    calls = CounterCalls(state, fail)
    fast = InstrumentedFast(calls.base)
    return state, calls, fast, ForwardMeter(fast, calls.create, **TRACE, **owner)


def sample_owner(path):
    """Test-local counting profile only. No model and no historical reservations."""
    objective = digest_json("unit observation of an inert dispatch")
    actions = ("BASE", "MEMORY")
    binding = Binding(digest_json("counter only"), objective, action_set_digest(actions),
                      digest_json("shape-only fixture"), digest_json("one reservation per step"))
    owner = BudgetOwner.create(path)
    owner.create_run("unit", Cost(events=3), objective, maximum_operations=3)
    frontier = owner.register("unit", "counter", binding, digest_json("blank"), actions)
    return owner, binding, frontier


class DispatchTest(unittest.TestCase):
    def assert_calls(self, calls, meter):
        flattened = [(q["phase"], q["input_count"], q["balance_at_entry"])
                     for r in meter.receipts() for q in r["calls"]]
        self.assertEqual(calls.calls, flattened)
        for r in meter.receipts():
            self.assertTrue(all(q["source"]["kind"] == "test_stub" for q in r["calls"]))
            self.assertEqual(sum(q["logical_debit_since_previous_entry"] for q in r["calls"]),
                             r["balance_before"] - r["balance_after"])
            self.assertTrue(all(v is None for v in r["observed_cost"].values()))
            self.assertNotIn("fixture detail must stay private", str(r))

    def test_base_identity_and_grouping(self):
        s, c, fast, m = create_fixture(10, 40)
        for n in (3, 7):
            result, _ = m.step(tokens(n), "BASE", s)
            self.assertIs(result, c.original)
            self.assertIs(result, fast.last_result)
        self.assertEqual((fast.calls, fast.tokens), (2, 10))
        self.assertEqual(c.calls, [("baseline", 3, 28), ("baseline", 7, 0)])
        self.assert_calls(c, m)
        self.assertTrue(all(r["owner_at_entry"] is None for r in m.receipts()))

    def test_uninstrumented_controller_agrees(self):
        s, c, _, m = create_fixture(5, 31)
        plain = ControlState(5, 31)
        other = CounterCalls(plain)
        ref = OptionalMemoryController(other.base, other.create)
        for n, a in [(2, "MEMORY"), (1, "BASE"), (1, "MEMORY"), (1, "BASE")]:
            out, event = m.step(tokens(n), a, s)
            orig, reference = ref.step(tokens(n), a, plain)
            self.assertEqual(event, reference)
            self.assertEqual(out is c.original, orig is other.original)
            self.assertEqual((s.remaining, s.future_inputs), (plain.remaining, plain.future_inputs))
        self.assertEqual(c.calls, other.calls)
        self.assertEqual((s.memory_init_attempts, s.memory_attempt_tokens), (1, 3))
        self.assertEqual([q["logical_debit_since_previous_entry"] for q in m.receipts()[0]["calls"]],
                         [8, 3, 4])
        self.assert_calls(c, m)

    def test_fallback_retains_debits_and_separates_return(self):
        for stage, charge, returned in [
            ("optional_init", 7, [True, False]),
            ("optional_forward", 9, [True, True, False]),
            ("cache", 9, [True, True, True]),
        ]:
            with self.subTest(stage=stage):
                s, c, _, m = create_fixture(3, 17, stage)
                result, _ = m.step(tokens(1), "MEMORY", s)
                self.assertIs(result, c.original)
                row, = m.receipts()
                self.assertEqual(row["logical_event"]["charged"], charge)
                self.assertEqual(row["logical_event"]["outcome"], "explicit_base_fallback")
                self.assertEqual([e["returned"] for e in row["calls"]], returned)
                self.assertTrue(row["step_returned"])
                with self.assertRaises(ValueError):
                    m.step(tokens(1), "MEMORY", s)
                self.assertIsNone(m.receipts()[-1]["logical_event"])
                self.assertEqual(m.receipts()[-1]["calls"], [])
                self.assert_calls(c, m)

    def test_baseline_exception_and_fresh_denial(self):
        s, c, _, m = create_fixture(3, 17)
        m.step(tokens(1), "BASE", s)
        c.fail = "baseline"
        with self.assertRaisesRegex(RuntimeError, "fixture detail"):
            m.step(tokens(1), "MEMORY", s)
        failure = m.receipts()[-1]
        self.assertEqual(failure["logical_event"]["outcome"], "baseline_failed")
        self.assertFalse(failure["calls"][0]["returned"])
        self.assertTrue(failure["terminal"])
        self.assertFalse(failure["step_returned"])
        for action in ("BASE", "MEMORY"):
            with self.assertRaises(RuntimeError):
                m.step(tokens(1), action, s)
            self.assertIsNone(m.receipts()[-1]["logical_event"])
            self.assertFalse(m.receipts()[-1]["calls"])
        self.assertEqual((s.remaining, s.future_inputs, len(c.calls)), (9, 1, 2))
        self.assert_calls(c, m)

    def test_preflight_rejection_is_not_an_attempt(self):
        s, c, _, m = create_fixture(3, 12)
        with self.assertRaises(ValueError):
            m.step(tokens(1), "MEMORY", s)
        row, = m.receipts()
        self.assertEqual((row["balance_after"], row["calls"], row["logical_event"]), (12, [], None))
        m.step(tokens(3), "BASE", s)
        self.assert_calls(c, m)

    def test_previous_receipts_are_detached(self):
        s, c, _, m = create_fixture(1, 4)
        _, event = m.step(tokens(1), "BASE", s)
        a = m.receipts()
        a[0]["calls"].clear()
        event.clear()
        self.assertEqual(m.receipts()[0]["logical_event"]["charged"], 4)
        self.assert_calls(c, m)

    def test_default_unlinked_origins_remain_unknown(self):
        state = ControlState(1, 4)
        calls = CounterCalls(state)
        m = ForwardMeter(calls.base, calls.create)
        m.step(tokens(1), "BASE", state)
        self.assertEqual(m.receipts()[0]["calls"][0]["source"],
                         {"kind": "unknown", "artifact_sha256": None})


class NativeOwnerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "only-test.sqlite"
        self.owner, self.binding, self.f = sample_owner(self.path)
        self.state, self.calls, _, self.meter = create_fixture(
            3, 17, owner=self.owner, binding=self.binding,
        )

    def test_real_ticket_readback_and_reopen(self):
        t = self.owner.admit(self.f, "op", "MEMORY", Cost(events=1))
        self.meter.step(tokens(1), "MEMORY", self.state, ticket=t)
        row, = self.meter.receipts()
        self.assertEqual(len(row["calls"]), 3)
        self.assertEqual(row["logical_event"]["charged"], 9)
        self.assertEqual(row["owner_at_entry"]["reserved_cost"]["events"], 1)
        self.assertEqual(check_owner(row, self.owner, t, self.binding)["owner_outcome"], "pending")
        self.owner.complete(t, digest_json("local-counter-only"))
        reopened = BudgetOwner(self.path)
        self.assertEqual(check_owner(row, reopened, t, self.binding)["owner_outcome"], "succeeded")
        self.assertEqual(reopened.inspect("unit")["run"]["remaining"]["events"], 2)
        self.assertEqual(len(reopened.reservation_projection("unit")), 1)

    def test_failed_ticket_does_not_auto_complete_or_refund(self):
        self.calls.fail = "baseline"
        t = self.owner.admit(self.f, "op", "MEMORY", Cost(events=1))
        with self.assertRaises(RuntimeError):
            self.meter.step(tokens(1), "MEMORY", self.state, ticket=t)
        row, = self.meter.receipts()
        self.assertEqual(row["logical_event"]["charged"], 4)
        self.assertEqual(check_owner(row, self.owner, t, self.binding)["owner_outcome"], "pending")
        self.owner.complete(t, digest_json("explicit failure"), "failed")
        self.assertEqual(check_owner(row, self.owner, t, self.binding)["owner_outcome"], "failed")
        self.assertEqual(BudgetOwner(self.path).inspect("unit")["run"]["remaining"]["events"], 2)

    def test_repeated_or_mismatched_step_not_observed(self):
        t = self.owner.admit(self.f, "op", "BASE", Cost(events=1))
        with self.assertRaises(ValueError):
            self.meter.step(tokens(1), "MEMORY", self.state, ticket=t)
        self.assertFalse(self.calls.calls)
        self.meter.step(tokens(1), "BASE", self.state, ticket=t)
        with self.assertRaises(ValueError):
            self.meter.step(tokens(1), "BASE", self.state, ticket=t)
        self.assertEqual(len(self.calls.calls), 1)
        self.owner.complete(t, digest_json("complete"))
        with self.assertRaises(ValueError):
            self.meter.step(tokens(1), "BASE", self.state, ticket=t)
        self.assertEqual(len(self.meter.receipts()), 1)

    def test_ticketless_linked_call_stops_before_forward(self):
        with self.assertRaises(ValueError):
            self.meter.step(tokens(1), "BASE", self.state)
        self.assertFalse(self.calls.calls)
        self.assertFalse(self.meter.receipts())

    def test_owner_preheld_but_logical_preflight_denied(self):
        state, calls, _, meter = create_fixture(3, 12, owner=self.owner, binding=self.binding)
        t = self.owner.admit(self.f, "op", "MEMORY", Cost(events=1))
        with self.assertRaises(ValueError):
            meter.step(tokens(1), "MEMORY", state, ticket=t)
        row, = meter.receipts()
        self.assertEqual((row["calls"], calls.calls, row["logical_event"]), ([], [], None))
        self.assertEqual((row["balance_before"], row["balance_after"]), (12, 12))
        self.assertEqual(check_owner(row, self.owner, t, self.binding)["owner_outcome"], "pending")
        self.owner.complete(t, digest_json("step was refused"), "failed")
        self.assertEqual(self.owner.inspect("unit")["run"]["remaining"]["events"], 2)

    def test_fallback_does_not_choose_ticket_outcome(self):
        self.calls.fail = "optional_forward"
        t = self.owner.admit(self.f, "op", "MEMORY", Cost(events=1))
        output, _ = self.meter.step(tokens(1), "MEMORY", self.state, ticket=t)
        self.assertIs(output, self.calls.original)
        row, = self.meter.receipts()
        self.assertEqual(row["logical_event"]["outcome"], "explicit_base_fallback")
        self.assertFalse(row["calls"][-1]["returned"])
        self.assertTrue(row["step_returned"])
        self.assertEqual(check_owner(row, self.owner, t, self.binding)["owner_outcome"], "pending")
        self.owner.complete(t, digest_json("counter fixture stopped"), "stopped")
        self.assertEqual(check_owner(row, self.owner, t, self.binding)["owner_outcome"], "stopped")

    def test_one_reservation_per_dispatch_not_per_phase(self):
        t = self.owner.admit(self.f, "op", "MEMORY", Cost(events=1))
        self.meter.step(tokens(1), "MEMORY", self.state, ticket=t)
        row, = self.meter.receipts()
        self.assertTrue(all("reserved_cost" not in call for call in row["calls"]))
        self.owner.complete(t, digest_json(row))
        reopened = BudgetOwner(self.path)
        outcome = check_owner(row, reopened, t, self.binding)
        self.assertEqual(outcome["result_digest"], outcome["receipt_sha256"])
        self.assertEqual(reopened.inspect("unit")["run"]["used_operations"], 1)
        self.assertEqual(sum(call["input_count"] is not None for call in row["calls"]), 2)
