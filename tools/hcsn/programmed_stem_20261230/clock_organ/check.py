"""Exhaustive independent reference for the synthetic clock organ. CPU only."""
from pathlib import Path
import hashlib
from itertools import product
import json
import sys

sys.dont_write_bytecode = True
import numpy as np
from organ import (DEN, HB, N, PRESS, TH, TICKS, TP, Organ, Slot, heartbeat_survival,
                   pressure_survival, weight_table)

HERE = Path(__file__).resolve().parent
START = (0, 5, 13, 19, 27)
DELAYS = dict(immediate=(0, 0, 0, 0, 0), delayed=(1, 3, 2, 8, 4),
              reordered=(15, 1, 12, 1, 3), loss=(0, None, 0, None, 0),
              mixed=(16, 1, None, 7, 0), blackout=(None,)*5)
assert (N, TICKS, HB, PRESS, DEN) == (5, 8, 12, 24, 1024)
SYMBOLS = np.array(list(product(range(4), repeat=5)), np.int64)
H, P = SYMBOLS//2, SYMBOLS%2
SIZE = len(SYMBOLS)
DUE = set(t+d for t in START for d in (0, 12, 24))
DELIVERY = set(t+d for seq in DELAYS.values() for t, d in zip(START, seq) if d is not None)
QUERIES = sorted(t+j for t in DUE | DELIVERY for j in (-1, 0, 1) if 0 <= t+j <= 52)
QUERIES = sorted(set(QUERIES))
ARMS = ("oracle", "organ", "counter", "no_pressure", "latest_pressure", "no_heartbeat",
        "missing_is_zero", "arrival_as_origin")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def objective(now):
    # Full-information label, no neural quantities or estimated probabilities.
    valid_h = [i for i, t in enumerate(START) if t <= now <= t+12]
    valid_p = [i for i, t in enumerate(START) if t <= now <= t+24]
    return (H[:, valid_h].sum(1) == 0) | (P[:, valid_p].sum(1) >= 2)


def oracle_group(y, h_ids, p_ids):
    # The group key is exactly the observed bit string. Visibility is fixed per query.
    key = np.zeros(SIZE, np.int64)
    for i in h_ids:
        key = 2*key+H[:, i]
    for i in p_ids:
        key = 2*key+P[:, i]
    total = np.bincount(key)
    bad = np.bincount(key[y], minlength=len(total))
    assert (total > 0).all() and (bad*1024 % total == 0).all()
    prob = (bad*1024//total)[key]
    # Cost of warning = count of safe worlds. Cost of silence = 3 * dangerous worlds.
    warn = ((total-bad) < 3*bad)[key]
    least = int(np.minimum(total-bad, 3*bad).sum())
    return prob, warn, least, len(total), int(np.count_nonzero(4*bad == total))


def arithmetic(ages, received, missing_zero=False, arrival_ages=None):
    # Linear counters and direct combinatorial probabilities. No readout table.
    hs, ps, mh, mp = [], [], 0, 0
    for i, age in enumerate(ages):
        if i in received:
            d = arrival_ages[i] if arrival_ages is not None else age
            if d <= 12:
                hs.append(i)
            if d <= 24:
                ps.append(i)
        elif not missing_zero:
            mh += int(age <= 12)
            mp += int(age <= 24)
    heartbeats = H[:, hs].sum(1)
    pressure = P[:, ps].sum(1)
    stale = (heartbeats == 0)/(2**mh)
    clears = np.where(pressure == 0, 1+mp, pressure == 1)/(2**mp)
    prob = 1-(1-stale)*clears
    return np.rint(1024*prob).astype(np.int64), prob > .25


def cost(y, pred):
    fp = int(np.count_nonzero(pred & ~y))
    fn = int(np.count_nonzero(~pred & y))
    return fp, fn, fp+3*fn


def zero_stats():
    return {k:dict(false_alarms=0, missed=0, cost=0, different_actions=0, wrong_probabilities=0,
                   squared_error_numerator=0) for k in ARMS}


def add(stats, k, y, p, alarm, ref):
    fp, fn, value = cost(y, alarm)
    s = stats[k]
    s["false_alarms"] += fp
    s["missed"] += fn
    s["cost"] += value
    s["different_actions"] += int((alarm != ref[1]).sum())
    s["wrong_probabilities"] += int((p != ref[0]).sum())
    s["squared_error_numerator"] += int(np.sum((p-1024*y)**2))
    return value


def run(delays, dense=False, backend="f64", shift=0):
    arrivals = {i:t+d for i, (t, d) in enumerate(zip(START, delays)) if d is not None}
    ticks = list(range(53)) if dense else QUERIES
    assert set(arrivals.values()).issubset(ticks) and set(START).issubset(ticks)
    organ = Organ(SIZE, backend)
    stats, visible = zero_stats(), set()
    ordered, ages, late = [], [], {}
    keys = ties = hidden_checks = same_tick = total_bad = 0
    witness, digest = None, hashlib.sha256()
    previous = 0
    for now in ticks:
        organ.tick(shift+now)
        ages = [age+now-previous for age in ages]
        late = {i:age+now-previous for i, age in late.items()}
        previous = now
        if now in START:
            organ.release(START.index(now))
            ages.append(0)
        if now in QUERIES:
            # The organ sees no wall time, hidden payload or release time at readout.
            posterior, action = organ.query()
            y = objective(now)
            total_bad += int(y.sum())
            known = sorted(i for i, t in arrivals.items() if t < now)
            assert set(known) == visible
            same_tick += sum(t == now for t in arrivals.values())
            ref = oracle_group(y, known, known)
            keys += ref[3]
            ties += ref[4]
            hidden_checks += SIZE - ref[3]
            assert np.array_equal(posterior, ref[0]) and np.array_equal(action, ref[1])
            digest.update(posterior.astype(">i2").tobytes())
            for name, h, p in (("oracle", known, known), ("no_pressure", known, []),
                               ("latest_pressure", known, known[-1:]), ("no_heartbeat", [], known)):
                result = ref if name == "oracle" else oracle_group(y, h, p)
                assert add(stats, name, y, *result[:2], ref) == result[2]
            assert add(stats, "organ", y, posterior, action, ref) == ref[2]
            assert add(stats, "counter", y, *arithmetic(ages, visible), ref) == ref[2]
            add(stats, "missing_is_zero", y, *arithmetic(ages, visible, True), ref)
            add(stats, "arrival_as_origin", y, *arithmetic(ages, visible, arrival_ages=late), ref)
            if witness is None:
                # Flip only one earlier visible pressure mark. All other bits stay fixed.
                for i in known[:-1]:
                    j = np.arange(SIZE) ^ (4**(4-i))
                    candidates = np.flatnonzero((action != action[j]) & (P[:, i] == 0))
                    if len(candidates):
                        w = int(candidates[0])
                        pair = [w, int(j[w])]
                        witness = dict(tick=now, known_slots=known, changed_slot=i,
                                       heartbeat=H[w, known].tolist(), stress=P[pair][:, known].tolist(),
                                       posterior_q1024=posterior[pair].tolist(), alarm=action[pair].tolist())
                        break
        for i, t in arrivals.items():
            if t == now:
                incoming = np.stack([H[:, i], P[:, i]])
                assert organ.receive(i, incoming)
                assert not organ.receive(i, incoming)
                visible.add(i)
                late[i] = 0
                ordered.append(i)
    assert stats["organ"] == stats["oracle"] == stats["counter"]
    return dict(count=len(QUERIES)*SIZE, danger=total_bad, available_groups=keys, tie_groups=ties,
                within_group_redundant_worlds=hidden_checks, boundary_deliveries=same_tick,
                delivery_order=ordered, older_pulse_witness=witness, metrics=stats,
                posterior_sequence_sha256=digest.hexdigest())


def boundary_tests():
    s = Organ(1)
    attempts = 0
    def reject(fn, *args):
        nonlocal attempts
        try:
            fn(*args)
        except ValueError:
            attempts += 1
        else:
            raise AssertionError("invalid event accepted")
    reject(s.tick, -1)
    reject(s.tick, .25)
    reject(s.tick, True)
    reject(s.release, 0)
    reject(s.query)
    s.tick(3)
    reject(s.tick, 3)
    reject(s.tick, 2)
    reject(s.receive, 0, [[0], [1]])
    s.release(0)
    reject(s.release, 0)
    reject(s.receive, 0, [[2], [0]])
    reject(s.receive, 0, [[1]])
    p0, a0 = s.query()
    assert p0[0] == 512 and a0[0]
    reject(s.release, 1)
    incoming = np.array([[1], [0]])
    assert s.receive(0, incoming)
    incoming[0] = 0
    reject(s.receive, 0, incoming)
    reject(s.query)
    s.tick(4)
    p1, a1 = s.query()
    assert p1[0] == 0 and not a1[0]
    reject(s.tick, 8000005)
    return dict(invalid_inputs_rejected=attempts, tie_before_delivery=int(p0[0]),
                after_delivery=int(p1[0]), duplicate_identical_inert=True, payload_copied=True)


def clock_tests():
    out = {}
    for backend in ("f64", "q24"):
        worst = np.zeros(2)
        margin = np.ones(2)
        worst_ledger = 0.
        tested = 0
        for age in range(53):
            for cut in range(age+1):
                slot = Slot(backend)
                for delta in (cut, age-cut):
                    slot.step(delta/8)
                h, p = slot.survival()
                assert (h > TH) == (age <= 12) and (p > TP) == (age <= 24)
                expected = np.array([heartbeat_survival(age/8), pressure_survival(age/8)])
                errors = abs(np.array([h, p])-expected)
                worst = np.maximum(worst, errors)
                margin = np.minimum(margin, [abs(h-TH), abs(p-TP)])
                worst_ledger = max(worst_ledger, slot.theta.error_bound)
                assert errors[0] < 2e-14 and errors[1] <= slot.theta.error_bound+2.e-14
                tested += 1
        assert worst_ledger < margin[1]
        out[backend] = dict(cases=tested, max_error=worst.tolist(), min_gate_gap=margin.tolist(),
                            max_theta_error_bound=worst_ledger)
    return out


def informative_loss():
    # At tick 1 the first packet is lost iff its heartbeat bit equals one.
    # Visibility itself now reveals the bit, breaking the declared independence.
    visible = H[:, 0] == 0
    y = objective(1)
    assert np.array_equal(y, visible)
    exact = visible.copy()
    p = np.where(visible, arithmetic([1], {0})[0], arithmetic([1], set())[0])
    return dict(tick=1, condition="loss iff heartbeat is present", count=SIZE,
                exact_cost=cost(y, exact)[2], assumed_independent_cost=cost(y, 4*p > 1024)[2],
                missing=int((~visible).sum()), true_missing_risk=0, assumed_missing_risk_q1024=512)


def main():
    weights = json.loads((HERE/"WEIGHTS.json").read_text())
    assert weights == weight_table()
    results = {}
    for name, delays in DELAYS.items():
        base = run(delays)
        assert run(delays, dense=True) == base
        assert run(delays, backend="q24") == base
        assert run(delays, shift=3981) == base
        results[name] = base
    summary = zero_stats()
    for v in results.values():
        for k, row in v["metrics"].items():
            for key, val in row.items():
                summary[k][key] += val
    records = sum(v["count"] for v in results.values())
    for k, row in summary.items():
        row["brier"] = row["squared_error_numerator"]/(1024**2*records)
        row["excess_cost"] = row["cost"]-summary["oracle"]["cost"]
    return dict(scope="synthetic exhaustive population, no fitting", worlds=SIZE, query_ticks=QUERIES,
                scenarios=DELAYS, count=records, metrics=summary, detail=results,
                controls=dict(dense_clock_matches=True, q24_theta_matches=True, time_shift_matches=True),
                clock=clock_tests(), boundary=boundary_tests(), informative_loss=informative_loss(),
                sha256={p.name:sha(p) for p in [HERE/"PROTOCOL_ZH.md", HERE/"WEIGHTS.json", HERE/"organ.py",
                                               HERE/"check.py", HERE.parent/"stem.py", HERE.parent/"hia_theta.py"]},
                numpy=np.__version__)


if __name__ == "__main__":
    if sys.argv[1:] == ["--weights"]:
        print(json.dumps(weight_table(), sort_keys=True, allow_nan=False))
    elif len(sys.argv) == 1:
        print(json.dumps(main(), sort_keys=True, indent=2, allow_nan=False))
    else:
        raise SystemExit("usage: python -B check.py [--weights]")
