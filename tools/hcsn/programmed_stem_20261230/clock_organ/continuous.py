"""Follow-up: event times off the original grid. Use a timestamp only inside a guard."""
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
from check import DELAYS, SIZE, H, P, oracle_group, cost, sha
from organ import DEN, Organ, RISK, heartbeat_survival, pressure_survival

HERE = Path(__file__).resolve().parent
NS = 10**9
START = (0, 625000003, 1625000001, 2375123457, 3375011233)
H_NS, P_NS = 1500000000, 3000000000
CUT = (heartbeat_survival(1.5), pressure_survival(3.))
HOST_BUDGET = 1e-12  # Empirically checked below. Not a formal bound over all libm implementations.


def arrivals(delays):
    return {i:START[i]+d*125000000+(i+1 if d else 0)
            for i, d in enumerate(delays) if d is not None}


EVENTS = set(START) | {t for d in DELAYS.values() for t in arrivals(d).values()}
QUERIES = sorted(EVENTS | {s+d+j for s in START for d in (H_NS, P_NS)
                           for j in (-31250000, -5000, -100, -1, 0, 1, 100, 5000, 31250000)})


class Continuous(Organ):
    def __init__(self, backend):
        super().__init__(SIZE, backend)
        self.started = {}
        self.tested = [0, 0]
        self.fallback = [0, 0]
        self.exact_ties = [0, 0]
        self.unguarded_misses = [0, 0]
        self.max_residual = np.zeros(2)
        self.max_theta_bound = 0.

    def tick(self, now):
        if type(now) != int or now < 0 or (self.last is not None and now <= self.last):
            raise ValueError("expected increasing integer nanosecond event timestamps")
        if self.last is not None:
            for slot in self.slots.values():
                slot.step((now-self.last)/NS)
        self.phase = 0
        self.last = now

    def release(self, i):
        super().release(i)
        self.started[i] = self.last

    def guarded(self):
        if self.phase == 2 or not self.slots:
            raise ValueError("query order")
        self.phase = 1
        heart = np.zeros(SIZE, np.int64)
        stress = np.zeros(SIZE, np.int64)
        mh = mp = 0
        for i, slot in self.slots.items():
            remain = slot.survival()
            budget = (HOST_BUDGET, HOST_BUDGET+slot.theta.error_bound)
            self.max_theta_bound = max(self.max_theta_bound, slot.theta.error_bound)
            active = []
            for role, window in enumerate((H_NS, P_NS)):
                self.tested[role] += 1
                score = remain[role]-CUT[role]
                if abs(score) <= budget[role]:
                    # Explicit hybrid path on ambiguous comparisons.
                    self.fallback[role] += 1
                    gate = self.last-self.started[i] <= window
                else:
                    gate = score > 0
                active.append(gate)
                # Instrumentation checks only. It cannot change the gate above.
                age = self.last-self.started[i]
                self.exact_ties[role] += int(age == window)
                self.unguarded_misses[role] += int((score >= 0) != (age <= window))
                assert gate == (age <= window)
            expected = (heartbeat_survival(age/NS), pressure_survival(age/NS))
            delta = np.abs(np.array(remain)-expected)
            self.max_residual = np.maximum(self.max_residual, delta)
            assert (delta <= np.array(budget)).all()
            if slot.payload is None:
                mh += int(active[0])
                mp += int(active[1])
            else:
                heart += slot.payload[0]*active[0]
                stress += slot.payload[1]*active[1]
        pred = RISK[np.minimum(heart, 1), mh, np.minimum(stress, 2), mp]
        return pred, 4*pred > DEN


def evaluate(backend):
    summary = dict(guarded_cost=0, grid_cost=0, grid_diff_actions=0, grid_diff_posterior=0,
                   oracle_cost=0, count=0, max_theta_error_bound=0.)
    digest = hashlib.sha256()
    for delays in DELAYS.values():
        stream = Continuous(backend)
        visible = []
        schedule = arrivals(delays)
        for now in QUERIES:
            stream.tick(now)
            if now in START:
                stream.release(START.index(now))
            p, act = stream.guarded()
            grid_p, grid_act = stream.query()
            assert sorted(visible) == sorted(i for i, t in schedule.items() if t < now)
            hv = [i for i, t in enumerate(START) if 0 <= now-t <= H_NS]
            pv = [i for i, t in enumerate(START) if 0 <= now-t <= P_NS]
            y = (H[:, hv].sum(1) == 0) | (P[:, pv].sum(1) >= 2)
            exact = oracle_group(y, visible, visible)
            assert np.array_equal(p, exact[0]) and np.array_equal(act, exact[1])
            digest.update(p.astype(">i2").tobytes())
            summary["guarded_cost"] += cost(y, act)[2]
            summary["grid_cost"] += cost(y, grid_act)[2]
            summary["oracle_cost"] += exact[2]
            summary["grid_diff_actions"] += int((grid_act != act).sum())
            summary["grid_diff_posterior"] += int((grid_p != p).sum())
            summary["count"] += SIZE
            for i, t in schedule.items():
                if t == now:
                    stream.receive(i, np.stack([H[:, i], P[:, i]]))
                    visible.append(i)
        for attr in ("tested", "fallback", "exact_ties", "unguarded_misses"):
            total = summary.setdefault(attr, [0, 0])
            for i in (0, 1):
                total[i] += getattr(stream, attr)[i]
        summary["max_residual"] = np.maximum(summary.get("max_residual", [0., 0.]), stream.max_residual).tolist()
        summary["max_theta_error_bound"] = max(summary["max_theta_error_bound"], stream.max_theta_bound)
    summary["prediction_sha256"] = digest.hexdigest()
    assert summary["guarded_cost"] == summary["oracle_cost"]
    return summary


if __name__ == "__main__":
    report = dict(scope="post-protocol irregular timestamp stress", starts_ns=START, queries_ns=QUERIES,
                  cutoffs=CUT, comparison_budget=HOST_BUDGET, f64=evaluate("f64"), q24=evaluate("q24"),
                  sha256={p.name:sha(p) for p in (HERE/"organ.py", HERE/"check.py", HERE/"continuous.py")})
    assert report["f64"]["prediction_sha256"] == report["q24"]["prediction_sha256"]
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
