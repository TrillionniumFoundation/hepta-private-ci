import copy
import unittest

import numpy as np
import torch

import nine_data as nd
import recursive_value as rv
from adjoint import fit_rule, forward_table, replay
from generator import GRANTS, MASK, PREV, Generator, ancestors
from losses import actions, allowed_logits, continuous, qualities
from policy_tree import AT, FEE, FROM, MENU
from test_tree import independent


def fixture(n=12):
    r = np.random.default_rng(1273)
    raw = {
        "frames": r.integers(0, 256, (n, 21, 32, 32, 3), dtype=np.uint8),
        "wav": r.integers(-1400, 1400, (n, 21, 800), dtype=np.int16),
        "script": np.arange(n) % 9,
        "actor": np.arange(n) % 7,
    }
    return raw, nd.batch(raw, nd.normal(raw)), rv.history(raw, rv.thresholds(raw))


class GeneratorTest(unittest.TestCase):
    def test_cues(self):
        raw, b, _ = fixture()
        self.assertEqual(len(nd.ALPHA), 4)
        self.assertEqual(nd.WHITELIST.sum(1).tolist(), [1, 4, 1, 3])
        self.assertTrue(b["allowed"][:12].all())
        np.testing.assert_array_equal(
            b["allowed"][12:].sum(1), [1, 4, 4, 4, 4, 1, 3, 3, 3, 1, 4, 4]
        )
        original = nd.normal(raw)
        x, allowed = nd.paired(raw, original)
        raw["script"][:] = 0
        raw["frames"][:, 16:] = 0
        raw["wav"][:, 16:] = 0
        y, mask = nd.paired(raw, original)
        np.testing.assert_array_equal(x[:12], y[:12])
        np.testing.assert_array_equal(allowed[:12], mask[:12])
        raw["wav"][:, 12:16] = 0
        raw["frames"][:, 12:16] = 0
        np.testing.assert_array_equal(nd.paired(raw, original)[0][:12, 0], x[:12, 0])

    def test_initial_and_order(self):
        _, b, _ = fixture()
        nets = [Generator(k, 71) for k in ("hepta", "direct")]
        self.assertEqual(
            [sum(v.numel() for v in m.parameters()) for m in nets], [62538, 62574]
        )
        for name in ("encoder", "drive", "join", "text", "sound", "pixels"):
            for x, y in zip(
                getattr(nets[0], name).parameters(),
                getattr(nets[1], name).parameters(),
                strict=True,
            ):
                torch.testing.assert_close(x, y, rtol=0, atol=0)
        for model in nets:
            x = b["x"]
            results = model(x)
            states = []
            logits = []
            for node in range(5):
                origin = None if node == 0 else states[PREV[node]]
                mask = torch.full((len(x),), MASK[node], dtype=torch.long)
                grant = torch.full_like(mask, GRANTS[node])
                st, pred = model.step(x[:, MASK[node]], grant, mask, origin)
                states.append(st)
                logits.append(pred[0])
                _, nodes, *out = results[0 if node == 0 else 1 if node < 3 else 2]
                for test, want in zip(out, pred, strict=True):
                    torch.testing.assert_close(
                        test[nodes == node], want, atol=2e-14, rtol=1e-13
                    )
            self.assertGreater((logits[3] - logits[4]).abs().max().item(), 1e-6)
            current = model(x)
            updated = x.clone()
            updated[:, [1, 3]] = 0
            no_sound = model(updated)
            for a, y in zip(current[:2], no_sound[:2], strict=True):
                use = a[1] != 1
                for left, right in zip(a[2:], y[2:], strict=True):
                    torch.testing.assert_close(left[use], right[use], rtol=0, atol=0)

    def test_expected(self):
        raw, b, law = fixture()
        model = Generator("hepta", 17)
        out = model(b["x"])
        q, s = qualities(out, b)
        u = actions(q)
        # Direct pixel expansion for the V -> A continuation and all nine event outcomes.
        _rows, nodes, logits, _, pixels = out[2]
        delta = (
            pixels[nodes == 4]
            .repeat_interleave(4, 2)
            .repeat_interleave(4, 3)
            .unsqueeze(-1)
        )
        frames = torch.tensor(np.tile(raw["frames"], (2, 1, 1, 1, 1)), dtype=nd.T) / 255
        err = (
            (frames[:, 15, None] + delta - frames[:, [20, 16, 17, 18, 19]])
            .square()
            .mean((2, 3, 4))
        )
        torch.testing.assert_close(q[:, 4, 1], 1 / (1 + err[:, 0] / 0.0025))
        torch.testing.assert_close(q[:, 4, 3], 1 / (1 + err[:, 1:].mean(1) / 0.0025))
        pi = torch.softmax(allowed_logits(logits[nodes == 4], b["allowed"]), 1)
        self.assertEqual(torch.count_nonzero(pi[~b["allowed"]]).item(), 0)
        j = int(np.flatnonzero(FROM[:, 0] == 4)[-1])
        branches = 0.0
        for token in range(9):
            realized = torch.stack(
                [
                    (b["label"] == token).to(nd.T),
                    *(q[:, FROM[j, k], k] for k in (1, 2, 3)),
                ],
                1,
            )
            r = realized.sum(1) / 8 + realized.amin(1) / 2 - FEE[j]
            branches = branches + pi[:, token] * (1 - torch.exp(-4 * r)) / 4
        torch.testing.assert_close(branches, u[:, j], rtol=1e-13, atol=2e-15)
        self.assertTrue(torch.isfinite(s).all())
        tab = rv.estimate(law, u.detach().numpy())
        value, plan = rv.solve(tab)
        v = independent(law, u, plan, 1.0, rv.TAU)
        self.assertAlmostEqual(value, v.item(), 14)
        (-v).backward()
        ref = copy.deepcopy(model)
        ref.zero_grad(set_to_none=True)
        _, w = rv.adjoint(law, tab, plan)
        replay(ref, b, "E", w, u.detach().numpy())
        for p, g in zip(model.parameters(), ref.parameters(), strict=True):
            torch.testing.assert_close(p.grad, g.grad, rtol=1e-10, atol=1e-14)

    def test_sparse_adam(self):
        _, b, _ = fixture()
        rows = len(b["x"])
        r = np.random.default_rng(991)
        for kind in ("hepta", "direct"):
            model = Generator(kind, 131)
            dense = copy.deepcopy(model)
            opt = [
                torch.optim.AdamW(m.parameters(), lr=0.0003, weight_decay=0.002)
                for m in (model, dense)
            ]
            for k in range(4):
                w = np.zeros((rows, len(MENU)))
                if k in (0, 3):
                    w[:, 0] = 1 / rows
                elif k == 1:
                    w[np.arange(rows), r.integers(0, len(MENU), rows)] = 1 / rows
                else:
                    for path in ((1, 2), (2, 1)):
                        w[np.arange(rows), r.choice(AT[path], size=rows)] = 0.5 / rows
                active = ancestors(w)
                self.assertTrue(active[:, 0].all())
                for i, m in enumerate((model, dense)):
                    opt[i].zero_grad(set_to_none=True)
                    y, _ = forward_table(m, b, 11)
                    stats = replay(m, b, "E", w, y, 11, bool(i))
                    if i == 0 and k in (0, 3) and kind == "direct":
                        self.assertEqual(stats["explicit_zero_parameters"], 112)
                for p, g in zip(model.parameters(), dense.parameters(), strict=True):
                    torch.testing.assert_close(p.grad, g.grad, rtol=1e-10, atol=1e-14)
                for o in opt:
                    o.step()
                for p, g in zip(model.parameters(), dense.parameters(), strict=True):
                    torch.testing.assert_close(p, g, rtol=1e-10, atol=2e-13)
                torch.testing.assert_close(
                    opt[0].state_dict(), opt[1].state_dict(), rtol=1e-10, atol=2e-13
                )

    def test_chunked_hybrid(self):
        _, b, law = fixture()
        m = Generator("direct", 17)
        t = copy.deepcopy(m)
        _, p, u, w, _ = fit_rule(m, b, law, "H", 9)
        replay(m, b, "H", w, u, 9)
        a, s = continuous(t, b)
        (
            0.01 * torch.dot(b["prob"], s) - independent(law, a, p, 1.0, rv.TAU)
        ).backward()
        for x, y in zip(m.parameters(), t.parameters(), strict=True):
            torch.testing.assert_close(x.grad, y.grad, atol=1e-14, rtol=1e-10)


if __name__ == "__main__":
    unittest.main()
