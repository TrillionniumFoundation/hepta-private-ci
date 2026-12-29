"""Check the constants and compare two discrete update contracts with exact rationals."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import re

P = Path(__file__).resolve().parent
PIN = "5fad5731611366823a1406c27543a63f71237747d7d30aee506ad24f26aeae5b"
S, U, Q, H = 1 << 102, 1 << 48, 1 << 24, 1 << 27


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


@lru_cache(maxsize=1024)
def coefficient(rate, dt):
    check(0 <= rate < 2**128 and 0 < dt < 2**64, "domain")
    v = F(rate * dt, S)
    if v > 64:
        return 0
    count = 0
    while v > F(1, 4):
        v /= 2
        count += 1
    reduced = F(round(v * S), S)
    a = S
    for j in range(20, 0, -1):
        a = round(S - reduced * a / j)
    for _ in range(count):
        a = round(F(a * a, S))
    check(0 <= a <= S, "retention bound")
    return a


def update(x, d, r, dt):
    check(abs(d) <= H and abs(x) <= H*U, "signal range")
    a = coefficient(r, dt)
    y = round(F(a*x + (S-a)*d*U, S))
    check(min(x, d*U) <= y <= max(x, d*U), "convex range")
    return y


def q24(x):
    return round(F(x, U))


def table(text, name):
    row = re.search(r"const " + name + r": \[(?:u128|i128|i64); 151\] = \[([^\]]+)\]", text)
    check(row, "table " + name)
    symbols = {"Q": Q, "ONE": Q*U}
    fields = [v.strip() for v in row[1].strip(" ,\n").split(",")]
    check(len(fields) == 151, "width")
    return [symbols[v] if v in symbols else int(v) for v in fields]


def spectrum(text, rates):
    out = []
    for i, dt in enumerate((1000, 10**6, 86_400_000_000)):
        y = [update(0, Q, r, dt) for r in rates]
        p = list(map(q24, y))
        check(y == table(text, f"SCALED_{i}") and p == table(text, f"READOUT_{i}"),
              "embedded exact vectors")
        out.append(dict(dt=dt, checked=len(y), hidden_only=sum(bool(x) and not v for x,v in zip(y,p))))
    return out


def split_reference(slow):
    knots = (2, 3, 7, 17, 39, 202, 955)
    rates = (slow, S//731, 0)
    start = (0, H*U, -H*U)
    drive = (Q, -H, H)
    step = lambda x, n: tuple(update(a, d, r, n) for a,d,r in zip(x, drive, rates))
    direct = step(start, 1000)
    check(direct[0] == 205_033, "slow one-shot")
    old, anchored = Counter(), Counter()
    old_output_different = 0
    for mask in range(128):
        cuts = [t for j,t in enumerate(knots) if mask & (1 << j)] + [1001]
        prev, state = 1, start
        for now in cuts:
            state = step(state, now-prev)
            # Each held coordinate has the same start and target throughout.
            from_anchor = step(start, now-1)
            prev = now
        old[state] += 1
        anchored[from_anchor] += 1
        old_output_different += tuple(map(q24,state)) != tuple(map(q24,direct))
    check(anchored == {direct: 128}, "fixed run")
    return dict(ordered_knots=knots, trials=128, direct=direct, direct_q24=list(map(q24,direct)),
                incremental_unique=len(old), anchored_unique=len(anchored),
                incremental_internal_differences=128-old[direct],
                incremental_output_differences=old_output_different,
                incremental_max_abs=[max(abs(v[i]-direct[i]) for v in old) for i in range(3)])


def example(rate, d, cut, end, expected):
    mid = update(0, d, rate, cut)
    direct = update(0, d, rate, end)
    via = update(mid, d, rate, end-cut)
    check((mid, direct, via) == expected and q24(via) != q24(direct), "observable example")
    check(abs(direct-via) == 1, "one hidden unit")
    check(2*direct % (2*U) == U or 2*via % (2*U) == U, "halfway example")
    # The same timing and opposite drives must obey signed nearest-even.
    minus = update(-mid, -d, rate, end-cut)
    check(minus == -via and update(0, -d, rate, end) == -direct, "sign symmetry")
    return dict(rate_q102=rate, drive_q24=d, elapsed_us=[cut, end], mid=mid,
                anchored=direct, incremental=via, q24=[q24(direct), q24(via)])


def owner_reference(text, rates):
    values = []
    for i in range(3):
        drive = Q if not i else Q + q24(x)
        x = Q*U if not i else update(x, drive, rates[100], 10)
        # The second and third samples share a run beginning at t=10.
        y = 0 if not i else update(0, Q, rates[101], 10*i)
        if i:
            check(all(f"{v:_}" in text for v in (x,y)), "owner fixture values")
        values.append(dict(t_us=10*(i+1), drive_100=drive, x100=x, x101=y,
                           q24=[q24(x), q24(y)], run_start=[max(10, 10*i), 10]))
    check([v["q24"][0] for v in values] == [Q, 20_931_661, 25_086_106], "feedback")
    return values


def main():
    data = (P / "temporal_trace_anchored.rs").read_bytes()
    check(sha256(data).hexdigest() == PIN, "source")
    text = data.decode()
    rates = table(text, "RATES")
    check(len(set(rates)) == 151 and rates == sorted(rates), "ordered rates")
    return dict(source_sha256=PIN, scope="independent integer check, not a native run",
                spectrum=spectrum(text, rates), partitions=split_reference(rates[0]),
                synthetic=example(1757336878966648154435781817106, 1, 1, 2,
                                  (82442111944226, 140737488355328, 140737488355329)),
                first_rate=example(rates[0], Q, 16, 177781701445853,
                                   (3281, 36451009484029951, 36451009484029952)),
                owner_fixture=owner_reference(text, rates),
                lengths=[dict(width=w, wire=317+26*w, external_rates=16*w,
                              remaining_8192=8192-317-26*w) for w in (151,256)])


if __name__ == "__main__":
    print(json.dumps(main(), sort_keys=True, indent=2))
