"""Matched projection solvers. Every solver writes the same real stem architecture."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as ns

import torch

from speech_readout import frames, weights, Dictionary, cosine, mse
from speech_edit import edit, ready, invert
from speech_edit_trial import new
from speech_replay import require, replay, identity, stream, write

HERE = Path(__file__).resolve().parent
PLAN = "776ff997f097b156caffdfb14fd963a908e9b600"
PREVIOUS = "b9ba76fffdb4ab94e3d1e095df5463c5022b78a7f8e90ec871be051aeabff306"
STEPS = {"A": 0, "B": 256, "C": 320, "D": 512}
ORDERS = [x[i:]+x[:i] for x in ("ABCD", "DCBA") for i in range(4)]


def prepare(train, ids):
    rows, _, _ = weights(train, ids)
    x = frames(train[0])
    local = []
    for i in range(8):
        w = rows[i::8]
        y = x[i::8][w > 0]
        w = w[w > 0].reshape(-1, 1)
        local.append((int(w.sum()), (w*y).sum(0), y.T@(w*y)))
    count = sum(t[0] for t in local)
    mean = sum(t[1] for t in local)/count
    cov = sum(t[2] for t in local)/count-mean[:, None]*mean
    return mean, (cov+cov.T)/2


def loss(q, c, eye):
    r = eye-q@q.T
    return torch.trace(r.T@c@r)/torch.trace(c)


def solve(tag, c, init, eye):
    if tag == "A":
        return torch.linalg.eigh(c).eigenvectors[:, -2:].flip(1)
    q = init.clone()
    for _ in range(STEPS[tag]):
        with torch.enable_grad():
            q.requires_grad_()
            value = loss(q, c, eye)
            value.backward()
        q = torch.linalg.qr(q.detach()-.5*q.grad, mode="reduced").Q
    return q


def project(q):
    return q@q.T


@torch.no_grad()
def measure(train, validation, model, ids, tag, init, eye):
    # Input records, initial model, eye and cosine are fixed before this timer.
    begin = ns()
    mean, cov = prepare(train, ids)
    start = ns()
    q = solve(tag, cov, init, eye)
    stop = ns()
    d = Dictionary(mean, q)
    edit(model, d)
    again = ns()
    raw, _ = ready(model, validation[0])
    forward = ns()
    code, _ = invert(raw)
    inv = ns()
    validation_mse, _ = mse(d.decode(code), validation)
    end = ns()
    t = [start-begin, stop-start, again-stop, forward-again, inv-forward, end-inv]
    require(sum(t) == end-begin and min(t) > 0, "clock")
    return d, cov, validation_mse, t


@torch.no_grad()
def run(root, src, subset, proof, checkpoints, out):
    p = HERE/"speech_edit.json"
    require(identity(p) == PREVIOUS, "edit")
    prior = json.loads(p.read_bytes())
    for k, h in prior["sources"].items():
        require(identity(HERE/k) == h, k)
    base, types, data, _, _, _ = replay(root, src, subset, proof, checkpoints)
    eye = torch.eye(64, dtype=torch.float64)
    init = cosine().axes
    results = []
    for row in prior["rows"]:
        seed = row["seed"]
        ids, order = stream(seed)
        require(order == row["order"], "stream")
        panels, best = [], {}
        for n in (50, 100):
            stats = {}
            keep = {}
            tests = ids[:16*n]
            for j, schedule in enumerate(["ABCD"]+ORDERS):
                for tag in schedule:
                    model = new(base, types, seed)
                    d, cov, score, timing = measure(data["train"], data["validation"], model, tests, tag, init, eye)
                    if not j:
                        keep[tag] = d, model
                        ortho = float((d.axes.T@d.axes-eye[:2, :2]).abs().max())
                        require(ortho < 1e-11, "orthogonality")
                        stats[tag] = dict(loss=float(loss(d.axes, cov, eye)), orthogonality=ortho,
                                          validation=score, times=[], repeat_gap=0.)
                        continue
                    first = keep[tag][0]
                    gap = float((project(first.axes)-project(d.axes)).abs().max())
                    require(gap <= 1e-11 and abs(score-stats[tag]["validation"]) <= 1e-13, "repeat")
                    stats[tag]["repeat_gap"] = max(gap, stats[tag]["repeat_gap"])
                    stats[tag]["times"].append(timing)
            for tag, (d, model) in keep.items():
                stats[tag]["projector_gap"] = float((project(d.axes)-project(keep["A"][0].axes)).abs().max())
                val = stats[tag]["validation"]
                if tag not in best or val < best[tag][0]:
                    best[tag] = val, n, d, model
            panels.append(dict(prefix=n, initial=float(loss(init, cov, eye)), by=stats))
            print(seed, n, [round(stats[t]["loss"], 10) for t in STEPS], flush=True)
        scores, errors = {}, {}
        for tag, (_, n, d, model) in best.items():
            r, _ = ready(model, data["test"][0])
            y = d.decode(invert(r)[0])
            score, errors[tag] = mse(y, data["test"])
            scores[tag] = dict(step=n, test=score)
        require(scores["A"]["step"] == row["chosen"] and abs(scores["A"]["test"]-row["test"]) < 1e-13,
                "direct replay")
        lengths = data["test"][1]
        for tag, e in errors.items():
            diff = e-errors["A"]
            lo = (diff.sum()-diff)/(lengths.sum()-lengths)
            scores[tag].update(wins_over_A=int((diff < 0).sum()), ties=int((diff == 0).sum()),
                               min_deleted=float(lo.min()), max_deleted=float(lo.max()))
        results.append(dict(seed=seed, order=order, panels=panels, scores=scores))
    write(out, dict(plan=PLAN, previous=PREVIOUS, source=identity(Path(__file__)), steps=STEPS, orders=ORDERS,
                    columns=["statistics", "solve", "install_check", "stem", "inverse", "decode_score"],
                    rows=results, torch=torch.__version__, external=False, settlement=False))


if __name__ == "__main__":
    run(*(Path(a).resolve() for a in sys.argv[1:]))
