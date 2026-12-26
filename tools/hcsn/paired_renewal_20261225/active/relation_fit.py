"""Weighted kernel fit, equal-feature full-batch Adam, and lexical controls."""

from pathlib import Path
from collections import Counter, defaultdict
import sys
import numpy as np
import torch

from phase_words import features, lookup
from relation_data import Corpus
from relation_select import sha
from vocab_model import timer
from external_suite import atomic


def ridge(x, label):
    s = np.sqrt(label.sum(1, keepdims=True))
    f = x.multiply(s).tocsr()
    k = (f @ f.T).toarray()
    system = k + 0.1 * np.eye(len(label))
    w = np.asarray(f.T @ np.linalg.solve(system, label / s))
    return w


def adam(x, label, ce):
    w = np.zeros((x.shape[1], label.shape[1]))
    s = label.sum(1, keepdims=True)
    m, v = np.zeros_like(w), np.zeros_like(w)
    for k in range(1, 101):
        z = x @ w
        if ce:
            p = np.exp(z - z.max(1, keepdims=True))
            g = x.T @ (s * p / p.sum(1, keepdims=True) - label)
        else:
            g = x.T @ (s * z - label) + 0.1 * w
        m = 0.9 * m + 0.1 * g
        v = 0.999 * v + 0.001 * g * g
        w -= 0.05 * (m / (1 - 0.9**k)) / (np.sqrt(v / (1 - 0.999**k)) + 1e-8)
    return w


def unique(train, labels, c):
    ids = {}
    for t in train:
        ids.setdefault(t, len(ids))
    pos = np.array([ids[t] for t in train])
    first = np.full(len(ids), len(train), dtype=np.int64)
    np.minimum.at(first, pos, np.arange(len(train)))
    counts = np.zeros((len(ids), c))
    np.add.at(counts, (pos, labels), 1)
    return first, counts


def model(corpus, mode, book):
    clocks = {}
    train, labels, seen = corpus.sample(mode)
    test = corpus.test
    with timer(clocks, "group"):
        pick, Y = unique(train, labels, len(corpus.classes))
        table = defaultdict(Counter)
        for t, y in zip(train, labels, strict=True):
            table[t][int(y)] += 1
    summary = dict(
        prompts=len(labels),
        unique=len(Y),
        ambiguous=int(((Y > 0).sum(1) > 1).sum()),
        covered=int((Y.max(1)).sum()),
        clock=clocks,
        arms={},
        features={},
        fits={},
    )
    arms = summary["arms"]

    def add(k, guess):
        trigger = corpus.route(guess)
        arms[k] = corpus.measure(trigger, seen)

    arms["template"] = corpus.measure(corpus.template, seen)
    arms["key"] = corpus.measure(corpus.entity, seen)
    with timer(clocks, "lookup"):
        guess = np.array(
            [
                min(table[t], key=lambda k: (-table[t][k], k)) if t in table else -1
                for t in test
            ]
        )
    add("table", guess)
    for variant in ["single", "unordered", "directed"]:
        with timer(clocks, variant + "_features"):
            f, z, count = features(train, test, book, variant)
            x = f[pick]
        summary["features"][variant] = count
        with timer(clocks, variant + "_knn"):
            sim = (z @ x.T).toarray()
            winner = sim.argmax(1)
            guess = Y[winner].argmax(1)
            guess[sim.max(1) <= 0] = -1
        add(variant + "_knn", guess)
        for op in ("ridge", "adam", "ce"):
            k = variant + "_" + op
            with timer(clocks, k):
                w = ridge(x, Y) if op == "ridge" else adam(x, Y, op == "ce")
            with timer(clocks, k + "_infer"):
                scores = z @ w
                guess = scores.argmax(1)
                guess[np.ptp(scores, axis=1) == 0] = -1
            add(k, guess)
            s = Y.sum(1, keepdims=True)
            fit = x @ w
            objective = float(
                (s * fit**2 - 2 * Y * fit + Y).sum() + 0.1 * (w * w).sum()
            )
            grad = float(np.linalg.norm(x.T @ (s * fit - Y) + 0.1 * w))
            if op == "ridge" and grad > 1e-7:
                raise ArithmeticError("normal equation")
            summary["fits"][k] = dict(
                penalized=objective,
                ridge_grad=grad,
                train_correct=int(Y[np.arange(len(Y)), fit.argmax(1)].sum()),
                entries=w.size,
            )
    return summary


def run(folder, path, out):
    torch.set_num_threads(1)
    env = {}
    with timer(env, "data"):
        c = Corpus(folder, path)
    with timer(env, "lookup"):
        book, a = lookup()
    fixed = dict(
        source={
            p: sha(p)
            for p in [
                "relation_fit.py",
                "relation_data.py",
                "phase_words.py",
                "relation_select.py",
                "relation_physical.json",
                "relation_ids.json",
                "abandonment.py",
                "../quotes.py",
            ]
        },
        torch=str(torch.__version__),
        numpy=np.__version__,
        pricing=a,
    )
    record = dict(**fixed, clocks=env, modes={})
    for mode in ("full", "half"):
        rec = model(c, mode, book)
        record["modes"][mode] = rec
        atomic(out, record)
        print(mode, rec["prompts"], rec["unique"], rec["ambiguous"], flush=True)
        for k, v in rec["arms"].items():
            r = v["test"]
            print(
                k,
                r["para"],
                r["near"],
                r["other"],
                r["both"],
                r["new_para"],
                r["new_other"],
                flush=True,
            )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
