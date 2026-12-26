import json
from pathlib import Path
from unittest import TestCase

import numpy as np

from ..runtime.test_runtime import panel
from ..runtime.worker import HOST, K, N, PERIOD, floats
from .client import Partial
from .schedule import Policy, execute, routes
from .study import schedules, synthetic_hang
from .verify import allowed, compare


class PartialTests(TestCase):
    def test_precommitted_fanout_and_expiry(self):
        for _, policy, _ in schedules():
            calendar, stats = routes(114, policy)
            if policy.mode == "pair":
                self.assertEqual(stats["requested"], 14 * 8 * 2)
            for tick in range(8, 114, 8):
                for i in range(8):
                    observed = {src for release, src, dst in calendar[tick]
                                if dst == i and release == tick}
                    if policy.mode == "group" and len(observed) != 7:
                        observed.clear()
                    self.assertEqual(observed, allowed(policy, tick // 8, i))
        for i in range(N):
            counts = np.zeros(N)
            for b in range(1, 8):
                peers = allowed(Policy("pair"), b, i)
                counts[list(peers)] += 1
            self.assertEqual(counts[i], 0)
            self.assertTrue((np.delete(counts, i) == 2).all())

    def test_live_substitutes_follow_local_updates(self):
        key = b"x" * 8
        client = Partial(0, PERIOD + 3, key, "pair")
        for t in range(PERIOD):
            client.accept(b"X", key, HOST, 0, t, b"")
            client.accept(b"Y", key, HOST, 0, t, b"")
        peer = floats([1] + [0] * (K - 1))
        with self.assertRaisesRegex(ValueError, "unsubscribed"):
            client.accept(b"M", key, 3, 0, PERIOD, peer)
        client.accept(b"M", key, 1, 0, PERIOD, peer)  # slot 2 missing
        payload = bytes([2] + [0] * (K - 1))
        client.accept(b"X", key, HOST, 0, PERIOD, payload)
        first = client.pending[1][0]
        self.assertEqual(client.kept, {1})
        client.accept(b"Y", key, HOST, 0, PERIOD, bytes([1]))
        client.accept(b"M", key, 2, 0, PERIOD, peer)
        client.accept(b"X", key, HOST, 0, PERIOD + 1, payload)
        next_vote = client.pending[1][0]
        self.assertEqual(first[1], next_vote[1])
        self.assertGreater(next_vote[0], first[0])
        np.testing.assert_array_equal(next_vote[2:], np.full(N - 2, next_vote[0]))
        self.assertEqual(client.old, 1)

    def test_real_workers_with_empty_batch_and_two_blackouts(self):
        tasks = panel(58)
        for policy in (Policy("edge", True), Policy("pair", True)):
            info = compare(tasks, policy, execute(tasks, policy))
            self.assertLessEqual(info["max_error"], 1e-12)
            self.assertGreater(info["no_peer_decisions"], 0)

    def test_watchdog_does_not_release_partial_feedback(self):
        result = synthetic_hang()
        self.assertEqual(result["prior_receipts"], 7)
        self.assertEqual(result["released_on_stall"], 0)
        self.assertEqual(result["reaped"], 8)
        self.assertTrue(result["fresh_replay_exact"])

    def test_all_published_arms(self):
        bundle = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual((bundle["tasks"], bundle["rows"]), (114, 15855))
        arms = bundle["arms"]
        self.assertEqual(set(arms), {key for key, _, _ in schedules()})
        for name, result in arms.items():
            self.assertLessEqual(result["max_error"], 1e-12)
            self.assertLessEqual(result["worst_cumulative_minus_fixed_peer"], 2 * np.log(N))
            self.assertLessEqual(result["worst_cumulative_minus_fixed_graph"], 2 * np.log(N * K))
            self.assertEqual(result["total_bytes"], result["exchange_bytes"] + 476835)
            self.assertEqual(result["exchange_bytes"], 115 * (result["uploaded"] + result["relayed"]))
            if name.startswith("pair_"):
                self.assertLessEqual(result["relayed"], 224)
        self.assertEqual(arms["off"]["exchange_bytes"], 0)
        self.assertEqual(arms["clean"]["exchange_bytes"], 103040)
        self.assertEqual(arms["group"]["exchange_bytes"], arms["edge"]["exchange_bytes"])
        self.assertEqual(arms["group"]["no_peer_decisions"], 6689)
        self.assertLess(arms["edge"]["no_peer_decisions"], arms["group"]["no_peer_decisions"])
