"""Actual HIA state transitions, durable request isolation and cold recovery.

Set HEPTA_TEMPORAL_NATIVE_LIBRARY and HEPTA_TEMPORAL_NATIVE_SHA256 to the
separately qualified build. The suite fails when the supplied build is absent;
it never substitutes a Python state-transition implementation for HIA.
"""

import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict, replace
from fractions import Fraction
from pathlib import Path

from .component_types import Budget, CellError, Partition, StepContext, digest
from .deterministic import NumericAlgorithm
from .lifecycle import CellOwner
from .native_temporal_component import NativeTemporalComponent
from .native_temporal_runtime import STATE_SCALE, NativeTemporalRuntime
from .population import LINEAGES, CellSpec, PopulationPlan
from .population_session import PopulationSessions
from .stem_contract import TimeContract

BUDGET = Budget(max_elapsed_ms=60000)
COEFFICIENTS = ((64, 768), (512, -256))
LIBRARY = os.environ.get("HEPTA_TEMPORAL_NATIVE_LIBRARY")
LIBRARY_SHA = os.environ.get("HEPTA_TEMPORAL_NATIVE_SHA256")


def runtime():
    if LIBRARY is None or LIBRARY_SHA is None:
        raise RuntimeError("an actual qualified HIA build must be supplied")
    return NativeTemporalRuntime(LIBRARY, LIBRARY_SHA)


def clock(boot="boot:one"):
    return TimeContract(4, "clock:native", "availability", boot, 2_000_000)


def component(native, run="train", start=1000, contract=None):
    return NativeTemporalComponent(
        native,
        "pred",
        COEFFICIENTS,
        run,
        clock() if contract is None else contract,
        start,
    )


def event(model, cursor, timestamp, values):
    return {
        "operation": "observe",
        "event": {
            "cursor": cursor,
            "available_us": timestamp,
            "clock_identity": model.contract.clock_identity,
            "values": values,
        },
    }


def reference(states, ticks, values):
    delta = Fraction(ticks, 256)
    result = []
    for index, ((lam, omega), state) in enumerate(
        zip(COEFFICIENTS, states, strict=True)
    ):
        drive = [
            Fraction(0 if v is None else v) for v in values[2 * index : 2 * index + 2]
        ]
        drive = [
            Fraction(math.floor(value * 4096 + Fraction(1, 2)), 4096) for value in drive
        ]
        rhs = [
            Fraction(value, STATE_SCALE) + delta * u
            for value, u in zip(state, drive, strict=True)
        ]
        a, b = 1 + delta * Fraction(lam, 256), delta * Fraction(omega, 256)
        determinant = a * a + b * b
        solved = [
            (a * rhs[0] - b * rhs[1]) / determinant,
            (b * rhs[0] + a * rhs[1]) / determinant,
        ]
        result.append(
            [math.floor(value * STATE_SCALE + Fraction(1, 2)) for value in solved]
        )
    return result


def fixture(path, native):
    loaded = {name.lower(): NumericAlgorithm("dot", digest(name)) for name in LINEAGES}
    loaded["pred"] = component(native)
    specs = tuple(
        CellSpec(
            name.lower(),
            name,
            "stateful_temporal" if name == "PRED" else "deterministic",
            "hia_rot2_be" if name == "PRED" else "numerical",
            loaded[name.lower()].identity.digest,
            "objective:" + name.lower(),
            budget=BUDGET,
        )
        for name in LINEAGES
    )
    plan = PopulationPlan(
        "native:principal", "native:agent", specs, max_plastic_cells=0
    )
    owner = CellOwner(path, population=plan)
    for name, model in loaded.items():
        owner.create(
            Partition(plan.principal_id, plan.agent_id, name, "train"),
            model,
            budget=BUDGET,
        )
    return owner


class Artifacts:
    def __init__(self, native, origin=None):
        self.native, self.origin = native, origin

    def __call__(self, partition, binding):
        if partition.cell_id != "pred":
            return NumericAlgorithm("dot", binding["identity"]["bundle_digest"])
        retained = binding.get("execution_binding", self.origin)
        if retained is None:
            raise CellError("new native request requires a declared clock origin")
        return component(
            self.native,
            partition.run_id,
            retained["start_us"],
            TimeContract(**retained["contract"]),
        )


def cold(directory):
    root, native = Path(directory), runtime()
    owner = CellOwner(root / "owner.sqlite")
    try:
        sessions = PopulationSessions(owner, Artifacts(native))
        result = {}
        for request in ("early", "late"):
            session = sessions.resume(request)
            model = sessions._component(session.snapshot["bindings"]["pred"])
            start = model.start_us
            replay = session.step(
                "pred", "first", event(model, 0, start + 500000, [1.0, 0.0, None, -0.5])
            )
            before = native.calls
            actual = session.step(
                "pred", "next", event(model, 1, start + 1500000, [0.25, None, 0.5, 1.0])
            )
            repeated = session.step(
                "pred", "next", event(model, 1, start + 1500000, [0.25, None, 0.5, 1.0])
            )
            if actual != repeated or native.calls != before + 1:
                raise AssertionError(
                    "cold exact retry executed the native kernel twice"
                )
            result[request] = {
                "replay": replay,
                "next": actual,
                "binding": model.execution_binding,
            }
        result["native_calls"] = native.calls
        return result
    finally:
        owner.close()


class NativeTemporalTests(unittest.TestCase):
    def test_actual_fraction_trajectory_and_absolute_time_rounding(self):
        native, hidden = runtime(), [[0, 0], [0, 0]]
        model = component(native)
        state, previous_tick = model.initial_state(), 0
        target = Partition("native:principal", "native:agent", "pred", "train")
        deltas = [0, 1000, 2000, 3000, 777000, 1500000, 1500000, 3500000]
        values = [0.25, None, -0.5, 1.0]
        expected_steps = []
        for cursor, delta in enumerate(deltas):
            tick = math.floor(Fraction(delta * 256, 1_000_000) + Fraction(1, 2))
            context = StepContext(target, str(cursor), model.identity, None, BUDGET)
            actual = model.step(
                event(model, cursor, model.start_us + delta, values), state, context
            )
            hidden = reference(hidden, tick - previous_tick, values)
            self.assertEqual(actual.state["state_q24"], hidden)
            self.assertEqual(actual.output["observed_mask"], [1.0, 0.0, 1.0, 1.0])
            self.assertEqual(actual.work_units, 2)
            expected_steps.append(actual.output["step_ticks_q8"])
            state, previous_tick = actual.state, tick
        self.assertEqual(expected_steps[:4], [0, 0, 1, 0])
        self.assertEqual(native.calls, len(deltas))

    def test_bad_events_and_state_do_not_invoke_native(self):
        native, model = runtime(), None
        model = component(native)
        target = Partition("native:principal", "native:agent", "pred", "train")
        context = StepContext(target, "bad", model.identity, None, BUDGET)
        for payload in (
            event(model, 1, 1000, [0.0] * 4),
            event(model, 0, 999, [0.0] * 4),
            event(model, 0, 2_001_001, [0.0] * 4),
            event(model, 0, 1000, [True, 0.0, 0.0, 0.0]),
            event(model, 0, 1000, [1.1, 0.0, 0.0, 0.0]),
        ):
            with self.subTest(payload=payload), self.assertRaises(CellError):
                model.step(payload, model.initial_state(), context)
        wrong = dict(model.initial_state(), elapsed_ticks_q8=1)
        with self.assertRaises(CellError):
            model.step(event(model, 0, 1000, [0.0] * 4), wrong, context)
        with self.assertRaises(CellError):
            model.step(
                event(model, 0, 1000, [0.0] * 4),
                model.initial_state(),
                replace(context, budget=Budget(max_work_units=1)),
            )
        self.assertEqual(native.calls, 0)

    def test_model_identity_excludes_run_clock_but_keeps_encoding(self):
        native = runtime()
        first, other = (
            component(native),
            component(native, "other", 9999, clock("boot:other")),
        )
        self.assertEqual(first.identity, other.identity)
        self.assertNotEqual(first.execution_binding, other.execution_binding)
        changed = NativeTemporalComponent(
            native, "pred", COEFFICIENTS, "train", clock(), 1000, 2_000_000
        )
        self.assertNotEqual(first.identity, changed.identity)
        with self.assertRaises(CellError):
            CellSpec(
                "pred",
                "PRED",
                "stateful_temporal",
                "hia_rot2_be",
                first.identity.digest,
                "objective:pred",
                trainable="kernel_and_heads",
                update_rule=digest("r"),
                evaluation_profile=digest("e"),
            )

    def test_real_owner_cold_requests_replay_and_keep_original_clocks(self):
        with tempfile.TemporaryDirectory() as directory:
            root, native = Path(directory), runtime()
            owner = fixture(root / "owner.sqlite", native)
            loader = Artifacts(native)
            sessions = PopulationSessions(owner, loader)
            saved = {}
            for request, start in (("early", 1000), ("late", 9000000)):
                loader.origin = {
                    "contract": asdict(clock("boot:" + request)),
                    "start_us": start,
                }
                session = sessions.open(request, {"task": "native-time"})
                model = sessions._component(session.snapshot["bindings"]["pred"])
                saved[request] = session.step(
                    "pred",
                    "first",
                    event(model, 0, start + 500000, [1.0, 0.0, None, -0.5]),
                )
            owner.close()
            child = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "hepta_cells.test_native_temporal_component",
                    str(root),
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(child.returncode, 0, child.stderr)
            actual = json.loads(child.stdout)
            self.assertEqual(actual["native_calls"], 2)
            for request, start in (("early", 1000), ("late", 9000000)):
                self.assertEqual(actual[request]["replay"], saved[request])
                expected = reference(
                    saved[request]["output"]["state_q24"], 256, [0.25, None, 0.5, 1.0]
                )
                self.assertEqual(
                    actual[request]["next"]["output"]["state_q24"], expected
                )
                self.assertEqual(actual[request]["binding"]["start_us"], start)
                self.assertEqual(
                    actual[request]["binding"]["contract"]["boot_id"], "boot:" + request
                )
            owner = CellOwner(root / "owner.sqlite")
            try:

                def wrong_clock(partition, binding):
                    model = loader(partition, binding)
                    return (
                        component(native, partition.run_id, 42)
                        if partition.cell_id == "pred"
                        else model
                    )

                session = PopulationSessions(owner, wrong_clock).resume("early")
                with self.assertRaises(CellError):
                    session.step("pred", "bad-load", {})
            finally:
                owner.close()


if __name__ == "__main__":
    if len(sys.argv) == 2 and Path(sys.argv[1]).is_dir():
        print(json.dumps(cold(sys.argv[1])))
    else:
        unittest.main()
