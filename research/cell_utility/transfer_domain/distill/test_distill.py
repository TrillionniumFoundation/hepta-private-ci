import json
import os
from pathlib import Path
from unittest import TestCase, mock

import numpy as np

from prefix import Q
from .experiment import (CUTOFF, ORDER, UNIFORM, Circuit, History, evaluate, experiment,
                         fit, key_rows, panel, readout, soft, stack, task_stats)


def sample():
    x = np.zeros((6, 65), dtype=np.int64)
    x[:, -1] = 1
    x[:, 0] = [0, 1, 1, 0, 1, 0]
    x[:, 63] = [0, 0, 1, 0, 1, 1]
    y = np.array([0, 0, 1, 1, 1, 1])
    base = fit(stack([(x, y)], False), ())
    twin = [np.asarray(base[0])[::-1].tolist()]
    model = dict(source=twin, local=base, centered=twin, local_split=base+twin,
                 centered_split=twin+base, intercept=base)
    return x, y, model


def python_readout(_, models, x):
    a = np.asarray(models)
    ids = x[:, 0] if len(a) == 2 else np.zeros(len(x), dtype=int)
    return np.einsum("ij,ikj->ik", x, a[ids])


class Distillation(TestCase):
    def test_weighted_moments(self):
        rng = np.random.default_rng(15)
        history = History()
        xs, scores = [], []
        for n in (12, 18, 23):
            x = rng.integers(0, 2, (n, 65))
            x[:, -1] = 1
            y = rng.integers(0, 2, n)
            s = soft(rng.normal(size=(n, 6, 2))*Q)
            np.testing.assert_allclose(s.sum(axis=2), 1)
            history.add(x, y, s)
            xs.append(x)
            scores.append(s)
        for p in (UNIFORM, rng.dirichlet(np.ones(6)), np.eye(6)[4]):
            self.assertLess(history.verify(p, xs, scores)["max_abs"], 1e-9)

    def test_full_input_cache(self):
        x, _, model = sample()
        with mock.patch(__package__+".experiment.readout", python_readout):
            a = Circuit(None, model)
            v = a.training_scores(x)
            np.testing.assert_array_equal(a.training_scores(x[::-1]), v[::-1])
            self.assertEqual(a.calls, 24)
            self.assertEqual(len(set(key_rows(x))), 4)
            x[0, -1] = 0
            with self.assertRaisesRegex(ValueError, "input schema"):
                key_rows(x)

    def test_alias_projection_and_terminal_labels(self):
        x, y, model = sample()
        stream = [(x, y)]*294
        altered = stream[:CUTOFF]+[(x, 1-y)]*98
        with mock.patch(__package__+".experiment.readout", python_readout):
            first = experiment(stream, [(x, y)], model, None)
            second = experiment(altered, [(x, y)], model, None)
        self.assertEqual(first["freeze"], second["freeze"])
        self.assertEqual(first["history"], second["history"])
        self.assertEqual(first["cost"]["physical"], second["cost"]["physical"])
        self.assertEqual(first["cost"]["compiled_terminal"]["student"], 98*len(y))

    def test_minority_and_ties(self):
        p = np.array([1, 0, -1, 1])
        pred = dict(teacher=p, student=p)
        a = task_stats(np.array([1, 0, 1, 0]), pred)
        b = task_stats(np.array([1, 1, 0, 1]), pred)
        c = task_stats(np.zeros(4, dtype=int), pred)
        self.assertEqual(a["teacher"][1], .5)
        self.assertEqual(b["teacher"][1], 0)
        self.assertTrue(np.isnan(c["teacher"][1]))
        self.assertEqual(panel([a, b, c])["mixed"], 2)

    def test_published_panels(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(r["teacher_order"], list(ORDER))
        for z in r["streams"].values():
            self.assertEqual(z["final"]["tasks"], 98)
            self.assertEqual(z["history"]["tasks"], CUTOFF)
            self.assertEqual(z["final"]["methods"], z["by_variant"]["no-user-op"]["methods"])
            self.assertLessEqual(z["freeze"]["proof"]["max_q24"], 1)
            self.assertEqual(z["cost"]["compiled_terminal"]["student"], z["cost"]["terminal_rows"])

    def test_native_role_projection(self):
        binary = Path(os.environ.get("CELL_BIN", ".")) / "replay"
        if not binary.is_file():
            self.skipTest("need native replay")
        x, _, model = sample()
        a = Circuit(binary, model)
        z = a.training_scores(x)
        p = np.arange(1, 7, dtype=float) / 21
        role, folded, _ = a.merge(p)
        _, _, _, error = evaluate(x, p, z, role, dict(fold=readout(binary, folded, x)))
        self.assertTrue((error <= x.sum(axis=1)*.5+1e-5).all())
