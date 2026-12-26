"""Small signed mistake table. Return symbols and predictions never leave local replay."""
from array import array
from collections import Counter, defaultdict
from math import isqrt
import struct
import zlib

from ..telemetry.coder import fixed, unfixed
from ..telemetry.model import Predict
from .codec import instructions, restore, pack

ROWS = 14*8
BLANK = 7
CLASSES = (1, 2, 3, 4, 5, 6, 0)
TRAINED = ("static", "LL", "LA", "LAB", "LBA", "P", "LP")
MODES = ("raw", "repeat", "count", "KT", "KTLL", "D", *TRAINED, "unknown")
DIRECT = ("D", "unknown", "late", "LL", "LA", "LAB", "LBA", "P", "LP")


def prefer(values):
    return max(CLASSES, key=values.__getitem__)


def context(methods, history):
    return tuple(8*m+history.get(m, BLANK) for m in methods)


def commit(history, methods, labels):
    current = defaultdict(Counter)
    for m, y in zip(methods, labels, strict=True):
        current[m][y] += 1
    for m, counts in current.items():
        history[m] = min(counts, key=lambda y: (-counts[y], y))


def histogram(tasks):
    table = defaultdict(Counter)
    for task in tasks:
        for trial in task:
            history = {}
            for batch in trial:
                methods, labels = zip(*batch)
                for key, y in zip(context(methods, history), labels, strict=True):
                    table[key][y] += 1
                commit(history, methods, labels)
    return table


def winners(tasks):
    table = histogram(tasks)
    return fixed([prefer(table[k]) if k in table else BLANK for k in range(ROWS)])


def seed(rows):
    score = array("i", [0]*(ROWS*7))
    if rows:
        assert len(rows) == 3 and all(len(row) == 42 for row in rows)
        for k, ballots in enumerate(zip(*(unfixed(row, ROWS) for row in rows))):
            counts = Counter(y for y in ballots if y != BLANK)
            if counts:
                top = max(counts, key=counts.get)  # Counter preserves first insertion
                score[7*k+top] = 1
    return score


def bound(summary, clashes, initial):
    """Uniform per-stream integer mistake bound, allowing stale within-update scores."""
    active = len(summary)
    total = sum(row.total() for row in summary.values())
    loss = sum(row.total()-max(row.values()) for row in summary.values())
    anchor = sum(initial[7*k+prefer(row)] for k, row in summary.items())
    norm = sum(v*v for v in initial)
    b = 2*loss-anchor
    top = b+active+isqrt(active*(active+2*b+norm+2*clashes))
    return dict(oracle_loss=loss, active=active, pairs=clashes, anchor=anchor,
                squared_norm=norm, upper=min(total, top))


def score(labels, guesses):
    return dict(events=len(labels), errors=labels.count(0), missed=sum(y == 0 and p != 0 for y, p in zip(labels, guesses)),
                false=sum(y != 0 and p == 0 for y, p in zip(labels, guesses)),
                wrong=sum(y != p for y, p in zip(labels, guesses, strict=True)))


def signature(table):
    return zlib.crc32(struct.pack(">"+"i"*len(table), *table))


def run(tasks, mode, rows=(), prior=None, packets=None, flip=False):
    model = Predict("history", prior) if mode in ("KT", "KTLL") else None
    initial = seed(rows)
    state = array("i", initial)
    total = Counter()
    log, sent, truth, predictions = [], [], bytearray(), bytearray()
    active = defaultdict(Counter)
    clashes = 0
    for i, task in enumerate(tasks):
        changes, stale = Counter(), Counter()
        size = sum(len(g) for trial in task for g in trial)
        operations = instructions(packets[i], size) if packets is not None else None
        labels, guesses = bytearray(), bytearray()
        if model is not None and flip:
            raise ValueError("legacy model retains request order")

        def apply():
            nonlocal clashes
            for pos, v in changes.items():
                state[pos] += v
            clashes += sum(n*(n-1) for n in stale.values())
            stale.clear()
            changes.clear()

        for trial in task:
            past = {}
            if model is not None:
                model.last.clear()
            for original in trial:
                group = original[::-1] if flip else original
                methods = tuple(m for m, _ in group)
                keys = context(methods, past)
                if model is not None:
                    predicted = tuple(prefer(model.forecast(m)) for m in methods)
                elif mode == "repeat":
                    predicted = tuple(past.get(m, 1) for m in methods)
                else:
                    predicted = tuple(prefer(state[7*k:7*k+7]) for k in keys)
                if operations is None:
                    actual = tuple(y for m, y in group)
                else:
                    actual = tuple(restore(operations[len(labels)+j], p) for j, p in enumerate(predicted))
                if model is not None:
                    model.update(tuple(zip(methods, actual, strict=True)))
                for key, p, y in zip(keys, predicted, actual, strict=True):
                    active[key][y] += 1
                    stale[key] += 1
                    if mode == "count":
                        changes[7*key+y] += 1
                    if mode in DIRECT and p != y:
                        changes[7*key+p] -= 1
                        changes[7*key+y] += 1
                commit(past, methods, actual)
                if mode != "late":
                    apply()
                labels.extend(actual)
                guesses.extend(predicted)
        apply()
        packet, stats = pack(labels, guesses, mode == "raw")
        if packets is not None:
            assert packets[i] == packet
        sent.append(packet)
        row = score(labels, guesses)
        log.append(row)
        truth.extend(labels)
        predictions.extend(guesses)
        total.update(row)
        total.update(stats)
        total.update(payload=len(packet), tasks=1)
    output = dict(total)
    if mode in DIRECT:
        output.update(bound(active, clashes, initial))
        assert total["wrong"] <= output["upper"]
    rates = [x["wrong"]/x["events"] for x in log if x["events"]]
    output["nonempty_tasks"] = len(rates)
    output["macro"] = round(sum(rates)/len(rates), 10) if rates else None
    return output, sent, truth, predictions, signature(state), log
