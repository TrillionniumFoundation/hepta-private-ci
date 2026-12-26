"""Frozen-packet experiments with paired person-level uncertainty."""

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
import test_corpus as ext
import torch
import training_ieo as tr
from build_inputs import labels
from material_ieo import read
from quantize_ieo import render, target
from train_coverage import PARENT, frozen_context

import packet as p

HERE = Path(__file__).resolve().parent
BASE = {
    "ieo": HERE.parent / "eval_final_v1.json",
    "rav": Path(ext.__file__).with_name("no_refit_v1.json"),
}
ARMS = {
    "AHE": ("original", "fine", "rgb", "y"),
    "AFE": ("y",),
    "BHE": ("double", "short", "rgb", "y"),
}
TESTS = {
    "luma": ("AHE_y", "BHE_double"),
    "rgb": ("AHE_rgb", "BHE_double"),
    "resolution": ("AHE_y", "AHE_rgb"),
    "evolution": ("AHE_y", "AFE_y"),
}


def sources(root, index, rav):
    raw, meta = read(root, index, "final")
    if json.loads(json.dumps(meta)) != json.loads(BASE["ieo"].read_text())["meta"]:
        raise ValueError("changed IEO final")
    yield "ieo", raw, 28
    raw, meta = ext.load(rav)
    if meta != json.loads(BASE["rav"].read_text())["roster"]:
        raise ValueError("changed external corpus")
    yield "rav", raw, 24


def check_parent(root, parent, name):
    model, _ = ieo.checkpoint(root, name)
    rule = parent["rules"][name]
    if (
        tr.stamp(model) != rule["model"]
        or rule["plans"]["flex"]["nodes"] != [[0, False, []]] * 4
    ):
        raise ValueError("changed model or purchasing history")
    return model


@torch.inference_mode()
def forecast(design, raw, const, model, kinds):
    n = len(design)
    result = {mode: np.full((n, 5), np.nan) for mode in kinds}
    stamps = {mode: hashlib.sha256() for mode in kinds}
    errors = {mode: 0.0 for mode in kinds}
    for first in range(0, n, 96):
        pos = np.arange(first, min(first + 96, n))
        idx = pos % (n // 2)
        b = p.start(model, design[pos])
        anchor = raw["frames"][idx, 11]
        outputs = {}
        memo = {}
        for k in kinds:
            wire = p.pack(b, None if k in ("double", "short") else anchor, k)
            stamps[k].update(b"".join(wire))
            restored, frame = p.unpack(wire, k)
            errors[k] = max(errors[k], float(np.max(np.abs(b - restored))))
            key = restored.tobytes()
            if key not in memo:
                memo[key] = p.heads(model, restored)
            outputs[k] = render(memo[key], const.template, frame)
            if first == 0:
                plain = p.emit(model, const.template, wire, k)
                for field in ("script", "audio", "video", "image"):
                    np.testing.assert_array_equal(
                        getattr(plain, field), getattr(outputs[k], field)
                    )
        answer = labels({"wav": raw["wav"][idx], "frames": raw["frames"][idx]})
        goal = target(
            raw, idx, answer[np.arange(len(pos)) + len(pos) * (pos // (n // 2))]
        )
        for k, out in outputs.items():
            result[k][pos] = np.column_stack((media.scores(out, goal), out.script))
    if not all(np.isfinite(v).all() for v in result.values()):
        raise ArithmeticError("incomplete delivery")
    return result, {
        k: {"wire": stamps[k].hexdigest(), "max_error": errors[k]} for k in kinds
    }


def compare(series, n, tests, family):
    if family < len(tests):
        raise ValueError("incomplete adjustment")
    out = ieo.contrasts(series, n, tests)
    for k, (a, b) in tests.items():
        v = np.mean([series[str(s) + a] - series[str(s) + b] for s in tr.SEEDS], axis=0)
        low = float(np.quantile(v[n + 1 :], 0.05 / family))
        out[k].update(adjusted_lower=low, support=low > 0)
    return out


def mean(metrics, arms):
    return {
        k: {
            f: np.mean(
                [metrics[str(seed) + k][f] for seed in tr.SEEDS], axis=0
            ).tolist()
            for f in metrics[str(tr.SEEDS[0]) + k]
        }
        for k in arms
    }


def run(repo, root, rav):
    index, parent, const, *_ = frozen_context(repo, root)
    studies = {}
    for panel, raw, n in sources(root, index, rav):
        design = ext.design(raw, const)
        if len(np.unique(raw["actor"])) != n:
            raise ValueError("actor count")
        check = json.loads(BASE[panel].read_text())
        law = rv.history(raw, parent["cut"])
        draws = ae.draws(n)
        y = labels(raw)
        series, metrics, wire = {}, {}, {}
        for seed in tr.SEEDS:
            for prefix, kinds in ARMS.items():
                name = str(seed) + prefix
                model = check_parent(root, parent, name)
                score, logs = forecast(design, raw, const, model, kinds)
                for k, v in score.items():
                    arm = name + "_" + k
                    series[arm], metrics[arm] = ext.measure(law, y, v, draws)
                    wire[arm] = logs[k]
                    if k in ("original", "double"):
                        ref = (
                            check["observed"][name]["flex"]
                            if panel == "ieo"
                            else check["individual"][name]
                        )
                        if abs(ref["J"] - metrics[arm]["J"]) >= 1e-13:
                            raise ValueError("changed uncompressed utility")
                print(panel, name, flush=True)
        av = mean(metrics, [k + "_" + m for k, row in ARMS.items() for m in row])
        studies[panel] = {
            "individual": metrics,
            "base": tr.digest(BASE[panel]),
            "requests": len(y),
            "actors": n,
            "packets": wire,
            "average": av,
            "comparison": compare(series, n, TESTS, 8),
        }
    return {
        "parent": tr.digest(PARENT),
        "program": {
            f.name: tr.digest(f)
            for f in (
                Path(__file__),
                Path(p.__file__),
                Path(ext.__file__),
                HERE / "PLAN_ZH.md",
            )
        },
        "payload": p.LENGTH,
        "corpora": studies,
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    for name in ("repo", "root", "rav"):
        a.add_argument(name, type=Path)
    args = a.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    result = run(args.repo, args.root, args.rav)
    with (HERE / "memory64_v1.json").open("x") as f:
        print(json.dumps(result, allow_nan=False, sort_keys=True, indent=2), file=f)
