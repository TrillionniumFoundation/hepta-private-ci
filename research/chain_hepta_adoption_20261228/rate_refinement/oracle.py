"""Fixed-rate exponential relaxation. Independent integer reference, no compiler calls."""
from argparse import ArgumentParser
from collections import Counter
from decimal import Decimal, localcontext, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from math import factorial
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
S = 1 << 102
UNIT = 1 << 48
SIGNAL = 1 << 24
MAX_STATE = 1 << 75
MAX_DT = (1 << 64) - 1
MAX_RATE = (1 << 128) - 1
GRID = (1, 10, 100, 1000, 10**4, 100000, 200000, 10**6, 10**7, 10**8, 10**9, 86400000000)
WIDTHS = (62, 102)
SOURCE = "cd0be8399cf754a635297cfd3e28aa11e2278282a2a8c95177caf42aa0a44750"
OLD_INPUT = "212d3c9eb4da61b31eab083fd1e31c97a8a4636941c9ed4ffefb11ef30dc3517"
OLD_OUTPUT = "d7265ba3dae78dc1b864eeaf74e500d72e7362f752d8606ef30ac616da61b8f0"
OLD_COEFS = "68bd6690d721accfc5cfafba6b7a2b6f026343191be14b8616dc1a74d99f0951"


def require(ok, why):
    if not ok:
        raise ArithmeticError(why)


def sha(data):
    return sha256(data).hexdigest()


def even(n, d):
    # Euclidean quotient also covers negative integers without a sign branch.
    q, r = divmod(n, d)
    return q + int(2*r > d or (2*r == d and q % 2))


def retention_product(p, bits):
    if p > 64*S:
        return 0
    if bits == 102:
        shift = next(k for k in range(9) if p <= (S << k) // 4)
        z, degree = even(p, 1 << shift), 20
    elif bits == 62:
        shift, z, degree = 8, even(p, 1 << 48), 14
    else:
        raise ValueError("unsupported width")
    scale = 1 << bits
    require(0 <= 4*z <= scale, "range reduction")
    a = scale
    for k in range(degree, 0, -1):
        a = scale - even(z*a, k*scale)
    for _ in range(shift):
        a = even(a*a, scale)
    require(0 <= a <= scale, "bounded coefficient")
    return a


def coef(rate, dt):
    require(0 <= rate <= MAX_RATE and 1 <= dt <= MAX_DT, "encoded rate or time")
    return retention_product(rate*dt, 102)


def advance(old, drive, a, bits=102):
    target = drive << 48
    require(abs(old) <= MAX_STATE and abs(target) <= MAX_STATE, "signal domain")
    require(bits in WIDTHS and 0 <= a <= 1 << bits, "coefficient")
    y = target + even((old-target)*a, 1 << bits)
    require(min(old, target) <= y <= max(old, target), "convex hull")
    return y


def inputs():
    for dt in (1, 2, 3, 999, 1000, 10**6, 86400000000, 10**12, MAX_DT):
        centers = [1 << b for b in range(128)] + [i*S//dt for i in range(65)]
        for center in centers:
            for rate in range(center-1, center+2):
                if rate > 0:
                    yield rate, dt


def generate(bits=102):
    pairs = list(inputs())
    cases, answers, coefficients = bytearray(), bytearray(), bytearray()
    for i, (rate, dt) in enumerate(pairs + [(0, 1), (MAX_RATE, MAX_DT), (1, 1)]):
        a = retention_product(rate*dt, bits)
        if i < len(pairs):
            coefficients.extend(f"{a}\n".encode("ascii"))
        for old, drive in ((-MAX_STATE, 1 << 27), (MAX_STATE, -(1 << 27)),
                           (MAX_STATE - i, -1), (i - 3171, 0)):
            y = advance(old, drive, a, bits)
            require(y == round(Q((old - (drive << 48))*a, 1 << bits) + (drive << 48)),
                    "signed nearest-even")
            cases.extend(f"{rate} {dt} {old} {drive}\n".encode("ascii"))
            answers.extend(f"{a} {y}\n".encode("ascii"))
    return bytes(cases), bytes(answers), sha(coefficients)


# Fixed binary interval arithmetic. No floating-point exp, no imported producer.
B = 1 << 320


@lru_cache(maxsize=None)
def decay(x):
    require(x >= 0, "decay domain")
    if x == 0:
        return (B, B)
    if x >= 256:
        # e^256 > (1 + 1 + 1/2)^256 > 2^320.
        return (0, 1)
    p, d = x.numerator, 1024*x.denominator
    lo = hi = B
    for k in range(60, 0, -1):
        # Horner interval for the even Taylor partial sum at -x/1024.
        lo, hi = B + (-hi*p)//(d*k), B - (lo*p)//(d*k)
    # The omitted alternating tail has magnitude less than 1/B.
    lo = max(0, lo - 1)
    hi = min(B, hi)
    for _ in range(10):
        lo, hi = lo*lo//B, (hi*hi + B - 1)//B
    require(0 <= lo <= hi <= B and hi-lo <= (1 << 20), "reference interval")
    return lo, hi


def report(q, lower=False):
    # The printed endpoint is rounded outwards. All decisions use exact integers.
    q = Q(q)
    if not q:
        return "0"
    with localcontext() as ctx:
        ctx.prec = 16
        ctx.rounding = ROUND_FLOOR if lower else ROUND_CEILING
        return str(Decimal(q.numerator) / Decimal(q.denominator))


def abs_interval(value, endpoints):
    lo, hi = endpoints
    return max(0, lo-value, value-hi), max(hi-value, value-lo)


class Peak:
    def __init__(self):
        self.lower = self.upper = 0
        self.sample = None

    def add(self, value, endpoints, key):
        low, high = abs_interval(value, endpoints)
        if self.sample is None or low > self.lower:
            self.lower, self.sample = low, key
        self.upper = max(self.upper, high)
        return high

    def render(self, unit=B):
        return dict(lo=report(Q(self.lower, unit), True), hi=report(Q(self.upper, unit)),
                    lower_witness=self.sample)


def global_bound(bits):
    k = 20 if bits == 102 else 14
    scale = 1 << bits
    residual = Q(1, 4**(k+1) * factorial(k+1))
    horner = sum(Q(1, 4**i * factorial(i)) for i in range(k))
    reduced = residual + (1 + horner)/(2*scale)
    core = 256*reduced + Q(255, 2*scale)
    cut_lo, cut_hi = decay(Q(64))
    eps = max(core, Q(cut_hi, B))
    require(eps < (Q(1, 10**16) if bits == 62 else Q(161, 10**30)), "uniform bound")
    if bits == 102:
        require(Q(cut_lo, B) > core, "positive before cutoff")
    hidden = Q(1, 2) + (1 << 76)*eps
    return eps, dict(degree=k, max_shift=8, core_abs_hi=report(core),
                     cutoff_abs_hi=report(Q(cut_hi, B)), coefficient_abs_hi=report(eps),
                     next_hidden_units_hi=report(hidden), next_q24_units_hi=report(hidden/UNIT),
                     displayed_q24_units_hi=report(Q(1, 2)+hidden/UNIT))


def old_edges():
    # The monotonicity argument is in ORACLE.md. Find the first exact zero.
    lo, hi = 0, 64*S+1
    while hi-lo > 1:
        mid = (hi+lo)//2
        if retention_product(mid, 62):
            lo = mid
        else:
            hi = mid
    require(retention_product(lo, 62) == 1 and retention_product(hi, 62) == 0,
            "old zero transition")
    stop = 1 << 47
    require(retention_product(stop, 62) == 1 << 62
            and retention_product(stop+1, 62) < 1 << 62, "old unity transition")
    edge = coef(64*S, 1)
    require(coef(1, 1) == S-1 and edge > 0 and coef(64*S+1, 1) == 0,
            "new unity and zero edges")
    return dict(old_last_unity_product=str(stop), old_first_zero_product=str(hi),
                old_first_zero_x_upper=report(Q(hi, S)),
                new_last_unity_product="0", new_last_nonzero_coefficient=edge,
                new_first_zero_product=str(64*S+1))


def fixed_tests(bounds):
    pairs = list(inputs())
    require(len(pairs) == 5184, "original vector count")
    rows = {}
    for bits in WIDTHS:
        unity = zeros = truncation = 0
        shifts = Counter()
        peak = Peak()
        for i, (rate, dt) in enumerate(pairs):
            p = rate * dt
            a = retention_product(p, bits)
            if p <= 64*S:
                shift = next(k for k in range(9) if 4*p <= S << k) if bits == 102 else 8
                shifts[shift] += 1
            else:
                truncation += 1
            unity += int(a == 1 << bits)
            zeros += int(a == 0)
            high = peak.add(a << (320-bits), decay(Q(p, S)), [i, str(rate), dt])
            require(high <= B*bounds[bits], "vector error")
        fixture, expected, coeff = generate(bits)
        require(sha(fixture) == OLD_INPUT and fixture.count(b"\n") == 20748, "identical state inputs")
        if bits == 62:
            require(sha(expected) == OLD_OUTPUT and coeff == OLD_COEFS, "P377 native identity")
        else:
            require(unity == 0 and zeros == truncation, "exact endpoints")
        rows[str(bits)] = dict(unity=unity, zero=zeros, beyond_64=truncation,
                               zero_inside_range=zeros-truncation, shifts=dict(shifts),
                               abs_error=peak.render(), coefficient_sha=coeff,
                               state_output_sha=sha(expected))
    return dict(input_rows=len(pairs), distinct_pairs=len(set(pairs)),
                input_sha=sha(b"".join(f"{r} {t}\n".encode("ascii") for r, t in pairs)),
                state_rows=20748, state_input_sha=OLD_INPUT, formats=rows)


def source_data():
    path = HERE / "spectrum.json"
    if not path.exists():
        path = HERE.parent / "work377" / "spectrum.json"
    raw = path.read_bytes()
    require(sha(raw) == SOURCE, "frozen spectrum")
    sample = json.loads(raw)
    rates = [Q.from_float(x)/10**6 for x in sample["rates"]]
    weights = [Q.from_float(x) for x in sample["weights"]]
    encoded = [round(r*S) for r in rates]
    require(len(weights) == len(rates) == 151 and
            all(0 < u <= MAX_RATE for u in encoded), "dimensions")
    require(all(2*abs(r*S-u) <= 1 for r, u in zip(rates, encoded)), "encoding")
    return rates, weights, encoded


def power_box(x, n):
    # Interval enclosure of (x/B)^n. All values here are nonnegative.
    def multiply(left, right):
        return (left[0]*right[0]//B, (left[1]*right[1] + B-1)//B)
    out = (B, B)
    factor = (x, x)
    while n:
        if n % 2:
            out = multiply(out, factor)
        n //= 2
        factor = multiply(factor, factor)
    return out


def spectral(bits, bounds, rates, weights, encoded):
    scale = 1 << bits
    eps = bounds[bits]
    terminal = SIGNAL * UNIT
    powers = 1 << (320-bits)
    # All coefficients, weights and reference endpoints use exact ratios.
    # Align weights to a common power of two before summation.
    wd = max(w.denominator for w in weights)
    numerators = [int(w*wd) for w in weights]
    require(all(Q(n, wd) == w for n, w in zip(numerators, weights)), "dyadic weights")
    pages = []
    peaks = {k: Peak() for k in (
        "coefficient_vs_encoded", "coefficient_vs_source", "weighted_vs_source",
        "weighted_projected_vs_source", "retention_power_vs_encoded",
        "step_hidden_units_vs_encoded", "repeat_hidden_units_vs_encoded",
        "step_q24_units_vs_encoded", "repeat_q24_units_vs_encoded",
        "retention_power_vs_single",
    )}
    first = None
    totals = Counter()
    digest = sha256()
    for elapsed in GRID:
        count = min(1000, elapsed)
        small = elapsed // count
        require(small*count == elapsed, "exact subdivision")
        page = Counter()
        max_split = 0
        max_shown = 0
        ideal_lo = ideal_hi = actual = projected = 0
        for j, (r, u, w) in enumerate(zip(rates, encoded, numerators)):
            witness = [elapsed, j]
            raw = decay(r*elapsed)
            ideal = decay(Q(u*elapsed, S))
            a = retention_product(u*elapsed, bits)
            b = retention_product(u*small, bits)
            page["unity"] += int(a == scale)
            page["zero"] += int(a == 0)
            page["cut"] += int(u*elapsed > 64*S)
            coeff = a*powers
            hi = peaks["coefficient_vs_encoded"].add(coeff, ideal, witness)
            require(hi <= B*eps, "encoded coefficient bound")
            hi = peaks["coefficient_vs_source"].add(coeff, raw, witness)
            require(hi <= B*(eps + Q(elapsed, 2*S)), "rate encoding bound")
            ideal_lo += min(w*raw[0], w*raw[1])
            ideal_hi += max(w*raw[0], w*raw[1])
            actual += w*coeff
            projected += w*even(a*SIGNAL, scale)*(B//SIGNAL)
            prod = power_box(b*powers, count)
            peaks["retention_power_vs_single"].add(coeff, prod, witness)
            peaks["retention_power_vs_encoded"].add(
                0, (prod[0]-ideal[1], prod[1]-ideal[0]), witness)
            require(max(abs(prod[0]-ideal[1]), abs(prod[1]-ideal[0])) <= B*count*eps,
                    "unrounded retention power bound")
            y = advance(0, SIGNAL, a, bits)
            z = 0
            for _ in range(count):
                z = terminal + even((z-terminal)*b, scale)
            require(0 <= y <= terminal and 0 <= z <= terminal, "bounded response")
            display_y, display_z = even(y, UNIT), even(z, UNIT)
            ref = ((B-ideal[1])*terminal, (B-ideal[0])*terminal)
            one = peaks["step_hidden_units_vs_encoded"].add(y*B, ref, witness)
            many = peaks["repeat_hidden_units_vs_encoded"].add(z*B, ref, witness)
            peaks["step_q24_units_vs_encoded"].add(display_y*UNIT*B, ref, witness)
            peaks["repeat_q24_units_vs_encoded"].add(display_z*UNIT*B, ref, witness)
            step_bound = Q(1, 2) + eps*terminal
            require(one <= B*step_bound and many <= count*B*step_bound,
                    "rounded state error")
            require(abs(y-z) <= (count+1)*step_bound, "composition gap")
            page["different_hidden"] += int(y != z)
            page["different_shown"] += int(display_y != display_z)
            page["single_hidden_zero"] += int(y == 0)
            page["single_shown_zero"] += int(display_y == 0)
            max_split = max(max_split, abs(y-z))
            max_shown = max(max_shown, abs(display_y-display_z))
            if j == 0 and elapsed == 1000:
                first = dict(encoded_rate=str(u), hidden_one_us=advance(0, SIGNAL, b, bits),
                             hidden_single_1000us=y, hidden_1000x1us=z,
                             shown_single=display_y, shown_repeat=display_z)
            digest.update(f"{elapsed} {j} {u} {a} {b} {y} {z} {display_y} {display_z}\n".encode())
        weighted = peaks["weighted_vs_source"].add(actual, (ideal_lo, ideal_hi), elapsed)
        weighted_projected = peaks["weighted_projected_vs_source"].add(
            projected, (ideal_lo, ideal_hi), elapsed)
        totals.update(page)
        pages.append(dict(page, elapsed_us=elapsed, substeps=count, substep_us=small,
                          largest_hidden_gap=max_split, largest_shown_gap=max_shown,
                          weighted_abs_hi=report(Q(weighted, wd*B)),
                          weighted_projected_abs_hi=report(Q(weighted_projected, wd*B))))
    units = {"weighted_vs_source": wd*B, "weighted_projected_vs_source": wd*B,
             "step_q24_units_vs_encoded": UNIT*B, "repeat_q24_units_vs_encoded": UNIT*B}
    if bits == 62:
        require(totals["unity"] == 32, "P377 spectral unity count")
        old = Q.from_float(6.449863360937339e-17)
        require(abs(Q(peaks["coefficient_vs_source"].upper, B)-old) < Q(1, 10**31),
                "P377 spectral coefficient")
    else:
        require(not totals["unity"] and totals["zero"] == totals["cut"],
                "no positive unity, no early zero")
    return dict(totals=dict(totals), slowest_example=first, record_sha=digest.hexdigest(),
                maxima={key: peak.render(units.get(key, B)) for key, peak in peaks.items()},
                grid=pages)



def spectrum_stream(encoded, bits):
    for elapsed in GRID:
        for rate in encoded:
            a = retention_product(rate*elapsed, bits)
            y = advance(0, SIGNAL, a, bits)
            yield (f"{rate} {elapsed} 0 {SIGNAL}\n".encode("ascii"),
                   f"{a} {y}\n".encode("ascii"), a, y)


def compare_formats(encoded):
    counters = Counter()
    max_hidden = max_shown = 0
    inputs_sha = sha256()
    old_sha, new_sha = sha256(), sha256()
    for old, new in zip(spectrum_stream(encoded, 62), spectrum_stream(encoded, 102)):
        require(old[0] == new[0], "same spectral source")
        inputs_sha.update(new[0])
        old_sha.update(old[1])
        new_sha.update(new[1])
        x, y = old[3], new[3]
        delta = abs(even(x, UNIT)-even(y, UNIT))
        counters["coefficient_differences"] += int((old[2] << 40) != new[2])
        counters["hidden_differences"] += int(x != y)
        counters["visible_differences"] += int(delta != 0)
        counters["direct_q24_retention_differences"] += int(
            even(old[2]*SIGNAL, 1 << 62) != even(new[2]*SIGNAL, 1 << 102))
        max_hidden = max(max_hidden, abs(x-y))
        max_shown = max(max_shown, delta)
    return dict(counters, largest_hidden_gap=max_hidden, largest_visible_gap=max_shown,
                input_sha=inputs_sha.hexdigest(), answers_62_sha=old_sha.hexdigest(),
                answers_102_sha=new_sha.hexdigest())


def audit():
    require(5**256 > B * 2**256 and 4**61*factorial(61) > B, "interval premises")
    bounds, proof = {}, {}
    for bits in WIDTHS:
        bounds[bits], proof[str(bits)] = global_bound(bits)
    rates, weights, encoded = source_data()
    error = max(abs(r-Q(u, S)) for r, u in zip(rates, encoded))
    require(error <= Q(1, 2*S), "quantization")
    return dict(
        kind="offline-integer-relaxation-v1", spectrum_sha=SOURCE,
        coefficient_limits=proof, edges=old_edges(), vectors=fixed_tests(bounds),
        spectrum=dict(
            rates=len(rates), times_us=list(GRID), coordinates=len(rates)*len(GRID),
            repeated_updates=len(rates)*sum(min(1000, n) for n in GRID),
            max_rate_encoding_abs_per_us_hi=report(error),
            weight_l1_hi=report(sum(abs(w) for w in weights)),
            same_grid_single_step=compare_formats(encoded),
            formats={str(k): spectral(k, bounds, rates, weights, encoded) for k in WIDTHS},
        ))


def main():
    p = ArgumentParser(description=__doc__)
    opts = p.add_mutually_exclusive_group()
    opts.add_argument("--cases", action="store_true", help="P377-compatible 20748-row input")
    opts.add_argument("--answers", action="store_true", help="expected coefficient + state output")
    opts.add_argument("--coefficients", action="store_true", help="5184 coefficients")
    opts.add_argument("--spectrum-cases", action="store_true", help="1812 spectral steps")
    opts.add_argument("--spectrum-answers", action="store_true", help="spectral coefficient + state")
    p.add_argument("--q62", action="store_true", help="use old format for the requested stream")
    args = p.parse_args()
    width = 62 if args.q62 else 102
    if args.cases or args.answers:
        sys.stdout.buffer.write(generate(width)[int(args.answers)])
    elif args.coefficients:
        for rate, dt in inputs():
            print(retention_product(rate*dt, width))
    elif args.spectrum_cases or args.spectrum_answers:
        for row in spectrum_stream(source_data()[2], width):
            sys.stdout.buffer.write(row[int(args.spectrum_answers)])
    elif args.q62:
        p.error("--q62 requires a stream option")
    else:
        print(json.dumps(audit(), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
