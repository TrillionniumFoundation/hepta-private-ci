"""Rational tests only. No model, examples, captured labels or solver invoked."""
from pathlib import Path
import hashlib
import itertools
import json
import sys
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parent))
from signed_prefix import (F, N, K, S, R, C, BETA, M, D, D_NEG, LAMBDA, RHO,
    require, Plan, independent, joint, threshold, shared_tariff, radical_sign,
    radical_interval, risk_interval, risk_test, paired_delta, slope_boxes,
    gap_sign, rank_plan, screen, compare, outward_ticks, floor_at, ceil_at)

SOURCE = ("source_root/science_repo/research/ndu_portfolio_continuation_20261229/"
          "natural_inputs/shared_capture_compute_choice_v1/")
PINS = {
    "source_root/THEORY_AND_INTERFACE_V1_ZH.md":
        "1d7e7fa2079b2a95c9903867800bd08406dcb0b9520d7de7bc706eed93b03392",
    "basis_originals/091/COMPUTE_CHOICE_NDU_THEOREM_V2_ZH.md":
        "3f57c4192fd82f1eaa55dde65d52f3d9a854f6bd1151454471980408ecbd8414",
    "basis_originals/092/COPY15_TO5_DOMINANCE_V1_ZH.md":
        "c57d68fa332aee06b69d1f397eb282d88bd3e3d1a4861774ba11d91725c8af27",
    SOURCE+"choice_contract.py":
        "9b93ddcd74845c38eaf47b390085aedc7e6c2e40676a14a598b354a01bd95682",
    SOURCE+"interval_proof.py":
        "288c4643f3103a3d9153febe27da9e59c51a8f364976890c7ca10f275129001f",
    SOURCE+"prefix_bounds.py":
        "3b7fa7624552933189453bd41854b7805087adfce0b30064853b8bc651a065eb",
}

ZERO = (0,)*N
BOX = ((D, C),)*N
NEGBOX = ((D_NEG, C),)*N


def ticked(bounds):
    return dict(whole_tick_cover=outward_ticks(bounds), sign=gap_sign(bounds))


def simple(ticks, *fees):
    return Plan(((ticks, 1),), tuple(fees)+(0,)*(N-len(fees)))


def changes(a, b):
    return tuple(F(t-u, S) for u, t in zip(a.fees, b.fees))


def check_vertices():
    counts = Counter()
    def audit(delta, fees, slopes):
        values = []
        cutoffs = []
        for bs in itertools.product(*slopes):
            discount = F(1)
            cost = F(0)
            for b, a in zip(bs, fees):
                discount *= b
                cost += discount*a
            cutoffs.append(cost/discount)
            values.extend(x*discount-cost for x in delta)
        result = joint(delta, fees, slopes)
        z = threshold(fees, slopes)
        wide = independent(delta, fees, slopes)
        require(result == (min(values), max(values)), "attained extrema")
        require(z == (min(cutoffs), max(cutoffs)), "threshold extrema")
        require(wide[0] <= result[0] <= result[1] <= wide[1], "nesting")
        direct = 1 if delta[0] > z[1] else -1 if delta[1] < z[0] else 0
        require(direct == gap_sign(result), "same decision")
        counts["fee_delta_boxes"] += 1
        counts["expanded_vertex_values"] += len(values)
        counts["strictly_tighter"] += int(result != wide)
        counts["extra_strict_signs"] += int(not gap_sign(wide) and bool(direct))
    states = [(-4, -2), (-2, 0), (-2, 3), (0, 0), (1, 3)]
    for n in range(1, 5):
        slopes = tuple((F(8+i, 10+i), F(12+i, 13+i)) for i in range(n))
        for fees in itertools.product((F(-2, 1000), F(0), F(2, 1000)), repeat=n):
            for a, b in states:
                audit((F(a, 1000), F(b, 1000)), fees, slopes)
    for u in range(1, 9):
        a = tuple(F(((i*u+3) % 7)-3, 10_000) for i in range(8))
        audit((F(-1, 20_000), F(1, 40_000)), a, NEGBOX)
    return dict(counts)


def same_radical_sign(q, r, u):
    # Independent reference for sign(q+u*sqrt(r)).
    if q == 0:
        return (u > 0)-(u < 0)
    if u == 0 or (u > 0) == (q > 0):
        return (q > 0)-(q < 0)
    f = q*q-r*u*u
    return ((q > 0)-(q < 0))*((f > 0)-(f < 0))


def radical_tests():
    count = ties = 0
    for r, i, j, k in itertools.product((1, 2, 3), range(3, 7), range(3, 7), range(-12, 13)):
        p, t, q = F(i, 3), F(j, 3), F(k, 6)
        a, b = r*p*p, r*t*t
        true = same_radical_sign(q, r, p-t)
        m = radical_interval(q, a, b)
        require(radical_sign(q, a, b) == gap_sign(m) == true, "radical sign")
        require(same_radical_sign(q-m[0], r, p-t) >= 0 and
                same_radical_sign(q-m[1], r, p-t) <= 0, "conjugate bracket")
        count += 1
        ties += int(not true)
    return dict(trials=count, exact_equalities=ties)


def negative_counterexample():
    a = simple(-5_000_000_000, 85_000_000)
    b = simple(-5_100_000_000)
    t = F(-1, 100)
    fake = D**8*t + D*F(85, 10_000)
    require(fake > 0 and D_NEG**7 > F(85, 100), "wrong sign")
    true = joint((t, t), changes(a, b), NEGBOX)
    require(true[1] < 0 and compare(a, b)["sign"] < 0, "signed failure")
    unsound_max = C**8*t+C*F(85, 10_000)
    require(unsound_max < fake, "baseline extension inverted")
    # A valid *ordered* interval with a false positive lower endpoint.
    # Use a nonzero support width via a second atom with very small mass.
    almost = Plan(((-5_100_000_000, 99), (-5_080_000_000, 1)), ZERO)
    low = fake
    high = C**8*F(-8, 1000)+C*F(85, 10_000)
    require(0 < low < high and compare(a, almost)["sign"] < 0, "ordered false positive")
    return dict(incorrect_extension_lower_ticks=outward_ticks((fake, fake))[0],
                inverted_upper_ticks=outward_ticks((unsound_max, unsound_max))[1],
                valid_signed=ticked(true), ordered_naive=ticked((low, high)),
                actual_ordered_example=ticked(compare(a, almost)["gap"]))


def shared_stage():
    a = simple(-10_000_001)
    b = simple(0, *([0]*7+[10_000_000]))
    delta = paired_delta(a, b)
    f = changes(a, b)
    g = independent(delta, f, BOX)
    r = joint(delta, f, BOX)
    require(g[0] < 0 < g[1] and r[0] > 0, "one-tick coalescence")
    require(r == (D**8/S, C**8/S), "shared coefficient")
    require(compare(a, b)["sign"] == 1 and compare(b, a)["sign"] == -1, "orientation")
    equal = simple(-10_000_000)
    require(compare(equal, b)["sign"] == 0, "no equality pruning")
    return dict(uncoupled=ticked(g), shared=ticked(r), exact_tie_retained=True)


def shared_clock_mistake():
    a = simple(0, 0, 312_500_000, 0)
    b = simple(0, 50_000_000, 210_500_000, 52_020_001)
    f = changes(a, b)
    require(f[0] == F(1, 200) and f[1] == -2*f[0]*F(51, 50)
            and f[2] == f[0]*F(51, 50)**2+F(1, S), "polynomial identity")
    all_equal = joint((0, 0), f, NEGBOX)
    local = compare(a, b)
    require(not gap_sign(all_equal) and local["gap"][0] > 0, "local sign reversal")
    require(local["slopes"][1][0] > local["slopes"][2][1], "separate secants")
    return dict(single_slope_false_sign=-1, ordinary_box=ticked(all_equal),
                local=ticked(local["gap"]), stage_intervals_disjoint=True)


def tariff_cases():
    def fee(t):
        return (-t,)+(F(0),)*6+(t,)
    small, large = F(1, 1000), F(2, 1000)
    legal = shared_tariff([(0, fee(t)) for t in (small, large)], NEGBOX)
    split = shared_tariff([(0, (-x,)+(0,)*6+(y,)) for x, y in
                           itertools.product((small, large), repeat=2)], NEGBOX)
    require(legal[0] > 0 and split[0] < 0 < split[1], "common price")
    # Defer a charge but slightly increase its nominal total.
    f = (-small,)+(0,)*6+(F(105, 100)*small,)
    delayed = joint((0, 0), f, NEGBOX)
    require(sum(f) > 0 and delayed[0] > 0, "undiscounted total failed")
    return dict(common_unit_price=ticked(legal), split_price_relaxation=ticked(split),
                later_but_more_expensive=ticked(delayed))


def almost_tied():
    base = rank_plan(100, [50], [1], ZERO)
    report = []
    for t in (100_044_722, 100_044_723):
        trial = rank_plan(100, [51], [1], [0]*7+[t])
        uncentered = joint(risk_interval(base, trial), changes(base, trial), slope_boxes(base, trial))
        r = compare(base, trial)
        require(gap_sign(uncentered) == 0 and r["sign"] == gap_sign(r["gap"]), "strict rootless")
        require(r["sign"] == (1 if t == 100_044_722 else -1), "one tick boundary")
        report.append(dict(fee=t, before=ticked(uncentered), after=ticked(r["gap"])))
    return report


def four_edits():
    # Synthetic counts, not repository measurements. Rotate hits to expose
    # both gain and loss on every paired support. No examples are read.
    hist = [[60, 72, 84], [58, 76, 86], [64, 79, 87], [61, 80, 90], [65, 81, 91]]
    offsets = [0, 23, 44, 69, 12]
    patterns = Counter(tuple((j-t) % 100 < a[0] for a, t in zip(hist, offsets))
                       for j in range(100))
    fees = []
    for k in range(5):
        fees.append((0, 10_000_000*(k >= 1), 0, 20_000_000*(k >= 2),
                     0, 20_000_000*(k >= 3), 0, 130_000_000*(k >= 4)))
    paired = [Plan(tuple((0 if flag[k] else -S, w) for flag, w in patterns.items()), fees[k])
              for k in range(5)]
    single = [rank_plan(100, row[:1], [1], costs) for row, costs in zip(hist, fees)]
    nested = [rank_plan(100, row, [4, 2, 1], costs, nested=True) for row, costs in zip(hist, fees)]
    raw = []
    max_bits = 0
    for a, b in itertools.combinations(paired, 2):
        lo, hi = paired_delta(a, b)
        require((lo, hi) == (-1, 1), "signed joint support")
        raw.append(gap_sign(joint((lo, hi), changes(a, b), NEGBOX)))
    for group in (single, nested):
        for a, b in itertools.combinations(group, 2):
            r, reverse = compare(a, b), compare(b, a)
            require(reverse["sign"] == -r["sign"], "antisymmetry")
            require(reverse["gap"] == (-r["gap"][1], -r["gap"][0]), "reversed bounds")
            for endpoint in (*r["gap"], *r["tariff"]):
                max_bits = max(max_bits, abs(endpoint.numerator).bit_length(),
                               endpoint.denominator.bit_length())
    a, b = screen(single), screen(nested)
    require(not any(raw) and screen(paired) == a, "marginal consistency")
    require(a["survivors"] == [2] and b["survivors"] == [4], "two objectives")
    require(max_bits < 1024, "stored endpoints")
    return dict(n=100, counts=hist, ordered_fees=fees, grouped_atoms=len(patterns),
                minmax_strict_edges=sum(map(bool, raw)), first_hit=a, nested_4_2_1=b,
                max_endpoint_bits=max_bits)


def rejections():
    bad = [
        lambda: simple(1), lambda: simple(-4*S-1), lambda: simple(0, None),
        lambda: simple(0, -1), lambda: simple(0, True),
        lambda: simple(0, int(S*R)+1), lambda: Plan(((0, 0),), ZERO),
        lambda: rank_plan(20, [3, 5], [1, 1], ZERO),
        lambda: rank_plan(20, [6, 5], [1, 1], ZERO, nested=True),
        lambda: rank_plan(20, [3], [1], ZERO[:-1]),
        lambda: paired_delta(simple(0), rank_plan(4, [2], [1], ZERO)),
        lambda: joint((-1, 0.5), ZERO, BOX),
        lambda: joint((0, 0), (0,), [(0, 1)]),
        lambda: shared_tariff([], BOX),
    ]
    for f in bad:
        try:
            f()
        except ValueError:
            continue
        raise AssertionError("invalid case accepted")
    return len(bad)


def audit():
    require(BETA*M <= 1 and 0 <= LAMBDA < RHO and R <= (RHO-LAMBDA)*M, "box")
    return dict(source_pins=PINS, input_scope="theory plus synthetic integer controls only",
                vertex_checks=check_vertices(), radicals=radical_tests(),
                negative=negative_counterexample(), one_tick=shared_stage(),
                varying_secants=shared_clock_mistake(), prices=tariff_cases(),
                adjacent_exact_fees=almost_tied(), speech_style_synthetic=four_edits(),
                invalid_inputs_rejected=rejections())


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--basis":
        for filename, pin in PINS.items():
            data = (Path(sys.argv[2])/filename).read_bytes()
            require(hashlib.sha256(data).hexdigest() == pin, "source changed")
    elif len(sys.argv) != 1:
        raise SystemExit("usage: verify_signed_prefix.py [--basis PATH]")
    print(json.dumps(audit(), indent=2, sort_keys=True))
