"""Message accounting, prefix non-interference, exact caps, and damaged delivery checks."""
from copy import deepcopy
import unittest

import numpy as np

from ..growth.panels import batches
from .acquire import BUDGETS, MAIN, NEUTRAL, POLICIES, Support, replay
from .fit import repeated
from .wire import (BASE, GUIDE, LOCAL, MODEL, MODEL_SIZE, NODES, PING, REPLY, TASKS,
                   VERSION, WIDTH, Client, Link, Relay, decode, limit, origin, packet)


def fixture():
    rng = np.random.default_rng(3)
    models = rng.normal(scale=.01, size=(NODES, WIDTH, TASKS))
    profiles = rng.random((NODES, TASKS))
    rows = []
    for _ in range(24):
        x = rng.normal(size=(3, WIDTH))
        x[:, -1] = 1.
        rows.append((x, rng.integers(2, size=(3, TASKS)).astype(float)))
    return rows, models, profiles


def simulate(rows, models, profiles, method, budget, failure=None):
    c = Client(Link(origin(models, profiles)))
    path = replay(Support(rows, batches(0, 0)[0]), c, method, budget, failure)
    return path, c


class Protocol(unittest.TestCase):
    def test_frames(self):
        _, w, p = fixture()
        root = origin(w, p)
        frame = packet(MODEL, 0)
        payload = root(frame)
        self.assertIsNone(decode(frame, payload[:-1]))
        self.assertIsNone(decode(frame, payload+b"X"))
        self.assertIsNone(decode(packet(MODEL, 1), payload))
        other = REPLY.pack(VERSION+1, MODEL, 0, MODEL_SIZE)+payload[REPLY.size:]
        self.assertIsNone(decode(frame, other))
        self.assertEqual(MODEL_SIZE+BASE, len(frame)+len(payload))
        w[0, 0, 0] = np.nan
        self.assertIsNone(decode(frame, origin(w, p)(frame)))

    def test_cache(self):
        _, w, p = fixture()
        relay = Relay(Link(origin(w, p)))
        fresh = Client(Link(relay))
        for op in (PING, GUIDE, MODEL):
            self.assertIsNotNone(fresh.take(op))
        self.assertEqual(fresh.link.size, relay.upstream.size)
        second = Client(Link(relay))
        for op in (PING, GUIDE, MODEL):
            self.assertIsNotNone(second.take(op))
        self.assertEqual(second.link.size, fresh.link.size)
        self.assertEqual(relay.upstream.size, fresh.link.size+BASE)
        self.assertEqual(second.cache, fresh.cache)
        again = Client(Link(relay), second.cache)
        for op in (PING, GUIDE, MODEL):
            self.assertIsNotNone(again.take(op))
        self.assertEqual(again.link.size, BASE)
        self.assertEqual(again.hits, 2)

    def test_budgets(self):
        rows, models, profile = fixture()
        feed = Support(rows, batches(0, 0)[0])
        for n in BUDGETS:
            for method in POLICIES:
                c = Client(Link(origin(models, profile)))
                run = replay(feed, c, method, n)
                self.assertLessEqual(c.link.size, limit(n))
                if method == "global" or n == 1:
                    self.assertEqual(c.link.size, limit(1))
                    self.assertEqual(run.chosen, 0)
                elif not method.endswith("_skip"):
                    self.assertEqual(c.link.size, limit(n))
                arrived = {0}
                for h, v in zip(run.history[1:], run.fetch, strict=True):
                    self.assertIn(h, arrived)
                    if v >= 0:
                        self.assertNotIn(v, arrived)
                        if method.startswith("adjacent"):
                            self.assertIn((v-1)//2, arrived)
                        arrived.add(v)

    def test_failure(self):
        rows, models, profile = fixture()
        path, c = simulate(rows, models, profile, "free", MAIN)
        cut, dropped = simulate(rows, models, profile, "free", MAIN, "third")
        self.assertEqual(cut.fetch, path.fetch)
        self.assertNotIn(path.fetch[1], cut.history)
        self.assertNotIn(packet(MODEL, path.fetch[1]), dropped.cache)
        self.assertEqual(c.link.size-dropped.link.size, MODEL_SIZE//2)
        cold, stopped = simulate(rows, models, profile, "free", MAIN, "root")
        self.assertEqual(cold.chosen, LOCAL)
        np.testing.assert_equal(cold.parent, NEUTRAL)
        self.assertEqual(stopped.link.size, 2*BASE+MODEL_SIZE//2)
        old = Client(Link(origin(models, profile)), c.cache)
        saved = replay(None, old, "free", MAIN, "version", path)
        self.assertIs(saved, path)
        self.assertEqual(len(old.requests), 1)
        self.assertEqual(old.cache, c.cache)

    def test_unseen_models(self):
        rows, models, profile = fixture()
        before, c = simulate(rows, models, profile, "free", MAIN)
        untouched = set(range(NODES))-{j for op, j in c.requests if op == MODEL}
        models[list(untouched)] += 20.
        after, _ = simulate(rows, models, profile, "free", MAIN)
        self.assertEqual(before.history, after.history)
        self.assertEqual(before.fetch, after.fetch)
        self.assertEqual(before.observed, after.observed)
        np.testing.assert_equal(before.parent, after.parent)
        # A newly acquired coefficient cannot affect the preceding block.
        models[after.fetch[1]] += 25.
        next_run, _ = simulate(rows, models, profile, "free", MAIN)
        self.assertEqual(after.history[:3], next_run.history[:3])
        self.assertEqual(after.observed[:2], next_run.observed[:2])

    def test_future_labels(self):
        rows, models, profile = fixture()
        first, _ = simulate(rows, models, profile, "adjacent", 6)
        for split in range(1, 6):
            other = deepcopy(rows)
            for x, y in other[split*4:]:
                y[:] = 1.-y
                x[:, 0] *= 10
            path, _ = simulate(other, models, profile, "adjacent", 6)
            self.assertEqual(first.fetch[:split], path.fetch[:split])
            self.assertEqual(first.history[:split+1], path.history[:split+1])
            self.assertEqual(first.observed[:split], path.observed[:split])

    def test_repeat_delivery(self):
        _, w, p = fixture()
        service = origin(w, p)
        logs = []
        for k in range(2):
            row = []
            for r in range(8):
                c = Client(Link(service))
                for op, i in ((PING, 0), (MODEL, 0), (GUIDE, 0), (MODEL, k+1+r%2)):
                    c.take(op, i)
                row.append(c)
            logs.append(row)
        traffic = repeated(service, logs)
        np.testing.assert_equal(traffic[:, 1, 0], np.full(8, 2*BASE))
        np.testing.assert_equal(traffic[:, 2, 0], np.full(8, 2*(2*BASE+MODEL_SIZE)))
        self.assertTrue((traffic[:, 2, 5] < traffic[:, 2, 0]).all())
