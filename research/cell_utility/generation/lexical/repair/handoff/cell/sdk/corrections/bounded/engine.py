"""Packet scheduling never changes the order of predictions, labels or model updates."""
from collections import Counter
from zlib import crc32

from ...telemetry.model import Predict
from ..codec import pack
from ..online import seed, prefer, context, commit
from .bits import Decode, arithmetic

SCHEDULE = ("task", "batch", "trial", "archive")
RULES = ("raw", "D", "KT", "KTLL", "aKT", "aKTLL")


def divide(records, mode):
    assert mode in SCHEDULE
    group = []
    for task in records:
        for trial in task:
            for i, batch in enumerate(trial):
                group.append((i == 0, batch))
                if mode == "batch":
                    yield group
                    group = []
            if mode == "trial":
                yield group
                group = []
        if mode == "task":
            yield group
            group = []
    if mode == "archive":
        yield group


class Student:
    def __init__(self, rule, prior):
        assert rule in RULES and rule.endswith("LL") == bool(prior)
        self.rule = rule
        self.kt = Predict("history", prior) if "KT" in rule else None
        self.state, self.history = seed([]), {}
        self.count = Counter(events=0, errors=0, wrong=0, packets=0, payload=0, empty=0, bits=0, ceiling=0, direct=0, pad=0)
        self.truth = self.predictions = self.largest = 0

    def play(self, group, read=None):
        n = sum(len(b) for _, b in group)
        interval = self.rule.startswith("a")
        dec = Decode(read, n, interval) if read else None
        guesses, values, masses = bytearray(), bytearray(), []
        for first, batch in group:
            if first:
                self.history.clear()
                if self.kt:
                    self.kt.last.clear()
            methods = tuple(m for m, _ in batch)
            keys = context(methods, self.history)
            if self.kt:
                mass = tuple(self.kt.forecast(m) for m in methods)
                predictions = tuple(prefer(row) for row in mass)
                masses.extend(mass)
            else:
                mass = [None]*len(batch)
                predictions = tuple(prefer(self.state[7*k:7*k+7]) for k in keys)
            actual = (tuple(dec.next(p, q) for p, q in zip(predictions, mass, strict=True)) if dec else
                      tuple(y for _, y in batch))
            if self.kt:
                self.kt.update(tuple(zip(methods, actual, strict=True)))
            elif self.rule == "D":
                for key, x, y in zip(keys, predictions, actual, strict=True):
                    if x != y:
                        self.state[7*key+x] -= 1
                        self.state[7*key+y] += 1
                commit(self.history, methods, actual)
            guesses.extend(predictions)
            values.extend(actual)
        data, info = arithmetic(values, masses) if interval else pack(values, guesses, self.rule == "raw")
        if dec:
            dec.stream.finish()
            assert dec.stream.used == info["bits"] and dec.stream.bytes == data
        self.count.update(info)
        self.count.update(events=n, errors=values.count(0), wrong=sum(p != y for p, y in zip(guesses, values)),
                          packets=1, payload=len(data), empty=int(not n))
        self.truth = crc32(values, self.truth)
        self.predictions = crc32(guesses, self.predictions)
        self.largest = max(self.largest, len(data))
        return data

    def check(self):
        return self.count["events"], self.count["errors"], self.count["wrong"], self.truth, self.predictions
