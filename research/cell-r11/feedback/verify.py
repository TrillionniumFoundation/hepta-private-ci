"""Run exact small-population checks, replay the action streams, verify saved results."""
import argparse
import itertools
import json
from fractions import Fraction
from math import comb

import audit
from stream import HERE, MODES, collect, linked, split


def enumerate_checks():
    cases = 0
    for m in range(8):
        rows = list(itertools.product((0, 1), repeat=m))
        for d in {-m, -1, 0, m, m + 1}:
            for q in audit.FEES:
                cap = min(m, 5)
                cuts, out = audit.sequential(d, m, q, cap)
                hc = {k: audit.hard(d, m, q, k) for k in range(m + 1)}
                for K in range(m + 1):
                    truth = d - m + 2*K
                    pos = bad = paid = 0
                    times = []
                    for row in rows:
                        if sum(row) != K:
                            continue
                        first, seq = None, None
                        for k in range(m + 1):
                            x = sum(row[:k])
                            # Unopened outcomes may independently be -1 or +1.
                            known = d + 2*x - k
                            lower = 4*(known - (m-k)) - q*k
                            upper = 4*(known + (m-k)) - q*k
                            assert lower <= 4*truth - q*k <= upper
                            assert (lower > 0) == (x >= hc[k])
                            if first is None and lower > 0:
                                first = k
                            if seq is None and k in cuts and x >= cuts[k]:
                                seq = k
                        if first is not None:
                            times.append(first)
                        paid += cap if seq is None else seq
                        if seq is not None:
                            if 4*truth > q*seq:
                                pos += 1
                            else:
                                bad += 1
                    den = comb(m, K)
                    assert tuple(Fraction(z, den) for z in (pos, bad, paid)) == out[K]
                    assert 20*bad <= den
                    assert audit.histogram(m, K, hc) == [times.count(i) for i in range(m+1)]
                    for k in range(m + 1):
                        exact = {x: comb(K, x)*comb(m-K, k-x)
                                 for x in range(k+1) if x <= K and k-x <= m-K}
                        assert dict(audit.mass(m, K, k)) == exact
                        cut = audit.critical(d, m, q, k)
                        if 4*truth <= q*k:
                            assert 20*sum(n for x, n in exact.items() if x >= cut) <= comb(m, k)
                        elif d <= m:
                            c, size, p, coin, r = audit.powers(d, m, K, q, k)
                            assert c == cut and size <= Fraction(1, 20) and p <= r <= 1
                            K0 = (4*(m-d) + q*k) // 8
                            exact_coin_size = sum(
                                (int(x >= c) + coin*int(x == c-1))*n
                                for x, n in audit.mass(m, K0, k))
                            assert 20*exact_coin_size == comb(m, k)
                    cases += 1
    assert linked(bytes([0, 64, 128, 127])) == linked(bytes([128, 192, 0, 255]))
    return cases


def run():
    cases = enumerate_checks()
    panels, tickets = collect()
    budgets = {}
    for mode in MODES:
        budgets[mode] = {}
        for view in ("ttl", "settled"):
            d, hidden = split(tickets[mode], view)
            budgets[mode][view] = [audit.evaluate(d, hidden, q, mode == "reserve_mix")
                                   for q in audit.FEES]
    # Independent second calculation of all 191 entire path laws on the main control.
    cuts, out = audit.sequential(120, 190, 4, 64)
    for K, row in enumerate(out):
        hist = audit.histogram(190, K, cuts)
        den = comb(190, K)
        good = sum(n for k, n in enumerate(hist) if -70+2*K > k)
        bad = sum(hist) - good
        paid = sum(k*n for k, n in enumerate(hist)) + 64*(den - good - bad)
        assert tuple(Fraction(v, den) for v in (good, bad, paid)) == row
    return dict(small_cases=cases, populations_cross_checked=len(out), panels=panels,
                budgets=budgets)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run with assertions enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    data = run()
    path = HERE / "results.json"
    if args.generate:
        path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    assert json.loads(path.read_text()) == data
    print("feedback OK", data["small_cases"], data["populations_cross_checked"])
