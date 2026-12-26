"""Rebuild pinned native inputs once, then compare in a fresh eight-worker run per arm."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..online import ARMS, metrics, play, soft, sparse, summarize
from .pipes import execute
from .worker import F64, K, N, PERIOD, check


def error(actual, expected):
    a, b = np.asarray(actual), np.asarray(expected)
    check(a.shape == b.shape and np.allclose(a, b, equal_nan=True, rtol=0, atol=1e-12),
          "numerical mismatch")
    return float(np.max(np.abs(a - b), initial=0, where=np.isfinite(a)))


def flatten(rows):
    return np.concatenate([x for row in rows for x in row])


def reference(tasks, faults):
    # Independent schedule from the planned block numbers, no sent-packet log.
    active = np.ones((len(tasks), N), dtype=bool)
    if faults:
        for t in range(PERIOD, len(tasks)):
            block = t // PERIOD
            broken = range(N) if block in (5, 6) else range(block, block + (2 if block == 1 else 3))
            active[t, [i % N for i in broken]] = False
    stats = np.full((len(tasks), N, 5, 2), np.nan)
    labels = np.zeros((N, K))
    links = np.zeros((N, N))
    expected, snapshots = [], {}
    for t, batch in enumerate(tasks):
        local = soft(labels)
        if t % PERIOD == 0:
            bank = local.copy()
            if t:
                for i in range(N):
                    snapshots[t, i] = bank[i]
        peers = soft(links)
        group = []
        for i, (x, y) in enumerate(batch):
            own = x @ local[i]
            if active[t, i]:
                mapping = bank.copy()
                mapping[i] = local[i]
                candidates = x @ mapping.T
                pair = sparse(peers[i], i)[0]
                outcomes = [x[:, 0], own, candidates.mean(axis=1),
                            candidates @ peers[i], candidates @ pair]
                if len(y):
                    links[i] += ((candidates - y[:, None])**2).mean(axis=0)
            else:
                outcomes = [x[:, 0]] + [own] * 4
            group.append(outcomes[3])
            if len(y):
                labels[i] += ((x - y[:, None])**2).mean(axis=0)
                stats[t, i] = [metrics(f, y) for f in outcomes]
        expected.append(group)
    return stats, expected, active, soft(links), snapshots


def compare(tasks, run, faults, archive=None):
    info, scores, probs, available, links, packets = run
    stats, expected, mask, final, snapshots = reference(tasks, faults)
    check(np.array_equal(available, mask) and snapshots.keys() == packets.keys(), "availability")
    errors = dict(
        scores=error(scores, stats), linked=error(flatten(probs), flatten(expected)),
        links=error(links, final),
        uploads=max((error(np.frombuffer(v, dtype=F64), snapshots[k])
                     for k, v in packets.items()), default=0))
    frozen, baseline, original = play(tasks, PERIOD, trace=True)
    errors["self_vs_original"] = error(scores[:, :, 1], baseline[:, :, 1])
    if not faults:
        errors.update(original_scores=error(scores, baseline),
                      original_linked=error(flatten(probs), flatten(original)),
                      original_links=error(links, frozen["final"]))
        check(info["operations"]["U"]["payload"] == frozen["payload_bytes"] and
              info["operations"]["M"]["payload"] == frozen["point_to_point_bytes"], "budget")
    counts = np.array([[len(x) for x, _ in batch] for batch in tasks])
    info.update(max_error=errors, decisions=int(counts.sum()),
                missing=int((counts == 0).sum()), local_decisions=int(counts[~mask].sum()),
                local_nonempty=int(((counts > 0) & ~mask).sum()),
                fallback_blocks=int((~mask[PERIOD::PERIOD]).sum()),
                rejoin_blocks=int((mask[1:] & ~mask[:-1]).sum()),
                relayed_snapshots=info["operations"]["M"]["frames"])
    sources = {}
    for teacher, offset in (("o4", 0), ("gpt", 4)):
        stream = scores[:, offset:offset + 4]
        before = baseline[:, offset:offset + 4]
        report = summarize(stream)
        linked = ARMS.index("linked")
        change = stream[:, :, linked, 0] - before[:, :, linked, 0]
        affected = ~mask[:, offset:offset + 4]
        report.update(linked_brier_delta_from_clean=float(np.nanmean(change)),
                      local_nonempty=int((affected & np.isfinite(change)).sum()))
        if not faults and archive is not None:
            old = archive["sources"][teacher]
            errors[teacher + "_published"] = max(
                error([report[a]["brier"], report[a]["accuracy"]],
                      [old[a]["brier"], old[a]["accuracy"]]) for a in ARMS)
            check(old["passes"] == report["passes"], "decision drift")
            errors["published_final"] = error(links, archive["traces"]["final"])
        sources[teacher] = report
    info["sources"] = sources
    return info


def run(chain, hepta, compiler, train, target, binaries):
    from ..study import fit, stream
    start = perf_counter()
    maps, heads, _ = fit(chain, hepta, compiler, train, binaries)
    roster, o4 = stream(target, "o4", binaries, maps, heads)
    other, gpt = stream(target, "gpt", binaries, maps, heads)
    check(roster == other, "roster")
    tasks = [a + b for a, b in zip(o4, gpt, strict=True)]
    print(f"native preparation {perf_counter() - start:.3f}s", file=sys.stderr)
    runs = {}
    for name, faults in (("clean", False), ("faults", True)):
        start = perf_counter()
        runs[name] = execute(tasks, faults)
        print(f"{name} including startup {perf_counter() - start:.3f}s", file=sys.stderr)
    archived = json.loads(Path(__file__).parents[1].joinpath("results.json").read_bytes())
    check(archived["order"] == ["raw", *maps], "variant order")
    output = dict(clean=compare(tasks, runs["clean"], False, archived["conditions"]["8"]),
                  faults=compare(tasks, runs["faults"], True))
    check(archived["label_count"] == output["clean"]["decisions"], "coverage")
    return output


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), indent=2, sort_keys=True, allow_nan=False))
