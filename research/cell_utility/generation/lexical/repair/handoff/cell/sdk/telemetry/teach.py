"""All splits depend on the published task roster, not the holdout event counts."""
from collections import Counter
from . import corpus
from .model import CELLS, SIZE, pack

SOURCES = ("L", "LL", "LA", "LAB", "LBA", "A", "AB")


def length(episode):
    return sum(map(len, episode))


def aggregates(data, key, source, clip=False):
    a, b = corpus.remote(key)
    selected = corpus.select(key, source)
    counts = {peer: [0]*CELLS for peer in sorted(set(selected))}
    detail = {peer: Counter() for peer in counts}
    for row, peer in enumerate(selected):
        stats = detail[peer]
        stats["tasks"] += 1
        for i, trial in enumerate(data[peer][row]):
            cap = min(length(data[k][row][i]) for k in (key, a, b)) if clip else length(trial)
            stats.update(trials=1, events=cap)
            remaining = cap
            for batch in trial:
                for method, symbol in batch:
                    if remaining:
                        counts[peer][method*SIZE+symbol] += 1
                        remaining -= 1
    pooled = tuple(map(sum, zip(*counts.values())))
    outside = [tuple(v) for peer, v in counts.items() if peer != key]
    local = tuple(counts.get(key, [0]*CELLS))
    return local, outside, pooled, detail


def train(data, audit):
    result = {}
    for key in data:
        record = {}
        for source in SOURCES:
            _, outside, pooled, detail = aggregates(data, key, source)
            record[source] = dict(detail=detail, events=sum(pooled), remote_sizes=[len(pack(c)) for c in outside],
                                  pooled_size=len(pack(pooled)), matched=sum(aggregates(data, key, source, True)[2]))
        result[key] = record
    return dict(archives=audit, sources=result)
