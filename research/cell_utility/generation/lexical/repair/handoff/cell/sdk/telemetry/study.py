"""Training-first local replay and independent decoding. Only aggregate reports are written."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys
from time import perf_counter_ns, process_time_ns
import zlib

from . import corpus
from .coder import fixed, unfixed
from .model import directory, requests, labels_for, replay, static_bounds
from .teach import SOURCES, train, aggregates
from .wire import consumer, transmit, check

HERE = Path(__file__).resolve().parent
RULES = dict(global_KT=("global", None), method=("method", None), repeat=("repeat", None),
             online=("history", None), mixed=("mix", None), static=("static", "LL"),
             mixed_LL=("mix", "LL"), mixed_LAB=("mix", "LAB"))
RULES.update({k: ("history", k) for k in SOURCES})
SUBSET = ("online", "LL", "LAB", "LBA")


def clock():
    return perf_counter_ns(), process_time_ns()


def elapsed(start):
    current = clock()
    return dict(wall_ns=current[0]-start[0], host_cpu_ns=current[1]-start[1])


def evaluate(training, key, records, send):
    manifest = directory(records)
    shape = tuple(requests(manifest))
    values = labels_for(records)
    report = dict(events=len(values), errors=values.count(0), directory=send(b"D", manifest),
                  entropy=static_bounds(records), models={})
    report["histogram"] = send(b"A", struct.pack(">7I", *(values.count(i) for i in range(7))))
    for label in ("fixed", "zlib"):
        if label == "fixed":
            result = fixed(values)
            check(unfixed(result, len(values)) == values)
        else:
            result = zlib.compress(values, 9)
            check(zlib.decompress(result) == values)
        report[label] = transmit(send, label, result, values, {}, None)
    for label, (mode, source) in RULES.items():
        teachers = aggregates(training, key, source) if source else None
        prior = teachers[2] if teachers else None
        raw, stats = replay(records, mode, prior)
        # Independent pre-delivery reconstruction checks every emitted symbol.
        decoded, verification = replay(shape, mode, prior, raw)
        check(values == decoded and verification == stats)
        stats["bytes"] = transmit(send, mode, raw, values, stats, teachers)
        report["models"][label] = stats
    return report


def filter_all(training, scoring, mode, reverse=False):
    table, other = {}, {}
    removed = Counter()
    order = list(training)
    if reverse:
        order.reverse()
    seen = set()
    per_archive = {k: set() for k in order}
    for source, outcome in ((training, table), (scoring, other)):
        for key in order:
            match = seen if mode == "cross" else per_archive[key]
            groups, cost = corpus.compact(source[key], match, mode)
            outcome[key] = groups
            stage = "train" if outcome is table else "score"
            removed[stage] += cost["removed"]
            if key in corpus.PRIMARY:
                removed[stage+"_primary"] += cost["removed"]
    return table, other, removed


def sensitivity(training, scoring, label):
    part = {}
    if label in ("matched", "reversed"):
        teach, test, removed = training, scoring, {}
    else:
        teach, test, removed = filter_all(training, scoring, "cross" if label.startswith("cross") else label,
                                           label == "cross_reverse")
    for key in corpus.PRIMARY:
        stream = tuple(reversed(test[key])) if label == "reversed" else test[key]
        row = {}
        for method in SUBSET:
            source = RULES[method][1]
            prior = aggregates(teach, key, source, clip=label == "matched")[2] if source else None
            data, metrics = replay(stream, "history", prior)
            row[method] = dict(training=sum(prior) if prior else 0, length=len(data), **metrics)
        part[key] = row
    return dict(removed=removed, result=part)


def study(repo, stage):
    check(stage in ("train", "test"))
    start = clock()
    teaching, audit = corpus.load(repo, True)
    fixed_training = train(teaching, audit)
    timing = dict(train=elapsed(start))
    if stage == "train":
        return fixed_training, timing
    check(fixed_training == json.loads((HERE/"lock.json").read_text()))
    t = clock()
    scoring, audit = corpus.load(repo, False)
    timing["test_projection"] = elapsed(t)
    t = clock()
    with consumer() as send:
        scores = {key: evaluate(teaching, key, data, send) for key, data in scoring.items()}
    timing["encode_upload_decode"] = elapsed(t)
    t = clock()
    other = {k: sensitivity(teaching, scoring, k)
             for k in ("matched", "reversed", "task", "archive", "cross", "cross_reverse")}
    timing["secondary"] = elapsed(t)
    timing["total"] = elapsed(start)
    return dict(audit=audit, targets=scores, sensitivity=other), timing


if __name__ == "__main__":
    report, timing = study(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(report, sort_keys=True, indent=2))
    print(json.dumps(timing, sort_keys=True, indent=2), file=sys.stderr)
