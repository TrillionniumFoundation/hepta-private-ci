"""Tiny CPU shape and receipt tests. No model weights, training, network or user inputs."""
from dataclasses import replace
import json
import multiprocessing
from pathlib import Path
import tempfile
import unittest

from .baseline_preserving_memory_20261229.controller import ControlState
from .forward_meter import check_owner
from .forward_once import AlreadyClaimed, DispatchOwner, SingleUseForwardMeter
from .forward_process_interface_20261229.budget_types import (
    Binding, BudgetError, Cost, action_set_digest, digest_json,
)
from .test_forward_meter import CounterCalls, TRACE, tokens


def fixture(folder, owner_type=DispatchOwner):
    path = Path(folder) / "isolated.sqlite"
    owner = owner_type.create(path)
    actions = ("BASE", "MEMORY")
    objective = digest_json("tiny CPU call counter")
    binding = Binding(digest_json("no model"), objective, action_set_digest(actions),
                      digest_json("test shapes only"), digest_json("one dispatch opportunity"))
    owner.create_run("local", Cost(events=2), objective, maximum_operations=2)
    frontier = owner.register("local", "test", binding, digest_json("new"), actions)
    return owner, frontier, binding


def _worker(path, ticket, binding, start, report, success_only, historical):
    # All workers independently open the same file. Calls are recorded inside base(),
    # separately from the observer receipt and the owner's reservation projection.
    if historical:
        from .forward_meter import ForwardMeter
        from .forward_process_interface_20261229.shared_budget import BudgetOwner
        cls, owner_cls = ForwardMeter, BudgetOwner
    else:
        cls, owner_cls = SingleUseForwardMeter, DispatchOwner

    state = ControlState(3, 17)
    entry = Path(report).with_suffix(".entry")

    class Seen(CounterCalls):
        def base(self, x, cache):
            with entry.open("a", encoding="ascii") as out:
                out.write(str(x.shape[1]) + "\n")
            return super().base(x, cache)

    calls = Seen(state, None if success_only else "baseline")
    owner = owner_cls(path)
    meter = cls(calls.base, calls.create, owner=owner, binding=binding, **TRACE)
    x = tokens(3)
    if start is not None:
        start.wait(timeout=90)
    try:
        output, _ = meter.step(x, "BASE", state, ticket=ticket)
        if output is not calls.original:
            raise AssertionError("identity")
        outcome = "returned"
    except AlreadyClaimed:
        outcome = "claimed"
    except RuntimeError as exc:
        if success_only or str(exc) != "fixture detail must stay private":
            raise
        outcome = "injected_error"
    receipts = meter.receipts()
    if outcome == "claimed":
        if receipts or calls.calls or state.remaining != 17:
            raise AssertionError("second dispatch")
    elif len(receipts) != 1 or len(calls.calls) != 1 or state.remaining != 5:
        raise AssertionError("call count")
    Path(report).write_text(json.dumps(dict(outcome=outcome, receipts=receipts)), encoding="utf-8")


def race(folder, owner, binding, ticket, *, success_only=True, historical=False):
    ctx = multiprocessing.get_context("spawn")
    barrier = ctx.Barrier(2)

    def one(index, start):
        target = Path(folder) / ("attempt-" + str(index) + ".json")
        return ctx.Process(target=_worker, args=(str(owner.path), ticket, binding, start, str(target),
                                                  success_only, historical)), target

    pair = [one(0, barrier), one(1, barrier)]
    for proc, _ in pair:
        proc.start()
    for proc, _ in pair:
        proc.join()
        if proc.exitcode != 0:
            raise AssertionError("concurrent child failed")
    # Issue another local observation attempt only after both original interpreters have exited.
    # No one has completed the ticket yet, so the operation remains pending.
    last = one(2, None)
    last[0].start()
    last[0].join()
    if last[0].exitcode != 0:
        raise AssertionError("cold observer failed")
    observations = []
    for proc, target in pair + [last]:
        row = json.loads(target.read_bytes())
        mark = target.with_suffix(".entry")
        entries = list(map(int, mark.read_text().splitlines())) if mark.is_file() else []
        row.update(entries=entries, exit=proc.exitcode)
        observations.append(row)
    if owner.inspect("local")["operations"][0]["outcome"] != "pending":
        raise AssertionError("unrequested completion")
    return observations


class SingleUseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.owner, self.f, self.binding = fixture(self.folder)

    def linked(self, **kwargs):
        state = ControlState(3, kwargs.get("budget", 17))
        calls = CounterCalls(state)
        owner = DispatchOwner(self.owner.path)
        meter = SingleUseForwardMeter(calls.base, calls.create, owner=owner,
                                      binding=kwargs.get("binding", self.binding), **TRACE)
        return state, calls, meter

    def test_pending_ticket_in_two_children_and_cold_observer(self):
        self.check_race(True)

    def test_same_after_injected_exception(self):
        self.check_race(False)

    def check_race(self, success):
        t = self.owner.admit(self.f, "same", "BASE", Cost(events=1))
        reports = race(self.folder, self.owner, self.binding, t, success_only=success)
        self.assertCountEqual([r["outcome"] for r in reports[:2]],
                              ["returned" if success else "injected_error", "claimed"])
        self.assertEqual(reports[2]["outcome"], "claimed")
        self.assertEqual([entry for r in reports for entry in r["entries"]], [3])
        receipt, = [q for r in reports for q in r["receipts"]]
        self.assertIs(receipt["step_returned"], success)
        self.assertEqual(receipt["logical_event"]["charged"], 12)
        reopened = DispatchOwner(self.owner.path)
        self.assertTrue(reopened.entry_claimed(t))
        self.assertEqual(check_owner(receipt, reopened, t, self.binding)["owner_outcome"], "pending")
        final = "succeeded" if success else "failed"
        reopened.complete(t, digest_json(receipt), final)
        self.assertEqual(check_owner(receipt, self.owner, t, self.binding)["owner_outcome"], final)
        self.assertEqual(len(self.owner.reservation_projection("local")), 1)
        self.assertEqual(self.owner.inspect("local")["run"]["remaining"]["events"], 1)

    def test_refusal_after_claim_does_not_release_it(self):
        ticket = self.owner.admit(self.f, "refused", "MEMORY", Cost(events=1))
        s, c, m = self.linked(budget=12)
        with self.assertRaises(ValueError):
            m.step(tokens(1), "MEMORY", s, ticket=ticket)
        self.assertEqual(c.calls, [])
        self.assertTrue(self.owner.entry_claimed(ticket))
        s2, c2, m2 = self.linked()
        with self.assertRaises(AlreadyClaimed):
            m2.step(tokens(1), "MEMORY", s2, ticket=ticket)
        self.assertEqual(c2.calls, [])
        self.assertEqual(self.owner.inspect("local")["processes"][0]["status"], "pending")

    def test_binding_then_next_distinct_operation(self):
        t = self.owner.admit(self.f, "first", "BASE", Cost(events=1))
        other = replace(self.binding, support_digest=digest_json("other test scope"))
        s, c, m = self.linked(binding=other)
        with self.assertRaises(BudgetError):
            m.step(tokens(1), "BASE", s, ticket=t)
        self.assertEqual(c.calls, [])
        self.assertFalse(self.owner.entry_claimed(t))
        s, c, m = self.linked()
        m.step(tokens(1), "BASE", s, ticket=t)
        f = self.owner.complete(t, digest_json(m.receipts()[0]))
        second = self.owner.admit(f, "second", "MEMORY", Cost(events=1))
        m.step(tokens(1), "MEMORY", s, ticket=second)
        self.owner.complete(second, digest_json(m.receipts()[1]))
        self.assertTrue(self.owner.entry_claimed(t))
        self.assertTrue(self.owner.entry_claimed(second))
        self.assertEqual(self.owner.inspect("local")["run"]["used_operations"], 2)
        self.assertEqual([r[0] for r in c.calls],
                         ["baseline", "baseline", "optional_init", "optional_forward"])
