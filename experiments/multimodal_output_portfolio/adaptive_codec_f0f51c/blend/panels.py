"""Private panels for the two development corpora, bound to the original choices."""

import argparse
import json
import os
from pathlib import Path

import backward
import confirm
import counterfactual
import fit
import freeze
import learn
import media
import numpy as np
import panel
import score
import segments
import torch
from joint import T
from portfolio import IV, SEEDS, I, V, at, endpoints, read

from curves import FULL, MENU, costs, features, visible_curvature

BASE = Path(__file__).resolve().parent.parent
SPLITS = ("train", "validation", "final")


def document(path):
    return json.loads((BASE / path).read_bytes())


def offers(data, x, pred, g):
    rows = score.render_rows(data, x, g, pred)
    return np.concatenate(
        [np.concatenate([r.image[:, None], r.video], axis=1) for r in rows]
    )


@torch.no_grad()
def paired(data, model, law, path):
    x = torch.as_tensor(score.features_from_fit(data, path), dtype=T)
    _, _, pred = score.predictions(model, x)
    p, q = (offers(data, x, pred, g) for g in (0, 2))
    z = counterfactual.predictors(data, pred, x)
    decisions, first = confirm.choose(law, z, 0)
    prior = z[:, 0]
    np.testing.assert_array_equal(law.plan(prior, 6, True), first)
    observed = np.tile(data["frames"][:, 16:20], (2, 1, 1, 1, 1))
    r, f = features(z, observed, p, q)
    visible = visible_curvature(p, q)
    # Nothing above this line requires any hidden target pixels or speech.
    grades = score.forms(data, {"x": x}, pred)
    m = endpoints(grades)
    target = np.tile(data["frames"][:, [24, 20, 21, 22, 23]], (2, 1, 1, 1, 1))
    mu, nu, risk = costs(p, q, target, grades[:, 0][:, [0, 2]])
    np.testing.assert_array_equal(visible, nu)
    for k, j in [(FULL, IV), (MENU.index((8, 0)), I), (MENU.index((0, 8)), V), (0, 12)]:
        np.testing.assert_allclose(risk[:, k], m[:, j], rtol=0, atol=1e-14)
    table = {
        "r": r,
        "f": f,
        "mu": mu,
        "nu": visible,
        "risk": risk,
        "first": first,
        "base": m[:, 0],
        "prior": at(m, decisions[:, -1]),
        "actor": np.tile(data["actor"], 2),
    }
    if not all(np.isfinite(a).all() for a in table.values()):
        raise ValueError("nonfinite panel")
    return table, z, grades, first


def build(study, legacy, dest, corpus):
    torch.set_num_threads(1)
    dest.mkdir(mode=0o700, exist_ok=True)
    if corpus == "crema":
        seal = document("external/lock_v1.json")
        freeze.verify(study, seal)
        ref = document("external/final_v1.json")
        source = study / "training.npz"
    else:
        original = document("content/score_v1.json")
        source = legacy / "content_panel.npz"
    for stage in SPLITS:
        if corpus == "crema":
            raw, screen = segments.load(study / "bins", stage)
            expected = ref["screen"] if stage == "final" else seal["integrity"][stage]
            if freeze.canonical(screen) != freeze.canonical(expected):
                raise ValueError("media changed")
        else:
            old_stage = "diagnostic" if stage == "final" else stage
            raw = media.load(legacy / "rav", panel.GROUPS[old_stage])
        for seed in SEEDS:
            key = f"supervised-{seed}"
            if corpus == "crema":
                info, model = fit.recover(study, "supervised", seed)
                law = freeze.restore_law(study, key, seal["controller"][key])
            else:
                info = original["fits"][key]
                model = learn.restore(
                    legacy / "content_fits" / (key + ".pt"),
                    "supervised",
                    seed,
                    info["weight"],
                )
                tr, _, _ = read(legacy / "shared_bank", "train", key, original)
                law = backward.learn(tr)
            if info["panel"] != learn.sha(source):
                raise ValueError("wrong normalization")
            table, z, grades, first = paired(raw, model, law, source)
            if corpus == "crema" and stage == "final":
                stored = ref["models"]["supervised"]
                actions, first = confirm.choose(law, z, stored["static"])
                if (
                    confirm.digest(actions, first, grades)
                    != stored["seed"][str(seed)]["trace"]
                ):
                    raise ValueError("different execution")
            if corpus == "rav":
                old, _, q0 = read(legacy / "shared_bank", old_stage, key, original)
                np.testing.assert_array_equal(z, old.x)
                np.testing.assert_array_equal(grades, q0)
            target = dest / f"{corpus}-{stage}-{seed}.npz"
            with target.open("xb") as f:
                np.savez(f, **table, weight=info["weight"], law=freeze.model_hash(law))
            print(target.name, np.bincount(first, minlength=3).tolist(), flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    for item in ("study", "legacy", "dest"):
        a.add_argument(item, type=Path)
    a.add_argument("corpus", choices=("crema", "rav"))
    options = a.parse_args()
    os.umask(0o077)
    build(**vars(options))
