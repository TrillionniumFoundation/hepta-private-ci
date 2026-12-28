"""Paired local action latency. All cross-checks run outside the timed calls."""
from hashlib import sha256
from statistics import median
from time import perf_counter_ns as clock
import sys
import numpy as np

from batch_bench import SESSION, state
from massive_panel import body, digest, require
from q24_read import Decide, SCALE, bound, select
from rls_checks import RLS
from rls_live import EXPECTED


def grid(a):
    fraction, whole = np.modf(np.abs(a)*SCALE)
    return np.copysign(whole+(fraction >= 0.5), a).astype("<i8")


def parts(x):
    for i in range(0, len(x), 32):
        yield x[i:i+32]


class Audit:
    def __init__(self):
        self.rows = self.calls = self.deferred = self.misses = self.false = self.words = 0
        self.exact_time = self.q_time = self.deferred_calls = 0
        self.q_log, self.full_log, self.log = sha256(), sha256(), sha256()
        self.delta = self.ratio = 0.

    def validate(self, model, w, x, version, owner=None):
        decisions = []
        low = grid(w)
        for z in parts(x):
            t = clock()
            pred, sure, raw = model(w, z, version, owner)
            self.q_time += clock()-t
            t = clock()
            exact = model.exact(w, z, version)
            self.exact_time += clock()-t
            expected = select(exact, owner)
            missed = raw.argmax(axis=1) != expected
            self.misses += int(missed.sum())
            self.false += int((missed & sure).sum())
            require(self.false == 0 and np.array_equal(pred, expected), "ranking")
            require(np.array_equal(grid(z)@low.T, raw), "integer word")
            error = np.max(np.abs(exact-raw.astype("<f8")/SCALE**2))
            self.delta = max(self.delta, float(error))
            self.ratio = max(self.ratio, float(error)*SCALE**2/bound(z.shape[1]))
            require(self.ratio < 1., "margin")
            self.calls += 1
            self.rows += len(z)
            self.words += raw.size
            self.deferred += int((~sure).sum())
            self.deferred_calls += int(not sure.all())
            self.log.update(pred.astype("<i8").tobytes()+sure.tobytes())
            self.q_log.update(raw.tobytes())
            self.full_log.update(exact.tobytes())
            decisions.append(pred)
        return np.concatenate(decisions)

    def report(self):
        return dict(steps=self.calls, rows=self.rows, scores=self.words,
                    fallback=self.deferred, fallback_calls=self.deferred_calls,
                    integer_misses=self.misses, false_accept=self.false,
                    max_abs_error=self.delta, max_fraction_of_bound=self.ratio,
                    verify_quantized_ns=self.q_time, verify_full_ns=self.exact_time,
                    decision_mask=self.log.hexdigest(), q_scores=self.q_log.hexdigest(),
                    full_scores=self.full_log.hexdigest())


def run(saved, old_lib, full_lib, q_lib):
    old, model = RLS(old_lib), Decide(q_lib, full_lib)
    inverse, w, x, version, owner, y, spend = state(saved, old)
    def snap():
        return sha256(inverse.tobytes()+w.tobytes()+x.tobytes()).hexdigest()
    frozen = snap()

    def float_batch():
        return np.concatenate([select(model.exact(w, z, version), owner) for z in parts(x)])

    def quant_batch():
        return np.concatenate([model(w, z, version, owner)[0] for z in parts(x)])

    def numpy_batch():
        return np.concatenate([select(z@w.T, owner) for z in parts(x)])

    backends = (float_batch, quant_batch, numpy_batch)
    arms = ("full", "quantized", "numpy")
    times = {a: [] for a in arms}
    warm = {}
    for rep in range(-1,5):
        for i in range(3):
            index = (max(0,rep)+i)%3
            which = arms[index]
            t = clock()
            pred = backends[index]()
            duration = clock()-t
            if rep < 0:
                warm[which] = duration
            else:
                times[which].append(duration)
            require(digest(pred.tolist()) == EXPECTED and (pred == y).sum() == 969, "actions")
            require(snap() == frozen, "snapshot")
        print("round", rep, file=sys.stderr, flush=True)
    audit = Audit()
    measured = audit.validate(model, w, x, version, owner)
    require(digest(measured.tolist()) == EXPECTED and snap() == frozen, "audit")
    return dict(old=old.image, full=model.full.image, quant=model.quantized.image,
                session=SESSION, version=version, snapshot=frozen, actions=EXPECTED, correct=969,
                update_ns=spend, warm_ns=warm, measure_ns=times, audit=audit.report(),
                median_ns={k: median(v) for k,v in times.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
