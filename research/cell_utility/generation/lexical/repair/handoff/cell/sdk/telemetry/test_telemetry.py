"""Synthetic, public-schema-only checks. No holdout projections."""
from collections import Counter
from random import Random
import unittest

from . import corpus
from .coder import Stream, distribution, BASE, fixed, unfixed
from .model import replay
from .model import labels_for, directory, requests, static_bounds, CELLS
from .study import evaluate, filter_all
from .wire import consumer


class Synthetic(unittest.TestCase):
    def test_symbol_projection(self):
        for length, expected in ((0, 1), (127, 1), (128, 2), (256, 3), (512, 4), (1024, 5), (2048, 6)):
            self.assertEqual(corpus.symbol(dict(content="x"*length, error=False)), expected)
        self.assertEqual(corpus.symbol(dict(content="x"*3000, error=True)), 0)
        seen = Counter()
        first = dict(name="get_customer_by_phone", id=0)
        second = dict(name="get_details_by_id", id=1)
        rows = [dict(role="assistant", tool_calls=[first, second]),
                dict(role="tool", requestor="user", content="ignored"),
                dict(role="tool", requestor="assistant", content="a", error=False, id=0)]
        self.assertEqual(corpus.project(rows, seen), (((0, 1),),))
        self.assertEqual(seen["requests"], 2)
        self.assertEqual(seen["unfinished"], 1)

    def test_round_trip(self):
        rng = Random(271)
        for length in (0, 1, 2, 5, 18, 300, 2500):
            masses = [distribution([rng.randrange(1, 10**6) for _ in range(7)]) for _ in range(length)]
            labels = bytes(rng.randrange(7) for _ in masses)
            tx = Stream()
            for p, y in zip(masses, labels):
                self.assertEqual(sum(p), BASE)
                tx.step(p, y)
            raw = tx.finish()
            rx = Stream(raw)
            self.assertEqual(bytes(rx.step(p) for p in masses), labels)
            self.assertEqual(unfixed(fixed(labels), length), labels)

    def test_causal_batch(self):
        batch = ((2, 0), (2, 0))
        data = (((batch,),),)
        _, a = replay(data, "history", None)
        sequential = ((batch[0],), (batch[1],))
        _, b = replay(((sequential,),), "history", None)
        self.assertEqual(a["alerts"], 1)
        self.assertEqual(a["hits"], 1)
        self.assertLess(b["bits"], a["bits"])
        self.assertEqual(static_bounds(data)["method"]["bits"], 0)
        self.assertEqual(tuple(requests(directory(data)))[0][0][0], [(2, None), (2, None)])

    def test_aggregation_and_wire(self):
        episode = (((1, 2), (2, 0)), ((1, 2),))
        task = (episode, episode, (), ())
        training = {k: (task,)*74 for k in corpus.PRIMARY}
        testing = {k: (task,)*40 for k in corpus.PRIMARY}
        _, filtered, _ = filter_all(training, testing, "archive")
        self.assertEqual(labels_for(filtered["gpt"]), b"")
        _, filtered, _ = filter_all(training, testing, "task")
        self.assertEqual(len(labels_for(filtered["gpt"])), 120)
        with consumer() as send:
            report = evaluate(training, "gpt", (task, task), send)
        self.assertEqual(report["errors"], 4)
        self.assertEqual(report["events"], 12)
        for model in report["models"].values():
            self.assertEqual(model["events"], report["events"])
            self.assertEqual(model["errors"], report["errors"])

    def test_variants(self):
        rng = Random(3)
        record = tuple(tuple(tuple(tuple((rng.randrange(14), rng.randrange(7)) for _ in range(4))
                                   for _ in range(4)) for _ in range(3)) for _ in range(10))
        prior = tuple(rng.randrange(50) for _ in range(CELLS))
        for mode in ("mix", "static", "history", "method", "repeat"):
            payload, expected = replay(record, mode, prior)
            output, actual = replay(tuple(requests(directory(record))), mode, prior, payload)
            self.assertEqual(expected, actual)
            self.assertEqual(labels_for(record), output)
