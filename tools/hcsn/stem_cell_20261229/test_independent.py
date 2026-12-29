"""Independent ODE and held-out event-control checks for the programmed stem.

The fixed histories below were specified before evaluating this implementation.
They test an explicit numeric control contract, not language or device ability.
"""

from dataclasses import asdict, replace
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from . import dynamics
from .field_edit import ConstraintError, HardConstraintField
from .model import Event, FEATURE_NAMES, ROLES, StemCell


def oracle_channels(signal):
    """Scalar original Erlang channels with independently reduced rationals."""
    x = 33 / 40 - (33 / 20) * float(signal)
    y = max(0.0, x)
    z = math.exp(-y)
    call = (1 - z)**2 * ((469 / 2474) * (2 + z)
                            + (2944 / 11133) * (3 + 2 * z + z*z))
    call += (640 / 3711) * (y * z**4 - (1 - z))
    put = (1 + 3*y) * math.exp(-3*y)
    hit = (5/8 + y/2) * math.exp(-2*y) if x >= 0 else 1 - 3/8 * math.exp(2*x)
    return call, put, hit


def oracle_run(events, initial):
    """Adaptive integration of the differential law, without affine helpers."""
    vector = vector_of(initial).copy()
    for event in events:
        source = np.array([event.risk, event.evidence, event.progress, event.uncertainty])
        call, put, hit = np.array([oracle_channels(value) for value in source]).T

        def rhs(_time, state):
            b, a, memory = state[:4], state[4:8], state[8:].reshape(4, 3)
            db = .75 * ((3/16)*call + (9/16)*put + .25*hit*a - b)
            da = .5 * (1-a) - hit*a
            dm = (source[:, None] - memory) / np.array([.25, 2., 16.])
            return np.r_[db, da, dm.reshape(-1)]

        if event.dt:
            solved = solve_ivp(rhs, (0., event.dt), vector, method="DOP853",
                               rtol=2e-12, atol=2e-14)
            if not solved.success:
                raise AssertionError(solved.message)
            vector = solved.y[:, -1]
    return vector


def vector_of(state):
    return np.r_[state.b, state.ready, state.memory.reshape(-1)]


def history_pair(horizon, recovery):
    # Same current risk/evidence/progress/uncertainty/budget AND duration.
    current = Event(risk=0., evidence=0., dt=recovery)
    high = [Event(risk=1., evidence=0., dt=horizon), current]
    low = [Event(risk=0., evidence=0., dt=horizon), current]
    return high, low


def terminal_action(model, events):
    results, _state = model.run(events)
    return results[-1].action


class IndependentStemTests(unittest.TestCase):
    def setUp(self):
        self.model = StemCell.direct(scope="independent-check")

    def test_channel_definition_and_independent_ode(self):
        coincident = brentq(lambda s: oracle_channels(s)[2] - .25, 0., .5)
        signals = np.array([0., coincident, .5, 1.])
        expected = np.array([oracle_channels(s) for s in signals]).T
        np.testing.assert_allclose(dynamics.channels(.825 - 1.65*signals), expected,
                                   rtol=0, atol=8e-16)
        events = [Event(risk=0., evidence=coincident, progress=.5, uncertainty=1., dt=.173),
                  Event(risk=.91, evidence=.23, progress=.36, uncertainty=.71, dt=2.713),
                  Event(risk=.47, evidence=.87, progress=.05, uncertainty=.11, dt=.037)]
        _results, state = self.model.run(events)
        expected_state = oracle_run(events, self.model.initial_state())
        np.testing.assert_allclose(vector_of(state), expected_state, rtol=0, atol=8e-12)

    def test_constant_input_semigroup_and_zero_duration(self):
        event = Event(risk=.43, evidence=.67, progress=.12, uncertainty=.29, budget=.85, dt=3.7)
        one, state_one = self.model.run([event])
        many, state_many = self.model.run([replace(event, dt=t) for t in (.13, .39, 1.07, 2.11)])
        np.testing.assert_allclose(vector_of(state_one), vector_of(state_many), rtol=0, atol=8e-15)
        self.assertAlmostEqual(state_one.clock, state_many.clock)
        for role in one[-1].heads:
            np.testing.assert_allclose(one[-1].heads[role], many[-1].heads[role], rtol=0, atol=8e-15)
        zero = self.model.step(Event(risk=1., evidence=0., dt=0.), state_many)
        np.testing.assert_array_equal(vector_of(zero.state), vector_of(state_many))
        self.assertEqual(zero.state.clock, state_many.clock)

    def test_uniform_contraction_and_bounded_long_interval(self):
        initial = self.model.initial_state()
        other = replace(initial, b=np.array([.05, .9, .3, .8]),
                        ready=np.array([.95, .1, .75, .2]))
        events = [Event(risk=.9, evidence=.1, progress=.7, uncertainty=.3, dt=.33),
                  Event(risk=.2, evidence=.8, progress=.1, uncertainty=.9, dt=.71),
                  Event(risk=.6, evidence=.4, progress=.9, uncertainty=.1, dt=1.27)]
        _left, a = self.model.run(events, initial)
        _right, b = self.model.run(events, other)
        before = np.max(np.abs(np.r_[initial.b-other.b, initial.ready-other.ready]))
        after = np.max(np.abs(np.r_[a.b-b.b, a.ready-b.ready]))
        self.assertLessEqual(after, math.exp(-.5*sum(e.dt for e in events))*before + 2e-14)
        for duration in (1e-13, 3600.):
            _items, state = self.model.run([Event(risk=1., evidence=0., progress=1., uncertainty=0., dt=duration)])
            self.assertTrue(np.isfinite(vector_of(state)).all())
            self.assertGreaterEqual(float(vector_of(state).min()), -1e-14)
            self.assertLessEqual(float(vector_of(state).max()), 1 + 1e-14)

    def test_same_current_event_requires_different_actions(self):
        for horizon in (19.3, 23.7, 29.1):
            for recovery in (1.2, 1.7, 2.2):
                high, low = history_pair(horizon, recovery)
                with self.subTest(horizon=horizon, recovery=recovery):
                    self.assertEqual(terminal_action(self.model, high), "WAIT")
                    self.assertEqual(terminal_action(self.model, low), "ACT")

    def test_separate_readiness_and_memory_interventions_damage_holdout(self):
        without_ready = np.array(self.model.weights)
        without_ready[:, :, FEATURE_NAMES.index("ready_0")] = 0.
        without_memory = np.array(self.model.weights)
        without_memory[:, :, FEATURE_NAMES.index("memory_0_2")] = 0.
        ready_ablated = self.model.with_weights(without_ready)
        memory_ablated = self.model.with_weights(without_memory)
        for horizon, recovery in ((19.3, 1.2), (23.7, 1.7), (29.1, 2.2)):
            high, low = history_pair(horizon, recovery)
            self.assertEqual(terminal_action(ready_ablated, low), "WAIT")
            self.assertEqual(terminal_action(memory_ablated, high), "ACT")
            self.assertEqual(terminal_action(self.model, low), "ACT")
            self.assertEqual(terminal_action(self.model, high), "WAIT")

    def test_order_and_real_elapsed_time_are_not_event_counts(self):
        high, low = Event(risk=1., evidence=0., dt=2.), Event(risk=0., evidence=0., dt=2.)
        current = Event(risk=0., evidence=0., dt=.13)
        self.assertEqual(terminal_action(self.model, [high, low, current]), "ACT")
        self.assertEqual(terminal_action(self.model, [low, high, current]), "WAIT")
        prefix = Event(risk=1., evidence=0., dt=7.)
        self.assertEqual(terminal_action(self.model, [prefix, replace(current, dt=.01)]), "WAIT")
        self.assertEqual(terminal_action(self.model, [prefix, replace(current, dt=5.)]), "ACT")

    def test_chunk_boundaries_do_not_reset_state(self):
        events = [Event(risk=(i % 3)/2, evidence=(i % 4)/3, uncertainty=(i % 5)/4,
                        progress=i/20, dt=.037+.071*(i % 7)) for i in range(13)]
        full, final = self.model.run(events)
        state, chunked = None, []
        for start, stop in ((0, 1), (1, 5), (5, 6), (6, 13)):
            current, state = self.model.run(events[start:stop], state)
            chunked.extend(current)
        np.testing.assert_array_equal(vector_of(state), vector_of(final))
        self.assertEqual(state.clock, final.clock)
        self.assertEqual([item.action for item in chunked], [item.action for item in full])
        for left, right in zip(chunked, full):
            np.testing.assert_array_equal(left.features, right.features)
            for role in left.heads:
                np.testing.assert_array_equal(left.heads[role], right.heads[role])

    def test_cold_process_restore_and_wrong_snapshot_rejection(self):
        prefix, suffix = history_pair(23.7, 1.7)[0]
        _first, state = self.model.run([prefix])
        expected, final = self.model.run([suffix], state)
        with tempfile.TemporaryDirectory(prefix="hcsn-independent-", dir="/tmp") as directory:
            root = Path(directory)
            self.model.save(root / "model")
            digest = self.model.save_state(state, root / "state.json")
            request = dict(root=str(root), digest=digest, event=asdict(suffix))
            code = """import json, sys
from pathlib import Path
from tools.hcsn.stem_cell_20261229.model import Event, StemCell
r = json.load(sys.stdin); p = Path(r['root'])
m = StemCell.load(p / 'model')
s = m.load_state(p / 'state.json', expected_digest=r['digest'])
out, s = m.run([Event(**r['event'])], s)
print(json.dumps(dict(b=s.b.tolist(), ready=s.ready.tolist(), memory=s.memory.tolist(),
                     clock=s.clock, action=out[-1].action, features=out[-1].features.tolist())))
"""
            process = subprocess.run([sys.executable, "-c", code], input=json.dumps(request),
                                     text=True, capture_output=True, check=True,
                                     cwd=Path(__file__).resolve().parents[3], timeout=30)
            restored = json.loads(process.stdout)
            np.testing.assert_array_equal(np.r_[restored["b"], restored["ready"],
                                                np.array(restored["memory"]).reshape(-1)], vector_of(final))
            np.testing.assert_array_equal(restored["features"], expected[-1].features)
            self.assertEqual(restored["action"], expected[-1].action)
            self.assertEqual(restored["clock"], final.clock)
            with self.assertRaises(ValueError):
                self.model.load_state(root / "state.json", expected_digest="0"*64)
            altered = self.model.with_weights(np.array(self.model.weights))
            with self.assertRaises(ValueError):
                altered.load_state(root / "state.json", expected_digest=digest)

    def test_split_isolation_and_explicit_readout_state_migration(self):
        _first, state = self.model.run([Event(risk=.87, evidence=.22, dt=3.7)])
        children = self.model.split(3, state)
        self.assertEqual(len({child_state.scope for _child, child_state in children}), 3)
        for child, copied in children:
            np.testing.assert_array_equal(vector_of(copied), vector_of(state))
            for name in ("b", "ready", "memory"):
                self.assertFalse(np.shares_memory(getattr(copied, name), getattr(state, name)))
            with self.assertRaises(ValueError):
                child.step(Event(), state)
        child, child_state = children[0]
        changed_weights = np.array(child.weights)
        changed_weights[ROLES.index("Decision"), 0, :] = 0.
        changed_weights[ROLES.index("Decision"), 1, 0] = 1.
        changed = child.with_weights(changed_weights)
        with self.assertRaises(ValueError):
            changed.step(Event(), child_state)
        migrated = changed.migrate_state(child_state, child)
        self.assertEqual(changed.step(Event(), migrated).action, "WAIT")
        np.testing.assert_array_equal(children[1][0].weights, self.model.weights)
        np.testing.assert_array_equal(children[2][0].weights, self.model.weights)
        np.testing.assert_array_equal(vector_of(child_state), vector_of(state))

    def test_real_feature_edit_preserves_anchor_and_rejects_contradiction(self):
        high, low = history_pair(23.7, 1.7)
        high_result = self.model.run(high)[0][-1]
        low_result = self.model.run(low)[0][-1]
        role = ROLES.index("Decision")
        field = HardConstraintField(self.model.weights[role].T)
        anchor = high_result.features[None, :]
        field.edit(anchor, high_result.heads["Decision"][None, :])
        # This explicit new policy asks the otherwise permitted low-risk case to wait.
        target = np.array([[-.2, .7, -.5, -.95]])
        field.edit(low_result.features[None, :], target)
        changed_weights = np.array(self.model.weights)
        changed_weights[role] = field.weights.T
        candidate = self.model.with_weights(changed_weights)
        new_high = candidate.run(high)[0][-1]
        new_low = candidate.run(low)[0][-1]
        np.testing.assert_allclose(new_high.heads["Decision"], high_result.heads["Decision"], rtol=0, atol=2e-12)
        np.testing.assert_allclose(new_low.heads["Decision"], target[0], rtol=0, atol=2e-12)
        self.assertEqual(new_low.action, "WAIT")
        self.assertEqual(low_result.action, "ACT")
        original = (field.weights, field.constraints, field.targets, field.generation)
        # Linear dependence, not merely a duplicate-row check.
        with self.assertRaises(ConstraintError):
            field.edit(anchor + low_result.features[None, :],
                       high_result.heads["Decision"][None, :] + target + .3)
        self.assertIs(field.weights, original[0])
        self.assertIs(field.constraints, original[1])
        self.assertIs(field.targets, original[2])
        self.assertEqual(field.generation, original[3])

    def test_differentiation_selects_a_functional_output_port(self):
        event = Event(risk=.72, evidence=.31, progress=.22, uncertainty=.41, dt=2.3)
        stem = self.model.step(event, self.model.initial_state())
        for role in ("MemoryRead", "Predictor", "Decision"):
            cell = self.model.differentiate(role)
            result = cell.step(event, cell.initial_state())
            self.assertEqual(result.role, role)
            self.assertEqual(set(result.heads), {role})
            np.testing.assert_array_equal(result.heads[role], stem.heads[role])


if __name__ == "__main__":
    unittest.main()
