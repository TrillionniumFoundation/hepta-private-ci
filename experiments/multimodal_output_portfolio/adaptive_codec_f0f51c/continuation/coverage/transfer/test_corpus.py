"""No-refit external scoring of the energy and motion prompts on RAVDESS."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import assess_ieo as ieo
import assessment as ae
import media
import numpy as np
import recursive_value as rv
import torch
import training_ieo as tr
from blend_rule import sample_weights
from build_inputs import labels, prefix
from nine_data import T
from quantize_ieo import render, target
from score_support import LOCK, opened
from train_coverage import PARENT, frozen_context, read_model

HERE = Path(__file__).resolve().parent
TESTS = {
    "support": ("AHC", "AHE"),
    "against_S": ("AHC", "AHS"),
    "anchor": ("AHE", "BHE"),
    "evolution": ("AHE", "AFE"),
}
ITEMS = tuple(sorted({k for pair in TESTS.values() for k in pair}))


def load(path):
    actors = range(1, 25)
    check = media.roster(path, actors)
    if check != {"entries": 1440, "unique": 1439, "within_speaker_repeats": 1}:
        raise ValueError("source count")
    raw = media.load(path, actors)
    digest = hashlib.sha256()
    for key in ("sha", "frames", "wav", "times", "actor"):
        digest.update(raw[key].tobytes())
    return {k: raw[k] for k in ("frames", "wav", "actor")}, {
        **check,
        "actors": 24,
        "sha256": digest.hexdigest(),
    }


def design(raw, const):
    obs = prefix(raw["wav"][:, :12], raw["frames"][:, :12])
    return np.vstack([const.transform(0, obs, np.full(len(obs), j)) for j in range(2)])


def reference(train):
    prob = sample_weights(train["actor"])
    levels = media.bands(train["wav"][:, 16:20])[1]
    spectrum = (prob[:, None, None] * levels).sum(0)
    y = labels(train)
    fixed = np.asarray(
        [np.bincount(ys, weights=prob, minlength=4).argmax() for ys in np.split(y, 2)]
    )
    return fixed, spectrum


def loaded(root, parent, support):
    for seed in tr.SEEDS:
        for key in ITEMS:
            name = str(seed) + key
            if key == "AHC":
                tag = str(seed) + "C"
                item = support["models"][tag]
                model = read_model(root, tag, item)
                state = item["state"]
            else:
                item = parent["rules"][name]
                model, _ = ieo.checkpoint(root, name)
                state = item["model"]
            if (
                tr.stamp(model) != state
                or item["plans"]["flex"]["nodes"] != [[0, False, []]] * 4
            ):
                raise ValueError("model or tree changed")
            yield name, key, seed, model
        yield str(seed) + "BASE", "BASE", seed, None


@torch.inference_mode()
def predict(design, raw, const, model, key, fixed):
    n = len(design)
    keep = (
        ("A", "B", "copy")
        if key == "AHE"
        else ("A", "B")
        if key == "BHE"
        else (key[0] if key != "BASE" else "copy",)
    )
    result = {mode: np.full((n, 5), np.nan) for mode in keep}
    for start in range(0, n, 96):
        pos = np.arange(start, min(start + 96, n))
        rows = pos % (n // 2)
        anchor = raw["frames"][rows, 11]
        if model is None:
            words, spectrum = fixed
            logit = torch.tensor(np.eye(4)[words[pos // (n // 2)]], dtype=T)
            sound = torch.tensor(np.tile(spectrum, (len(pos), 1, 1)), dtype=T)
            pixels = torch.zeros((len(pos), 5, 8, 8), dtype=T)
        else:
            _, (logit, sound, pixels) = model.step(
                torch.tensor(design[pos], dtype=T),
                torch.zeros(len(pos), dtype=torch.long),
            )
        rendered = {}
        for mode in keep:
            delta = pixels if mode != "copy" else torch.zeros_like(pixels)
            rendered[mode] = render(
                (logit, sound, delta), const.template, None if mode == "B" else anchor
            )
        # Open the reference target only after the predicted content has been materialized.
        truth = target(
            raw,
            rows,
            labels({"wav": raw["wav"][rows], "frames": raw["frames"][rows]})[
                np.arange(len(rows)) + len(rows) * (pos // (n // 2))
            ],
        )
        for mode, out in rendered.items():
            q = media.scores(out, truth)
            result[mode][pos] = np.column_stack((q, out.script))
    if not all(np.isfinite(v).all() for v in result.values()):
        raise ArithmeticError("incomplete root delivery")
    return result


def measure(law, y, scores, draw):
    q = scores[:, :4]
    p = sample_weights(law.actor)
    r = q.sum(1) / 8 + q.min(1) / 2
    u = -np.expm1(-4 * r) / 4
    a, b, count = np.unique(law.actor, return_inverse=True, return_counts=True)
    cells = b * 16 + 4 * law.b + law.z
    parts = tuple(
        np.bincount(cells, weights=v / count[b], minlength=len(a) * 16).reshape(
            len(a), 16
        )
        for v in (np.ones(len(b)), u, np.zeros(len(b)))
    )
    x = np.concatenate([ae.nonlinear(parts, w) for w in np.array_split(draw, 8)])
    # No unpurchased actions are simulated. Independently sum the observed cells.
    tab = np.bincount(4 * law.b + law.z, weights=p, minlength=16).reshape(4, 4)
    sums = np.bincount(4 * law.b + law.z, weights=p * u, minlength=16).reshape(4, 4)
    mean = np.divide(sums, tab, out=np.zeros_like(sums), where=tab > 0)
    mass = tab.sum(1)
    inner = (tab * rv.transform(mean, 1.0)).sum(1)
    result = mass @ rv.transform(
        np.divide(inner, mass, out=np.zeros_like(inner), where=mass > 0), 1.0
    )
    if abs(result - x[0]) > 1e-13:
        raise ArithmeticError("grouped estimator")
    e = scores[:, 4].astype(int) ^ y
    if not np.array_equal(q[:, 0], e == 0):
        raise ArithmeticError("wrong prompt")
    return x, {
        "J": float(x[0]),
        "quality": (p @ q).tolist(),
        "weakest": float(p @ q.min(1)),
        "attributes": [float(p @ ((e & flag) == 0)) for flag in (2, 1)],
        "by_prompt": [float(2 * p[v] @ q[v, 0]) for v in (law.b < 2, law.b >= 2)],
    }


def run(repo, root, rav):
    _, parent, const, train, _, _ = frozen_context(repo, root)
    support = opened()
    baseline = reference(train)
    raw, meta = load(rav)
    visible = design(raw, const)
    predictions = {}
    roles = {}
    for name, key, seed, model in loaded(root, parent, support):
        v = predict(visible, raw, const, model, key, baseline)
        if key == "BASE":
            roles[name] = "fixed"
            predictions[name] = v["copy"]
        else:
            roles[name] = tr.stamp(model)
            predictions[name] = v[key[0]]
        if key == "AHE":
            predictions[str(seed) + "AB"] = v["B"]
            predictions[str(seed) + "COPY"] = v["copy"]
        if key == "BHE":
            predictions[str(seed) + "BA"] = v["A"]
        print(name, flush=True)
    y = labels(raw)
    law = rv.history(raw, parent["cut"])
    draw = ae.draws(meta["actors"])
    boot = {}
    metrics = {}
    for name, value in predictions.items():
        boot[name], metrics[name] = measure(law, y, value, draw)
    comparisons = ieo.contrasts(boot, meta["actors"], TESTS)
    series = {}
    means = {}
    for stem in (*ITEMS, "AB", "BA", "COPY", "BASE"):
        series[stem] = np.mean([boot[str(seed) + stem] for seed in tr.SEEDS], axis=0)
        means[stem] = {
            k: np.mean([metrics[str(seed) + stem][k] for seed in tr.SEEDS], 0).tolist()
            for k in metrics["17" + stem]
        }
    aa, ab, ba, bb = (series[x] for x in ("AHE", "AB", "BA", "BHE"))
    origin = 0.5 * ((aa - ab) + (ba - bb))
    adaptation = 0.5 * ((aa - ba) + (ab - bb))
    np.testing.assert_allclose(origin + adaptation, aa - bb, atol=1e-14, rtol=0)
    terms = {
        "reference": origin,
        "learning": adaptation,
        "residual": aa - series["COPY"],
        "whole": aa - series["BASE"],
    }
    diagnosis = {
        k: {
            "value": float(v[0]),
            "interval": np.quantile(v[25:], [0.025, 0.975]).tolist(),
        }
        for k, v in terms.items()
    }
    return {
        "roster": meta,
        "requests": len(y),
        "parent": tr.digest(PARENT),
        "coverage": tr.digest(LOCK),
        "plan": tr.digest(HERE / "PLAN_ZH.md"),
        "implementation": tr.digest(Path(__file__)),
        "prompt_guess": baseline[0].tolist(),
        "label_mass": np.bincount(
            y, weights=sample_weights(law.actor), minlength=4
        ).tolist(),
        "roles": roles,
        "individual": metrics,
        "average": means,
        "comparison": comparisons,
        "diagnostic": diagnosis,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("repo", "root", "rav"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    report = run(a.repo, a.root, a.rav)
    with (HERE / "no_refit_v1.json").open("x") as f:
        print(json.dumps(report, sort_keys=True, allow_nan=False, indent=2), file=f)
