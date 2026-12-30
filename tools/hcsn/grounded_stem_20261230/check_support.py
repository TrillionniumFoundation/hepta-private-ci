"""Independent convex clipping and Decimal reference for a sealed pure math probe."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import hashlib, json, itertools

sealed = Path("finite_candidate.json").read_bytes()
assert hashlib.sha256(sealed).hexdigest() == "7d50ddaefd0954ff4c33f153b92b48dea044fa3cf0c1a7b26e2390715ab7579f"
payload = json.loads(sealed)
from decimal import Decimal as D, getcontext
from support_m4 import m4_box, project, EmptySupportBox

getcontext().prec = 135
beta = F.from_float(0.1)


def clip(xs, box):
    """Closed polygon clipping, no use of a support projection formula."""
    vertices = [(x, x*x) for x in sorted(set(xs))]
    for axis, sign, bound in ((0, 1, box[0]), (0, -1, box[1]),
                              (1, 1, box[2]), (1, -1, box[3])):
        out = []
        for a, b in zip(vertices, vertices[1:]+vertices[:1]):
            ia, ib = sign*(a[axis]-bound) >= 0, sign*(b[axis]-bound) >= 0
            if ia:
                out.append(a)
            if ia != ib:
                t = (bound-a[axis]) / (b[axis]-a[axis])
                out.append(tuple(u + t*(v-u) for u, v in zip(a, b)))
        vertices = list(dict.fromkeys(out))
    return vertices


def risk_order(p, q, b=beta):
    # For x<=y and b>0, y-x >= b(sqrt(w)-sqrt(v)). Squaring is safe
    # after checking the sign of w-v-((y-x)/b)^2.
    x, s = p
    y, t = q
    assert x <= y and b > 0
    v, w, d2 = 1+s-x*x, 1+t-y*y, ((y-x)/b)**2
    excess = w-v-d2
    return excess <= 0 or excess*excess <= 4*d2*v


def grid():
    means = tuple(map(F, [-4, -2, -1, 0, 1, 2, 4]))
    seconds = tuple(map(F, [0, 1, 3, 8, 16]))
    bands = list(itertools.product(itertools.combinations_with_replacement(means, 2),
                                   itertools.combinations_with_replacement(seconds, 2)))
    counts = {k: Counter() for k in ("negative","negative_zero","mixed","nonnegative")}
    for n in range(1, 5):
        for xs in itertools.combinations(means, n):
            kind = ("negative" if xs[-1] < 0 else "negative_zero" if xs[-1] == 0 and xs[0] < 0
                    else "mixed" if xs[0] < 0 else "nonnegative")
            count = counts[kind]
            for mab, sab in bands:
                box = (*mab, *sab)
                vertices = clip(xs, box)
                count["boxes"] += 1
                try:
                    p = project(box, xs)
                except EmptySupportBox:
                    assert not vertices
                    count["empty"] += 1
                    continue
                count["feasible"] += 1
                assert vertices
                a, b = min(x for x, s in vertices), max(x for x, s in vertices)
                l = [s for x, s in vertices if x == a]
                r = [s for x, s in vertices if x == b]
                assert (a, b, min(l), max(l), min(r), max(r)) == tuple(vars(p).values())
                low, high = p.risk_points()
                assert low in vertices and high in vertices
                assert all(risk_order(low, v) and risk_order(v, high) for v in vertices)
                count["vertices_checked"] += len(vertices)
                if min(r) > max(l):
                    count["naive_inversion"] += 1
                if xs[-1] <= 0:
                    a0, b0, c, d = m4_box(box, xs)
                    assert b0 == min(b0, -c/4) and a0*a0 <= d
                    assert low == (a0, min(d, -4*a0))
                    assert high == (b0, max(c, b0*b0))
                    assert all(a0 <= x <= b0 and c <= s <= d for x,s in vertices)
                    count["m4_equal_extrema"] += 1
                else:
                    try:
                        m4_box(box, xs)
                    except ValueError:
                        count["rejected_m4"] += 1
                    else:
                        raise AssertionError("outside M4")
    assert sum(r["boxes"] for r in counts.values()) == 98*420
    return counts


def counterexamples():
    full = tuple(map(F, [-4,0,0,16]))
    xs = tuple(map(F, [-2,-1]))
    tight = m4_box(full, xs)
    x, s = F(-3,2), F(9,4)
    assert tight[0] <= x <= tight[1] and tight[2] <= s <= tight[3] and x*x <= s <= -4*x
    assert not clip(xs, (x,x,s,s))
    for support in ((1,2), (-1,3)):
        q = project(tuple(map(F, [-4,4,0,16])), tuple(map(F,support)))
        assert q.s_lo_right > q.s_hi_left
    # Risk monotonicity can fail for a parameter outside the contract.
    assert not risk_order((F(-4),F(16)),(F(-15,4),F(15)),F(1))
    try:
        m4_box(tuple(map(F, [-1,-1,2,2])), (F(-1),))
    except EmptySupportBox:
        assert "value" in payload["impossible_without_support"]
    else:
        raise AssertionError("impossible singleton")
    # Check the endpoint representation limit in the adapter.
    try:
        m4_box(full, (F(-1, 2**150),))
    except OverflowError:
        pass
    else:
        raise AssertionError("avoid silent rounding of overwide endpoint")
    return {"not_set_equal": True, "naive_inverts_nonnegative_and_mixed": True,
            "beta_above_contract_nonmonotone": True, "impossible_singleton_filtered": True,
            "tight_endpoint_bit_limit_enforced": True}


def decimal(x):
    return D(x.numerator) / D(x.denominator)


def phi(v):
    m, s = map(decimal,v)
    return m - D.from_float(0.1)*((1+s-m*m).sqrt()-1)


def h(x):
    return ((1 + D.from_float(0.02))*x +
            D.from_float(0.005)*(((x.exp()+(-x).exp())/2).ln()))


def inverse(y):
    a, b = D(-4), D(0)
    for _ in range(340):
        mid = (a+b)/2
        if h(mid) <= y:
            a = mid
        else:
            b = mid
    return (a+b)/2


def point(raw):
    return D(raw) / D(2**256)


def encloses(interval, *tests):
    assert interval["denominator_bits"] == 256
    lo, hi = point(interval["lo_units"]), point(interval["hi_units"])
    assert all(lo <= x <= hi for x in tests)
    return max(min(t-lo, hi-t) for t in tests)


def independent_decimal():
    errors = []
    for case in payload["probes"]:
        xs = tuple(map(F, case["xs"]))
        box = tuple(map(F, case["raw"]))
        v = clip(xs, box)
        lo, hi = min(map(phi, v)), max(map(phi, v))
        data = case["result"]
        encloses(data["phi_min"], lo)
        encloses(data["phi_max"], hi)
        lhs = inverse(lo-D(1)/64)
        rhs = inverse(hi-D(1)/192)
        encloses(data["value"], lhs, rhs)
        errors.extend([lhs-point(data["value"]["lo_units"]),point(data["value"]["hi_units"])-rhs])
    assert max(errors) < D(2)**(-159)
    assert set(payload["refusals"].values()) == {"INPUT_REJECTED"}
    assert len(payload["refusals"]) == 2
    report = dict(checked=len(errors), max_endpoint_offset=str(float(max(errors))),
                  refusal_count=len(payload["refusals"]))
    trees = payload["trees"]
    assert {k:t["policy"][0] for k,t in trees.items()} == {"raw":0,"tight":1,"tight_old":0}
    first, second = [z["backup"]["value"] for z in trees["tight"]["root"]["actions"]]
    margin = point(second["lo_units"])-point(first["hi_units"])
    assert margin > D(0)
    report["action_separation_lower"] = str(float(margin))
    report["policy_root"] = {}
    for key, tree in trees.items():
        node = tree["root"]
        report["policy_root"][key] = {
            "action": tree["policy"][0],
            "regret_bound": float(point(tree["regret_upper_units"])),
            "lower": float(point(node["policy_lower_units"])),
            "upper_opt": float(point(node["optimal_upper_units"]))}
    assert len(payload["attempted_success"]) == 11
    return report


if __name__ == "__main__":
    report = dict(frozen_outputs_sha256=hashlib.sha256(sealed).hexdigest(),
                  arithmetic=independent_decimal(), counterexamples=counterexamples(),
                  grid=grid(), authority="DENY_ALL", complete_host_fee=None, natural_calibration=None)
    data = json.dumps(report,sort_keys=True,indent=2).encode()+b"\n"
    path = Path("finite_support_result.json")
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    assert data == path.read_bytes()
    print(data.decode())
    print(path.name,len(data),hashlib.sha256(data).hexdigest())
