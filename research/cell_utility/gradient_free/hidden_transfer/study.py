"""Two-phase text-only transfer. Refuse evaluation before matching the training receipt."""
import argparse

import json
from pathlib import Path
import platform
from time import perf_counter_ns

import numpy as np
import scipy
import sklearn
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_info, threadpool_limits

import hybrid as h
from .. import clinc as c
from ..hidden_fit import projection as p, study as previous
from . import corpus

HERE = Path(__file__).parent
METHODS = previous.METHODS


def source_digests():
    files = ("PLAN.md", "study.py", "corpus.py", "../clinc.py", "../g1.py", "../g4.py",
             "../hidden_fit/projection.py", "../hidden_fit/study.py", "../../hybrid.py",
             "../hidden_fit/results.json")
    return {key: c.digest((HERE/key).read_bytes()) for key in files}


def unchanged_sources():
    old = json.loads((HERE.parent/"hidden_fit/results.json").read_bytes())["sources"]
    for file, digest in old.items():
        if c.digest((HERE.parent/"hidden_fit"/file).read_bytes()) != digest:
            raise ValueError("frozen CLINC rules changed")


def non_time(value):
    if isinstance(value, dict):
        return {key: non_time(item) for key, item in value.items() if key != "ms" and not key.endswith("_ms")}
    if isinstance(value, list):
        return [non_time(t) for t in value]
    return value


def endpoints(x, y):
    models, runs, hashes = {}, {}, {}
    for seed in h.SEEDS:
        order = np.random.default_rng(16010+seed).permutation(METHODS).tolist()
        models[seed], hashes[str(seed)], reports = {}, {}, {}
        for method in order:
            start = perf_counter_ns()
            if method == "projection":
                (b, w), details = p.train(x, y, seed)
            elif method == "linear":
                b, w, details = None, h.readout(x, y), {}
            else:
                (b, w), details = c.endpoint(x, y, seed, method), {}
            duration = p.elapsed(start)
            if method == "linear":
                loss = float((np.sum((x @ w-y)**2)+np.sum(w*w))/(2*len(x)))
                z, stamp = x, c.digest(w.tobytes())
            else:
                if b.shape != (97, 48) or w.shape != (49, 10):
                    raise ValueError("hidden dimensions changed")
                z, stamp = h.hidden(x, b), c.model_hash((b, w))
                loss = h.loss(z, y, b, w)
                if (method == "projection"
                        and loss != details["candidates"][details["selected"]]["loss"]):
                    raise ValueError("changed selection")
            models[seed][method] = b, w
            hashes[str(seed)][method] = stamp
            reports[method] = dict(ms=duration, loss=loss,
                                   train=float(np.mean((z @ w).argmax(axis=1) == y.argmax(axis=1))),
                                   **details)
        runs[str(seed)] = dict(order=order, scores=reports)
    return models, runs, hashes


def fit(repo):
    unchanged_sources()
    start = perf_counter_ns()
    raw = corpus.read(repo, "train")
    rows, invalid = corpus.parse(raw)
    labels, held, split = corpus.partition(rows)
    train = corpus.select(rows, labels, held, False)
    texts = [t for t, _ in train]
    y = np.eye(10)[[labels[key] for _, key in train]]
    prepare_ms = p.elapsed(start)
    start = perf_counter_ns()
    state, x = c.fit_features(texts, y)
    features_ms = p.elapsed(start)
    models, runs, hashes = endpoints(x, y)
    training = dict(prepare_ms=prepare_ms, features_ms=features_ms, seeds=runs)
    threads = [{k: item[k] for k in ("internal_api", "num_threads", "version")}
               for item in threadpool_info()]
    if any(item["num_threads"] != 1 for item in threads):
        raise RuntimeError("multi-thread library")
    identity = dict(revision=corpus.REV, blobs=corpus.BLOBS, raw_sha256=c.digest(raw),
                    raw_rows=len(rows)+invalid, malformed=invalid, eligible=len(labels), novel=len(held),
                    withheld_rows=len(corpus.select(rows, labels, held, True)), used=len(train),
                    other=sum(key not in labels for _, _, key in rows), split=split,
                    class_counts=np.bincount(y.argmax(axis=1), minlength=10).tolist(),
                    features=c.feature_digest(state), models=hashes,
                    training_hash=c.digest(c.canonical(non_time(training))), sources=source_digests(),
                    environment=dict(threads=threads, python=platform.python_version(),
                                     numpy=np.__version__, scipy=scipy.__version__,
                                     sklearn=sklearn.__version__))
    return dict(identity=identity, training=training), (labels, held, texts, state, models)


def summarize(groups, domains, predictions, truth):
    counts = [len(group) for group in groups]
    summary = dict(rows=sum(counts), counts=counts, complete=all(counts),
                   strata=np.bincount(domains, minlength=10).tolist())
    if not all(counts):
        return dict(**summary, scores=None)
    accuracy = {name: np.column_stack([(prediction[:, g] == truth[g]).mean(axis=1) for g in groups])
                for name, prediction in predictions.items()}
    estimates = c.aggregate(groups, accuracy, domains)
    return dict(**summary, scores=estimates)


def panel(test, labels, held, templates, state, models, novel):
    names = sorted([label for label in labels if (label in held) == novel], key=c.key)
    domains = np.asarray([labels[name] for name in names])
    rows = corpus.select(test, labels, held, novel)
    texts = [text for text, _ in rows]
    intents = np.asarray([label for _, label in rows], dtype=str)
    truth = np.asarray([labels[key] for key in intents])
    predictions = {}
    if rows:
        vectors, _, svd, mean, sd = state
        x = h.augment((svd.transform(normalize(vectors.transform(texts)))-mean)/sd)
        for method in METHODS:
            estimates = []
            for seed in (h.SEEDS[:1] if method == "linear" else h.SEEDS):
                b, w = models[seed][method]
                z = x if b is None else h.hidden(x, b)
                estimates.append((z @ w).argmax(axis=1))
            predictions[method] = np.asarray(estimates)
    keep, removed = templates.indices(texts)
    result = dict(removed=removed, intents=names)
    for tag, ids in (("all", np.arange(len(rows))), ("filtered", keep)):
        groups = [ids[intents[ids] == name] for name in names]
        result[tag] = summarize(groups, domains, predictions, truth)
    return result


def decision(training, panels):
    # Match the original summation order, even after loading canonical JSON.
    fixed = dict(training, seeds={str(seed): training["seeds"][str(seed)] for seed in h.SEEDS})
    measured = previous.comparison(fixed, {k: v for k, v in panels.items() if v["filtered"]["complete"]})
    measured["checks"]["coverage"] = all(v["filtered"]["complete"] for v in panels.values())
    measured["passed"] = all(measured["checks"].values())
    return measured


def evaluate(repo, current, frozen, context):
    if current["identity"] != frozen["identity"] or non_time(current["training"]) != non_time(frozen["training"]):
        raise ValueError("changed rules, data, parameters, selections or seed order")
    labels, held, texts, state, models = context
    raw = corpus.read(repo, "test")
    test, invalid = corpus.parse(raw)
    templates = c.Templates(texts)
    panels = {tag: panel(test, labels, held, templates, state, models, novel)
              for tag, novel in (("novel", True), ("known", False))}
    return dict(training_receipt=c.digest(c.canonical(frozen)), test_sha256=c.digest(raw),
                test_rows=len(test)+invalid, malformed=invalid,
                other=sum(key not in labels for _, _, key in test), results=panels,
                decision=decision(frozen["training"], panels), replay=decision(current["training"], panels))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("fit", "score"))
    parser.add_argument("repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        record, bundle = fit(args.repo)
        if args.phase == "score":
            frozen = json.loads((HERE/"freeze.json").read_bytes())
            record = evaluate(args.repo, record, frozen, bundle)
        print(c.canonical(record).decode())
