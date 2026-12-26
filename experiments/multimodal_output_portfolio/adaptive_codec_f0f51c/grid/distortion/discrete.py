"""Frozen training cohort only. Separate four changes in measurement from repricing."""

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import catalogue
import certificate
import coupled
import numpy as np
import pooled
import receiver
import roster_grid as rg
import score_rows

HERE = Path(__file__).resolve().parent
GRID = HERE.parent


def shapley(values):
    # The four-bit mask carries text, image, audio and film, in that order.
    x = np.asarray(values)
    if x.shape != (16,):
        raise ValueError("all subsets")
    out = np.zeros(4)
    for i in range(4):
        bit = 1 << i
        for j in range(16):
            if not j & bit:
                out[i] += (x[j | bit] - x[j]) / (4 * math.comb(3, j.bit_count()))
    if abs(out.sum() - x[-1] + x[0]) > 1e-13:
        raise ArithmeticError("additivity")
    return out


def counterfactual(b, z, proxy, actual):
    base = coupled.solve(b, z, coupled.moment(proxy))
    distribution = base.solution.mix()
    fixed = []
    best = []
    plans = []
    gaps = []
    for k in range(16):
        q = np.where((k & np.array([1, 2, 4, 8])) > 0, actual, proxy)
        book = coupled.solve(b, z, coupled.moment(q))
        s = book.solution
        f = pooled.envelope(s.counts, book.group, book.table, distribution)[0]
        _, gap, _ = certificate.bound(
            s.report(), book.group.tolist(), book.table.tolist()
        )
        if gap > 1.0e-9 or f > s.value + s.gap + 1.0e-12:
            raise ArithmeticError("no optimality certificate")
        gaps.append(float(gap))
        fixed.append(float(f))
        best.append(s.value)
        plans.append(s.mix().sum(0).tolist())
    return {
        "fixed": fixed,
        "best": best,
        "trees": plans,
        "gap": max(gaps),
        "fixed_effects": shapley(fixed).tolist(),
        "selected_effects": shapley(best).tolist(),
        "reprice": (np.asarray(best) - fixed).tolist(),
    }


def source():
    paths = [
        Path(__file__),
        HERE / "replay.py",
        GRID / "training" / "gauge_v1.json",
        GRID / "peer" / "test_sources.json",
        *(
            Path(t.__file__)
            for t in (
                coupled,
                certificate,
                pooled,
                coupled.contracts,
                certificate.budget,
                receiver,
                receiver.motion,
                score_rows,
                score_rows.packet,
                score_rows.grading,
            )
        ),
    ]
    return {t.name: rg.sha(t) for t in paths}


def run(home, work, cache):
    t0 = time.process_time()
    start = source()
    location = cache / "replay17"
    original = json.loads((location / "replay.json").read_text())
    if original["source"] != start["replay.py"]:
        raise ValueError("replay")
    gauge = json.loads((GRID / "training" / "gauge_v1.json").read_text())
    with np.load(cache / "bank.npz", allow_pickle=False) as training:
        b, z = training["b"], training["z"]
    for key, t in (("b", b), ("z", z)):
        if hashlib.sha256(t.tobytes()).hexdigest() != gauge["bank"][key]:
            raise ValueError("groups")
    norm = receiver.load(
        cache.parent / "norm.npz",
        json.loads((GRID / "peer" / "test_sources.json").read_text())["normalizer"],
    )
    out = []
    choices = []
    for row in original["states"]:
        step = row["step"]
        model = receiver.load(location / f"state{step}.npz", row["file"])
        filename = location / f"discrete{step}.npz"
        stamp = hashlib.sha256(
            json.dumps([start, row], sort_keys=True).encode()
        ).hexdigest()
        if not filename.exists():
            p = []
            for n in catalogue.GROUPS["train"]:
                data, info, _ = rg.roster(home, work, [n])
                if info["usable"] != 128:
                    raise ValueError("missing rows")
                p.append(score_rows.grade(data, model, "H", norm, files=False))
                print(step, n, round(time.process_time() - t0, 1), flush=True)
            values = {
                key: np.concatenate([getattr(x, key) for x in p])
                for key in ("quality", "continuous", "words")
            }
            with filename.open("xb") as f:
                np.savez(f, stamp=stamp, **values)
        with np.load(filename, allow_pickle=False) as f:
            if f["stamp"].item() != stamp:
                raise ValueError("stale")
            q = f["quality"][:, :, :4]
            y = f["continuous"]
            choices.append(f["words"])
        score = counterfactual(b, z, y, q)
        if (
            abs(score["best"][0] - row["J"]) > 1.0e-11
            or abs(score["best"][1] - row["argmax_J"]) > 1.0e-11
        ):
            raise ArithmeticError("different target")
        score.update(summary=q.reshape(-1, 2, 4, 4).mean(0).tolist(), state=step)
        print(step, [score["best"][k] for k in (0, 1, 15)], flush=True)
        out.append(score)
    if source() != start:
        raise ValueError("code")
    delta = {
        k: (np.array(out[1][k]) - out[0][k]).tolist()
        for k in (
            "fixed",
            "best",
            "fixed_effects",
            "selected_effects",
            "reprice",
            "summary",
        )
    }
    changes = (choices[0] != choices[1]).reshape(-1, 2, 4).sum(0).tolist()
    print("effect", delta["selected_effects"], "changes", changes, flush=True)
    with (HERE / "discrete_v1.json").open("x") as f:
        print(
            json.dumps(
                {
                    "source": start,
                    "trial": original,
                    "states": out,
                    "delta": delta,
                    "changed_words": changes,
                    "cpu": time.process_time() - t0,
                },
                sort_keys=True,
                allow_nan=False,
            ),
            file=f,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("home", "work", "cache"):
        p.add_argument(k, type=Path)
    run(**vars(p.parse_args()))
