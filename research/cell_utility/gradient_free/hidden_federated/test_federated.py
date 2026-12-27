import socket
import unittest

import numpy as np

import hybrid as h
from ..hidden_fit import projection
from . import server, study, verify, wire, worker


def synthetic(rows=123):
    rng = np.random.default_rng(94)
    x = h.augment(rng.normal(size=(rows, 96)))
    y = np.eye(10)[np.arange(rows) % 10]
    return x, y


class Shards(unittest.TestCase):
    def test_reconstruct_global_training_codes(self):
        x, y = synthetic()
        local, book = server.assignments(x, y, 47)
        signs, _ = projection.codes(x, y, 47)
        for i in range(4):
            labels = y[i::4].argmax(axis=1)
            np.testing.assert_array_equal(worker.signed(labels, local[i::4], book), signs[i::4])
        with self.assertRaises(ValueError):
            worker.signed(np.array([0]), np.array([3]), book)

    def test_real_unequal_shards_all_modes(self):
        x, y = synthetic()
        shards = [np.arange(i, len(x), 4) for i in range(4)]
        models, trace = {}, {}
        with wire.Pool(4) as pool:
            self.assertEqual(len({p.pid for p in pool.children}), 4)
            pool.install(x, y, shards)
            for mode in study.METHODS:
                model, record, path = study.run_method(pool, x, y, shards, mode, 11)
                models[mode], trace[mode] = model, path
                self.assertEqual(record["traffic"], server.budget(mode, len(x), 4))
                self.assertTrue(np.isfinite(record["loss"]))
        self.assertTrue(verify.projection(x, y, 11, trace["full"], trace["projection"]["selected"])["passed"])
        self.assertTrue(verify.gradients(x, y, 11, trace["sync_bp"])["passed"])
        for method, ref in (("sync_bp", "bp"), ("full", "projection")):
            for matrix, expected in zip(models[method], models[ref], strict=True):
                np.testing.assert_allclose(matrix, expected, atol=1e-7)

    def test_rolling_refresh_and_stable_ties(self):
        cache = np.zeros((wire.D, wire.H))
        desired = np.ones_like(cache)
        restored = np.zeros(wire.ROWS)
        for step in range(4):
            reply = worker.refresh(cache, desired)
            self.assertEqual(len(reply), wire.TOP*10)
            scalar, extra = server.consume(wire.binary([.25])+reply, restored, True, True)
            self.assertEqual(scalar, .25)
            self.assertEqual(len(extra), 0)
            self.assertTrue(np.all(restored[:(step+1)*wire.TOP] == 1.))
            np.testing.assert_array_equal(cache.ravel(), restored)
        np.testing.assert_array_equal(restored, desired.ravel())

    def test_missing_and_malformed_messages(self):
        shard = worker.Shard()
        with self.assertRaises(ValueError):
            shard.process(wire.PROJECT, 1, 11, b"")
        with self.assertRaises(ValueError):
            wire.attributes(bytes(wire.WEIGHTS))
        with self.assertRaises(ValueError):
            server.consume(bytes(8+10*wire.TOP), np.zeros(wire.ROWS), True, True)
        for header in (wire.HEAD.pack(wire.SYNC, 1, 1, 11, 0),
                       wire.HEAD.pack(wire.SYNC, 0, 1, 11, wire.LIMIT+1)):
            left, right = socket.socketpair()
            with left, right:
                left.sendall(header)
                with self.assertRaises(ValueError):
                    wire.receive(right, 0)

    def test_clustering_permutation_cost(self):
        x, y = synthetic()
        full = server.assign_change(x, y, 11, np.ones(len(y), dtype=bool))
        self.assertEqual((full["affected"], full["changed"], full["balanced_columns"]), (0, 0, 0))
