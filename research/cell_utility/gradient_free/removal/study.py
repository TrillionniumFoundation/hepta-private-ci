"""Reproducible CLINC150 fixed-representation source deletion experiment."""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import resource
from time import perf_counter_ns

import numpy as np
import scipy
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from threadpoolctl import threadpool_info, threadpool_limits

from .. import clinc as c, sparse_core as sc
from . import algebra as a

HERE = Path(__file__).parent
SEED = 20261224
REPEATS = 11


def timed(function, *args, **kwargs):
    start = perf_counter_ns()
    result = function(*args, **kwargs)
    return result, (perf_counter_ns()-start)/1e6


def mask_source(intent_domains, train):
    first = {}
    for label, domain in intent_domains.items():
        value = c.digest(("clinc-delete-20261224/"+label).encode())
        if domain not in first or value < first[domain][0]:
            first[domain] = value, label
    chosen = {item[1] for item in first.values()}
    mask = np.zeros(len(train), dtype=bool)
    counts = Counter()
    for i, (_, label) in enumerate(train):
        if label in chosen and counts[label] < 10:
            counts[label] += 1
            mask[i] = True
    if counts != dict.fromkeys(chosen, 10):
        raise ValueError("missing selected examples")
    return mask


def data(root):
    identity = json.loads((HERE.parent/"clinc_freeze.json").read_bytes())["identity"]
    raw, domains = c.corpus(root, "data_full"), c.corpus(root, "domains")
    if (c.REV, c.digest(raw), c.digest(domains)) != (
            identity["commit"], identity["data"], identity["domains"]):
        raise ValueError("CLINC release drift")
    labels, _ = c.partition(json.loads(domains))
    train, test = c.array(raw, "train"), c.array(raw, "test")
    ids = {label: i for i, label in enumerate(sorted(labels))}
    for rows, count in ((train, 100), (test, 30)):
        if Counter(label for _, label in rows) != dict.fromkeys(ids, count):
            raise ValueError("unexpected label coverage")
    mask = mask_source(labels, train)
    if mask.sum() != 100:
        raise ValueError("wrong source size")
    y = np.array([ids[label] for _, label in train])
    truth = np.array([ids[label] for _, label in test])
    return (dict(commit=c.REV, data=c.digest(raw), domains=c.digest(domains)),
            [t for t, _ in train], y, mask, [t for t, _ in test], truth)


def representation(train, mask, test):
    model = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=768,
                            min_df=2, sublinear_tf=True, dtype=np.float64, norm="l2")
    model.fit([text for text, remove in zip(train, mask, strict=True) if not remove])
    def transform(texts):
        return sc.augmented(sc.compact(model.transform(texts)*np.sqrt(96.)))
    fingerprint = c.digest(c.canonical(model.get_feature_names_out().tolist())+model.idf_.tobytes())
    return transform(train), transform(test), fingerprint


def benchmark(paths):
    results = {name: [] for name in paths}
    runs = []
    rng = np.random.default_rng(SEED)
    for fn in paths.values():
        fn()
    for i in range(REPEATS):
        order = rng.permutation(list(paths)).tolist()
        runs.append(order)
        for name in order:
            output, elapsed = timed(paths[name])
            results[name].append(elapsed)
            del output
    return dict(orders=runs, seed=SEED, samples_ms=results,
                summary_ms={key: a.extrema(times) for key, times in results.items()})


def run(root):
    release, train, y, mask, test, truth = data(root)
    (x, z, fingerprint), vectors_ms = timed(representation, train, mask, test)
    if x.shape != (15000, 769) or z.shape != (4500, 769):
        raise ValueError("unexpected dimensions")
    target = np.eye(150)[y]
    x0, y0 = x[~mask], target[~mask]
    block = x[mask]
    u, v = block.toarray(), target[mask]
    positive = np.any(v != 0, axis=0)
    if int(positive.sum()) != 10:
        raise ValueError("wrong source label coverage")

    (gram, rhs), gram_ms = timed(a.moments, x, target, 1.)
    old, solve_ms = timed(a.solve, gram, rhs)
    (dgram, drhs), source_ms = timed(a.moments, u, v)
    qr, qr_ms = timed(a.qr_rows, u, v)
    paths = dict(history=lambda: a.solve(*a.moments(x0, y0, 1.)),
                 subtract=lambda: a.solve(gram-dgram, rhs-drhs),
                 block=lambda: a.remove(old, u, v),
                 qr=lambda: a.remove(old, *qr))
    timings = benchmark(paths)
    survivor_gram, survivor_rhs = a.moments(x0, y0, 1.)
    ref = a.solve(survivor_gram, survivor_rhs)
    exact = {name: a.check(fn(), ref, survivor_gram, survivor_rhs, z, truth, positive)
             for name, fn in paths.items()}
    partial = old.weights.copy()
    partial[:, positive] = ref.weights[:, positive]
    controls = {name: a.score_report(w, ref, z, truth, positive)
                for name, w in (("unchanged", old.weights), ("ten_columns", partial),
                                ("rhs_only", old.inverse @ (rhs-drhs)))}
    spectrum = np.linalg.eigvalsh(a.schur(old, u)[1])
    columns = a.column_impact(old, ref, u, v, positive)
    storage = dict(gram=gram.nbytes, rhs=rhs.nbytes, inverse=old.inverse.nbytes,
                   weights=old.weights.nbytes, survivor_csr=sc.csr_bytes(x0),
                   survivor_onehot=y0.nbytes, source_csr=sc.csr_bytes(block),
                   source_int64=y[mask].nbytes, source_dense=u.nbytes+v.nbytes,
                   source_qr=sum(f.nbytes for f in qr), source_moments=dgram.nbytes+drhs.nbytes)
    files = ("study.py", "algebra.py", "PLAN.md", "../clinc.py", "../sparse_core.py",
             "../clinc_freeze.json")
    threads = [{k: t[k] for k in ("internal_api", "num_threads", "version")}
               for t in threadpool_info()]
    if any(t["num_threads"] != 1 for t in threads):
        raise RuntimeError("multi-thread library")
    return dict(release=release, features=fingerprint, train=len(train), removed=len(u),
                test=len(test), width=u.shape[1], classes=v.shape[1],
                exact=exact, controls=controls, columns=columns, storage_bytes=storage,
                schur_spectrum=a.extrema(spectrum), timings=timings,
                preparation_ms=dict(features=vectors_ms, old_gram=gram_ms, old_solve=solve_ms,
                                    source_moments=source_ms, source_qr=qr_ms),
                sources={file: c.digest((HERE/file).read_bytes()) for file in files},
                environment=dict(python=platform.python_version(), numpy=np.__version__,
                                 scipy=scipy.__version__, sklearn=sklearn.__version__,
                                 threads=threads, os=platform.system()),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clinc_repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.clinc_repo)).decode())
