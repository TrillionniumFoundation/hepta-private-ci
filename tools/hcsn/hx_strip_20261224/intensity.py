"""Do not optimize on IEO. Recover each original pair of encoders before evaluating."""

import argparse
import json
from pathlib import Path
import torch

from intensity_data import load
from retrieval import embed, inputs, measure, scores, contrastive, write, SEEDS
from select_pair import fit, fingerprint


def models(train, seed):
    refs = {
        r["seed"]: r["results"]
        for r in map(json.loads, Path("retrieval.jsonl").read_text().splitlines())
    }
    if seed == 0:
        for row in map(json.loads, Path("select_pair.jsonl").read_text().splitlines()):
            mode = row["mode"]
            net, _ = fit(mode, train, row["choice"])
            if fingerprint(net) != row["fingerprint"]:
                raise ValueError("candidate drift")
            yield mode, net, row
        net, _ = write(train, "direct")
        yield "original", net, refs[11]["direct"]
    else:
        for name in ("bp", "attention", "lif"):
            net, meta = contrastive(train, name, seed)
            r = refs[seed][name]
            if meta["loss"] != r["loss"]:
                raise ArithmeticError("training drift")
            yield name, net, r


@torch.no_grad()
def evaluate(net, z, plain):
    a, b = [embed(fn, v if plain else v.double()) for fn, v in zip(net, z, strict=True)]
    sim = (a @ b.transpose(1, 2)).double()
    hist = torch.stack([scores(sim), scores(sim.transpose(1, 2))], 1)
    assert hist.shape == (135, 2, 3)
    # A random assignment of targets, averaged over cyclic shifts, has exact uniform ranks.
    for layout in [sim, sim.transpose(1, 2)]:
        null = sum(scores(layout.roll(i, dims=2)) for i in range(3))
        torch.testing.assert_close(null, torch.full_like(null, 3.0))
        p = torch.tensor([2, 0, 1])
        torch.testing.assert_close(
            scores(layout[:, p][:, :, p]), scores(layout), rtol=0, atol=1e-12
        )
    # 5 expression categories per person, 3 candidates per category.
    view = hist.unflatten(0, (27, 5))
    return dict(people=view.sum(1).tolist(), expression=view.sum(0).tolist())


def run(seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, g, u, source = inputs()
    train = [a[g == 0] for a in x]
    z, manifest = load(u[g == 2].unique())
    results = {}
    for mode, net, ref in models(train, seed):
        if ref["panels"] != measure(net, x, g, u, seed != 0):
            raise ValueError("previous ranks changed")
        results[mode] = dict(fingerprint=fingerprint(net), **evaluate(net, z, seed != 0))
    return dict(seed=seed, source=source, manifest=manifest, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("seed", type=int, choices=[0] + SEEDS)
    print(json.dumps(run(parser.parse_args().seed), allow_nan=False))
