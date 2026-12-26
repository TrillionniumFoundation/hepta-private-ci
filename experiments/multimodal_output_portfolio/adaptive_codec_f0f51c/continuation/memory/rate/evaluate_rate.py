"""Compare 64-byte states with a charged adaptive transform selector."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import assessment as ae
import compare_memory as base
import media
import numpy as np
import packet
import recursive_value as rv
import test_corpus as ext
import torch
import training_ieo as tr
from blend_rule import sample_weights
from build_inputs import labels
from quantize_ieo import render, target
from train_coverage import PARENT, frozen_context

import wire_rate as w
from allocate import CODES
from train_rate import LOCK, open_tables

HERE = Path(__file__).resolve().parent
PREV = HERE.parent / "memory64_v1.json"
MODES = (*CODES, "route")
CROSSED = ("AHE_y", "AHE_rgb", "BHE_double")
NAMES = ("AHE", "AFE", "BHE")


def pictures(plans, raw):
    x = raw["frames"][:, 11]
    prob = sample_weights(raw["actor"])
    payload = {}
    meta = {}
    for k in MODES:
        data = w.visual(plans, x, k)
        image, which = w.restore(plans, data, k)
        again = np.vstack([w.visual(plans, z, k) for z in np.array_split(x, 5)])
        np.testing.assert_array_equal(again, data)
        mse = np.square(image.astype(float) - x).mean((1, 2, 3))
        meta[k] = {
            "mse": float(prob @ mse),
            "counts": np.bincount(which, minlength=4).tolist(),
            "weights": np.bincount(which, weights=prob, minlength=4).tolist(),
            "wire": hashlib.sha256(data.tobytes()).hexdigest(),
        }
        payload[k] = data
    return payload, meta


@torch.inference_mode()
def forecasts(plans, design, raw, const, model, key, visual):
    n = len(design)
    keep = MODES if key == "AHE" else ("route",) if key == "AFE" else ()
    old = tuple(s.split("_")[1] for s in CROSSED if s.startswith(key))
    modes = keep + old
    result = {k: np.full((n, 5), np.nan) for k in modes}
    hashes = {k: hashlib.sha256() for k in modes}
    for first in range(0, n, 96):
        pos = np.arange(first, min(n, first + 96))
        rows = pos % (n // 2)
        b = packet.start(model, design[pos])
        outputs = {}
        body = None
        for k in modes:
            if k in old:
                wire = packet.pack(
                    b, None if k == "double" else raw["frames"][rows, 11], k
                )
                restored, image = packet.unpack(wire, k)
            else:
                wire = w.join(b, visual[k][rows])
                restored, image, _ = w.open_packet(plans, wire, k)
            if body is None:
                body = restored
                logits = packet.heads(model, body)
            else:
                np.testing.assert_array_equal(restored, body)
            hashes[k].update(b"".join(wire))
            outputs[k] = render(logits, const.template, image)
        y = labels({"wav": raw["wav"][rows], "frames": raw["frames"][rows]})
        truth = target(raw, rows, y[np.arange(len(pos)) + len(pos) * (pos // (n // 2))])
        for k, v in outputs.items():
            result[k][pos] = np.column_stack((media.scores(v, truth), v.script))
    if not all(np.all(np.isfinite(r)) for r in result.values()):
        raise ArithmeticError("incomplete outcomes")
    return result, {k: v.hexdigest() for k, v in hashes.items()}


def run(repo, root, rav, books):
    lock, plans = open_tables(books)
    old = json.loads(PREV.read_text())
    if old["parent"] != tr.digest(PARENT):
        raise ValueError("changed frozen training")
    index, parent, const, _, meta, _ = frozen_context(repo, root)
    if json.loads(json.dumps(meta)) != lock["train"]:
        raise ValueError("changed train roster")
    fixed = "AHE_" + lock["fixed"]
    route = "AHE_route"
    tests = {
        "fixed": (fixed, "BHE_double"),
        "routing": (route, "BHE_double"),
        "switch": (route, fixed),
        "luma": (route, "AHE_y"),
        "rgb": (route, "AHE_rgb"),
        "evolution": (route, "AFE_route"),
    }
    panels = {}
    for stage, raw, n in base.sources(root, index, rav):
        design = ext.design(raw, const)
        visual, info = pictures(plans, raw)
        print(stage, info["route"], flush=True)
        law = rv.history(raw, parent["cut"])
        y = labels(raw)
        draws = ae.draws(n)
        streams, metrics, digests = {}, {}, {}
        for seed in tr.SEEDS:
            for k in NAMES:
                name = str(seed) + k
                model = base.check_parent(root, parent, name)
                terms, wires = forecasts(plans, design, raw, const, model, k, visual)
                for mode, v in terms.items():
                    tag = name + "_" + mode
                    streams[tag], metrics[tag] = ext.measure(law, y, v, draws)
                    digests[tag] = wires[mode]
                    if k + "_" + mode in CROSSED:
                        prev = old["corpora"][stage]
                        if (
                            digests[tag] != prev["packets"][tag]["wire"]
                            or abs(metrics[tag]["J"] - prev["individual"][tag]["J"])
                            >= 1e-13
                        ):
                            raise ArithmeticError("changed earlier control")
                print(stage, name, flush=True)
        avg = base.mean(metrics, ["AHE_" + s for s in MODES] + ["AFE_route", *CROSSED])
        panels[stage] = {
            "actors": n,
            "requests": len(y),
            "visual": info,
            "average": avg,
            "individual": metrics,
            "wire": digests,
            "comparisons": base.compare(streams, n, tests, 12),
        }
    return {
        "lock": tr.digest(LOCK),
        "previous": tr.digest(PREV),
        "versions": {
            p.name: tr.digest(p)
            for p in (
                Path(__file__),
                Path(base.__file__),
                Path(ext.__file__),
                Path(packet.__file__),
            )
        },
        "panels": panels,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in ("repo", "root", "rav", "books"):
        parser.add_argument(label, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    result = run(args.repo, args.root, args.rav, args.books)
    with (HERE / "comparison_v1.json").open("x") as f:
        print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True), file=f)
