"""Private rendered panels for matched training. A complete row contains counterfactuals."""

import argparse
import json
import os
from pathlib import Path

import learn
import media
import numpy as np
import panel
import score
import torch
from blend_rule import SEEDS, pack
from curves import FULL, costs
from joint import T
from select_rule import CORPORA, sha

import recursion as rr
from updates import ARMS, get, version, warm


def load_fit(study, legacy, dest, name, seed, arm, cut):
    path = dest / f"{name}-{seed}-{arm}.json"
    meta = json.loads(path.read_bytes())
    if (meta["corpus"], meta["seed"], meta["arm"], meta["code"], meta["cut"]) != (
        name,
        seed,
        arm,
        version(),
        cut,
    ):
        raise ValueError("fit does not match design")
    orig, ref = warm(study, legacy, name, seed)
    if meta["origin"] != orig["weight"] or meta["panel"] != orig["panel"]:
        raise ValueError("different initial model")
    model = learn.restore(path.with_suffix(".pt"), "supervised", seed, meta["weight"])
    if arm == "W":
        for p, q in zip(model.parameters(), ref.parameters(), strict=True):
            torch.testing.assert_close(p, q, rtol=0, atol=0)
    return meta, model


@torch.no_grad()
def rendered(raw, x, model):
    """Use only the root and V path. Both are evaluated for offline menu construction."""
    rows = []
    acc = []
    for piece in x.split(96):
        _, st, pre = model.begin(piece[:, 0])
        _, after = model.resume(
            st, torch.full((len(piece),), 2, dtype=torch.long), piece[:, 2]
        )
        rows.append(pre)
        acc.append(after[2])
    initial = tuple(torch.cat(vals) for vals in zip(*rows, strict=True))
    revised = torch.cat(acc)
    n = len(raw["actor"])
    fixed = []
    left = []
    right = []
    truth = score.scoring_target(raw)
    for s in (slice(n), slice(n, 2 * n)):
        args = [x[s, 0, -1].numpy(), *(pred[s].numpy() for pred in initial)]
        out = panel.render(panel.visible(raw, 0), 0, *args)
        changed = panel.render(panel.visible(raw, 2), 2, *args[:3], revised[s].numpy())
        fixed.append(media.scores(out, truth))
        left.append(np.concatenate((out.image[:, None], out.video), axis=1))
        right.append(np.concatenate((changed.image[:, None], changed.video), axis=1))
    grades = np.concatenate(fixed)
    target = np.tile(raw["frames"][:, [24, 20, 21, 22, 23]], (2, 1, 1, 1, 1))
    _, _, risk = costs(
        np.concatenate(left), np.concatenate(right), target, grades[:, [0, 2]]
    )
    base = np.exp(-4 * score.quality(grades))
    np.testing.assert_allclose(
        base, risk[:, 0] * np.exp(-4 * 4 / 128), rtol=0, atol=1e-14
    )
    return (1 - np.column_stack((base, risk))) / 4, grades


def run(study, legacy, dest, bank, name):
    torch.set_num_threads(1)
    train, source = get(study, legacy, name, "train")
    final, path = get(study, legacy, name, "final")
    if source != path or set(train["actor"]) & set(final["actor"]):
        raise ValueError("partition error")
    cut = rr.fit_cuts(train)
    for stage, raw in (("train", train), ("final", final)):
        hist = rr.record(raw, cut)
        x = torch.tensor(score.features_from_fit(raw, source), dtype=T)
        for seed in SEEDS:
            cache = {}
            for arm in ARMS:
                key = f"{name}-{seed}-{arm}"
                meta, model = load_fit(study, legacy, dest, name, seed, arm, cut)
                digest = meta["weight"]
                out = dest / f"{key}-{stage}.npz"
                if digest in cache:
                    u, grades = cache[digest]
                else:
                    u, grades = rendered(raw, x, model)
                    cache[digest] = (u, grades)
                if meta["panel"] != sha(source):
                    raise ValueError("changed standardization")
                hist.panel(u)
                if arm == "W":
                    ref = pack(bank, name, stage, seed)
                    np.testing.assert_array_equal(hist.actor, ref["actor"])
                    np.testing.assert_allclose(
                        1 - 4 * u,
                        np.column_stack((ref["base"], ref["risk"])),
                        rtol=0,
                        atol=1e-14,
                    )
                with out.open("xb") as f:
                    np.savez(
                        f,
                        actor=hist.actor,
                        b=hist.b,
                        z=hist.z,
                        util=u,
                        grades=grades,
                        weight=digest,
                        fit=sha(dest / f"{key}.json"),
                        render=sha(Path(__file__)),
                        full=FULL,
                    )
                print(out.name, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("study", "legacy", "dest", "bank"):
        p.add_argument(k, type=Path)
    p.add_argument("name", choices=CORPORA)
    os.umask(0o077)
    run(**vars(p.parse_args()))
