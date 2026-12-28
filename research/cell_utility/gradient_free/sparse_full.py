"""Full sparse matrix endpoints on the previous CLINC training and test panel."""
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_limits

from . import class_stream as s, clinc as c, representation as r, sparse_core as sc
from . import study_representation as study

HERE = Path(__file__).parent


def panel(root):
    old = json.loads((HERE/"class_stream_results.json").read_bytes())
    return study.prepare(root, old)


def run(root):
    chunks, test, domains, setup = panel(root)
    texts = [text for batch, _ in chunks for text in batch]
    labels = np.concatenate([y for _, y in chunks])
    output = {}
    for tag, width in (("small", 96), ("large", sc.LARGE), ("lexical", 0)):
        start = perf_counter_ns()
        vectorizer = sc.vectorizer(width)
        x = sc.features(vectorizer, texts, fit=True)
        extraction = s.elapsed(start)
        z = sc.features(vectorizer, test[0])
        vocabulary = (sum(len(k.encode()) for k in vectorizer.vocabulary_) if not width else 0)
        heads = {}
        for method in sc.METHODS:
            start = perf_counter_ns()
            stats = sc.Stats.build(x, labels, method == "diagonal")
            model = sc.Head(stats, method)
            elapsed = s.elapsed(start)
            acc = r.per_class(model.predict(z), test[1], model.ids)
            fit = sc.objective(x, labels, model) if method != "cosine" else None
            heads[method] = dict(accuracy=r.summary(acc, model.ids), classes=acc.tolist(),
                                 model_ms=elapsed, objective=fit, stats_bytes=stats.size(),
                                 model_bytes=model.storage())
        full = sc.linear_solve(x, labels, (z, test[1]), check_dense=width == 96)
        output[tag] = dict(width=x.shape[1], features_ms=extraction, matrix=sc.storage(x),
                           dictionary_key_bytes=vocabulary, heads=heads, full=full)
    return dict(setup=setup, results=output, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                sources={Path(f).name: c.digest(Path(f).read_bytes()) for f in (
                    __file__, sc.__file__, study.__file__, s.__file__, r.__file__, c.__file__)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.root)).decode())
