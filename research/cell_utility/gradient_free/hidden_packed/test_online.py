"""Check task isolation, independent reconstruction and recorded budgets."""
import json
import unittest

import numpy as np

import hybrid as h
from ..hidden_federated import wire as w
from ..hidden_stream import protocol as p
from . import audit, calibrate as cal, codec as q, process, study


class OnlineTest(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(98)
        self.x = h.augment(self.rng.normal(size=(70, 96)))

    def test_held_tasks_cannot_be_read(self):
        cfg = q.Config(0, 12, 1., 10.)
        owner = process.Client(0, 11, False, "unit")
        data = b"".join(p.ITEM.pack(t, 2, 70)+w.binary(self.x) for t in (0, 4, 8))
        owner.process(w.INSTALL, 0, 11, data)
        init = cfg.serialize(b"")
        with self.assertRaises(PermissionError):
            owner.process(w.PROJECT, 0, 11, init+bytes([10]))
        result = owner.process(w.PROJECT, 0, 11, init+bytes([0, 4, 8]))
        self.assertEqual(len(result), 3*cfg.task_bytes)
        self.assertFalse(owner.tasks)
        with self.assertRaises(PermissionError):
            owner.process(w.PROJECT, 0, 11, init+bytes([0, 4, 8]))
        with self.assertRaises(PermissionError):
            owner.process(w.INSTALL, 0, 11, data)

    def test_mixed_width_serial_check(self):
        for m, bits in (*q.CANDIDATES, (144, 8)):
            cfg = q.Config(m, bits, 1., .1)
            centers = q.k.unit(self.rng.normal(size=(m, 96)))
            mapping = q.Map.restore(cfg, q.center_packet(centers))
            packet = q.encode(mapping.transform(self.x), 3, cfg)
            state = q.Sum(cfg)
            state.update(10, (packet, 70))
            terms = {10: audit.independent(packet, cfg, 70)}
            b, digest = audit.packed(terms, [10], cfg)
            self.assertEqual(state.checksum(), digest)
            np.testing.assert_allclose(b, state.solve(), atol=1e-9)

    def test_counterfactual_and_perturbation(self):
        cfg = q.Config(48, 12, 2., .1)
        original = self.rng.normal(size=(48, 96))
        c = q.k.unit(original)
        mapped = q.Map.restore(cfg, q.center_packet(c))
        xs = {i: h.augment(self.rng.normal(size=(8, 96))) for i in range(27)}
        domains = {i: i % 10 for i in xs}
        models, logs, checks = {}, {}, {}
        for seed in h.SEEDS:
            models[seed], checks[seed], logs[str(seed)] = [], [], dict(steps=[])
            state = q.Sum(cfg)
            for _, new, gone in p.stages(False):
                for i in new:
                    packet = q.encode(mapped.transform(xs[i]), domains[i], cfg)
                    state.update(i, (packet, 8))
                for i in gone:
                    state.update(i)
                models[seed].append((state.solve(),))
                checks[seed].append(state.checksum())
                logs[str(seed)]["steps"].append({})
        panels = {"known": (self.x,), "novel": (self.x[:7],)}
        out, diag = audit.kernels(xs, domains, False, cfg, mapped, q.Map(cfg, c),
                                  panels, models, logs, checks)
        self.assertEqual(out["exact"]["known"].shape, (5, 6, 70))
        for d in diag:
            for mode in ("compressed", "int8"):
                self.assertLessEqual(d[mode]["weight_frobenius"], d[mode]["posterior_bound"]+1e-8)
                self.assertGreaterEqual(d[mode]["loss_gap"], -1e-12)
        self.assertTrue(all(s["verified"] for v in logs.values() for s in v["steps"]))

    def test_released_receipts(self):
        folder = study.HERE
        if not (folder/"results.json").exists():
            self.skipTest("requires full benchmark")
        report = json.loads((folder/"results.json").read_bytes())
        for source, digest in report["sources"].items():
            self.assertEqual(cal.c.digest((folder/source).read_bytes()), digest)
        locked = json.loads((folder/"freeze.json").read_bytes())
        self.assertEqual(locked["sources"], cal.sources())
        self.assertEqual(cal.choose(locked["candidates"]), locked["winner"])
        cfg = locked["candidates"][locked["winner"]]
        for key in ("forward", "reverse"):
            data = report[key]
            for name, trials in data["trials"].items():
                self.assertTrue(data["summary"][name]["verified"])
                self.assertEqual(len(trials), 5)
                for trace in trials.values():
                    self.assertEqual(len(trace["steps"]), 6)
                    self.assertEqual(trace["with_upload"]-trace["bytes"], 6076*97*8)
                    if name == "packed":
                        self.assertEqual(trace["bytes"], cfg["bytes"]-int(key == "forward"))
                    if name != "replay_bp":
                        self.assertLess(trace["bytes"], q.LIMIT)
                        self.assertTrue(all(v["integer"] and v["old"] == 0 for v in trace["steps"]))
                        self.assertEqual(trace["steps"][-1]["exchanges"], 0)
            for panel in data["panels"].values():
                self.assertTrue(all(abs(v["delta"]["replay_bp"]) < 1e-12 for v in panel["replay_bp"]))
            for name, phases in data["gate"].items():
                for j, passed in enumerate(phases):
                    self.assertEqual(passed, all(table[name][j]["delta"]["fresh_bp"] >= -.03
                                                 for table in data["panels"].values()))
