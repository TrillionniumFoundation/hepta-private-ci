"""Post-exposure CLINC comparison. Finish all training before decoding any test examples."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_info, threadpool_limits

import hybrid as h
from .. import clinc as c
from . import projection as p

HERE = Path(__file__).parent
METHODS = ("bp", "g4_p", "linear", "projection")


def fit(root):
    saved = json.loads((HERE.parent/"clinc_freeze.json").read_bytes())["identity"]
    start = perf_counter_ns()
    domains, raw = c.corpus(root, "domains"), c.corpus(root, "data_full")
    labels, held = c.partition(json.loads(domains))
    train = c.select(c.array(raw, "train"), labels, held, 100, False)
    texts = [text for text, _ in train]
    y = np.eye(10)[[labels[name] for _, name in train]]
    prepare_ms = p.elapsed(start)
    start = perf_counter_ns()
    state, x = c.fit_features(texts, y)
    features_ms = p.elapsed(start)
    if (saved["commit"] != c.REV or saved["domains"] != c.digest(domains)
            or saved["data"] != c.digest(raw) or saved["held"] != c.digest(c.canonical(sorted(held)))
            or saved["features"] != c.feature_digest(state) or x.shape != (12000, 97)):
        raise ValueError("frozen representation mismatch")
    models, reports = {}, {}
    for seed in h.SEEDS:
        order = np.random.default_rng(16010+seed).permutation(METHODS).tolist()
        models[seed] = {}
        records = {}
        for method in order:
            start = perf_counter_ns()
            if method == "projection":
                model, info = p.train(x, y, seed)
            elif method == "linear":
                model, info = (None, h.readout(x, y)), {}
            else:
                model, info = c.endpoint(x, y, seed, method), {}
            duration = p.elapsed(start)
            b, w = model
            if method == "linear":
                if c.digest(w.tobytes()) != saved["linear"]:
                    raise ValueError("linear model drift")
                z = x
                loss = float((np.sum((x @ w-y)**2)+np.sum(w*w))/(2*len(x)))
            else:
                if b.shape != (97, 48) or w.shape != (49, 10):
                    raise ValueError("architecture mismatch")
                if method != "projection" and c.model_hash(model) != saved["models"][str(seed)][method]:
                    raise ValueError("frozen nonlinear endpoint changed")
                z = h.hidden(x, b)
                loss = h.loss(z, y, b, w)
                if method == "projection" and loss != info["candidates"][info["selected"]]["loss"]:
                    raise ValueError("different selected endpoint")
            records[method] = dict(ms=duration, loss=loss,
                                   train=float(np.mean((z @ w).argmax(axis=1) == y.argmax(axis=1))), **info)
            models[seed][method] = model
        reports[str(seed)] = dict(order=order, scores=records)
    return (labels, held, raw, texts, state, models), dict(prepare_ms=prepare_ms,
                                                          features_ms=features_ms, seeds=reports)


def panel(rows, labels, state, models, templates, historical):
    texts = [text for text, _ in rows]
    intents = np.asarray([name for _, name in rows])
    truth = np.asarray([labels[i] for i in intents])
    names = sorted(set(intents), key=c.key)
    domain_ids = np.asarray([labels[i] for i in names])
    vectors, _, svd, mean, sd = state
    x = h.augment((svd.transform(normalize(vectors.transform(texts)))-mean)/sd)
    predictions = {}
    for method in METHODS:
        values = []
        for seed in (h.SEEDS[:1] if method == "linear" else h.SEEDS):
            b, w = models[seed][method]
            z = x if b is None else h.hidden(x, b)
            values.append((z @ w).argmax(axis=1))
        predictions[method] = np.asarray(values)
    keep, removed = templates.indices(texts)
    if (removed != historical["removed"] or domain_ids.tolist() != historical["domain_ids"]
            or c.digest(c.canonical(names)) != historical["intent_order"]):
        raise ValueError("filter or evaluation groups changed")
    report = dict(removed=removed)
    for name, indices in (("all", np.arange(len(rows))), ("filtered", keep)):
        groups = [indices[intents[indices] == intent] for intent in names]
        if historical[name]["counts"] != [len(g) for g in groups]:
            raise ValueError("changed split")
        scores = {m: np.column_stack([(v[:, g] == truth[g]).mean(axis=1) for g in groups])
                  for m, v in predictions.items()}
        estimates = c.aggregate(groups, scores, domain_ids)
        for method in ("bp", "linear", "g4_p"):
            if estimates[method] != historical[name]["scores"][method]:
                raise ArithmeticError("historical metrics changed")
        # Keep source material and individual examples out of the public report.
        report[name] = dict(rows=len(indices), intents=len(groups),
                            scores={m: {key: v for key, v in stats.items() if key != "by_intent"}
                                    for m, stats in estimates.items()})
    return report


def comparison(fit_report, results):
    setup = fit_report["prepare_ms"]+fit_report["features_ms"]
    times = {}
    for method in METHODS:
        records = [run["scores"][method] for run in fit_report["seeds"].values()]
        clocks = [r["ms"] for r in records]
        median = float(np.median(clocks))
        times[method] = dict(model_ms=median, standalone_ms=median+setup, min_ms=min(clocks),
                             max_ms=max(clocks), training_loss=float(np.mean([r["loss"] for r in records])))
    checks = {tag: result["filtered"]["scores"]["projection"]["delta_bp"] >= -.03
              for tag, result in results.items()}
    checks["faster"] = times["projection"]["model_ms"] < times["bp"]["model_ms"]
    return dict(timings=times, checks=checks, passed=all(checks.values()))


def run(root):
    (labels, held, raw, texts, state, models), record = fit(root)
    previous = json.loads((HERE.parent/"clinc_results.json").read_bytes())
    test = c.array(raw, "test")
    templates = c.Templates(texts)
    results = {tag: panel(c.select(test, labels, held, 30, novel), labels, state, models,
                          templates, previous[tag]) for tag, novel in (("novel", True), ("known", False))}
    files = ("PLAN.md", "projection.py", "study.py", "../clinc.py", "../g1.py", "../g4.py",
             "../../hybrid.py", "../clinc_freeze.json", "../clinc_results.json")
    threads = [{k: t[k] for k in ("internal_api", "num_threads", "version")}
               for t in threadpool_info()]
    if any(t["num_threads"] != 1 for t in threads):
        raise RuntimeError("thread budget")
    return dict(training=record, results=results, comparison=comparison(record, results),
                threads=threads, sources={name: c.digest((HERE/name).read_bytes()) for name in files})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clinc_repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.clinc_repo)).decode())
