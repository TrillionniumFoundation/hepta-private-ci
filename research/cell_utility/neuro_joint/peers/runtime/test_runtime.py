from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase, mock

import numpy as np

from . import pipes
from .study import compare
from .worker import Client, HEADER, HOST, K, N, PERIOD, floats, read, send


RUN = b"A" * 8
DIST = floats(np.full(K, 1.0 / K))


def panel(length=18):
    rng = np.random.default_rng(44)
    tasks = []
    for t in range(length):
        group = []
        for i in range(N):
            count = 0 if t == 4 and i == 2 else i + 1
            group.append((rng.integers(0, 3, (count, K)) / 2, rng.integers(0, 2, count)))
        tasks.append(group)
    return tasks


def boundary():
    worker = Client(0, 18, RUN)
    for t in range(PERIOD):
        worker.accept(b"X", RUN, HOST, 0, t, b"")
        worker.accept(b"Y", RUN, HOST, 0, t, b"")
    return worker


class PacketTests(TestCase):
    def test_versions_and_faults(self):
        w = boundary()
        packet = (b"M", RUN, 1, 0, PERIOD, DIST)
        w.accept(*packet)
        w.accept(*packet)
        self.assertEqual(len(w.inbox), 1)
        bad = [
            (1, b"B" * 8), (2, 0), (2, HOST), (3, 1), (4, 16), (4, 6), (4, 0),
            (5, floats(np.zeros(K))), (5, floats(np.full(K, np.nan))),
            (5, DIST[:-1]), (5, floats([1, *([0] * (K - 1))])),
        ]
        for key, value in bad:
            wrong = list(packet)
            wrong[key] = value
            with self.assertRaises(ValueError):
                w.accept(*wrong)
        with self.assertRaisesRegex(ValueError, "settlement order"):
            w.accept(b"Y", RUN, HOST, 0, PERIOD, bytes([1]))
        p, = w.accept(b"X", RUN, HOST, 0, PERIOD, bytes(K))
        self.assertEqual(p[2][0], 0)
        w.accept(b"M", RUN, 2, 0, PERIOD, DIST)
        self.assertEqual(w.old, 1)
        with self.assertRaises(ValueError):
            w.accept(b"Y", RUN, HOST, 0, PERIOD, bytes([2]))
        w.accept(b"Y", RUN, HOST, 0, PERIOD, bytes([1]))
        w.accept(*packet)
        self.assertEqual(w.old, 2)
        self.assertFalse(w.links.any())
        self.assertTrue(w.local.all())

    def test_weights_can_disclose_a_synthetic_label(self):
        # Only one controlled row distinguishes graphs 0 and 1. Eight-task
        # aggregation alone cannot hide its label from an informed recipient.
        for label in (0, 1):
            w = Client(0, PERIOD + 1, RUN)
            for t in range(PERIOD):
                row = bytes([2]) + bytes(K - 1) if t == 2 else bytes(K)
                w.accept(b"X", RUN, HOST, 0, t, row)
                replies = w.accept(b"Y", RUN, HOST, 0, t, bytes([label if t == 2 else 0]))
            upload = replies[1]
            self.assertEqual(upload[:2], (b"U", PERIOD))
            weights = np.frombuffer(upload[2], dtype="<f8")
            self.assertEqual(int(weights[0] > weights[1]), label)

    def test_bounds_and_roles(self):
        w = Client(1, 1, RUN)
        for packet in [
            (b"X", RUN, 2, 1, 0, bytes(K)),
            (b"X", RUN, HOST, 1, 0, bytes(K - 1)),
            (b"X", RUN, HOST, 1, 0, bytes([3]) * K),
            (b"Y", RUN, HOST, 1, 1, bytes([0])),
            (b"P", RUN, HOST, 1, 0, bytes(K)),
        ]:
            with self.assertRaises(ValueError):
                w.accept(*packet)
        stream = BytesIO()
        send(stream, b"M", RUN, 0, 1, 8, DIST)
        self.assertEqual(len(stream.getvalue()), HEADER.size + len(DIST))
        for cut in (0, HEADER.size - 1, len(stream.getvalue()) - 1):
            with self.assertRaises(ValueError):
                read(BytesIO(stream.getvalue()[:cut]))
        with self.assertRaises(ValueError):
            pipes.Relay([], RUN).local(b"Y", 0, 0, b"")


class ProcessTests(TestCase):
    def test_input_barrier_and_relay_inventory(self):
        tasks = panel(58)  # Includes both blackouts and a successful rejoin.
        receipts = [set() for _ in tasks]
        sent = []
        received = []
        uploads = {}
        test = self

        class Guard:
            def __init__(self, t, i):
                self.t, self.i = t, i

            def __getitem__(self, index):
                if index == 1:
                    test.assertEqual(receipts[self.t], set(range(N)))
                return tasks[self.t][self.i][index]

        def inspect_read(pipe):
            op, key, src, dst, tick, data = frame = read(pipe)
            self.assertEqual(dst, HOST)
            if op == b"P":
                receipts[tick].add(src)
            if op == b"U":
                uploads[tick, src] = data
            received.append(HEADER.size + len(data))
            return frame

        def inspect_send(pipe, op, key, src, dst, tick, data):
            if op == b"M":
                self.assertNotEqual(src, dst)
                self.assertEqual(len(data), K * 8)
                self.assertEqual(data, uploads[tick, src])
            else:
                self.assertIn(op, (b"X", b"Y"))
                self.assertEqual(src, HOST)
                x, y = tasks[tick][dst]
                payload = 2 * x if op == b"X" else y
                self.assertEqual(data, payload.astype(np.uint8).tobytes())
            sent.append(HEADER.size + len(data))
            send(pipe, op, key, src, dst, tick, data)

        guarded = [[Guard(t, i) for i in range(N)] for t in range(len(tasks))]
        with mock.patch.object(pipes, "send", inspect_send), mock.patch.object(pipes, "read", inspect_read):
            observed = pipes.execute(guarded, faults=True)
        info = compare(tasks, observed, faults=True)
        self.assertEqual(sum(received) + sum(sent), info["total_bytes"])
        self.assertEqual(info["fallback_blocks"], 2 + 4 * 3 + 2 * 8)
        self.assertGreater(info["rejoin_blocks"], 0)
        self.assertEqual(info["discarded"], 5 + 4)
        self.assertEqual(info["missing"], 1)

    def test_one_changed_label_only_affects_peers_after_next_exchange(self):
        tasks = panel()
        original = pipes.execute(tasks)
        compare(tasks, original, faults=False)
        tasks[6][0][1][0] ^= 1
        changed = pipes.execute(tasks)
        compare(tasks, changed, faults=False)
        before, after = original[2], changed[2]
        for t in range(8):
            for i in range(N):
                if i or t < 7:
                    np.testing.assert_array_equal(before[t][i], after[t][i])
        self.assertFalse(np.array_equal(before[7][0], after[7][0]))
        self.assertTrue(any(not np.array_equal(before[8][i], after[8][i]) for i in range(1, N)))


class PublishedTests(TestCase):
    def test_counts(self):
        runs = json.loads(Path(__file__).with_name("results.json").read_bytes())
        for name, run in runs.items():
            self.assertEqual(run["barriers"], 114)
            self.assertLessEqual(max(run["max_error"].values()), 1e-12)
            self.assertEqual(run["operations"]["U"]["frames"], 14 * N)
            self.assertEqual(run["fallback_blocks"], 0 if name == "clean" else 51)
            self.assertEqual(run["discarded"], 0 if name == "clean" else 23)
            self.assertEqual(run["operations"]["M"]["frames"], 784 if name == "clean" else 660)
