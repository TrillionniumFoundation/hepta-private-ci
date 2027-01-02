"""Complete the failed normal case; retain the prior passing case without rerunning it."""

import argparse
from contextlib import ExitStack
from dataclasses import asdict, replace
from enum import Enum
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


def write(path, value):
    path.write_text(
        json.dumps(
            value,
            indent=2,
            sort_keys=True,
            default=lambda x: x.value if isinstance(x, Enum) else str(x),
        )
        + "\n"
    )


class InjectedFutureStart(RuntimeError):
    """A declared refusal before the second native Program entry."""


class Scenario:
    def __init__(self, args, name, api):
        self.args, self.name, self.api = args, name, api
        self.directory = args.output / name
        self.directory.mkdir(exist_ok=False)
        self.trace = (self.directory / "TRACE.jsonl").open("x")
        self.records = []
        self.owner = api["DurableOwner"].create(self.directory / "ledger.sqlite")
        self.owner.create_run(
            name, api["Cost"](neural_calls=20), "1" * 64, maximum_operations=20
        )
        self.budget = api["WorkflowComputeBudget"](
            self.owner, name, "workflow", "1" * 64
        )
        self.bindings, self.controller = [], None
        self.entered = {"program": 0, "point": 0}
        self.returned = {"program": 0, "point": 0}
        self.injected, self.closed_refusals, self.fail_start = 0, 0, False
        self.expected = None
        raw = [
            (args.legacy / "inputs" / filename).read_bytes()
            for filename in ("strict_parent.json", "recovery_child.json")
        ]
        if [hashlib.sha256(x).hexdigest() for x in raw] != [
            "7c6a98def835452c386aa1edec91a5fe6e82d9e9dee20ba5a30abb35e01e471d",
            "5da40d819cb8bbd9f6c68818f4b673bee73263fa3aa98710aef2ae0c0a9daf1c",
        ]:
            raise ValueError("frozen model bytes differ")
        self.models = [api["Model"].loads(x) for x in raw]
        for stage, directory in enumerate(("object_0", "object_1")):
            program = api["NativeIntegerCell"](args.legacy / "integer" / directory)
            point = api["NativePointHead"](
                args.point / "build",
                self.models[stage],
                expected_build_sha256="e6f0ef6ea2b6cd4d6773437cf0be73fae1496267f5e70ac33f165f63c6c9ad39",
                expected_artifact_sha256="196130bc02985c9e0a95122c3e5ec5c5a010d216ef4e96ef2c477e35bbe78b12",
            )
            if program.calls != 0 or point.calls != 0:
                raise AssertionError("cold construction performed a counted forward")
            program.entry = self.wrap(program.entry, "program", stage)
            point.entry = self.wrap(point.entry, "point", stage)
            self.bindings.append(api["StageBackends"](program, point))

    def emit(self, event, **record):
        value = {
            "sequence": len(self.records),
            "case": self.name,
            "event": event,
            **record,
        }
        self.records.append(value)
        self.trace.write(json.dumps(value, sort_keys=True) + "\n")
        self.trace.flush()

    def phase(self, action, total, operations):
        self.expected = action, total, operations

    def pending_ledger(self):
        action, total, operations = self.expected
        observed = self.owner.inspect(
            self.name
        )  # A new SQLite connection observes committed data.
        status = self.budget.snapshot()
        pending = [row for row in observed["operations"] if row["outcome"] == "pending"]
        (process,) = observed["processes"]
        if (
            observed["run"]["remaining"]["neural_calls"] != 20 - total
            or observed["run"]["used_operations"] != operations
            or len(observed["operations"]) != operations
            or len(pending) != 1
            or process["status"] != "pending"
            or not status.closed
            or status.action != action
            or status.attempted_ticket is None
        ):
            raise AssertionError("native entry preceded its committed reservation")
        ticket = asdict(status.attempted_ticket)
        if (
            pending[0]["ticket"] != ticket
            or pending[0]["operation_id"] != process["pending_operation"]
            or ticket["action"] != action
            or ticket["cost"]
            != asdict(
                self.api["Cost"](
                    neural_calls={"construct": 1, "observe": 3, "feedback": 2}[action]
                )
            )
        ):
            raise AssertionError(
                "native entry is not bound to the exact pending ticket"
            )
        return observed

    def wrap(self, native_entry, kind, stage):
        def entry(*arguments):
            ledger = self.pending_ledger()
            if (
                kind == "program"
                and stage == 1
                and arguments[1] == 0
                and self.fail_start
            ):
                self.injected += 1
                self.emit(
                    "injection_before_ffi",
                    stage=stage,
                    state=arguments[0],
                    event_index=arguments[1],
                    ledger=ledger,
                )
                raise InjectedFutureStart("declared future start failure")
            self.entered[kind] += 1
            record = {"kind": kind, "stage": stage, "ledger": ledger}
            if kind == "program":
                record.update(state=arguments[0], event_index=arguments[1])
            else:
                record["input_hex"] = arguments[0].raw.hex()
            self.emit("ffi_enter", **record)
            result = int(native_entry(*arguments))
            self.returned[kind] += 1
            if kind == "point":
                record["output_hex"] = arguments[2].raw.hex()
            self.emit("ffi_return", result=result, **record)
            return result

        return entry

    def construct(self):
        api = self.api
        plan = tuple(
            api["Stage"](model, api["Goal"]("button", "stage" + str(i)), 2)
            for i, model in enumerate(self.models)
        )
        self.phase("construct", 1, 1)
        self.controller = api["Workflow"](
            plan,
            total_attempts=2,
            start_ns=0,
            deadline_ns=1000,
            pending_timeout_ns=100,
            max_age_ns=100,
            stage_backends=tuple(self.bindings),
            compute_budget=self.budget,
        )
        return self.controller

    def frame(self, stage, revision, observed):
        api = self.api
        node = api["Node"](
            "target_" + str(stage), "button", "stage" + str(stage), (10, 20, 91, 93)
        )
        return api["Frame"](revision, observed, 128, 128, (node,))

    def counts(self):
        return {
            "entered": self.entered.copy(),
            "returned": self.returned.copy(),
            "backend_counts": [
                [x.program_backend.calls, x.point_backend.calls] for x in self.bindings
            ],
            "injected_before_ffi": self.injected,
            "closed_refusals": self.closed_refusals,
        }

    def save(self):
        value = {
            "case": self.name,
            "counts": self.counts(),
            "ledger": self.owner.inspect(self.name),
            "compute": asdict(self.budget.snapshot()),
            "snapshot": None
            if self.controller is None
            else asdict(self.controller.snapshot()),
            "storage": self.owner.storage_receipt(self.name),
        }
        write(self.directory / "CASE.json", value)
        self.trace.close()
        return value


class NativeComputeTests(unittest.TestCase):
    arguments = None
    api = None
    saved = []

    def setUp(self):
        self.scenario = Scenario(self.arguments, self._testMethodName, self.api)

    def tearDown(self):
        self.saved.append(self.scenario.save())

    def settled(self, total, operations, status="active"):
        s = self.scenario
        observed = s.owner.inspect(s.name)
        self.assertEqual(observed["run"]["remaining"]["neural_calls"], 20 - total)
        self.assertEqual(observed["run"]["used_operations"], operations)
        self.assertEqual(len(observed["operations"]), operations)
        self.assertEqual([p["status"] for p in observed["processes"]], [status])
        self.assertFalse(
            any(op["outcome"] == "pending" for op in observed["operations"])
        )
        return observed

    def test_native_handoff(self):
        s = self.scenario
        # Exact oracle derived from the original four F32 coefficients and bounds.
        expected_point = (
            float.fromhex("0x1.21999ba000000p+4"),
            float.fromhex("0x1.4f3333a800000p+5"),
        )
        owner = s.construct()
        self.settled(1, 1)
        s.phase("observe", 4, 2)
        first = owner.observe(s.frame(0, 1, 10), now_ns=10)
        self.assertEqual(first.proposal.point, expected_point)
        self.assertEqual((first.stage, first.ordinal), (0, 1))
        self.settled(4, 2)
        s.phase("feedback", 6, 3)
        owner.feedback(
            first,
            self.api["Outcome"].POSTCONDITION_OBSERVED,
            observed_revision=2,
            now_ns=11,
        )
        handoff = owner.snapshot()
        self.assertEqual(
            (handoff.stage, handoff.session_count, len(handoff.completed)), (1, 2, 1)
        )
        self.assertNotEqual(handoff.session_id, first.proposal.session_id)
        self.assertIs(handoff.completed[0].proposal, first)
        self.settled(6, 3)
        s.phase("observe", 9, 4)
        second = owner.observe(s.frame(1, 2, 12), now_ns=12)
        self.assertEqual(second.proposal.point, expected_point)
        self.assertEqual((second.stage, second.ordinal), (1, 2))
        self.settled(9, 4)
        s.phase("feedback", 11, 5)
        owner.feedback(
            second,
            self.api["Outcome"].POSTCONDITION_OBSERVED,
            observed_revision=3,
            now_ns=13,
        )
        final = owner.snapshot()
        self.assertEqual(final.status, self.api["Status"].SUCCEEDED)
        self.assertEqual((final.used, final.remaining, len(final.completed)), (2, 0, 2))
        self.assertIs(final.completed[1].proposal, second)
        self.assertIsNone(final.pending)
        self.assertFalse(final.compute.closed)
        self.settled(11, 5)
        self.assertEqual(
            s.counts(),
            {
                "entered": {"program": 6, "point": 4},
                "returned": {"program": 6, "point": 4},
                "backend_counts": [[3, 2], [3, 2]],
                "injected_before_ffi": 0,
                "closed_refusals": 0,
            },
        )

    def test_native_future_start_fenced(self):
        s = self.scenario
        owner = s.construct()
        s.phase("observe", 4, 2)
        pending = owner.observe(s.frame(0, 1, 10), now_ns=10)
        before = owner.snapshot()
        s.fail_start = True
        s.phase("feedback", 6, 3)
        with self.assertRaises(InjectedFutureStart):
            owner.feedback(
                pending,
                self.api["Outcome"].POSTCONDITION_OBSERVED,
                observed_revision=2,
                now_ns=11,
            )
        after = owner.snapshot()
        self.assertEqual(replace(after, compute=before.compute), before)
        self.assertIs(after.pending, pending)
        self.assertEqual(after.completed, ())
        self.assertTrue(after.compute.closed)
        self.assertEqual(
            (
                after.compute.failure_phase,
                after.compute.failure_type,
                after.compute.settlement,
            ),
            ("execution", "InjectedFutureStart", "failed_recorded"),
        )
        self.assertEqual(
            after.compute.last_completed_frontier,
            before.compute.last_completed_frontier,
        )
        ledger = self.settled(6, 3, "failed")
        self.assertEqual(
            sorted(op["outcome"] for op in ledger["operations"]),
            ["failed", "succeeded", "succeeded"],
        )
        returns = [
            r
            for r in s.records
            if r["event"] == "ffi_return" and r["kind"] == "program"
        ]
        (injection,) = [r for r in s.records if r["event"] == "injection_before_ffi"]
        self.assertEqual((returns[-1]["stage"], returns[-1]["event_index"]), (0, 4))
        self.assertLess(returns[-1]["sequence"], injection["sequence"])
        counts = s.counts()
        actions = [
            lambda: owner.feedback(
                pending,
                self.api["Outcome"].POSTCONDITION_OBSERVED,
                observed_revision=2,
                now_ns=12,
            ),
            lambda: owner.observe(s.frame(0, 2, 13), now_ns=13),
        ]
        for action in actions:
            with self.assertRaisesRegex(self.api["BudgetError"], "consumer is closed"):
                action()
            s.closed_refusals += 1
            self.assertEqual(owner.snapshot(), after)
            self.assertEqual(s.owner.inspect(s.name), ledger)
            self.assertEqual(s.entered, counts["entered"])
            self.assertEqual(s.returned, counts["returned"])
        self.assertEqual(
            s.counts(),
            {
                "entered": {"program": 3, "point": 2},
                "returned": {"program": 3, "point": 2},
                "backend_counts": [[3, 2], [0, 0]],
                "injected_before_ffi": 1,
                "closed_refusals": 2,
            },
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runtime", "legacy", "point", "output", "protocol"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.runtime.resolve(strict=True)))
    from tools.hcsn.program_cell_20261231.object_tasks.hia_integer import (
        NativeIntegerCell,
    )
    from tools.hcsn.program_cell_20261231.object_tasks.hia_point import NativePointHead
    from tools.hcsn.program_cell_20261231.object_tasks.objects import Frame, Goal, Node
    from tools.hcsn.program_cell_20261231.object_tasks import policy
    from tools.hcsn.program_cell_20261231.object_tasks.session import Outcome
    from tools.hcsn.program_cell_20261231.object_tasks.workflow_owner import (
        Stage,
        StageBackends,
        Status,
        Workflow,
    )
    from tools.hcsn.program_cell_20261231.object_tasks.workflow_compute import (
        WorkflowComputeBudget,
    )
    from research.ndu_portfolio_continuation_20261229.natural_inputs.durable_state_v1.budget_types import (
        BudgetError,
        Cost,
    )
    from research.ndu_portfolio_continuation_20261229.natural_inputs.durable_state_v1.durable_owner import (
        DurableOwner,
    )

    NativeComputeTests.arguments = args
    NativeComputeTests.api = dict(
        NativeIntegerCell=NativeIntegerCell,
        NativePointHead=NativePointHead,
        Frame=Frame,
        Goal=Goal,
        Node=Node,
        Model=policy.Model,
        Outcome=Outcome,
        Stage=Stage,
        StageBackends=StageBackends,
        Status=Status,
        Workflow=Workflow,
        WorkflowComputeBudget=WorkflowComputeBudget,
        BudgetError=BudgetError,
        Cost=Cost,
        DurableOwner=DurableOwner,
    )
    protocol = json.loads(args.protocol.read_bytes())
    forbidden = []

    def denied(*args, **kwargs):
        forbidden.append("python_forward_or_model_generation")
        raise AssertionError("this gate permits only the admitted native entries")

    with ExitStack() as stack:
        for obj, name in (
            (policy, "forward"),
            (policy.Model, "point"),
            (policy, "compile_program"),
            (policy.Model, "authored"),
            (policy, "differentiate_recovery"),
        ):
            stack.enter_context(patch.object(obj, name, denied))
        suite = unittest.TestSuite(
            NativeComputeTests(name) for name in protocol["test_names"]
        )
        result = unittest.TextTestRunner(verbosity=2).run(suite)
    actual = {
        "program": sum(
            x["counts"]["returned"]["program"] for x in NativeComputeTests.saved
        ),
        "point": sum(
            x["counts"]["returned"]["point"] for x in NativeComputeTests.saved
        ),
    }
    success = (
        result.wasSuccessful()
        and result.testsRun == 1
        and not result.skipped
        and not forbidden
        and actual == protocol["expected_actual_ffi_returns"]
    )
    record = {
        "schema": "hepta.native-workflow.compute-qualification.v1",
        "success": success,
        "tests": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "actual_ffi_returns": actual,
        "forbidden_python_attempts": forbidden,
        "cases": NativeComputeTests.saved,
        "new_builds": 0,
        "device_calls": 0,
        "cross_process_workflow_recovery": False,
    }
    write(args.output / "RESULT.json", record)
    modules = sorted(
        {
            str(Path(m.__file__).resolve().relative_to(args.runtime.resolve()))
            for m in sys.modules.values()
            if getattr(m, "__file__", None)
            and Path(m.__file__).resolve().is_relative_to(args.runtime.resolve())
        }
    )
    write(args.output / "IMPORTED_RUNTIME.json", modules)
    print(json.dumps({k: v for k, v in record.items() if k != "cases"}, sort_keys=True))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
