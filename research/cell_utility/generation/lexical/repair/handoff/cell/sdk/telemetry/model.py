"""Sequential symbol scores. Forecast the entire concurrent batch before observing any outcome."""
from collections import defaultdict
from math import log2
import struct
import zlib

from .coder import BASE, SIZE, Stream, distribution

WIDTH = 14
CELLS = WIDTH*SIZE
FORMAT = struct.Struct("<"+"H"*CELLS)


def pack(counts):
    return zlib.compress(FORMAT.pack(*counts), 9)


def unpack(raw):
    return FORMAT.unpack(zlib.decompress(raw))


def labels_for(records):
    return bytes(y for task in records for trial in task for group in trial for _, y in group)


def directory(records):
    stream = bytearray()
    for task in records:
        for trial in task:
            for group in trial:
                for i, (method, _) in enumerate(group):
                    stream.append(method+16*int(i == 0))
            stream.append(254)
        stream.append(255)
    return zlib.compress(stream, 9)


def requests(raw):
    task, trial, group = [], [], []
    for byte in zlib.decompress(raw):
        if byte == 255:
            yield task
            task = []
        elif byte == 254:
            if group:
                trial.append(group)
                group = []
            task.append(trial)
            trial = []
        else:
            if byte >= 16 and group:
                trial.append(group)
                group = []
            group.append((byte & 15, None))


def windows(counts):
    return [counts[i:i+SIZE] for i in range(0, CELLS, SIZE)]


def zero():
    return [0]*SIZE


def half(c):
    return [1+2*x for x in c]


def shrink(c, prior, weight=8):
    """Use an effective sample size of eight, without intermediate rounding."""
    n = sum(prior)
    return [n*x+weight*w for x, w in zip(c, prior)]


class Predict:
    def __init__(self, mode, table):
        self.mode = mode
        self.table = windows(table) if table else None
        self.counts = defaultdict(zero)
        self.values = defaultdict(zero)
        self.all = zero()
        self.last = {}
        self.posterior = [1, 1, 1]
        self.pending = []

    def forecast(self, m):
        before = self.last.get(m, SIZE)
        prior = half(self.counts[m])
        if self.table:
            fixed = half(self.table[m])
            if self.mode == "static":
                return distribution(fixed)
            prior = shrink(prior, fixed, 16)  # doubled local KT counts
        if self.mode == "global":
            return distribution(half(self.all))
        if self.mode == "method":
            return distribution(prior)
        previous = [14 if i == before else 1 for i in range(SIZE)]
        if self.mode == "repeat":
            return distribution(previous)
        conditional = shrink(self.values[m, before], prior)
        if self.mode == "mix":
            experts = [distribution(t) for t in (prior, conditional, previous)]
            self.pending.append(experts)
            return distribution([sum(w*v for w, v in zip(self.posterior, col)) for col in zip(*experts)])
        return distribution(conditional)

    def update(self, events):
        keys = [(m, self.last.get(m, SIZE), y) for m, y in events]
        for i, (m, before, y) in enumerate(keys):
            self.values[m, before][y] += 1
            self.counts[m][y] += 1
            self.all[y] += 1
            self.last[m] = y
            if self.mode == "mix":
                old = [w*d[y] for w, d in zip(self.posterior, self.pending[i])]
                self.posterior = [max(1, round(w*(1 << 22)/sum(old))) for w in old]
        self.pending.clear()


def replay(records, mode, table, raw=None):
    model, coder = Predict(mode, table), Stream(raw)
    bits, brier = 0.0, 0.0
    macro, macro_error = 0.0, 0.0
    selected = hits = errors = n = task_count = trials = first_errors = 0
    recovered = bytearray()
    for task in records:
        task_bits, task_loss, task_n = 0.0, 0.0, 0
        for trial in task:
            model.last.clear()
            alerted = first = False
            for batch in trial:
                masses = [model.forecast(m) for m, _ in batch]
                # A review slot is assigned before reading the batch's result symbols.
                review = None
                if not alerted:
                    review = next((i for i, v in enumerate(masses) if 20*v[0] >= BASE), None)
                    alerted = review is not None
                    selected += int(alerted)
                applied = []
                for i, ((m, truth), mass) in enumerate(zip(batch, masses)):
                    y = coder.step(mass, truth)
                    recovered.append(y)
                    applied.append((m, y))
                    if not first:
                        first_errors += int(y == 0)
                        trials += 1
                        first = True
                    errors += int(y == 0)
                    hits += int(i == review and y == 0)
                    task_bits += log2(BASE/mass[y])
                    task_loss += (mass[0]/BASE-int(y == 0))**2
                    task_n += 1
                model.update(applied)
        if task_n:
            macro += task_bits/task_n
            macro_error += task_loss/task_n
            task_count += 1
            n += task_n
            bits += task_bits
            brier += task_loss
    stats = dict(events=n, errors=errors, tasks=task_count, trials=trials, first_hits=first_errors,
                 alerts=selected, hits=hits, misses=errors-hits,
                 bits=round(bits, 7), brier=round(brier/max(n, 1), 10),
                 task_bits=round(macro/max(task_count, 1), 9),
                 task_brier=round(macro_error/max(task_count, 1), 10))
    result = bytes(recovered) if raw is not None else coder.finish()
    return result, stats


def static_bounds(records):
    """Best retrospectively fixed categorical distributions without model description costs."""
    tables = {k: defaultdict(zero) for k in ("all", "method", "history")}
    for task in records:
        for trial in task:
            last = {}
            for group in trial:
                for method, y in group:
                    tables["all"][None][y] += 1
                    tables["method"][method][y] += 1
                    tables["history"][method, last.get(method, SIZE)][y] += 1
                last.update(group)
    summary = {}
    for name, data in tables.items():
        loss = sum(n*log2(sum(c)/n) for c in data.values() for n in c if n)
        squared = sum(c[0]*(1-c[0]/sum(c)) for c in data.values())
        summary[name] = dict(bits=round(loss, 7), brier=round(squared/max(1, sum(map(sum, data.values()))), 10))
    return summary
