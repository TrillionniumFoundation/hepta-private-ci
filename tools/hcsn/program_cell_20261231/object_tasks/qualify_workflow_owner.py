"""Frozen, finite integration contracts for the real Session-backed Workflow."""
import argparse
from dataclasses import asdict, replace
from enum import Enum
import hashlib
import json
from pathlib import Path
import sys
from threading import Barrier, Thread
import time
import unittest

from .objects import Frame, Goal, Node
from .policy import Model
from .session import Outcome, Session
from .workflow_owner import Stage, Status, Workflow, WorkflowStopped


def plain(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(x) for x in value]
    return value


def canonical(value):
    return (json.dumps(plain(value), sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


class World:
    """External finite state; success follows uid/geometry, not program output."""
    def __init__(self):
        self.stage, self.revision, self.time = 0, 0, 0
        self.nodes = (Node("first", "button", "alpha", (30, 20, 90, 60)),
                      Node("second", "button", "beta", (100, 80, 180, 120)))

    def frame(self, *, kind="candidate"):
        self.revision += 1
        self.time += 10
        nodes = (self.nodes[min(self.stage, 1)],) if self.stage < 2 else ()
        if kind == "missing":
            nodes = ()
        if kind == "ambiguous":
            nodes += (replace(nodes[0], uid="duplicate"),)
        return Frame(self.revision, self.time, 300, 200, nodes)

    def act(self, ticket, *, suppressed):
        proposal, node = ticket.proposal, self.nodes[self.stage]
        if proposal.node != node or node not in proposal.frame.nodes:
            raise AssertionError("world rejects wrong target uid/observation")
        x0, y0, x1, y1 = node.bounds
        if not (x0 < proposal.point[0] < x1 and y0 < proposal.point[1] < y1):
            raise AssertionError("world rejects point outside target")
        before = self.stage
        if not suppressed:
            self.stage += 1
        return (Outcome.NO_EFFECT_CONFIRMED if suppressed else Outcome.POSTCONDITION_OBSERVED,
                dict(stage_before=before, stage_after=self.stage, dispatched=not suppressed,
                     explicit_suppression=suppressed, proposal=asdict(ticket)))


class Contracts(unittest.TestCase):
    parent = child = emit = None

    def flow(self, models=None, *, budget=3, caps=(2, 2), deadline=1000, timeout=200):
        models = (self.child, self.parent) if models is None else models
        goals = (Goal("button", "alpha"), Goal("button", "beta"))
        stages = tuple(Stage(m, goals[i], caps[i]) for i, m in enumerate(models))
        flow = Workflow(stages, total_attempts=budget, start_ns=0, deadline_ns=deadline,
                        pending_timeout_ns=timeout, max_age_ns=50)
        self.record("created", flow)
        return flow

    def record(self, operation, flow, **details):
        self.emit(dict(test=self.id(), operation=operation, snapshot=asdict(flow.snapshot()), **details))
        s = flow.snapshot()
        completed = {row.session_id: row.attempts for row in s.completed}
        if s.session_id is not None:
            completed[s.session_id] = s.attempts
        self.assertEqual(s.used, sum(completed.values()))
        self.assertLessEqual(s.used, s.total_budget)

    def reject_unchanged(self, flow, call, error=ValueError):
        before = flow.snapshot()
        with self.assertRaises(error):
            call()
        self.assertEqual(flow.snapshot(), before)
        self.record("rejected_unchanged", flow)

    def attempt(self, flow, world, *, suppressed=False):
        frame = world.frame()
        ticket = flow.observe(frame, now_ns=world.time)
        self.assertIsNotNone(ticket)
        self.assertIs(flow.revalidate(ticket, frame, now_ns=world.time), ticket)
        self.record("proposal", flow, ticket=asdict(ticket))
        outcome, receipt = world.act(ticket, suppressed=suppressed)
        self.emit(dict(test=self.id(), operation="finite_world", receipt=receipt))
        later = world.frame()
        self.assertIsNone(flow.observe(later, now_ns=world.time))
        self.assertIs(flow.snapshot().pending, ticket)
        self.record("pending_observe", flow)
        result = flow.feedback(ticket, outcome, observed_revision=later.revision, now_ns=world.time)
        self.record("feedback", flow, outcome=outcome.value, ticket=asdict(ticket))
        return ticket, result

    def test_recovery_then_distinct_second_model(self):
        f, w = self.flow(), World()
        original = f.snapshot().session_id
        _, a = self.attempt(f, w, suppressed=True)
        self.assertEqual((a.status, a.used, a.stage, a.session_id), (Status.RUNNING, 1, 0, original))
        _, b = self.attempt(f, w)
        self.assertEqual((b.used, b.stage, b.session_count, b.attempt_cap), (2, 1, 2, 1))
        self.assertNotEqual(b.session_id, original)
        self.assertEqual((b.completed[0].model_id, b.model_id), (self.child.identity, self.parent.identity))
        _, c = self.attempt(f, w)
        self.assertEqual((c.status, c.used, len(c.completed), w.stage), (Status.SUCCEEDED, 3, 2, 2))

    def test_parent_failure_never_rebuilds(self):
        f, w = self.flow((self.parent, self.child)), World()
        _, s = self.attempt(f, w, suppressed=True)
        self.assertEqual((s.status, s.used, s.session_count, w.stage), (Status.FAILED, 1, 1, 0))
        self.reject_unchanged(f, lambda: f.observe(w.frame(), now_ns=30), WorkflowStopped)

    def test_budget_two_confirmed_miss_prunes_without_extra_attempt(self):
        for model, expected in ((self.parent, Status.FAILED), (self.child, Status.BUDGET_INFEASIBLE)):
            f, w = self.flow((model, self.child), budget=2), World()
            _, s = self.attempt(f, w, suppressed=True)
            self.assertEqual((s.status, s.used, s.remaining, len(s.completed)), (expected, 1, 1, 0))
            self.reject_unchanged(f, lambda: f.observe(w.frame(), now_ns=30), WorkflowStopped)

    def test_continuous_suppression_cannot_rebuild(self):
        f, w = self.flow((self.child, self.child)), World()
        self.attempt(f, w, suppressed=True)
        _, s = self.attempt(f, w, suppressed=True)
        self.assertEqual((s.status, s.used, s.session_count, len(s.completed)), (Status.BUDGET_INFEASIBLE, 2, 1, 0))

    def test_local_cap_also_stops(self):
        f, w = self.flow(budget=4, caps=(1, 2)), World()
        _, s = self.attempt(f, w, suppressed=True)
        self.assertEqual((s.status, s.used, s.remaining), (Status.STAGE_EXHAUSTED, 1, 3))

    def test_initial_plan_infeasible_creates_no_session(self):
        f = self.flow(budget=1)
        self.assertEqual((f.snapshot().status, f.snapshot().used, f.snapshot().session_count),
                         (Status.BUDGET_INFEASIBLE, 0, 0))
        self.reject_unchanged(f, lambda: f.observe(World().frame(), now_ns=10), WorkflowStopped)

    def test_model_change_preserves_remaining_budget(self):
        f, w = self.flow((self.parent, self.child)), World()
        self.attempt(f, w)
        _, s = self.attempt(f, w, suppressed=True)
        self.assertEqual((s.used, s.remaining, s.stage, s.model_id), (2, 1, 1, self.child.identity))
        _, s = self.attempt(f, w)
        self.assertEqual((s.status, s.used, w.stage), (Status.SUCCEEDED, 3, 2))

    def test_zero_remaining_with_pending_can_still_verify(self):
        f, w = self.flow(budget=2), World()
        self.attempt(f, w)
        frame = w.frame(); ticket = f.observe(frame, now_ns=w.time)
        self.assertEqual((f.snapshot().remaining, f.poll(now_ns=w.time).status), (0, Status.RUNNING))
        outcome, receipt = w.act(ticket, suppressed=False)
        self.emit(dict(test=self.id(), operation="finite_world", receipt=receipt))
        later = w.frame()
        s = f.feedback(ticket, outcome, observed_revision=later.revision, now_ns=w.time)
        self.assertEqual((s.status, s.used, w.stage), (Status.SUCCEEDED, 2, 2))
        self.record("last_pending_verified", f)

    def test_pending_timeout_preserves_unknown_and_rejects_replay(self):
        f, w = self.flow((self.child,), budget=2, timeout=10), World()
        frame = w.frame(); ticket = f.observe(frame, now_ns=10)
        before = f.snapshot()
        self.assertEqual(f.poll(now_ns=19).status, Status.RUNNING)
        after = f.poll(now_ns=20)
        self.assertEqual((after.status, after.reason, after.used), (Status.UNRESOLVED, "pending_deadline", 1))
        self.assertIs(after.pending, ticket)
        self.assertEqual((after.state, after.output, after.attempts, after.session_id),
                         (before.state, before.output, before.attempts, before.session_id))
        for call in (lambda: f.observe(frame, now_ns=21), lambda: f.revalidate(ticket, frame, now_ns=21),
                     lambda: f.feedback(ticket, Outcome.POSTCONDITION_OBSERVED, observed_revision=2, now_ns=21)):
            self.reject_unchanged(f, call, WorkflowStopped)
        self.assertIs(f.poll(now_ns=22).pending, ticket)
        self.record("pending_fenced", f)

    def test_global_deadline_admission_keeps_pending(self):
        f, w = self.flow((self.child,), budget=2, deadline=20, timeout=100), World()
        frame = w.frame(); ticket = f.observe(frame, now_ns=10)
        with self.assertRaises(WorkflowStopped):
            f.revalidate(ticket, frame, now_ns=20)
        self.assertEqual((f.snapshot().status, f.snapshot().reason), (Status.UNRESOLVED, "workflow_deadline"))
        self.assertIs(f.snapshot().pending, ticket)
        self.record("global_pending_fenced", f)

    def test_bound_uncertain_receipt_preserves_original_pending_frontier(self):
        f, w = self.flow(), World()
        frame = w.frame(); ticket = f.observe(frame, now_ns=10)
        before = f.snapshot()
        after = f.feedback(ticket, Outcome.EFFECT_UNCERTAIN, observed_revision=2, now_ns=20)
        self.assertEqual((after.status, after.reason, after.revision_floor, after.used),
                         (Status.UNRESOLVED, "feedback_uncertain", 2, 1))
        self.assertIs(after.pending, ticket)
        self.assertIs(f._frontier.session.pending, ticket.proposal)
        self.assertEqual((after.state, after.output, after.attempts, after.session_id),
                         (before.state, before.output, before.attempts, before.session_id))
        self.reject_unchanged(f, lambda: f.feedback(ticket, Outcome.NO_EFFECT_CONFIRMED, observed_revision=3, now_ns=21), WorkflowStopped)
        self.record("actual_uncertain_fenced", f)

    def test_missing_ambiguous_stale_and_invalid_end_via_poll(self):
        for kind in ("missing", "ambiguous", "stale", "invalid", "absent"):
            f, w = self.flow((self.child,), budget=2, deadline=100), World()
            if kind not in ("invalid", "absent"):
                frame = w.frame(kind="candidate" if kind == "stale" else kind)
                self.assertIsNone(f.observe(frame, now_ns=70 if kind == "stale" else 10))
            elif kind == "invalid":
                self.reject_unchanged(f, lambda: f.observe(object(), now_ns=10))
            self.assertEqual(f.snapshot().status, Status.RUNNING)
            s = f.poll(now_ns=100)
            self.assertEqual((s.status, s.used, len(s.completed)), (Status.EXPIRED, 0, 0))
            self.record("observation_gap_expired", f, kind=kind)

    def test_backward_clock_and_bad_clock_types_have_no_mutation(self):
        f, w = self.flow((self.child,), budget=2), World()
        frame = w.frame(); ticket = f.observe(frame, now_ns=10)
        for now in (9, True, 2**63):
            for call in (lambda n=now: f.observe(frame, now_ns=n), lambda n=now: f.poll(now_ns=n),
                         lambda n=now: f.revalidate(ticket, frame, now_ns=n),
                         lambda n=now: f.feedback(ticket, Outcome.NO_EFFECT_CONFIRMED, observed_revision=2, now_ns=n)):
                self.reject_unchanged(f, call)

    def test_invalid_observation_history_is_atomic(self):
        f, w = self.flow((self.child,), budget=2), World()
        frame = w.frame(); f.observe(frame, now_ns=10)
        bad = (object(), replace(frame, observed_ns=30), replace(frame, revision=0),
               replace(frame, nodes=()), replace(frame, revision=2, observed_ns=9))
        for changed in bad:
            self.reject_unchanged(f, lambda x=changed: f.observe(x, now_ns=20))

    def test_stage_handoff_preserves_history_and_rejects_old_handles(self):
        f, w = self.flow(), World()
        ticket, s = self.attempt(f, w)
        self.assertEqual((s.stage, s.revision_floor), (1, 2))
        self.reject_unchanged(f, lambda: f.observe(ticket.proposal.frame, now_ns=21))
        self.reject_unchanged(f, lambda: f.feedback(ticket, Outcome.POSTCONDITION_OBSERVED, observed_revision=3, now_ns=21))
        self.attempt(f, w)

    def test_equal_but_new_handle_and_foreign_workflow_refused(self):
        f, w = self.flow(), World()
        frame = w.frame(); ticket = f.observe(frame, now_ns=10)
        g = self.flow(); foreign = g.observe(frame, now_ns=10)
        for wrong in (replace(ticket), foreign, ticket.proposal, None):
            self.reject_unchanged(f, lambda x=wrong: f.revalidate(x, frame, now_ns=10))
            self.reject_unchanged(f, lambda x=wrong: f.feedback(x, Outcome.POSTCONDITION_OBSERVED, observed_revision=2, now_ns=20))

    def altered(self, event, update, output):
        w = self.child.program; count = w.rule_count
        rows = [r for r in range(count) if w.guard_weights[r*13+4+event] == 1]
        row = rows[0]
        updates, outputs = list(w.update_weights), list(w.output_weights)
        for i, value in enumerate(update): updates[i*count+row] = value
        for i, value in enumerate(output): outputs[i*count+row] = value
        return Model(replace(w, update_weights=tuple(updates), output_weights=tuple(outputs)), self.child.point_bytes)

    def test_initial_complete_cannot_skip_stage(self):
        bad = self.altered(0, (0, 0, 1, 0), (0, 0, 0, 1, 0, 0))
        with self.assertRaises(ValueError): self.flow((bad,), budget=1)

    def test_observe_complete_cannot_skip_verified_receipt(self):
        bad = self.altered(1, (-1, 0, 1, 0), (0, 0, 0, 1, 0, 0))
        f, w = self.flow((bad,), budget=1), World()
        self.reject_unchanged(f, lambda: f.observe(w.frame(), now_ns=10))

    def test_nonverified_complete_rejected_without_losing_pending(self):
        bad = self.altered(5, (-1, -1, 1, 0), (0, 0, 0, 1, 0, 0))
        f, w = self.flow((bad,), budget=2), World()
        frame = w.frame(); ticket = f.observe(frame, now_ns=10)
        self.reject_unchanged(f, lambda: f.feedback(ticket, Outcome.NO_EFFECT_CONFIRMED, observed_revision=2, now_ns=20))
        self.assertIs(f.snapshot().pending, ticket)

    def test_verified_without_done_rejected_without_handoff(self):
        bad = self.altered(4, (0, -1, 0, 0), (1, 0, 0, 0, 0, 0))
        f, w = self.flow((bad,), budget=2), World()
        frame = w.frame(); ticket = f.observe(frame, now_ns=10)
        self.reject_unchanged(f, lambda: f.feedback(ticket, Outcome.POSTCONDITION_OBSERVED, observed_revision=2, now_ns=20))

    def test_program_stop_while_pending_preserves_unresolved_frontier(self):
        bad = self.altered(7, (0, 0, 0, 0), (0, 0, 0, 0, 1, 0))
        f, w = self.flow((bad,), budget=2), World()
        frame = w.frame(); ticket = f.observe(frame, now_ns=10)
        before = f.snapshot()
        self.assertIsNone(f.observe(w.frame(), now_ns=20))
        after = f.snapshot()
        self.assertEqual((after.status, after.reason), (Status.UNRESOLVED, "program_stop_with_pending"))
        self.assertIs(after.pending, ticket)
        self.assertEqual((after.state, after.output, after.used), (before.state, before.output, before.used))
        self.record("pending_program_stop_fenced", f)

    def test_concurrent_observe_publishes_one_charged_proposal(self):
        f, w = self.flow((self.child,), budget=1), World()
        frame, barrier, results, errors = w.frame(), Barrier(3), [], []
        def worker():
            try:
                barrier.wait(); results.append(f.observe(frame, now_ns=10))
            except Exception as error:
                errors.append(repr(error))
        threads = [Thread(target=worker) for _ in range(2)]
        for thread in threads: thread.start()
        barrier.wait()
        for thread in threads: thread.join()
        self.assertEqual(errors, [])
        self.assertEqual((len(results), sum(x is not None for x in results), f.snapshot().used), (2, 1, 1))
        ticket = next(x for x in results if x is not None)
        self.assertIs(f.snapshot().pending, ticket)
        self.assertIs(type(f._frontier.session), Session)
        self.record("two_threads_one_proposal", f)


def main():
    parser = argparse.ArgumentParser()
    for name in ("parent", "candidate", "lock", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    output = Path(args.output); output.mkdir(parents=True, exist_ok=False)
    lock_path = Path(args.lock).resolve(); root = lock_path.parent
    lock_raw = lock_path.read_bytes()
    lock_sha = hashlib.sha256(lock_raw).hexdigest()
    lock = json.loads(lock_raw)
    files = {p: root/p for p in lock["files"]}
    before = {p: hashlib.sha256(path.read_bytes()).hexdigest() for p, path in files.items()}
    if before != lock["files"]:
        raise ValueError("frozen source/input/protocol identity mismatch")
    imports = {}
    for relative, path in files.items():
        if relative.startswith("source/") and path.suffix == ".py":
            module_name = relative.removeprefix("source/").removesuffix(".py").replace("/", ".")
            module = sys.modules["__main__" if path.resolve() == Path(__file__).resolve() else module_name]
            imports[module_name] = str(Path(module.__file__).resolve())
            if Path(module.__file__).resolve() != path.resolve():
                raise ValueError("runtime module escaped the frozen source tree")
    parent, child = Path(args.parent).read_bytes(), Path(args.candidate).read_bytes()
    if (hashlib.sha256(parent).hexdigest() != lock["parent_sha256"]
            or hashlib.sha256(child).hexdigest() != lock["candidate_sha256"]):
        raise ValueError("frozen model input mismatch")
    Contracts.parent, Contracts.child = Model.loads(parent), Model.loads(child)
    started = time.perf_counter()
    with (output/"TRACE.jsonl").open("xb") as stream:
        def emit(row):
            stream.write(canonical(row)); stream.flush()
        Contracts.emit = staticmethod(emit)
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Contracts))
    after = {p: hashlib.sha256(path.read_bytes()).hexdigest() for p, path in files.items()}
    lock_after = hashlib.sha256(lock_path.read_bytes()).hexdigest()
    report = dict(schema="hepta.workflow-owner.integration.v1",
        passed=result.wasSuccessful() and before == after and lock_sha == lock_after,
        tests_run=result.testsRun, failures=[(case.id(), detail) for case, detail in result.failures],
        errors=[(case.id(), detail) for case, detail in result.errors], before_sha256=before, after_sha256=after,
        lock_before_sha256=lock_sha, lock_after_sha256=lock_after,
        elapsed_seconds=time.perf_counter()-started, python=sys.version, runtime_imports=imports,
        application_calls=0, native_calls=0,
        environment="finite declared uid/geometry world and synthetic monotonic clock; no real application",
        old_panels_rerun=0, cost_scope="published proposals only; no general NDU claim")
    (output/"RESULT.json").write_bytes(canonical(report))
    print(json.dumps({k: v for k, v in report.items() if k not in ("before_sha256", "after_sha256")}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
