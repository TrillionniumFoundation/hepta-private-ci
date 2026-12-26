"""Small additive blocks driven only by visible past actions."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np

from teachers import (HERE, NAMES, load, mean, metric, moments, prefix,
                      prepare, require)

WIDTH = 257
PENALTY = F(1, 500)


def histories(folder, study):
    history = {}
    for name in NAMES:
        _, archive = load(folder, study.domain, name)
        for ep in archive:
            seen, previous = [], None
            rows = iter(prefix.project(study.domain, name, ep))
            for message in ep["messages"]:
                kind = message["role"]
                if kind == "assistant":
                    if previous in ("user", "tool"):
                        step = next(rows)
                        require(step.sample not in history, "repeated sample")
                        history[step.sample] = tuple(seen)
                    calls = message.get("tool_calls") or []
                    action = calls[0]["name"] if calls else "reply"
                    seen.append(prefix.ACTIONS[study.domain].index(action))
                previous = kind
            require(next(rows, None) is None, "lost action")
    return history


def state(row, past):
    x = np.zeros(WIDTH, dtype=np.uint8)
    x[:64] = row.x
    x[64] = 1
    for j, a in enumerate(past[::-1][1:5]):
        x[65 + j*16 + a] = 1
    run_tools = run_same = 0
    for a in reversed(past):
        if a == 0:
            break
        run_tools += 1
    for a in reversed(past):
        if a != past[-1]:
            break
        run_same += 1
    for i, value in enumerate((len(past), sum(a != 0 for a in past), run_tools, run_same)):
        x[129 + i*16 + min(15, value)] = 1
    if past:
        same = int(len(past) >= 2 and past[-1] == past[-2])
        require(row.x[8+past[-1]] == 1 and row.x[6] == same, "prefix alignment")
        x[193 + 16*(2*row.x[0]+same) + past[-1]] = 1
    return x


def design(rows, history):
    return np.stack([state(s, history[s.sample]) for s in rows])


def moments_of(z, y):
    require(len(z) == len(y) <= 65536 and z.shape[1] == WIDTH
            and z.dtype == np.uint8 and z.max() <= 1 and np.isin(y, [0, 1]).all(),
            "binary statistics")
    a = z.astype(float)
    return np.column_stack((a.T@a, a.T@y)).astype(np.int64)


def moments_by_source(sources, history, actions):
    pieces, labels = [], []
    samples = set()
    for name, rows in sources.items():
        before = len(samples)
        samples.update(r.sample for r in rows)
        require(len(samples) == before + len(rows) and all(r.teacher == name and r.success
                                                             for r in rows), "source")
        pieces.append(design(rows, history))
        labels.append(moments.matrix(rows, actions)[1])
    combined = sum(moments_of(z, y) for z, y in zip(pieces, labels, strict=True))
    require(np.array_equal(combined, moments_of(np.vstack(pieces), np.vstack(labels))),
            "central mismatch")
    return combined


def index(mask):
    require(type(mask) is int and 0 <= mask <= 7, "mask")
    selected = [np.arange(65)]
    for bit, offset in enumerate((65, 129, 193)):
        if mask & (1 << bit):
            selected.append(np.arange(offset, offset+64))
    return np.concatenate(selected)


def fit_block(stats, indices):
    w = moments.solve(stats[np.ix_(indices, indices)], stats[indices, WIDTH:])
    require(np.isfinite(w).all() and abs(w).max() <= 8, "weights")
    return np.rint(w*prefix.Q).astype(np.int64)


def heads(stats):
    bank = {}
    for m in range(8):
        idx = index(m)
        out = np.zeros_like(stats[:, WIDTH:])
        out[idx] = fit_block(stats, idx)
        bank[m] = out
    single = bank[0].copy()
    for off in (65, 129, 193):
        idx = np.arange(off, off+64)
        single[idx] = fit_block(stats, idx)
    bank["independent"] = single
    return bank


def predict_many(z, bank):
    values = {}
    for k, w in bank.items():
        # Each binary row selects at most 257 bounded Q24 coordinates, exact in float64.
        score = z.astype(float)@w.astype(float)
        require(np.abs(score).max() <= 8*prefix.Q, "logits")
        values[k] = score.argmax(axis=1)
    return values


def selected(cal):
    return max(range(8), key=lambda k: (cal[k] - k.bit_count()*PENALTY, -k.bit_count(), -k))


def certify(cal, model, lock):
    name = lock["selected"]
    require(0 <= name <= 7 and selected(cal) == name, "selection")
    ids = {str(k): sha256(v.astype("<i8").tobytes()).hexdigest() for k, v in model.items()}
    require(ids == lock["models"], "model identity")


def train(study, history, target, fixed):
    sources = {n: study.collect(n, 0, True) for n in NAMES if n != target}
    stats = moments_by_source(sources, history, study.actions)
    replicas = heads(stats)
    prior = np.stack([replicas[0][:65]]*2).astype("<i8")
    pool = "+".join(sources)
    require(sha256(prior.tobytes()).hexdigest() == fixed["model_sha256"][pool],
            "original baseline changed")
    rows = study.collect(target, 1)
    preds = predict_many(design(rows, history), replicas)
    cal = {k: mean(metric(study, rows, p)) for k, p in preds.items()}
    record = dict(selected=selected(cal), calibration={str(k): str(v) for k, v in cal.items()},
                  models={str(k): sha256(v.astype("<i8").tobytes()).hexdigest()
                          for k, v in replicas.items()}, central_exact=True)
    certify(cal, replicas, record)
    return record, replicas


def weights(rows, cluster):
    tasks = Counter(s.source for s in rows)
    groups = Counter(cluster[k] for k in tasks)
    result = [F(1, tasks[s.source]*groups[cluster[s.source]]*len(groups)) for s in rows]
    require(sum(result) == 1, "weights")
    return result


def ceiling(keys, labels, mass):
    table = defaultdict(Counter)
    for k, y, weight in zip(keys, labels, mass, strict=True):
        table[k][y] += weight
    count = sum(len(v) > 1 for v in table.values())
    best = sum(max(v.values()) for v in table.values())
    return dict(distinct=len(table), conflicting=count, best=str(best), minimum_error=str(1-best))


def evaluate(study, history, target, lock, models, reference):
    rows = study.collect(target, 2)
    z = design(rows, history)
    predictions = predict_many(z, models)
    chosen = lock["selected"]
    same_count = (1 << chosen.bit_count()) - 1
    labels = [r.y for r in rows]
    base_keys = [bytes(x[:64]) for x in z]
    trace = [(key, history[s.sample]) for key, s in zip(base_keys, rows, strict=True)]
    mass = weights(rows, study.cluster)
    caps = {k: ceiling(keys, labels, mass) for k, keys in (
        ("base", base_keys), ("extended", map(bytes, z)), ("trace", trace))}
    require(F(caps["base"]["best"]) <= F(caps["extended"]["best"]) <=
            F(caps["trace"]["best"]), "information order")
    result = dict(positions=len(rows), bounds=caps, selected=chosen, same_count=same_count)
    for kind in ("all", "tool"):
        metrics = {str(k): metric(study, rows, p, tools=kind == "tool") for k, p in predictions.items()}
        rates = {k: mean(m) for k, m in metrics.items()}
        base = metrics["0"]
        require(rates["0"] == F(reference[kind]["rates"][lock["pool"]]), "score drift")
        if kind == "all":
            require(rates["0"] <= F(caps["base"]["best"]) and
                    max(rates.values()) <= F(caps["extended"]["best"]), "ceiling")
        result[kind] = dict(rates={k: str(v) for k, v in rates.items()},
                            delta_by_group={k: [str(v-base[i]) for i, v in panel.items()]
                                            for k, panel in metrics.items()})
    return result


def run(folder, lock_path, output=None):
    prior = json.loads((HERE/"teacher_lock.json").read_bytes())
    pins = {n: sha256((HERE/n).read_bytes()).hexdigest()
            for n in ("history_cells.py", "HISTORY_PLAN.md", "teachers.py", "teacher_lock.json")}
    locks = dict(code=pins, folds={}, penalty=str(PENALTY))
    pending = []
    for domain in prefix.DOMAINS:
        study = prepare(folder, domain)
        hist = histories(folder, study)
        for n in NAMES:
            base = prior["domains"][domain]["folds"][n]
            entry, model = train(study, hist, n, base)
            entry["pool"] = "+".join(base["sources"])
            locks["folds"][domain+"/"+n] = entry
            if output:
                pending.append((study, hist, n, entry, model))
    if output:
        require(locks == json.loads(lock_path.read_bytes()), "unfrozen evaluation")
        baseline = json.loads((HERE/"teacher_scores.json").read_bytes())["scores"]
        report = {}
        for study, hist, n, entry, model in pending:
            report[study.domain+"/"+n] = evaluate(study, hist, n, entry, model, baseline[study.domain][n])
        payload = dict(folds=report, lock_sha256=sha256(lock_path.read_bytes()).hexdigest())
    else:
        payload = locks
    with (output or lock_path).open("x") as out:
        json.dump(payload, out, sort_keys=True, indent=2)
        out.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
