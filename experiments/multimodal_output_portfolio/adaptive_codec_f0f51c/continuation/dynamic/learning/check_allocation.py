"""Independent recursion on the information tree and full-parameter comparisons."""

import argparse
import json
import math
from fractions import Fraction as R
from pathlib import Path

import numpy as np
import recursive_value as rv
import reservation as pr
import torch
from blend_rule import sample_weights
from nine_data import piece
from train_coverage import frozen_context, state
from train_rate import open_tables

import allocation as a
import content_loss as cl

HERE = Path(__file__).resolve().parent
EXTRA = ("E", (2, True, 0, (1, True, 20, (90,), (45,)), (1, False, 12, (45,))))
FIXED = [((("E", (0,)), R(13, 17)), (EXTRA, R(4, 17)))] * 4


def reference(law, moment, choices, linear):
    prob = sample_weights(law.actor)

    def root(b, z, idx, observations):
        def node(t, mode):
            def terminal(i, k):
                c = (
                    2 * sum(pr.MENU[i].path)
                    + sum(x != 0 for x in pr.MENU[i].source)
                    + k
                )
                values = (
                    1
                    - torch.exp(moment.new_tensor(c / 256.0))
                    * moment[idx, "ELZ".index("Z" if mode == "B" else mode), i]
                ) / 4
                return torch.dot(observations, values)

            if len(t) == 1:
                return terminal(t[0], 0), 0.0
            g, read, fallback, *kids = t
            success, fees = node(kids[int(read and z & g > 0)], mode)
            return (terminal(fallback, 2 * g) + 7 * success) / 8, 7 * (
                fees + int(read) / 16384
            ) / 8

        pay = fee = 0.0
        for (mode, tree), t in choices[b]:
            value, charge = node(tree, mode)
            pay += float(t) * value
            fee += float(t) * charge
        return pay, fee

    def transform(y):
        return y if linear else y * (1 - y)

    total = 0.0
    for b in range(4):
        idx = np.flatnonzero(law.b == b)
        mass = prob[idx].sum()
        h = 0.0
        for z in range(4):
            obs = prob[idx] * ((law.z[idx] == z) + 1 / 32) / (1 + 1 / 8)
            q, bill = root(b, z, idx, moment.new_tensor(obs / obs.sum()))
            h += obs.sum() / mass * (transform(q) - bill)
        total = total + mass * transform(h)
    return total


def check_synthetic():
    rng = np.random.default_rng(97543)
    worst = np.zeros(3)
    tested = 0
    supports = set()
    for k in range(4):
        n = 49 + 7 * k
        law = rv.Law(rng.integers(7, size=n), np.arange(n) % 4, rng.integers(4, size=n))
        u = rng.uniform(0.05, 0.98, (n, 3, 99))
        cells = a.Cells.from_law(law)
        direction = rng.normal(size=u.shape) * 0.1
        for update in "PDOX":
            v, j, x, _ = a.adjoint(cells, u, update, FIXED)
            supports.update(len(t) for t in x)
            m = torch.tensor(u, requires_grad=True)
            value = reference(law, m, x, update == "D")
            gradient = torch.autograd.grad(value, m)[0].numpy()
            e = 2**-19
            vp, vm = (
                a.adjoint(cells, u + r * e * direction, update, FIXED)[0]
                for r in (1, -1)
            )
            dv = (vp - vm) / (2 * e)
            gap = [
                abs(v - float(value.detach())),
                np.max(abs(j - gradient)),
                abs(dv - (j * direction).sum()),
            ]
            if max(gap[:2]) > 2e-14 or gap[2] > 5e-9:
                raise ArithmeticError(("survival derivative", update, gap))
            worst = np.maximum(worst, gap)
            tested += 1
    return {
        "checks": tested,
        "value": worst[0],
        "gradient": worst[1],
        "reoptimized_difference": worst[2],
        "support_sizes": sorted(supports),
    }


def corner():
    law = rv.Law(np.arange(16) % 3, np.arange(16) // 4, np.arange(16) % 4)
    cells = a.Cells.from_law(law)
    u = np.full((16, 3, 99), 0.8)
    u[:, 1:, 0] = 0.25
    d = np.zeros_like(u)
    d[:, 1, 0] = 1
    d[:, 2, 0] = -1
    # This perturbation is in table space. A shared no-image renderer can constrain it.
    v, j, x, _ = a.adjoint(cells, u)
    e = 2**-20
    directions = []
    for sign in (1, -1):
        better, _, _, _ = a.adjoint(cells, u + sign * e * d)
        directions.append((better - v) / e)
    if not min(directions) > 0 or abs(directions[0] - directions[1]) > 1e-11:
        raise ArithmeticError("nondifferentiable corner")
    return {
        "base": v,
        "directional": directions,
        "selected_slope": float((j * d).sum()),
        "support": str(x[0]),
    }


def network(repo, root, books):
    _, parent, const, raw, _, law = frozen_context(repo, root)
    _, plans = open_tables(books)
    data = cl.batch(raw, const, plans)
    picks = np.random.default_rng(1325).choice(len(law.b), 47, replace=False)
    data = piece(data, picks)
    law = rv.Law(law.actor[picks], law.b[picks], law.z[picks])
    data["prob"] = torch.from_numpy(sample_weights(law.actor))
    m = state(parent, 17, root)
    cells = a.Cells.from_law(law)
    result = {}
    for rule in "PDOSX":
        u, s = cl.materials(m, data, chunk=16)
        v, j, choice, _ = a.adjoint(cells, u, "P" if rule == "S" else rule, FIXED)
        m.zero_grad(set_to_none=True)
        tape, loss = cl.forward(m, data)
        expected = (
            torch.dot(loss, data["prob"])
            if rule == "S"
            else -reference(law, tape, choice, rule == "D")
        )
        deviation = abs(float(expected.detach()) - (s if rule == "S" else -v))
        expected.backward()
        target = {k: p.grad.detach().clone() for k, p in m.named_parameters()}
        m.zero_grad(set_to_none=True)
        drift = cl.replay(m, data, j, u, rule == "S", chunk=11)
        delta = {
            k: float((p.grad - target[k]).abs().max()) for k, p in m.named_parameters()
        }
        if max(deviation, max(delta.values()), drift) > 2e-12:
            raise ArithmeticError("network gradient")
        result[rule] = {
            "value": deviation,
            "delta": delta,
            "replay": drift,
            "norm": math.sqrt(sum(float(z.square().sum()) for z in target.values())),
        }
    return result


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    for tag in ("repo", "root", "books"):
        args.add_argument(tag, type=Path)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    out = {"synthetic": check_synthetic(), "corner": corner()}
    print(out, flush=True)
    out["parameters"] = network(**vars(args.parse_args()))
    print({r: max(i["delta"].values()) for r, i in out["parameters"].items()})
    with (HERE / "derivatives_v1.json").open("x") as f:
        print(json.dumps(out, indent=2, sort_keys=True, allow_nan=False), file=f)
