import unittest
import numpy as np

import hybrid as h
from ..hidden_federated import wire as w
from . import audit, harness, local, protocol as p, trainer


class Fixture:
    domains = {i: i % 10 for i in range(27)}

    def activate(self, tasks):
        return {i: h.augment(np.random.default_rng(42+i).normal(size=(15+i % 7, 96))) for i in tasks}


class Stream(unittest.TestCase):
    def test_schedule_and_replay_budget(self):
        for reverse in (True, False):
            seen = set()
            schedule = {}
            for active, added, gone in p.stages(reverse):
                self.assertFalse(seen.intersection(added))
                seen.update(added)
                seen.difference_update(gone)
                self.assertSetEqual(seen, set(active))
                schedule.update({j: 55+j for j in added})
                if added:
                    for k in range(1, 8):
                        planned = p.choices(schedule, (active, added), 11, k, True)
                        rows = sum(count or schedule[j] for j, count in planned)
                        self.assertEqual(rows, sum(schedule[j] for j in added))
            self.assertEqual(len(seen), 22 if reverse else 23)

    def test_capped_exact_integer_aggregation(self):
        rng = np.random.default_rng(12)
        q = [rng.normal(size=70)*2.**(k-10) for k in range(27)]
        restored = [p.decode(p.encode(v), len(v)) for v in q]
        measured = sum(restored)
        for part in restored[1:9]:
            measured -= part
        np.testing.assert_array_equal(measured, restored[0]+sum(restored[9:]))
        self.assertLess(max(map(abs, measured)), 2**60)
        with self.assertRaises(OverflowError):
            p.encode(np.array([1e15]))
        with self.assertRaises(ValueError):
            p.decode(bytes([50])+b"\0\0", 1)

    def test_missing_future_and_deleted_task(self):
        client = local.Client(0)
        x = Fixture().activate([0])[0]
        data = p.ITEM.pack(0, 0, len(x))+w.binary(x)
        client.install(0, data)
        with self.assertRaises(KeyError):
            client.process(w.HELLO, p.GRAM, 11, bytes([10]))
        with self.assertRaises(PermissionError):
            client.install(0, data)
        packet = client.process(w.HELLO, p.FIXED, 11, bytes([0]))
        y = np.eye(10)[np.zeros(len(x), int)]
        gram, rhs = audit.integer_stats(x, y)
        values = trainer.unpack(packet, p.FIXED)
        np.testing.assert_array_equal(values, np.r_[gram[np.triu_indices(97)], rhs.ravel()])
        for stage in range(1, 5):
            client.install(stage, b"")
        client.install(5, bytes([0]))
        with self.assertRaises(KeyError):
            client.process(w.HELLO, p.GRAM, 11, bytes([0]))

    def test_actual_arrival_and_retraction(self):
        fixture = Fixture()
        _, observations, models, data = harness.simulate(fixture, True, 47)
        audit.inspect(fixture, data, True, 47, models, observations)
        for row in observations:
            for name in p.ARMS:
                self.assertTrue(row["stats"][name]["verified"], name)
            self.assertTrue(row["stats"]["fixed"]["integer"])
        final = observations[-1]["stats"]
        for name in ("linear", "fixed", "frozen"):
            self.assertEqual(final[name]["old_rows"], 0)
            self.assertEqual(final[name]["traffic"]["up"], 0)
        self.assertEqual(final["refresh"]["old_rows"], observations[-1]["active"])
        self.assertGreater(final["new_bp"]["old_rows"], 0)

    def test_variable_control_length_not_variable_draw_budget(self):
        from . import study
        trials = {}
        for idx, seed in enumerate(h.SEEDS):
            groups = []
            for _ in range(6):
                rows = {}
                for arm in p.ARMS:
                    n = idx if arm == "mix_bp" else 0
                    rows[arm] = dict(ms=1., verified=True, traffic={"up": 120, "down": 120+3*n,
                                     "exchanges": 1}, old_rows=5, new_rows=5, cache=0, total=0, fit=.02)
                groups.append(dict(stats=rows))
            trials[str(seed)] = dict(stages=groups)
        panel = {k: [dict(serial_changes=0, delta_bp=0.) for _ in range(6)] for k in p.ARMS}
        summary = study.summarize(trials, dict(known=panel, novel=panel))
        self.assertEqual(summary["mix_bp"]["byte_range"], [1440, 1512])
        self.assertEqual(summary["mix_bp"]["bytes"], 1476)
        trials["11"]["stages"][0]["stats"]["mix_bp"]["old_rows"] = 6
        with self.assertRaises(ArithmeticError):
            study.summarize(trials, dict(known=panel, novel=panel))

    def test_negative_transfer_without_order_dependence(self):
        y0, y1 = np.eye(2)
        initial = h.readout(np.ones((8, 1)), np.tile(y0, (8, 1)))
        new = np.tile(y1, (16, 1))
        target = np.vstack((np.tile(y0, (8, 1)), new))
        combined = h.readout(np.ones((24, 1)), target)
        swapped = h.readout(np.ones((24, 1)), target[::-1])
        self.assertEqual(initial.argmax(), 0)
        self.assertEqual(combined.argmax(), 1)
        np.testing.assert_array_equal(swapped, combined)
        np.testing.assert_allclose(combined-initial, np.ones((1, 16)) @ (new-initial)/25)
