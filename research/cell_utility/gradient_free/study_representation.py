"""Precommitted representation controls, scored on a previously exposed panel."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

import hybrid as h
from . import class_stream as s, clinc as c, representation as r, study_stream as original

HERE = Path(__file__).parent


def prepare(root, old):
    start = perf_counter_ns()
    domains, raw = c.corpus(root, "domains"), c.corpus(root, "data_full")
    if c.digest(raw) != old["inputs"]["archive"]:
        raise ValueError("unexpected dataset")
    labels, held = c.partition(json.loads(domains))
    groups = original.cohorts(labels, held)
    if c.digest(c.canonical(groups)) != old["inputs"]["schedule"]:
        raise ValueError("different schedule")
    index = {name: i for i, name in enumerate(sum(groups, []))}
    rows = c.select(c.array(raw, "train"), labels, held, 100, False)
    chunks = []
    for group in groups:
        subset = [(text, index[name]) for text, name in rows if name in group]
        chunks.append(([text for text, _ in subset], np.asarray([j for _, j in subset])))
    loaded = s.elapsed(start)
    start = perf_counter_ns()
    evaluation = c.select(c.array(raw, "test"), labels, held, 30, False)
    texts = [text for text, _ in evaluation]
    keep, removed = c.Templates([text for text, _ in rows]).indices(texts)
    truth = np.asarray([index[evaluation[i][1]] for i in keep])
    if removed != old["inputs"]["removed"] or np.bincount(truth).tolist() != old["inputs"]["test_counts"]:
        raise ValueError("different evaluation panel")
    return (chunks, ([texts[i] for i in keep], truth), np.asarray([labels[k] for k in index]),
            dict(train_ms=loaded, filter_ms=s.elapsed(start)))


def prefix_path(mode, chunks, test, base, initial_ms, old):
    cached = []
    results, endpoint = [], None
    ledger = s.Growing(97, "info") if mode in ("F", "H") else None
    texts, truth = test
    state = None
    for stage in range(8):
        deletion = stage == 7
        kept = [j for j in range(min(stage+1, 7)) if not deletion or j != original.REMOVE]
        all_text = [row for j in kept for row in chunks[j][0]]
        labels = np.concatenate([chunks[j][1] for j in kept])
        active = np.unique(labels)
        start = perf_counter_ns()
        if not stage and mode != "H":
            state, batch = base
            if ledger is not None:
                cached.append(batch)
            x = batch
            features = initial_ms
        elif ledger is None:
            state, x = r.rebuild(mode, all_text, base[0].vectors)
            features = s.elapsed(start)
        else:
            if not deletion:
                if not stage:
                    state = r.hashed()
                batch = state.transform(chunks[stage][0])
                cached.append(batch)
            features = s.elapsed(start) if not deletion else 0.
            # Only used for evaluation of the all-history reference, not for the update.
            x = np.vstack([cached[j] for j in kept])
        start = perf_counter_ns()
        if ledger is None:
            w = s.solve_history(x, labels, active)
        else:
            if deletion:
                ledger.revoke(original.REMOVE, ledger.version)
            else:
                ledger.extend(batch, chunks[stage][1], stage)
            w = ledger.w
        head = s.elapsed(start)
        start = perf_counter_ns()
        available = set(active.tolist())
        z = state.transform([text for text, label in zip(texts, truth, strict=True) if label in available])
        train_eval = r.per_class(z @ w, truth, active)
        accuracy = r.summary(train_eval, active)
        evaluation = s.elapsed(start)
        if mode == "F" and abs(accuracy["total"]-old["exact"]["info"][stage]["macro"]) > 1e-12:
            raise ArithmeticError("prior score drift")
        check = s.verify(z, ledger, active, s.solve_history(x, labels, active)) if ledger is not None else None
        raw_storage = sum(len(t.encode()) for t in all_text) if ledger is None else 0
        arrays = sum(ledger.bytes().values()) if ledger is not None else w.nbytes+active.nbytes
        results.append(dict(features_ms=features, head_ms=head, evaluation_ms=evaluation,
                            test_rows=len(z), train_rows=len(x), accuracy=accuracy, check=check,
                            representation_bytes=state.bytes(), head_bytes=arrays,
                            raw_training_text_bytes=raw_storage))
        if stage == 6:
            endpoint = x, labels, z, w
    return results, endpoint


def controls(chunks, test, fixed, states, old):
    active = np.arange(120)
    outputs, bp_scores, times = {}, {}, {}
    texts, truth = test
    for mode in r.MODES:
        x, labels, z, w = states[mode]
        state, independent, clocks = r.one_shot(mode, chunks, fixed)
        actual = z @ w
        check = state.transform(texts) @ independent
        gap = float(np.max(np.abs(check-actual)))
        if gap >= 1e-7 or np.any(check.argmax(axis=1) != actual.argmax(axis=1)):
            raise ArithmeticError("one-shot mismatch")
        acc = r.per_class(actual, truth, active)
        ridge = dict(accuracy=r.summary(acc, active), classes=acc.tolist(), standalone=clocks,
                     score_max_abs=gap)
        start = perf_counter_ns()
        y = np.eye(120)[labels]
        gradient, schedule = r.linear_gd(x, y)
        duration = s.elapsed(start)
        acc = r.per_class(z @ gradient, truth, active)
        gd = dict(accuracy=r.summary(acc, active), classes=acc.tolist(), schedule=schedule,
                  discrepancy=r.error(x, y, gradient, w, schedule), model_ms=duration)
        outputs[mode] = dict(ridge=ridge, linear_gradient=gd)
        bp_scores[mode], times[mode] = [], []
    for seed in h.SEEDS:
        order = np.random.default_rng(seed+88000).permutation(r.MODES).tolist()
        for mode in order:
            x, labels, z, _ = states[mode]
            start = perf_counter_ns()
            b, w = s.bp_update(x, labels, active, None, None, seed, 6, len(active))
            times[mode].append(s.elapsed(start))
            acc = r.per_class(h.hidden(z, b) @ w, truth, active)
            if mode == "F" and abs(float(acc.mean())-old["bp"][str(seed)]["refit"][6]["macro"]) > 1e-12:
                raise ArithmeticError("baseline BP drift")
            bp_scores[mode].append(acc)
    for mode in r.MODES:
        avg = np.mean(bp_scores[mode], axis=0)
        outputs[mode]["bp"] = dict(accuracy=r.summary(avg, active), classes=avg.tolist(),
                                    per_seed=[r.summary(v, active) for v in bp_scores[mode]],
                                    model_ms=times[mode])
    return outputs


def run(root):
    old = json.loads((HERE/"class_stream_results.json").read_bytes())
    chunks, test, domains, setup = prepare(root, old)
    start = perf_counter_ns()
    base = r.initial(*chunks[0])
    elapsed = s.elapsed(start)
    paths, states = {}, {}
    for mode in r.MODES:
        paths[mode], states[mode] = prefix_path(mode, chunks, test, base, elapsed, old)
    scores = controls(chunks, test, base[0].vectors, states, old)
    analysis = r.analyze(scores, paths, domains)
    sources = {Path(name).name: c.digest(Path(name).read_bytes()) for name in
               (__file__, r.__file__, s.__file__, c.__file__, h.__file__, original.__file__)}
    return dict(sources=sources, parent=c.digest(c.canonical(old)), seeds=h.SEEDS, setup=setup,
                paths=paths, scores=scores, analysis=analysis,
                process_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.root)).decode())
