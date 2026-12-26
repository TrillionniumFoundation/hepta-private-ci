"""Make a complete train-side lock before opening either of the other two panels."""

import argparse
import hashlib
import json
import os
from pathlib import Path

import assessment as ae
import numpy as np
import recursive_value as rv
import torch
from blend_rule import sample_weights
from policy_tree import FROM

import training_ieo as tr
from build_inputs import fit, labels
from material_ieo import catalog, read
from quantize_ieo import evaluate, signature

HERE = Path(__file__).resolve().parent
TESTS = {
    "training": ("AHE", "AHS"),
    "evolution": ("AHE", "ARE"),
    "strict": ("BHE", "BFE"),
    "reference": ("AHE", "BHE"),
}


def versions():
    return {
        "train": tr.lock(),
        **signature(),
        "evaluation": tr.digest(Path(__file__)),
        "statistics": tr.digest(Path(ae.__file__)),
    }


def basepath(root):
    return root / ("fit-" + tr.identifier())


def grid():
    for seed in tr.SEEDS:
        for state in tr.STATES:
            for kind in tr.KINDS:
                for arm in tr.ARMS:
                    yield f"{seed}{state}{kind}{arm}"


def checkpoint(root, name):
    folder = basepath(root) / name[:-1]
    spec = json.loads((folder / "record.json").read_text())
    if f"{spec['seed']}{spec['representation']}{spec['kind']}" != name[:-1]:
        raise ValueError("wrong parent")
    return tr.load(folder, spec, name[-1]), spec


def record(root, name, train, meta, const, law, cut):
    model, spec = checkpoint(root, name)
    if spec["train"] != json.loads(tr.dumps(meta)) or spec["thresholds"] != cut:
        raise ValueError("roster or data changed")
    arm = spec[name[-1]]
    hist = arm["history"]
    if (
        len(hist) != tr.MORE + 1
        or [r["index"] for r in hist] != list(range(tr.MORE + 1))
        or spec["parent"]["steps"] != tr.WARM
    ):
        raise ValueError("wrong update count")
    q, pred = evaluate(train, model, const, name[-3])
    plans = ae.fit(law, q)
    return {
        "model": arm["state"],
        "parent": spec["parent"]["state"],
        "batches": spec["draws"],
        "file": arm["file"],
        "parameters": spec["parameters"],
        "pair_seconds": spec["seconds"],
        "soft": [hist[0]["objective"], hist[-1]["objective"]],
        "supervised": [hist[0]["supervised"], hist[-1]["supervised"]],
        "active": np.sum([r["states_by_path"] for r in hist[:-1]], 0).tolist(),
        "replay": max(r["replay_deviation"] for r in hist[:-1]),
        "grades": hashlib.sha256(q.tobytes() + pred.tobytes()).hexdigest(),
        "plans": plans,
    }


def make_lock(root, bank):
    raw, meta = read(root, bank, "train")
    cut = rv.thresholds(raw)
    law = rv.history(raw, cut)
    const = fit(raw)
    entries = {}
    for name in grid():
        entries[name] = record(root, name, raw, meta, const, law, cut)
        print(name, entries[name]["plans"]["flex"]["J"], flush=True)
    for seed in tr.SEEDS:
        if (
            len({v["batches"] for k, v in entries.items() if k.startswith(str(seed))})
            != 1
        ):
            raise ArithmeticError("unpaired draws")
    for n in entries:
        if entries[n]["parent"] != entries[n[:-1] + "S"]["parent"]:
            raise ArithmeticError("unpaired weights")
    if len(entries) != 36 or len({v["model"] for v in entries.values()}) != 36:
        raise ArithmeticError("endpoints")
    return {
        "version": versions(),
        "train": meta,
        "cut": cut,
        "rules": entries,
        "torch": str(torch.__version__),
        "numpy": np.__version__,
        "steps": (tr.WARM + 2 * tr.MORE) * len(entries) // 2,
    }


def verified(root, bank, lockfile):
    lock = json.loads(lockfile.read_text())
    if (
        lock["version"] != versions()
        or set(lock["rules"]) != set(grid())
        or lock["torch"] != str(torch.__version__)
        or lock["numpy"] != np.__version__
    ):
        raise ValueError("different lock or version")
    train, meta = read(root, bank, "train")
    if (
        lock["train"] != json.loads(tr.dumps(meta))
        or rv.thresholds(train) != lock["cut"]
    ):
        raise ValueError("changed training inputs")
    for k, v in lock["rules"].items():
        model, spec = checkpoint(root, k)
        if (
            tr.stamp(model) != v["model"]
            or v["file"] != spec[k[-1]]["file"]
            or spec["parent"]["state"] != v["parent"]
        ):
            raise ValueError("changed weights")
    return lock, fit(train)


def bits(law, q, pred, y, plans):
    result = ae.split_summary(law, q, plans)
    for mode in ae.MODES:
        plan = ae.plan_for(plans, mode)
        action, _ = rv.routing(plan)
        j = action[law.b, law.z]
        sent = pred[np.arange(len(j)), FROM[j, 0]]
        good = sent ^ y
        if not np.array_equal(good == 0, q[np.arange(len(j)), FROM[j, 0], 0]):
            raise ArithmeticError("sentence")
        for name, rows in (
            ("all", np.ones(len(j), dtype=bool)),
            ("early", law.b < 2),
            ("recent", law.b >= 2),
        ):
            if mode != "flex" and name != "all":
                continue
            dest = result[mode]
            if name != "all":
                dest[name] = dest.pop("hidden" if name == "early" else "disclosed")
                dest = dest[name]
            w = sample_weights(law.actor[rows])
            dest["attributes"] = [float(w @ ((good[rows] & k) == 0)) for k in (2, 1)]
            if abs(dest["quality"][0] - w @ (good[rows] == 0)) > 1e-13:
                raise ArithmeticError("incorrect word quality")
    return result


def contrasts(series, n, tests=TESTS):
    result = {}
    for tag, (lhs, rhs) in tests.items():
        paired = np.stack(
            [series[str(s) + lhs] - series[str(s) + rhs] for s in tr.SEEDS]
        )
        delta = paired.mean(0)
        sample = delta[1 + n :]
        if len(sample) != ae.DRAWS:
            raise ValueError("incomplete resampling")
        lo = float(np.quantile(sample, 0.05 / len(tests)))
        result[tag] = {
            "difference": [lhs, rhs],
            "gain": float(delta[0]),
            "seeds": paired[:, 0].tolist(),
            "interval": np.quantile(sample, [0.025, 0.975]).tolist(),
            "adjusted_lower": lo,
            "support": lo > 0,
            "positive": int((sample > 0).sum()),
            "leave_one": [float(delta[1 : 1 + n].min()), float(delta[1 : 1 + n].max())],
        }
    return result


def summarize(observed):
    result = {}

    def mean(items):
        return {
            k: np.mean([a[k] for a in items], 0).tolist()
            for k in items[0]
            if k not in ("early", "recent")
        }

    for stem in sorted({name[-3:] for name in observed}):
        modes = {}
        for mode in ae.MODES:
            block = [observed[str(s) + stem][mode] for s in tr.SEEDS]
            modes[mode] = mean(block)
            if mode == "flex":
                for q in ("early", "recent"):
                    modes[mode][q] = mean([a[q] for a in block])
        result[stem] = modes
    return result


def assess(root, bank, lockfile, stage):
    lock, const = verified(root, bank, lockfile)
    raw, meta = read(root, bank, stage)
    law = rv.history(raw, lock["cut"])
    y = labels(raw)
    series = {}
    observed = {}
    n = len(np.unique(law.actor))
    draw = ae.draws(n) if stage == "final" else None
    cached = basepath(root) / ("panel-" + stage)
    cached.mkdir(exist_ok=True)
    for name in grid():
        model, _ = checkpoint(root, name)
        spec = lock["rules"][name]
        plans = spec["plans"]
        q, pred = evaluate(raw, model, const, name[-3])
        if stage == "train" and (
            hashlib.sha256(q.tobytes() + pred.tobytes()).hexdigest() != spec["grades"]
            or plans != ae.fit(law, q)
        ):
            raise ValueError("training replay")
        observed[name] = bits(law, q, pred, y, plans)
        if draw is not None and any(name[-3:] in pair for pair in TESTS.values()):
            parts = ae.by_actor(law, q, ae.plan_for(plans, "flex"))
            v = np.concatenate(
                [ae.nonlinear(parts, w) for w in np.array_split(draw, 8)]
            )
            if abs(v[0] - observed[name]["flex"]["J"]) > 1e-14:
                raise ArithmeticError("bootstrap and evaluation disagree")
            series[name] = v
        np.savez(cached / (name + ".npz"), grades=q, sentences=pred)
        print(stage, name, flush=True)
    return {
        "stage": stage,
        "meta": meta,
        "lock": tr.digest(lockfile),
        "bootstrap": None
        if draw is None
        else {"seed": ae.DRAW_SEED, "n": ae.DRAWS, "actors": n},
        "comparison": None if draw is None else contrasts(series, n),
        "observed": observed,
        "average": summarize(observed),
        "label_distribution": np.bincount(
            y, weights=sample_weights(law.actor), minlength=4
        ).tolist(),
    }


def run():
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=("lock", "train", "validation", "final"))
    for k in ("repo", "root", "lockfile"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    os.umask(0o077)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    bank = catalog(a.repo)
    if a.stage == "lock":
        data = make_lock(a.root, bank)
        path = a.lockfile
    else:
        data = assess(a.root, bank, a.lockfile, a.stage)
        path = a.lockfile.with_name("eval_" + a.stage + "_v1.json")
    text = tr.dumps(data)
    with path.open("x") as fp:
        fp.write(text)
    print(path, tr.digest(path), flush=True)


if __name__ == "__main__":
    run()
