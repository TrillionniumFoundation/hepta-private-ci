from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase, mock

import numpy as np

from ..runtime.test_runtime import panel
from ..runtime.worker import HEADER, K, N, floats, read, send
from . import fixture
from .peer import END, MODES, Learner, neighbors, ports, simplex
from .verify import audit, network, project


class GraphTests(TestCase):
    def test_routes_match_symmetric_stochastic_matrices(self):
        for mode in MODES:
            for cut in (False, True):
                messages = 0
                for t in range(114):
                    w, edges, _ = network(mode, t, cut)
                    np.testing.assert_allclose(w, w.T)
                    np.testing.assert_allclose(w.sum(axis=0), 1)
                    self.assertGreaterEqual(w.min(), 0)
                    for i in range(N):
                        _, actual = neighbors(mode, i, t, cut)
                        self.assertEqual(actual, tuple(np.flatnonzero(edges[i])))
                        self.assertTrue(set(actual) <= set(ports(mode, i)))
                        messages += len(actual)
                if not cut:
                    self.assertEqual(messages, {"self": 0, "dense": 6328}.get(mode, 784))

    def test_exact_static_mixing_keeps_global_drift(self):
        centered = np.arange(8.) - 3.5
        state = centered.copy()
        for t in range(33, 65):
            state = network("butterfly", t, True)[0] @ state
        self.assertGreater(np.linalg.norm(state), 0)
        for t in range(65, 69):
            state = network("butterfly", t, True)[0] @ state
        np.testing.assert_array_equal(state, np.zeros(N))
        # A final-step innovation need not vanish even though old differences do.
        self.assertGreater(np.linalg.norm(network("butterfly", 68, True)[0] @ centered), 0)
        row = np.linspace(-2, 2, K)
        row += (1 - row.sum()) / K
        np.testing.assert_allclose(simplex(row), project(row))
        self.assertAlmostEqual(simplex(row).sum(), 1)
        self.assertGreater(np.linalg.norm(row - simplex(row)), 0)

    def test_old_packet_is_rejected(self):
        key = b"a" * 8
        incoming = BytesIO()
        send(incoming, b"G", key, 1, 0, 1, floats(np.ones(K) / K))
        incoming.seek(0)
        worker = Learner(0, key, "butterfly", False,
                         {i: (incoming, BytesIO()) for i in (1, 2, 4)})
        worker.t = 2  # the first active round
        with self.assertRaisesRegex(ValueError, "misdirected"):
            worker.predict(bytes(K))


class DirectTests(TestCase):
    def test_parent_never_relays_and_waits_for_all_probabilities(self):
        data = panel(73)
        received = [set() for _ in data]
        wire = []
        test = self

        class Guard:
            def __init__(self, t, i):
                self.t, self.i = t, i

            def __getitem__(self, key):
                if key == 1:
                    test.assertEqual(received[self.t], set(range(N)))
                return data[self.t][self.i][key]

        def inspect_send(pipe, op, tag, src, dst, t, body):
            self.assertIn(op, (b"X", b"Y"))
            self.assertEqual(src, N)
            local = 2 * data[t][dst][0] if op == b"X" else data[t][dst][1]
            self.assertEqual(body, local.astype(np.uint8).tobytes())
            wire.append(HEADER.size + len(body))
            send(pipe, op, tag, src, dst, t, body)

        def inspect_read(pipe):
            op, tag, src, dst, t, body = packet = read(pipe)
            self.assertIn(op, (b"P", b"F"))
            self.assertEqual(dst, N)
            if op == b"P":
                received[t].add(src)
                self.assertEqual(len(body), 24 * len(data[t][src][0]))
            else:
                self.assertEqual(len(body), END.size)
            wire.append(HEADER.size + len(body))
            return packet

        guarded = [[Guard(t, i) for i in range(N)] for t in range(len(data))]
        with mock.patch.object(fixture, "send", inspect_send), mock.patch.object(fixture, "read", inspect_read):
            output = fixture.execute(guarded, "ring", True)
        _, report = audit(data, "ring", True, output)
        self.assertEqual(report["fixture"], sum(wire))
        self.assertGreater(report["exchange"], 0)
        self.assertTrue(report["signed_trajectory_match"])

    def test_one_label_affects_only_the_next_partner(self):
        x = np.array([[1.] * 6 + [0.] * 6])
        data = [[(x, np.array([t % 2])) for _ in range(8)] for t in range(9)]
        first, *_ = fixture.execute(data, "butterfly", False)
        data[6][0][1][0] = 1
        second, *_ = fixture.execute(data, "butterfly", False)
        np.testing.assert_array_equal(first[:7], second[:7])
        changed = {i for i in range(8) if first[7][i][0, 1] != second[7][i][0, 1]}
        self.assertEqual(changed, {0, 4})


class PublishedTests(TestCase):
    def test_complete_archive(self):
        doc = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual((doc["tasks"], doc["rows"]), (114, 15855))
        conditions = doc["conditions"]
        self.assertEqual(len(conditions), 11)
        for name, result in conditions.items():
            self.assertEqual(result["exchange"], result["frames"] * (HEADER.size + K * 8))
            self.assertTrue(result["signed_trajectory_match"])
            self.assertLess(result["max_mean_error"], 1e-12)
            self.assertLess(result["max_forecast_error"], 1e-12)
            self.assertLessEqual(result["max_regret"], 2 * np.log(2) + 1e-10)
            if name in ("periodic", "ring", "random", "butterfly"):
                self.assertEqual(result["frames"], 784)
        self.assertEqual(conditions["butterfly_cut"]["recovery_exact_tick"], 68)
