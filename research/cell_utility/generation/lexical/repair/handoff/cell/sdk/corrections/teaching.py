"""Only the 74-task training partition is eligible here."""
from collections import Counter
from pathlib import Path

from ..alerts.data import configuration, matched, reduce_trial
from ..telemetry import corpus, teach
from .online import MODES, TRAINED, winners

HERE = Path(__file__).resolve().parent
SHARDS = ((0, 18), (18, 27), (27, 37))


def source(key, mode):
    a, b = corpus.remote(key)
    pair = matched(key)
    return dict(static=(key, key, key), LL=(key, key, key), LA=(key, a, a), LAB=(key, a, b),
                LBA=(key, b, a), LP=(key, pair, pair), P=(pair, pair, pair))[mode]


def pooled(stream):
    counts = Counter((m, y) for task in stream for trial in task for batch in trial for m, y in batch)
    return tuple(counts[m, y] for m in range(14) for y in range(7))


def matched_trial(data, keys, teacher, task, trial):
    limit = min(teach.length(data[k][task][trial]) for k in keys)
    return reduce_trial(data[teacher][task][trial], limit)


def request_mode(mode, local, peer):
    if mode in ("LP", "P") and (local not in range(8) or local != peer):
        return "unknown"
    return mode


def lessons(data, codes, key, name, clip=False):
    mode = request_mode(name, codes[key], codes[matched(key)])
    details = dict(mode=mode, prior=None, versions=[255] if mode == "unknown" else [],
                   foreign=[], rows=[], events=0)
    if mode == "KTLL":
        details["prior"] = pooled(data[key])
        details["events"] = sum(details["prior"])
    if mode not in TRAINED:
        return details
    peers = set((key, *corpus.remote(key), matched(key)))
    if mode in ("P", "LP"):
        details["versions"] = [codes[key], codes[matched(key)]]
    for owner, (a, b) in zip(source(key, mode), SHARDS, strict=True):
        if clip:
            shard = tuple(tuple(matched_trial(data, peers, owner, t, trial) for trial in range(4))
                          for t in range(a, b))
        else:
            shard = data[owner][a:b]
        assert len(shard) == b-a
        details["foreign"].append(int(owner != key))
        details["rows"].append(winners(shard))
        details["events"] += sum(teach.length(trial) for task in shard for trial in task)
    return details


def freeze(data, codes):
    lock = {}
    for key in data:
        assert len(data[key]) == 37 and codes[key] == codes[matched(key)] != 255
        totals = {}
        for name in MODES:
            parts = lessons(data, codes, key, name)
            totals[name] = dict(events=parts["events"], remote=sum(parts["foreign"]),
                                ballots=len(parts["rows"]), metadata=len(parts["versions"]))
            if name in TRAINED:
                totals[name]["clipped"] = lessons(data, codes, key, name, True)["events"]
        assert len({totals[k]["clipped"] for k in TRAINED}) == 1
        lock[key] = dict(role=codes[key], costs=totals)
    return lock


def load(repo):
    corpus_train, _ = corpus.load(repo, True)
    assert all(len(rows) == 74 for rows in corpus_train.values())
    data, dev = ({k: v[:37] for k, v in corpus_train.items()}, {k: v[37:] for k, v in corpus_train.items()})
    codes = configuration(repo)
    return data, dev, codes, freeze(data, codes)
