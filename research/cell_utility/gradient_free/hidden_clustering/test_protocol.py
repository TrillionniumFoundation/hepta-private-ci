import unittest

import numpy as np

import hybrid as h
from ..hidden_federated import wire as w
from . import coordinator, owner, protocol as a, reference, run_workers as run


def training(n=590):
    rng = np.random.default_rng(17100)
    x = h.augment(rng.normal(size=(n, 96)))
    y = np.eye(10)[np.arange(n) % 10]
    return x, y, run.partition(y)


def install(method, n):
    x, y, _ = training(n)
    body = w.SHAPE.pack(n, n)+w.binary(x)+y.argmax(axis=1).astype(np.uint8).tobytes()
    client = owner.Owner()
    client.process(w.INSTALL, 0, 0, body)
    info = client.process(w.HELLO, a.START, 11, bytes([a.METHODS.index(method)]))
    client.process(w.HELLO, a.SET_TOTAL, 11, a.U.pack(n))
    return client, info


class HiddenClustering(unittest.TestCase):
    def test_rotation_in_both_memberships(self):
        _, y, owners = training(601)
        labels = y.argmax(axis=1)
        for d in range(10):
            group = owners[labels == d].astype(int)
            self.assertTrue(np.all(np.diff((group-d) % 4) >= 0))
            after = group[group != 0]
            self.assertTrue(np.all(np.diff((after-d) % 4) >= 0))
            self.assertEqual((group == d % 4).sum(), len(group)*70//100)

    def test_restricted_does_not_answer_row_or_rank(self):
        for method in ("restricted", "static", "short", "sparse"):
            client, header = install(method, 70)
            self.assertEqual(header, a.U.pack(70))
            for step, query in ((a.SELECT, a.i4([0]*10)), (a.RANK, w.binary(a.dirs(11)[:, :1]))):
                with self.assertRaises(ValueError):
                    client.process(w.HELLO, step, 11, query)
            if method == "static":
                continue
            body = client.process(w.HELLO, a.LLOYD, 11, b"")
            self.assertEqual(body, bytes(30*(4+96*8)))
            self.assertEqual(len(client.process(w.HELLO, a.FINAL, 11, w.binary(a.dirs(11)))), 32)
            with self.assertRaises(ValueError):
                client.process(w.HELLO, a.FINAL, 47, b"")

    def test_exact_permits_only_selected_rows(self):
        client, header = install("exact", 50)
        self.assertEqual(len(header), 44)
        request = a.i4([0, 1]+[-1]*8)
        output = client.process(w.HELLO, a.SELECT, 11, request)
        self.assertEqual(len(output), 96*2*8)
        with self.assertRaises(ValueError):
            client.process(w.HELLO, a.SELECT, 11, request)
        with self.assertRaises(ValueError):
            client.process(w.HELLO, a.FINAL, 11, b"")

    def test_real_workers_then_drop(self):
        x, y, owners = training()
        pool = w.Pool(4)
        try:
            run.launch(pool)
            pool.install(x, y, [np.flatnonzero(owners == i) for i in range(4)])
            for active in (run.FOUR, run.THREE):
                channels = w.Pool(len(active))
                channels.endpoints = [pool.endpoints[j] for j in active]
                models, records = {}, {}
                mask = np.isin(owners, active)
                for method in a.METHODS:
                    models[method], entry = coordinator.train(channels, active, 11, method)
                    rounds = entry.get("centroids", {}).get("rounds", 0)
                    for phase, expected in run.budget(method, len(active), rounds).items():
                        self.assertEqual(entry[phase], expected)
                    records[method] = entry
                reference.inspect(x[mask], y[mask], 11, owners[mask], active, models, records)
                for tag in (*a.RULES, "sync_bp"):
                    self.assertTrue(records[tag]["verification"]["passed"])
                if active is run.FOUR:
                    pool.endpoints[0].close()
                    self.assertEqual(pool.children[0].wait(timeout=20), 0)
        finally:
            self.assertFalse(any(pool.close()))
