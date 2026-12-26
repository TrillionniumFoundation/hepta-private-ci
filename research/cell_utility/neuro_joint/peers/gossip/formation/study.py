"""One chronological split with a packet-only selector and a frozen suffix graph."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from .audit import enumerate_rings, selection, verify_live
from .choose import BOUNDARY
from .run_pipes import execute
from ..study import change
from ...runtime.worker import check


def score(s):
    a, b = np.nanmean(s, axis=(0, 1))
    return dict(brier=float(a), accuracy=float(b))


def compare(records, population):
    result = {}
    for start, source in ((0, "o4"), (4, "gpt")):
        mask = np.s_[:, start:start + 4]
        subset = {name: array[mask] for name, array in records.items()}
        measured = {name: score(x) for name, x in subset.items()}
        delta = {name: change(subset["learned"], x) for name, x in subset.items()
                 if name != "learned"}
        rings = np.nanmean(population[:, :, start:start + 4], axis=(1, 2))
        local = np.array(list(measured["learned"].values()))
        ranks = dict(lower_brier=int((rings[:, 0] < local[0] - 1e-12).sum()),
                     higher_accuracy=int((rings[:, 1] > local[1] + 1e-12).sum()),
                     both=int(((rings[:, 0] < local[0] - 1e-12) &
                               (rings[:, 1] > local[1] + 1e-12)).sum()))
        result[source] = dict(metrics=measured, learned_minus=delta, census_better=ranks,
                              passes=all(entry["passes"] for entry in delta.values()))
    return result


def experiment(tasks):
    live = {}
    for policy in ("learned", "original", "periodic", "self"):
        start = perf_counter()
        live[policy] = execute(tasks, policy)
        print(f"{policy} {perf_counter() - start:.3f}s", file=sys.stderr)
    # All subsequent checks are evaluation only. The client processes are gone.
    ring, info = selection(tasks)
    stats, records = {}, {}
    for policy, output in live.items():
        records[policy], stats[policy] = verify_live(tasks, policy, ring, output)
    flipped = [batch if t < BOUNDARY else [(x, 1 - y) for x, y in batch]
               for t, batch in enumerate(tasks)]
    altered = execute(flipped, "learned")
    _, altered_stats = verify_live(flipped, "learned", ring, altered)
    check(np.array_equal(live["learned"][1], altered[1]) and
          all(np.array_equal(a, b) for x, y in zip(live["learned"][0][:BOUNDARY + 1],
                                                   altered[0][:BOUNDARY + 1], strict=True)
              for a, b in zip(x, y, strict=True)), "suffix changed selection or prior decisions")
    population, matched, audit = enumerate_rings(tasks, ring, live)
    for index, policies in matched.items():
        for policy in policies:
            check(np.allclose(population[index], records[policy], atol=1e-12, rtol=0, equal_nan=True),
                  "census scores")
    # Expected score of drawing one fixed ring, not the score of averaged probabilities.
    records["random_fixed"] = population.mean(axis=0)
    sources = compare(records, population)
    return dict(prefix_tasks=BOUNDARY, suffix_tasks=len(tasks) - BOUNDARY,
                suffix_rows=sum(len(x) for batch in tasks[BOUNDARY:] for x, _ in batch),
                learned_ring=ring, choice=info, audit=audit, runs=stats, sources=sources,
                passes=all(x["passes"] for x in sources.values()),
                flipped_suffix=dict(same_ring=True, same_first_receipts=True,
                                    audit_exchange=altered_stats["exchange"]))


def run(chain, hepta, compiler, train, target, binaries):
    from ...study import fit, stream
    maps, heads, _ = fit(chain, hepta, compiler, train, binaries)
    roster, a = stream(target, "o4", binaries, maps, heads)
    other, b = stream(target, "gpt", binaries, maps, heads)
    check(roster == other and len(roster) == 114, "roster")
    return experiment([x + y for x, y in zip(a, b, strict=True)])


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2, allow_nan=False))
