"""Fit shared linear factors, then audit both linear and firing classifiers."""

from pathlib import Path
from hashlib import sha256
import torch
from torch.nn import functional as F
import sys
from time_rank import Task, exercise
from shd_reversible import inputs, WIDTH
from target_repair import front
from contact_speech import net, excess, smooth
from cold_contact import onset
from stochastic_clock import WARM
from direct_pairs import readout
from vocab_model import digest, timer
from soft_record import encode, decode
from relation_results import read, check
from av_group import save

ENC = ["unit", "speed", "lowpass", "warm", "sigmoid"]


def summary(score, y, who):
    pred = score.argmax(1)
    hits = pred == y
    return dict(
        all=int(hits.sum()),
        held=[int(hits[who == i].sum()) for i in (4, 5)],
        pred=encode(pred.numpy().astype("u1")),
    )


def fit_linear(train, valid):
    x, y = train
    raw = F.one_hot(y, 20).double()
    clock = {}
    with timer(clock, "full"):
        task = Task(x, raw, WIDTH)
    paths = {}
    coords = {}
    fixed = {"full": task.W}
    for k in ["weighted", "pca"]:
        with timer(clock, k):
            A, trace, states, best = task.trajectory(k, valid)
            steps = {"start": 0, "end": 8, "validation": best}
            for i in sorted(set(steps.values())):
                q, w = states[i]
                name = f"{k}_{i}"
                fixed[name] = w
                coords[name] = task.canonical(q)
            if k == "weighted":
                raw = A / (x.flatten(0, 1) @ A).square().mean(0).sqrt()
                coords["weighted_original"] = raw
        ref = front(x, y, k, 431)[0]
        check_a = A / (x.flatten(0, 1) @ A).square().mean(0).sqrt()
        err = float((ref - check_a).abs().max())
        assert err < 1e-8
        paths[k] = dict(trace=trace, original_drift=err, steps=steps)
    return task, paths, coords, fixed, clock


def phi(x, A, key, ab):
    s = x @ A
    if key == "unit":
        return s.flatten(1)
    v = 0.5 * s
    if key == "sigmoid":
        h = (ab[0] + ab[1] * v).sigmoid()
    else:
        h = torch.cat([onset(net(a)) for a in v.split(256)])
    if key == "speed":
        return h.flatten(1)
    ht = h.transpose(1, 2)
    e = smooth(ht) if key == "lowpass" else excess(ht, WARM)
    return torch.stack([h, e.transpose(1, 2)], -1).flatten(1)


def ridge(A, key, ab, train, valid, evaluation):
    x, y = train
    vx, vy = valid
    xt, yt, who = evaluation
    tm = {}
    with timer(tm, "encode_train"):
        z = phi(x, A, key, ab)
        mu = z.mean(0)
        sd = z.std(0, correction=0).clamp_min(1e-5)
        data = (z - mu) / sd
    with timer(tm, "fit"):
        w, b = readout(data, y)
        bias = b - (mu / sd) @ w
        weight = w / sd[:, None]
    with timer(tm, "validate"):
        valid_score = phi(vx, A, key, ab) @ weight + bias
        n = int((valid_score.argmax(1) == vy).sum())
    with timer(tm, "test"):
        score = phi(xt, A, key, ab) @ weight + bias
    assert all(
        not v.requires_grad and torch.isfinite(v).all() for v in [A, w, b, score]
    )
    return dict(
        clock=tm,
        valid=n,
        test=summary(score, yt, who),
        weight=digest(weight),
        bias=digest(bias),
        width=z.size(1),
    )


@torch.no_grad()
def run(path, out):
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    tr, va, ev = inputs(path)
    ab = read("av_cohort_warm.json")["spec"]["ab"]
    meta = read("shd_rev_index.json")
    assert (ev[1].numpy() == decode(meta["labels"])).all() and (
        ev[2].numpy() == decode(meta["people"])
    ).all()
    files = [
        "TIME_RANK_PLAN.md",
        "time_rank.py",
        "time_rank_run.py",
        "target_repair.py",
        "shd_reversible.py",
        "direct_pairs.py",
        "av_cohort_warm.json",
        "contact_speech.py",
        "cold_contact.py",
        "shd_rev_index.json",
        "av_group.py",
    ]
    source = {k: sha256(Path(k).read_bytes()).hexdigest() for k in files}
    fixtures = exercise()
    task, paths, coords, fixed, cost = fit_linear(tr, va)
    common = dict(
        source=source,
        exercise=fixtures,
        paths=paths,
        lower=task.lower,
        full_residual=task.error,
        valid=task.acc(task.W, va),
        coords={k: digest(A) for k, A in coords.items()},
        weights={k: digest(W) for k, W in fixed.items()},
    )
    out.mkdir(exist_ok=True)
    save(
        out / "time_rank_linear.json",
        dict(
            spec=common,
            clock=cost,
            rows={
                k: summary(
                    (ev[0] - task.mean).flatten(1) @ W + task.offset, ev[1], ev[2]
                )
                for k, W in fixed.items()
            },
        ),
    )
    print([(k, a["steps"]) for k, a in paths.items()], flush=True)
    for name, A in coords.items():
        dest = out / f"time_rank_{name}.json"
        if dest.exists():
            old = read(dest)
            check(old["source"])
            assert old["feature"] == digest(A)
            continue
        result = {key: ridge(A, key, ab, tr, va, ev) for key in ENC}
        save(dest, dict(source=source, feature=digest(A), name=name, rows=result))
        print(name, [r["valid"] for r in result.values()], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))
