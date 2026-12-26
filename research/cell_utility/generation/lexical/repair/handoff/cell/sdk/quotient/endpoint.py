"""Local aggregate receiver. Test references open only after streaming and batch checks."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from .......data import require
from ..cachebit.endpoint import trial
from ..cachebit.meter import SCOPE, projection
from ..cachebit.runner import DONE
from ..observation.endpoint import total, paired
from ..observation.fixture import Fixtures
from ..observation.model import BIND, DETAILS, MENU, NTEST
from .codec import ARMS, MAPS, STREAMS, REASONS, binary, pack, unpack_map, token, encode


def transaction(site, cache, kind, table, reason, receive, send):
    site.start()
    word = None
    approval = [] if kind == "deny" else [BIND, DETAILS]
    for step in approval:
        require(receive(1) == bytes([step]), "single approved step")
        if step == BIND:
            require(site.observe(BIND, "D") == 0, "one identified synthetic line")
            send(bytes([0]))
            continue
        data = site.site.tools.get_details_by_id(site.binding.line)
        require(cache.valid(site.owner, site.binding.line, data.plan_id, SCOPE), "current tariff")
        if kind == "ur":
            # No projection of S and no read of the status attribute in this observer.
            u = int(data.data_used_gb >= cache.limit+data.data_refueling_gb)
            word = binary(u | (int(data.roaming_enabled) << 1), 2)
        else:
            x = projection(data, cache.limit)
            word = binary(x, 3) if kind == "raw" else encode(table, kind, reason, x)
        send(bytes([token(kind, word)]))
    require(receive(3) == bytes([DONE, len(approval), int(kind == "deny")]), "one outcome receipt")
    site.unchanged()
    y, = receive(1)
    require(y in MENU, "public method menu")
    send(b"K")
    return y, word


def run(repo, receive, send):
    clocks, fees = Counter(), Counter()
    a = wall()
    train = Fixtures(repo, "train")
    _, first = train.sample(train.items[0])
    clocks["train_inputs_ns"] = wall()-a
    send(b"T")
    _, opening = trial(first, "setup", None, receive, send, fees, clocks)
    cache = opening.cache
    require(cache is not None, "offline authorized cache")
    send(b"K")
    for item in train.items:
        r, site = train.sample(item)
        send(bytes([r]))
        x, _ = trial(site, "full", cache, receive, send, fees, clocks)
        require(0 <= x < 8, "training observation")
        send(bytes([train.label(item)]))
    maps = {}
    for name in MAPS:
        size, = receive(1)
        maps[name] = unpack_map(name, receive(size))
    send(bytes([fees["setup"], fees["full"]]))
    if receive(1) != b"A":
        return dict(clock=clocks, summary={})

    a = wall()
    test = Fixtures(repo, "test")
    clocks["test_inputs_ns"] = wall()-a
    send(b"R")
    strings, predictions = defaultdict(list), defaultdict(list)
    contexts = []
    for item in test.items:
        r, site = test.sample(item)
        require(r in REASONS, "known public reason")
        contexts.append(r)
        send(bytes([r]))
        for kind in ARMS:
            if kind in ("blind", "raw", "ur", "deny"):
                visible = None
            else:
                visible = r
            y, word = transaction(site, cache, kind, maps.get(kind), visible, receive, send)
            predictions[kind].append(y)
            if word is not None:
                strings[kind].append(word)
    require(all(len(v) == NTEST for v in predictions.values()), "all committed")
    # A second, explicitly offline transmission only. Identical committed inputs.
    t = wall()
    strings["reason"] = [binary(r-1, 2) for r in contexts]
    batches = {}
    for k in ("reason", *STREAMS):
        source = "".join(strings[k])
        raw = pack(source)
        send(len(raw).to_bytes(2, "big")+raw)
        batches[k] = dict(bits=len(source), payload=len(raw), frame=len(raw)+2)
    require(receive(1) == b"K", "batch decoder matched online")
    clocks["batch_ns"] = wall()-t
    labels = [test.label(t) for t in test.items]
    totals = {k: total(labels, z) for k, z in predictions.items()}
    gains = {k: paired(labels, z, predictions["raw"]) for k, z in predictions.items()}
    identical = {k: sum(i == j for i, j in zip(z, predictions["raw"], strict=True))
                 for k, z in predictions.items()}
    result = dict(totals=totals, vs_raw=gains, identical=identical, batches=batches,
                  unchanged=NTEST*len(ARMS))
    return dict(clock=clocks, summary=result)


def main(repo):
    def receive(n):
        raw = sys.stdin.buffer.read(n)
        require(len(raw) == n, "complete local record")
        return raw

    def send(raw):
        require(sys.stdout.buffer.write(raw) == len(raw), "local response")
        sys.stdout.buffer.flush()
    report = run(repo, receive, send)
    send(json.dumps(report, sort_keys=True, separators=(",", ":")).encode("ascii"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
