from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from ..hidden_clustering import run_workers as run
from ..hidden_clustering.test_protocol import training
from ..hidden_federated import wire as w
from . import harness, local, policy, reference, service


class LocalPolicy(unittest.TestCase):
    def test_snapshot_and_replay_rejected_across_connections(self):
        with TemporaryDirectory() as path:
            gates = policy.negatives(Path(path)/"state.db")
        self.assertEqual(len(gates), 8)
        self.assertTrue(all(gates.values()))

    def test_suppression_applies_to_every_owner(self):
        x, y, owners = training(341)
        for seed in (11, 29, 101):
            _, keep, member = reference.assignments(x, y, owners, seed)
            for j in run.FOUR:
                take = owners == j
                selected, assigned = local.groups(x[take], y[take].argmax(axis=1), seed, True)
                np.testing.assert_array_equal(keep[take], selected)
                np.testing.assert_array_equal(member[keep & take], assigned)
            views = reference.supports(y, owners, member, keep)
            self.assertTrue(all(value["minimum"] >= 8 for value in views.values()))

    def test_exactly_eight_survive_seven_excluded(self):
        x, _, _ = training(15)
        mask, member = local.groups(x, np.arange(15) >= 8, 47, True)
        self.assertEqual(int(mask.sum()), 8)
        self.assertEqual(len(np.unique(member)), 1)

    def test_frame_and_hop_checks(self):
        left, right = socket.socketpair()
        with left, right:
            w.send(left, w.PROJECT, 0, 3, 11, w.binary(np.ones(2)))
            with self.assertRaises(PermissionError):
                service.request(right, w.PROJECT, 2, 11, 16)
        with self.assertRaises(PermissionError):
            service.sum_vectors([bytes(7), bytes(8)], 1)
        with self.assertRaises(PermissionError):
            service.sum_vectors([w.binary([np.nan])], 1)
        self.assertEqual(service.sum_vectors([w.binary([3.]), w.binary([4.])], 1), w.binary([7.]))

    def test_isolated_ledger_transition_and_two_hops(self):
        x, y, owners = training(430)
        pool = w.Pool(4)
        try:
            harness.launch(pool)
            pool.install(x, y, [np.flatnonzero(owners == j) for j in run.FOUR])
            with TemporaryDirectory() as path:
                for active in (run.FOUR, run.THREE):
                    model, record = harness.fit(pool, active, "short", 11, Path(path)/"release.db")
                    pop = np.isin(owners, active)
                    _, eligible, code = reference.assignments(x[pop], y[pop], owners[pop], 11)
                    serial, choice = reference.solve(x[pop][eligible], y[pop][eligible], code[eligible], 11, True)
                    self.assertEqual(record["choice"], choice)
                    self.assertEqual(record["n"], int(eligible.sum()))
                    self.assertEqual(record["inner"]["exchanges"], 11)
                    self.assertLess(record["outer"]["up"], record["inner"]["up"])
                    for v, u in zip(model, serial, strict=True):
                        np.testing.assert_allclose(v, u, atol=1e-7)
                    if active == run.FOUR:
                        pool.endpoints[0].close()
                        self.assertEqual(pool.children[0].wait(timeout=20), 0)
        finally:
            self.assertFalse(any(pool.close()))
