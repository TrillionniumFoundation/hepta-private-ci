"""Offline independent exact reference for the two registered P386 span pairs."""
from pathlib import Path
from fractions import Fraction as F
import json, hashlib, re

ROOT = Path(__file__).resolve().parent
S = 1 << 102
U = 1 << 48
CASES = [
    (1757336878966648154435781817106, 1, 2, 3),
    (220152716199, 16777216, 17, 177781701445854),
]


def check(ok, name):
    if not ok:
        raise ValueError(name)


def kernel(rate, dt):
    x = rate * dt
    check(0 < x < S, "registered domain")
    shift = next(i for i in range(3) if 4 * x <= S << i)
    z = round(F(x, 1 << shift))
    a = S
    for k in range(20, 0, -1):
        a = S - round(F(z * a, S * k))
    for _ in range(shift):
        a = round(F(a * a, S))
    return a


def step(old, drive, coeff):
    target = U * drive
    return target + F((old - target) * coeff, S)


def exact_bounds(x):
    # Positive drive response 1-exp(-x). For this restricted domain
    # partial sums 80 and 81 enclose the continuous real response.
    check(0 < x < 1, "alternating domain")
    a = x
    lo = 0
    for k in range(1, 81):
        lo += a
        a = -a * x / (k + 1)
    check(0 < lo < lo+a < 1, "ordered enclosure")
    return lo, lo + a


def rounded(pair, unit=1):
    a,b = pair
    q = round(a / unit)
    check(q == round(b / unit), "unique ties-even integer")
    return q


def decimal(q, places=48):
    v = q * (10 ** places)
    check(v.denominator == 1, "finite decimal")
    i, frac = divmod(abs(v.numerator), 10**places)
    return ("-" if q < 0 else "") + str(i) + "." + str(frac).zfill(places)


def outward(bounds, places=48):
    x, y = bounds
    step = 10**places
    return [decimal(F((x * step)//1, step), places), decimal(F(-((-y*step)//1),step), places)]


def analytic(rate, elapsed, drive):
    unit = exact_bounds(F(rate * elapsed, S))
    coeff = rounded([(1-u)*S for u in reversed(unit)])
    scaled = sorted(v * U * drive for v in unit)
    hidden, q24 = rounded(scaled), rounded(scaled, U)
    check(rounded([F(v) for v in outward(scaled)]) == hidden, "printed hidden certificate")
    check(rounded([F(v) for v in outward(scaled)], U) == q24, "printed displayed certificate")
    return dict(analytic_scaled_interval=outward(scaled), nearest_hidden=hidden, nearest_q24=q24,
                ideal_retention_nearest_q102=coeff, retention_used_q102=kernel(rate,elapsed))


def project(value):
    return dict(rounded_hidden=round(value), q24=round(F(round(value),U)),
                exact_product_q24=round(value/U), unrounded_scaled=decimal(value,102))


def case(row, sign):
    rate, unsigned, cut, end = row
    drive = sign * unsigned
    k1 = kernel(rate,cut-1)
    k2 = kernel(rate,end-cut)
    kd = kernel(rate,end-1)
    mid = step(0, drive, k1)
    split = step(round(mid), drive, k2)
    direct = step(0, drive, kd)
    a, b, c = map(project, (mid, split, direct))
    midref = analytic(rate,cut-1,drive)
    endref = analytic(rate,end-1,drive)
    check(a["q24"] == 0 and a["rounded_hidden"] == midref["nearest_hidden"], "midpoint")
    check(b["q24"] - c["q24"] == sign and round(split)-round(direct)==sign, "fixed split differences")
    check(c["exact_product_q24"] == endref["nearest_q24"], "one projection on these two cases")
    hit = dict(hte4_split=b["q24"]==endref["nearest_q24"], hte5_or_direct=c["q24"]==endref["nearest_q24"])
    check(sum(hit.values())==1, "opposite outcomes")
    return dict(rate_q102=rate,drive_q24=drive,times=[1,cut,end],midpoint=a,
                hte4_split=b,hte5_or_direct=c,midpoint_reference=midref,final_reference=endref,
                final_matches_continuous_q24=hit,second_retention_q102=k2)


def main():
    cfg = json.loads((ROOT/"span_plan.json").read_bytes())
    src = (ROOT/"temporal_trace_span.rs").read_bytes()
    check(hashlib.sha256(src).hexdigest()==cfg["extra"]["temporal_trace_span"], "test pin")
    rust = [tuple(map(int,row.split(", "))) for row in re.findall(r"(?m)^ +\(([0-9, ]+)\),$",src.decode())]
    check([r[:4] for r in rust]==CASES, "two registered examples")
    records = [case(row,sign) for row in CASES for sign in (-1,1)]
    for i, ref in enumerate(rust):
        pos = records[2*i+1]
        a = pos["midpoint"]
        c = pos["hte5_or_direct"]
        check(ref[4:]==(a["rounded_hidden"], c["rounded_hidden"], c["q24"]), "Rust numbers")
        for name in ("midpoint","hte4_split","hte5_or_direct"):
            neg=records[2*i][name]
            for k in ("rounded_hidden","q24","exact_product_q24"):
                check(neg[k]==-pos[name][k], "sign symmetry")
    return dict(unsigned_examples=len(CASES),signed_replays=len(records),observations=records,
                distinct_test_keys=1,expected_processes=2,retained_payload_bytes=8*(357+343),pin_bytes=16*32)


if __name__=="__main__":
    print(json.dumps(main(),indent=2,sort_keys=True))
