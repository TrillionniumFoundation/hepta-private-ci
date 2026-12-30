"""Post-protocol counterexamples. No new samples, estimates or training."""
from itertools import product
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
from check import H, P, SIZE, START, QUERIES, cost, objective, sha
from organ import (DEN, HB, PRESS, RISK, TH, TP, Organ, Slot, heartbeat_survival,
                   pressure_survival)

HERE = Path(__file__).resolve().parent


def trajectory(ages):
    now = 52
    stream = Organ(1)
    for i, age in enumerate(sorted(ages, reverse=True)):
        stream.tick(now-age)
        stream.release(i)
        stream.receive(i, np.ones((2, 1), np.int64))
    stream.tick(now)
    risk, alarm = stream.query()
    pulses = [s.survival()[1] for s in reversed(list(stream.slots.values()))]
    integer = [round(v*(1 << 24)) for v in pulses]
    count = sum(a <= 24 for a in ages)
    assert bool(alarm[0]) == (count >= 2)
    return dict(ages_ticks=ages, pulse_q24=integer, sum_q24=sum(integer), recent=count,
                posterior_q1024=int(risk[0]), alarm=bool(alarm[0]))


def compressed():
    # Two different schedules, same number of marks and same latest event.
    a, b = trajectory([1, 18, 44, 46]), trajectory([1, 25, 32, 43])
    assert a["sum_q24"] == b["sum_q24"] and a["alarm"] != b["alarm"]
    return [a, b]


def off_grid():
    report = {}
    for width, idx, name, cut in [(HB, 0, "heartbeat", TH), (PRESS, 1, "pressure", TP)]:
        slot = Slot("f64")
        t = (width+.25)/8
        slot.step(t)
        state = slot.survival()[idx]
        assert state > cut and t > width/8
        report[name] = dict(seconds=t, deadline=width/8, remaining=state,
                            grid_threshold=cut, accepts_off_grid=True, correct_on_grid_only=True)
    return report


def marked_loss(informative):
    """Group batching separates packet masks, while the organ sees only visible fields."""
    prior_pred = np.zeros((len(QUERIES), SIZE), np.int64)
    revised_pred = prior_pred.copy()
    # Simulate batches sharing the same heartbeat-pattern-driven delivery decisions.
    for bits in product(range(2), repeat=5):
        idx = np.flatnonzero((H == bits).all(1))
        assert idx.size == 32
        s = Organ(len(idx))
        for j, now in enumerate(QUERIES):
            s.tick(now)
            if now in START:
                s.release(START.index(now))
            prior_pred[j, idx] = s.query()[0]
            # Alternative role. After immediate delivery was possible, a missing
            # active slot implies H=1. Same-tick hidden slots retain the fair prior.
            seen_h, kh, known_p, kp = 0, 0, np.zeros(len(idx), np.int64), 0
            for i, slot in s.slots.items():
                h, mh, p, mp = slot.gates()
                if slot.payload is None and START[i] < now:
                    seen_h |= mh
                else:
                    kh += mh
                    seen_h |= h
                known_p += p
                kp += mp
            revised_pred[j, idx] = RISK[seen_h, kh, np.minimum(2, known_p), kp]
            if now in START:
                i = START.index(now)
                if informative and not bits[i]:
                    s.receive(i, np.stack([H[idx, i], P[idx, i]]))
    totals = dict(oracle_cost=0, original_cost=0, revised_cost=0,
                  original_probability_mismatch=0, revised_probability_mismatch=0)
    first = {}
    for j, now in enumerate(QUERIES):
        # Direct observation group: no packet, visible packet with P=0 or P=1.
        code = np.zeros(SIZE, np.int64)
        if informative:
            for i, launch in enumerate(START):
                if launch < now:
                    code = 3*code + np.where(H[:, i] == 1, 0, 1+P[:, i])
        y = objective(now)
        counts = np.bincount(code)
        failures = np.bincount(code[y], minlength=len(counts))
        assert (counts > 0).all()
        expected = (DEN*failures//counts)[code]
        best = int(np.minimum(counts-failures, 3*failures).sum())
        totals["oracle_cost"] += best
        for name, values in [("original", prior_pred[j]), ("revised", revised_pred[j])]:
            c = cost(y, 4*values > DEN)[2]
            totals[name+"_cost"] += c
            totals[name+"_probability_mismatch"] += int(np.count_nonzero(values != expected))
            assert c >= best
            if now == 1:
                first[name+"_cost"] = c
        if now == 1:
            first["oracle_cost"] = best
    winner = "revised" if informative else "original"
    assert totals[winner+"_probability_mismatch"] == 0 and totals[winner+"_cost"] == totals["oracle_cost"]
    return dict(totals=totals, first_tick=first, count=len(QUERIES)*SIZE)


if __name__ == "__main__":
    result = dict(scope="post-protocol synthetic counterexamples",
                  same_summary=compressed(), off_grid=off_grid(),
                  missing_iff_heartbeat=marked_loss(True), always_missing=marked_loss(False),
                  sha256={p.name:sha(p) for p in [HERE/"edge.py", HERE/"RESULTS.json",
                                                 HERE/"organ.py", HERE/"check.py"]})
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
