"""Class incremental CLINC experiment on already disclosed tasks."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

import hybrid as h
from . import clinc as c, class_stream as s

REMOVE = 2


def cohorts(labels, held):
    groups = [[] for _ in range(7)]
    for domain in range(10):
        ordered = sorted([name for name, i in labels.items() if i == domain and name not in held],
                         key=lambda name: c.digest(("hepta-fine-20261224/"+name).encode()))
        groups[0].extend(ordered[:6])
        for index, name in enumerate(ordered[6:], 1):
            groups[index].append(name)
    if list(map(len, groups)) != [60]+[10]*6:
        raise ValueError("unexpected allocation")
    return groups


def prepare(root):
    start = perf_counter_ns()
    domains, raw = c.corpus(root, "domains"), c.corpus(root, "data_full")
    frozen = json.loads((Path(__file__).parent/"clinc_freeze.json").read_bytes())["identity"]
    if (c.digest(raw), c.digest(domains)) != (frozen["data"], frozen["domains"]):
        raise ValueError("source drift")
    labels, held = c.partition(json.loads(domains))
    groups = cohorts(labels, held)
    names = sum(groups, [])
    lookup = {name: i for i, name in enumerate(names)}
    rows = c.select(c.array(raw, "train"), labels, held, 100, False)
    chunks = []
    loaded = s.elapsed(start)
    transform_ms = []
    for j, group in enumerate(groups):
        start = perf_counter_ns()
        subset = [(text, lookup[name]) for text, name in rows if name in group]
        texts = [row[0] for row in subset]
        target = np.asarray([row[1] for row in subset])
        if j == 0:
            state, x = c.fit_features(texts, np.eye(len(group))[target])
            vectors, _, svd, mean, sd = state
        else:
            x = h.augment((svd.transform(normalize(vectors.transform(texts)))-mean)/sd)
        chunks.append((x, target))
        transform_ms.append(s.elapsed(start))
    begin = perf_counter_ns()
    evaluation = c.select(c.array(raw, "test"), labels, held, 30, False)
    test = [text for text, _ in evaluation]
    keep, removed = c.Templates([text for text, _ in rows]).indices(test)
    truth = np.asarray([lookup[evaluation[i][1]] for i in keep])
    z = h.augment((svd.transform(normalize(vectors.transform([test[i] for i in keep])))-mean)/sd)
    info = dict(archive=c.digest(raw), schedule=c.digest(c.canonical(groups)), features=c.feature_digest(state),
                train=[len(y) for _, y in chunks], evaluation=len(truth), removed=removed,
                test_counts=np.bincount(truth).tolist(), prepare_ms=loaded, transform_ms=transform_ms,
                evaluation_ms=s.elapsed(begin))
    return chunks, (z, truth), info


def stack(chunks):
    return np.vstack([a for a, _ in chunks]), np.concatenate([b for _, b in chunks])


def point(test, active, model, linear):
    begin = perf_counter_ns()
    z, truth = test
    ix = np.isin(truth, active)
    if linear:
        scores = z[ix] @ model
    else:
        b, w = model
        scores = h.hidden(z[ix], b) @ w
    correct = active[scores.argmax(axis=1)] == truth[ix]
    counts = np.bincount(truth[ix], minlength=120)[active]
    if not np.isfinite(scores).all() or counts.min() == 0:
        raise ArithmeticError("non-finite or empty evaluation")
    acc = np.bincount(truth[ix], weights=correct, minlength=120)[active]/counts
    cohort = np.where(active < 60, 0, (active-60)//10+1)
    groups = {str(i): float(acc[cohort == i].mean()) for i in np.unique(cohort)}
    return dict(macro=float(acc.mean()), groups=groups, evaluation_ms=s.elapsed(begin))


def exact(chunks, test):
    models = {mode: s.Growing(chunks[0][0].shape[1], mode) for mode in ("info", "rls")}
    result = {m: [] for m in s.EXACT}
    for j in range(8):
        revoke = j == 7
        prefix = [batch for i, batch in enumerate(chunks[:j+1]) if not revoke or i != REMOVE]
        x, y = stack(prefix)
        active = np.unique(y)
        start = perf_counter_ns()
        w = s.solve_history(x, y, active)
        duration = s.elapsed(start)
        result["history"].append(dict(
            **point(test, active, w, True), model_ms=duration, accesses=len(x),
            arrays=dict(core=w.nbytes+active.nbytes, ledger=0, replay=0, history=x.nbytes+y.nbytes)))
        for name, state in models.items():
            start = perf_counter_ns()
            if revoke:
                state.revoke(REMOVE, state.version)
            else:
                state.extend(*chunks[j], j)
            duration = s.elapsed(start)
            available = np.isin(test[1], active)
            check = s.verify(test[0][available], state, active, w)
            result[name].append(dict(
                **point(test, active, state.w, True), **check, model_ms=duration,
                accesses=0 if revoke else len(chunks[j][1]), arrays=state.bytes()))
    for name, state in models.items():
        try:
            state.revoke(REMOVE, state.version)
        except ValueError:
            result[name][-1]["rejected_repeat"] = True
        else:
            raise ArithmeticError("repeated removal accepted")
    return result


def train_bp(chunks, test, seed):
    order = np.random.default_rng(49000+seed)
    records = {name: [] for name in s.ADAM}
    live = {name: None for name in s.ADAM}
    memory = None
    rng = np.random.default_rng(68000+seed)
    for j in range(8):
        revoke = j == 7
        prefix = [batch for i, batch in enumerate(chunks[:j+1]) if not revoke or i != REMOVE]
        all_x, all_y = stack(prefix)
        active = np.unique(all_y)
        for name in (["refit"] if revoke else order.permutation(s.ADAM).tolist()):
            replay, refit = name == "replay", name == "refit"
            x, y = (all_x, all_y) if refit else chunks[j]
            start = perf_counter_ns()
            model = s.bp_update(x, y, active, None if refit else live[name],
                                memory if replay else None, seed, j, 120)
            if replay:
                memory = s.remember(memory, x, y, rng)
            duration = s.elapsed(start)
            live[name] = model
            records[name].append(dict(
                **point(test, active, model, False), model_ms=duration, accesses=len(y)*s.EPOCHS,
                arrays=dict(core=sum(a.nbytes for a in model)+active.nbytes, ledger=0,
                            replay=sum(a.nbytes for a in memory) if replay else 0,
                            history=all_x.nbytes+all_y.nbytes if refit else 0)))
    return records


def summarize(rows):
    runs = []
    for sequence in rows:
        start, final = sequence[0], sequence[6]
        acc = [sequence[j]["groups"][str(j)] for j in range(1, 7)]
        later = [final["groups"][str(j)] for j in range(1, 7)]
        seen = final["groups"]["0"]
        runs.append(dict(base=start["macro"], retained=seen, old_drop=start["macro"]-seen,
                         immediate=float(np.mean(acc)), novel=float(np.mean(later)),
                         new_drop=float(np.mean(acc)-np.mean(later)), final=final["macro"]))
    totals = [sum(step["model_ms"] for step in seq[:7]) for seq in rows]
    metrics = {k: float(np.mean([r[k] for r in runs])) for k in runs[0]}
    return dict(**metrics, per_seed=runs, cumulative_ms=float(np.median(totals)),
                final_stage_ms=float(np.median([seq[6]["model_ms"] for seq in rows])),
                final_arrays=rows[0][6]["arrays"], accesses=sum(r["accesses"] for r in rows[0][:7]),
                withdrawal_ms=float(np.median([seq[7]["model_ms"] for seq in rows])) if len(rows[0]) > 7 else None)


def decision(summary):
    diff = {k: summary["info"][k]-summary["replay"][k] for k in ("retained", "novel", "final")}
    return dict(delta_replay=diff, passed=all(a >= -.03 for a in diff.values()))


def run(root):
    chunks, test, data = prepare(root)
    exact_trials = exact(chunks, test)
    controls = {seed: train_bp(chunks, test, seed) for seed in h.SEEDS}
    summary = {name: summarize([path]) for name, path in exact_trials.items()}
    summary.update({name: summarize([row[name] for row in controls.values()]) for name in s.ADAM})
    x, y = chunks[0]
    counter = {n: s.cold(x[:n], np.eye(120)[y[:n]]) for n in (1, 4, 16, 64, 256)}
    dependencies = [Path(p) for p in (__file__, c.__file__, h.__file__, s.__file__)]
    deps = {p.name: c.digest(p.read_bytes()) for p in dependencies}
    return dict(inputs=data, sources=deps, seeds=h.SEEDS, exact=exact_trials, bp=controls,
                summary=summary, decision=decision(summary), small=counter,
                process_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.root)).decode())
