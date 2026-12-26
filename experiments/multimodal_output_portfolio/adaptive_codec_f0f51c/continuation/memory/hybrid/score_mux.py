"""Paid selector, exact controls, four-channel regret bounds and frozen-actor tests."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import assessment as ae
import compare_memory as base
import evaluate_rate as prior
import media
import numpy as np
import packet as p
import recursive_value as rv
import test_corpus as ext
import torch
import training_ieo as tr
import wire_rate as w
from blend_rule import sample_weights
from build_inputs import labels
from quantize_ieo import render, target
from train_coverage import frozen_context
from train_rate import LOCK, open_tables

import state_mux as mux

HERE = Path(__file__).resolve().parent
SCORES = Path(prior.__file__).with_name("comparison_v1.json")
TESTS = {
    k: ("mux", v)
    for k, v in (
        ("body", "BHE_double"),
        ("pca", "AHE_P"),
        ("luma", "AHE_y"),
        ("previous", "AHE_route"),
        ("evolution", "AFE"),
        ("training", "AHS"),
        ("copy", "copy"),
    )
}
ROLES = {
    "AHE": ("mux", "wide", "copy", "oracle", "AHE_y", "AHE_P", "AHE_route"),
    "AFE": ("AFE",),
    "AHS": ("AHS",),
    "BHE": ("BHE_double",),
}


def panel_images(plans, raw):
    x = raw["frames"][:, 11]
    codes, costs, which = mux.encode_images(plans, x)
    idx = np.arange(len(x))
    y = mux.images(plans, which, codes[idx, which])
    loss = np.square(y.astype(np.int64) - x).sum((1, 2, 3))
    np.testing.assert_array_equal(loss, costs.min(1))
    prob = sample_weights(raw["actor"])
    info = {
        "counts": np.bincount(which, minlength=4).tolist(),
        "weights": np.bincount(which, weights=prob, minlength=4).tolist(),
        "mse": float(prob @ loss / 3072),
        "fixed_mse": (prob @ costs / 3072).tolist(),
        "cost_sha": hashlib.sha256(costs.astype("<u4").tobytes()).hexdigest(),
    }
    return (codes, which, w.visual(plans, x, "route")), info


@torch.inference_mode()
def forecast(model, key, design, const, plans, views, raw):
    n = len(design)
    result = {k: np.full((n, 5), np.nan) for k in ROLES[key]}
    traces = {
        k: hashlib.sha256() for k in ROLES[key] if k not in ("wide", "copy", "oracle")
    }
    cert = np.zeros(n)
    worst = np.zeros(8)
    for start in range(0, n, 96):
        pos = np.arange(start, min(n, start + 96))
        i = pos % (n // 2)
        b = p.start(model, design[pos])
        out = {}
        if key == "BHE":
            wire = p.pack(b, None, "double")
            out["BHE_double"] = p.emit(model, const.template, wire, "double")
            traces["BHE_double"].update(b"".join(wire))
        else:
            sel = views[1][i]
            payload = views[0][i, sel]
            wire = mux.write(b, sel, payload)
            tag = "mux" if key == "AHE" else key
            traces[tag].update(b"".join(wire))
            restored, image, which = mux.read(plans, wire)
            np.testing.assert_array_equal(which, sel)
            worst = np.maximum(worst, np.abs(b - restored).max(0))
            logits = p.heads(model, restored)
            out[tag] = render(logits, const.template, image)
            if key == "AHE":
                out["copy"] = render(
                    (*logits[:2], torch.zeros_like(logits[2])), const.template, image
                )
                full = p.unpack(p.pack(b, None, "short"), "short")[0]
                control = p.heads(model, full)
                out["wide"] = render(
                    control, const.template, mux.images(plans, sel, payload)
                )
                for name, mode, data in (
                    ("AHE_y", "y", views[0][i, 2]),
                    ("AHE_P", "P", views[0][i, 0]),
                    ("AHE_route", "route", views[2][i]),
                ):
                    old = w.join(b, data)
                    traces[name].update(b"".join(old))
                    ref = (
                        p.unpack(old, mode)
                        if mode == "y"
                        else w.open_packet(plans, old, mode)
                    )
                    np.testing.assert_array_equal(ref[0], full)
                    out[name] = render(control, const.template, ref[1])
                hypothetical = []
                for k in range(4):
                    other = mux.write(b, np.full(len(i), k, dtype="u1"), views[0][i, k])
                    original, im, _ = mux.read(plans, other)
                    np.testing.assert_array_equal(original, restored)
                    hypothetical.append(render(logits, const.template, im))
        ans = labels({"wav": raw["wav"][i], "frames": raw["frames"][i]})
        truth = target(raw, i, ans[np.arange(len(i)) + len(i) * (pos // (n // 2))])
        for k, v in out.items():
            result[k][pos] = np.column_stack((media.scores(v, truth), v.script))
        if key == "AHE":
            allq = np.stack([media.scores(v, truth) for v in hypothetical], axis=1)
            np.testing.assert_array_equal(
                allq[np.arange(len(i)), sel], result["mux"][pos, :4]
            )
            ex_post = mux.gross(allq).argmax(1)
            top = allq[np.arange(len(i)), ex_post]
            result["oracle"][pos] = np.column_stack((top, out["mux"].script))
            cert[pos] = mux.regret(
                raw["frames"][i, 11],
                out["mux"],
                hypothetical,
                raw["frames"][i, 16:21],
                allq,
                result["mux"][pos, :4],
            )
    if (
        not all(np.all(np.isfinite(v)) for v in result.values())
        or (worst > 0.5 * p.SPAN / mux.TOP + 1e-15).any()
    ):
        raise ArithmeticError("state or panel")
    return result, {k: h.hexdigest() for k, h in traces.items()}, cert, worst


def run(repo, root, rav, books):
    index, parent, const, *_ = frozen_context(repo, root)
    _, plans = open_tables(books)
    previous = json.loads(SCORES.read_text())
    if previous["lock"] != tr.digest(LOCK):
        raise ValueError("changed visual plans")
    studies = {}
    for stage, raw, n in base.sources(root, index, rav):
        old = previous["panels"][stage]
        design = ext.design(raw, const)
        views, info = panel_images(plans, raw)
        print(stage, info["counts"], info["mse"], flush=True)
        law = rv.history(raw, parent["cut"])
        y = labels(raw)
        prob = sample_weights(law.actor)
        draws = ae.draws(n)
        series, metrics, digests, checks = {}, {}, {}, {}
        for seed in tr.SEEDS:
            for key in ROLES:
                prefix = str(seed)
                model = base.check_parent(root, parent, prefix + key)
                score, wires, bound, worst = forecast(
                    model, key, design, const, plans, views, raw
                )
                for k, v in score.items():
                    tag = prefix + k
                    series[tag], metrics[tag] = ext.measure(law, y, v, draws)
                    if k in wires:
                        digests[tag] = wires[k]
                    if tag in old["wire"] and (
                        wires[k] != old["wire"][tag]
                        or abs(metrics[tag]["J"] - old["individual"][tag]["J"]) >= 1e-13
                    ):
                        raise ArithmeticError("changed control")
                if key == "AHE":
                    gap = metrics[prefix + "oracle"]["J"] - metrics[prefix + "mux"]["J"]
                    if not -1e-14 <= gap <= prob @ bound + 1e-14:
                        raise ArithmeticError("aggregate envelope")
                    checks[prefix] = {
                        "gap": gap,
                        "certificate": float(prob @ bound),
                        "max_error": worst.tolist(),
                        "answers_changed": int(
                            (score["wide"][:, 4] != score["mux"][:, 4]).sum()
                        ),
                        "wider_minus_paid": metrics[prefix + "wide"]["J"]
                        - metrics[prefix + "mux"]["J"],
                    }
                print(stage, prefix + key, flush=True)
        studies[stage] = {
            "info": info,
            "wire": digests,
            "diagnostic": checks,
            "average": base.mean(metrics, [k for v in ROLES.values() for k in v]),
            "metrics": metrics,
            "comparisons": base.compare(series, n, TESTS, 14),
            "actors": n,
            "requests": len(y),
        }
    sources = (
        Path(__file__),
        HERE / "PLAN_ZH.md",
        Path(mux.__file__),
        Path(prior.__file__),
        Path(p.__file__),
        Path(base.__file__),
    )
    return {
        "previous": tr.digest(SCORES),
        "sources": {f.name: tr.digest(f) for f in sources},
        "panels": studies,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repo", "root", "rav", "books"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    report = run(args.repo, args.root, args.rav, args.books)
    with (HERE / "mux_v1.json").open("x") as f:
        print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False), file=f)
