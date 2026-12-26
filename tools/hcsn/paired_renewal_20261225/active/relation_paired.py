"""Match training-only and query work, rotate solvers, retain all paired timings."""

from pathlib import Path
import sys
import json
import numpy as np
import torch
from scipy import sparse

from phase_words import features, lookup
from relation_data import Corpus
from relation_select import sha
from vocab_model import timer
from external_suite import atomic
from relation_fit import unique, ridge, adam

METHODS = ("ridge", "adam", "ce")


def run(folder, path, out):
    torch.set_num_threads(1)
    setup = {}
    with timer(setup, "both_splits"):
        c = Corpus(folder, path)
    with timer(setup, "codes"):
        book, _ = lookup()
    prev = json.loads(Path("relation_fit.json").read_text())
    result = dict(
        source={
            p: sha(p)
            for p in [
                "relation_fit.json",
                "relation_paired.py",
                "relation_data.py",
                "phase_words.py",
                "relation_fit.py",
            ]
        },
        setup=setup,
        splits={},
    )
    for mode in ["full", "half"]:
        train, labels, seen = c.sample(mode)
        with timer(setup, mode + "_group"):
            pick, Y = unique(train, labels, len(c.classes))
        # Separate extraction costs. The repeated fit with no tests has identical IDF.
        with timer(setup, mode + "_train_only"):
            tmp, zero, _ = features(train, [], book, "directed")
        with timer(setup, mode + "_train_queries"):
            f, z, _ = features(train, c.test, book, "directed")
        assert (tmp - f).nnz == 0 and sparse.issparse(z) and zero.shape[0] == 0
        x = tmp[pick]
        rows = []
        result["splits"][mode] = rows
        for j in range(10):
            order = METHODS[j % 3 :] + METHODS[: j % 3]
            if j % 2:
                order = order[::-1]
            times = {}
            for k in order:
                with timer(times, k):
                    weights = ridge(x, Y) if k == "ridge" else adam(x, Y, k == "ce")
                with timer(times, k + "_apply"):
                    s = z @ weights
                    guess = s.argmax(-1)
                    guess[np.ptp(s, axis=1) == 0] = -1
                    trigger = c.route(guess)
                assert (
                    c.measure(trigger, seen)
                    == prev["modes"][mode]["arms"]["directed_" + k]
                )
            if j > 0:
                rows.append(dict(order=list(order), clocks=times))
            atomic(out, result)
            print(mode, j, [round(times[k]["cpu"], 4) for k in METHODS], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
