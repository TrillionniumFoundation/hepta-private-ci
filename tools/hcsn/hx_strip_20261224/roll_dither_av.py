"""Keep only the physical states between writes. Evaluation labels stay outside the carry."""

import argparse
from hashlib import sha256
from time import process_time as cpu
import numpy as np
import torch
from av_bipolar import AVBipolarMemory
import roll_channel as ch
import roll_switch as sw
from roll_decision import save
from roll_dither import draw, issue, hold, value, DELAYS, WIDTH

CASES = (("center", 1), ("uniform", 1), ("uniform", 9), ("strata", 9))


def summarize(y, truth, prob):
    hits = (y > 0.5) == truth
    return dict(
        byte=hits.all(-1).sum(-1).tolist(),
        bit=hits.sum((-1, -2)).tolist(),
        rmse=float(((y - prob).square().mean()).sqrt()),
        ties=int((y == 0.5).sum()),
        digest=sha256((y > 0.5).numpy().tobytes()).hexdigest(),
    )


@torch.no_grad()
def run_trial(power, k):
    kind, n = CASES[k]
    raw, g, _, t = ch.material()
    g = g > 1
    t = t[:, g]
    a = [torch.tensor(z[168:][g]) for z in raw]
    model = AVBipolarMemory()
    p = torch.stack([model.route(*a, direction=d, power=power) for d in sw.DIRECTIONS])
    old, new = sw.payload(int(g.sum()))
    target = torch.from_numpy(t @ new) > 0
    queries = [p @ torch.from_numpy((z + 1) / 2) for z in (old, new)]
    gold = summarize(queries[1], target, queries[1])
    prob = queries[1].flatten(0, 1)
    rng = torch.Generator().manual_seed(81193)
    rnd = np.random.default_rng(3648)

    def noise(length):
        x = rnd.uniform(-0.2, 0.2, (length, *new.shape))
        u = torch.from_numpy(x).movedim(0, 2).flatten(0, 1)
        return u.unsqueeze(-1).expand(*u.shape, n).flatten(2)

    prior = None
    outside = []
    start = cpu()
    for query in queries:
        q = query.flatten(0, 1)
        r = draw(q.shape, n, kind, rng)
        q = q.unsqueeze(-1).expand_as(r)
        prior = issue(q.flatten(1), r.flatten(1), noise(4), prior)
        outside.append(int(((q - r).abs() >= WIDTH).sum()))
    # Evaluation owns queries, not the state recursion.
    del query, q, r, p, queries
    rows = {}
    pos = 0
    for delay in DELAYS:
        while pos < delay:
            step = min(32, delay - pos)
            prior = hold(prior, noise(step))
            pos += step
        sec = cpu() - start
        sample = value(prior).view(*target.shape, n)
        y = sample.mean(-1)
        score = summarize(y, target, prob.reshape_as(y))
        rows[str(delay)] = dict(
            **score,
            seconds=sec,
            max_error=float((y - prob.reshape_as(y)).abs().max()),
            transition=int(((sample > 0) & (sample < 1)).sum()),
        )
        print(
            power,
            kind,
            n,
            delay,
            np.sum(score["byte"]),
            np.sum(score["bit"]),
            round(score["rmse"], 6),
            rows[str(delay)]["transition"],
            round(sec, 3),
            flush=True,
        )
    return dict(
        power=power, kind=kind, n=n, words=prior.numel(), outside=outside, reference=gold, rows=rows
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("power", type=int, choices=(1, 64))
    p.add_argument("index", type=int, choices=range(4))
    a = p.parse_args()
    torch.set_num_threads(1)
    save(f"dither_av_{a.power}_{a.index}", run_trial(a.power, a.index))
