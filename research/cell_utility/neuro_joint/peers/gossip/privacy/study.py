"""Utility simulation on an exposed archive. No live input or private release."""
import json
from math import log1p
from pathlib import Path
import sys

import numpy as np

from ..formation.audit import enumerate_rings, prefix, selection, verify_live
from ..formation.choose import BOUNDARY, N, pack
from ..formation.run_pipes import execute
from ..study import change
from ...online import metrics
from ...runtime.worker import HEADER, check
from .optimize import CROSSED, FALLBACK, scalar, select
from .release import BUDGETS, DRAWS, SCALE, merge, query, sensitivity, simulate


def outcomes(tasks):
    ring, _ = selection(tasks)
    live = {name: execute(tasks, name) for name in ("learned", "original")}
    original, direct = verify_live(tasks, "learned", ring, live["learned"])
    verify_live(tasks, "original", ring, live["original"])
    population, _, audit = enumerate_rings(tasks, ring, live)
    check(np.isfinite(population).all(), "this comparison requires all suffix tasks")
    local = np.asarray([[metrics(prob[:, 0], y) for prob, (_, y) in zip(row, batch, strict=True)]
                        for row, batch in zip(live["learned"][0][BOUNDARY:],
                                              tasks[BOUNDARY:], strict=True)])
    table = np.concatenate([population, local[None, :]])
    check(np.allclose(original, table[audit["index"]], rtol=0, atol=1e-12), "selector reference")
    return table, dict(index=audit["index"], max_census_error=audit["max_probability_error"],
                       direct_bytes=direct["direct"], fixture_bytes=direct["fixture"])


def score(values):
    loss, hit = values.mean(axis=(0, 1))
    return dict(brier=float(loss), accuracy=float(hit))


def measurement(samples):
    return dict(brier=float(samples[:, 0].std(ddof=1) / np.sqrt(len(samples))),
                accuracy=float(samples[:, 1].std(ddof=1) / np.sqrt(len(samples))))


def evaluate(table, raw_id, q, cap, epsilon, repeats):
    packets = simulate(q, cap, epsilon, repeats)
    received = merge(packets)
    selected, scalar_resolutions = select(received)
    frequency = np.bincount(selected, minlength=FALLBACK + 1)
    expected = ((frequency / DRAWS) @ table.reshape(len(table), -1)).reshape(table.shape[1:])
    random = table[:-1].mean(axis=0)
    sources = {}
    for key, first in (("o4", 0), ("gpt", 4)):
        s = np.s_[:, first:first + 4]
        candidates = table[:, :, first:first + 4].mean(axis=(1, 2))
        sources[key] = dict(score=score(expected[s]), mcse=measurement(candidates[selected]),
                            vs_random=change(expected[s], random[s]),
                            vs_unprotected=change(expected[s], table[raw_id][s]))
    m = sensitivity(cap)
    check(8 * (repeats * (HEADER.size + 24) + HEADER.size + 2) + 44160 <= 45080, "budget")
    return dict(cap=cap, repeats=repeats, epsilon=epsilon, all_eight_epsilon=8 * epsilon,
                likelihood_log_bound=repeats * m * log1p(epsilon / (repeats * m)),
                selected_original=int(frequency[raw_id]), selected_noiseless_cap=int(
                    frequency[scalar(q.astype("<u2"))]),
                source_crossings={str(n): int(frequency[:-1][CROSSED == n].sum())
                                  for n in (2, 4, 6, 8)},
                saturation=float(((packets == 0) | (packets == SCALE)).mean()),
                fallback=int(frequency[-1]), exact_resolutions=scalar_resolutions,
                selection_bytes=N * (repeats * (HEADER.size + 24) + HEADER.size + 2),
                sources=sources, beats_random=all(d["vs_random"]["passes"] for d in sources.values()))


def experiment(tasks):
    table, audit = outcomes(tasks)
    raw_id = audit["index"]
    controls = dict(local=table[-1], random_fixed=table[:-1].mean(axis=0),
                    unprotected=table[raw_id])
    queries, settings = {}, {}
    for cap in (3, 6):
        q, observed = query(tasks[:BOUNDARY], cap)
        packet = q.astype("<u2")
        index = scalar(packet, wire=True)
        if cap == 6:
            reference = [pack(loss) for loss in prefix(tasks)]
            check(index == raw_id and [row.tobytes() for row in packet] == reference,
                  "unprotected packet drift")
        controls["no_noise_cap_" + str(cap)] = table[index]
        queries[cap] = q
        settings[str(cap)] = dict(sensitivity=sensitivity(cap), trimmed=observed,
                                  no_noise_index=index,
                                  crossed=None if index == FALLBACK else int(CROSSED[index]))
    ref = {name: {source: score(values[:, offset:offset + 4])
                  for source, offset in (("o4", 0), ("gpt", 4))}
           for name, values in controls.items()}
    conditions = [evaluate(table, raw_id, queries[c], c, e, r)
                  for c in (3, 6) for e in BUDGETS for r in (1, 2)]
    return dict(prefix=BOUNDARY, suffix=len(tasks) - BOUNDARY, settings=settings,
                primary_pass=conditions[0]["beats_random"], controls=ref,
                audit=audit, draws=DRAWS, simulations=conditions)


def run(chain, hepta, compiler, train, target, binaries):
    from ...study import fit, stream
    maps, heads, _ = fit(chain, hepta, compiler, train, binaries)
    roster, a = stream(target, "o4", binaries, maps, heads)
    other, b = stream(target, "gpt", binaries, maps, heads)
    check(roster == other and len(roster) == 114, "roster")
    return experiment([x + y for x, y in zip(a, b, strict=True)])


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=2, sort_keys=True, allow_nan=False))
