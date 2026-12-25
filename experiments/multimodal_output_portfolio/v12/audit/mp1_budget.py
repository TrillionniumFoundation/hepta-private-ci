"""Compile V9's synthetic joint draft task under an inclusive MP1 MAC cap.

Offline fitting needs SciPy/NumPy. The verifier, dispatch and mask adapter
use only the standard library. No model files are loaded. The task parameters
come from experiments/multimodal_output_portfolio/v9/{law_control,mp1_draft}.py
at e9baf6fcbb332b3cfdbb7db47e6e487de31d2637.
"""
from fractions import Fraction
from functools import lru_cache, partial
from itertools import combinations, product
import json
import math
import sys

MP1 = ("text", "audio", "image", "video")
ROLLOUT = ("text", "image", "audio", "video")
CAP, INIT, EMIT, REFINE = 351232, 3584, 330240, 8704
SENSORS = ((88, 91, 86, 89), (89, 96, 89, 80))
PROB = 100**9
MOM = PROB * 100**90
ETA = 40 * math.log1p(.03)
BITS = 16
DEN = 1 << BITS


def rollout_mask(present):
    """Presence vector in MP1 order to generation-rollout.v1 required mask.

    This is NOT a refinement mask or a missing-input bitmap.
    """
    if len(present) != 4 or any(type(b) is not bool for b in present):
        raise ValueError("expected four presence flags")
    if sum(present) < 2:
        raise ValueError("generation-rollout.v1 requires >=2 modalities")
    return sum(1 << ROLLOUT.index(m) for m, b in zip(MP1, present) if b)


def max_depth(control_macs, cap=CAP):
    """Hard path limit. Reserve a known total controller upper bound once."""
    if any(type(v) is not int or v < 0 for v in (control_macs, cap)):
        raise ValueError("invalid MAC bound")
    free = cap - INIT - EMIT - control_macs
    if free < 0:
        raise ValueError("cannot promise delivery")
    return min(2, free // REFINE)


def menu(depth, feedback):
    # (draft, first bit mask, second after observing zero, second after one)
    for draft in range(16):
        yield (draft, 0, 0, 0)
        if depth:
            for first in (1, 2, 4, 8):
                options = [0]
                if depth > 1:
                    options += [b for b in (1, 2, 4, 8) if b != first]
                for lo, hi in product(options, repeat=2):
                    if feedback or (lo == hi and (lo == 0 or lo > first)):
                        yield (draft, first, lo, hi)


def dispatch(entries, ticket, read_bit):
    """Online: consume one unsigned ticket and observe only purchased bits."""
    if type(ticket) is not int or not 0 <= ticket < DEN:
        raise ValueError("invalid ticket")
    for count, (draft, first, lo, hi) in entries:
        if ticket < count:
            y, bit, visits = draft, first, []
            while bit:
                visits.append(bit)
                value = read_bit(bit.bit_length() - 1)
                if type(value) is not bool:
                    raise ValueError("expected a binary observation")
                y = y | bit if value else y & ~bit
                bit = (hi if value else lo) if len(visits) == 1 else 0
            return y, visits
        ticket -= count
    raise ValueError("incomplete probability table")


@lru_cache(maxsize=2)
def rows(sensor):
    """Sum integer masses over 2×16×16 possible hidden worlds.

    Target and observation bits are conditionally independent across channels.
    Each entry gives moment numerator, law residual numerators and error mass.
    """
    target = [0] * 16
    # Preaggregate moment and error by possible observation word and output.
    mass = [0] * 16
    base = [[0] * 16 for _ in range(16)]
    err = [[0] * 16 for _ in range(16)]
    powers = [103**k * 100**(90-k) for k in range(91)]
    for z, t, obs in product(range(2), range(16), range(16)):
        freq = ((82, 16, 76, 18), (20, 84, 22, 73))[z]
        weights = ((12, 8, 12, 8), (8, 12, 8, 12))[z]
        p = (55, 45)[z]
        for j, a in enumerate(sensor):
            p *= freq[j] if t & (1 << j) else 100-freq[j]
            p *= 100-a if (t ^ obs) & (1 << j) else a
        target[t] += p
        mass[obs] += p
        for y in range(16):
            e = t ^ y
            conflict = ((e ^ (e >> 2)) & 3).bit_count()
            loss = 18*(e != 0) + 6*conflict + sum(
                w for j, w in enumerate(weights) if e & (1 << j)
            )
            base[obs][y] += p * powers[loss]
            err[obs][y] += p * (e != 0)
    if sum(mass) != PROB:
        raise ArithmeticError("normalization")
    table = {}
    for key in menu(2, True):
        draft, first, lo, hi = key
        moment, error = 0, 0
        d = [-t for t in target]
        for obs in range(16):
            m = first | (hi if first & obs else lo)
            y = draft ^ ((draft ^ obs) & m)
            work = m.bit_count() + (m & 10).bit_count()
            moment += base[obs][y] // 100**work * 103**work
            error += err[obs][y]
            d[y] += mass[obs]
        table[key] = (moment, d, error)
    return table


def score(table, entries):
    v = sum(n*table[k][0] for n, k in entries)
    d = [sum(n*table[k][1][i] for n, k in entries) for i in range(16)]
    e = sum(n*table[k][2] for n, k in entries)
    return v, sum(x*x for x in d), e


def fit(table, keys):
    """Dual search, then recover the best mixture in the active affine hull."""
    import numpy as np
    from scipy.optimize import minimize

    keys = list({(table[k][0], tuple(table[k][1])): k for k in reversed(keys)}.values())
    m = np.array([table[key][0]/MOM for key in keys])
    d = np.array([table[key][1] for key in keys], dtype=float) / PROB
    # min moment at ||D'w|| <= sqrt(.03). Dual is max t - sqrt(.03)||b||
    # with m_i + d_i.b >= t. The numerical optimizer only proposes a face.
    a = np.column_stack((d, -np.ones(len(m))))
    radius = np.sqrt(.03)

    def objective(x):
        return radius*np.linalg.norm(x[:-1]) - x[-1]

    def jac(x):
        return np.r_[radius*x[:-1]/max(1e-20, np.linalg.norm(x[:-1])), -1.]

    x = minimize(objective, np.r_[np.zeros(16), m.min()], jac=jac,
                 constraints={"type": "ineq", "fun": lambda u: a@u + m,
                              "jac": lambda u: a}, method="SLSQP",
                 options={"maxiter": 400, "ftol": 1e-13}).x
    idx = np.where(a@x + m < 1e-7)[0]
    face = d[idx]
    delta = face[1:] - face[0]
    gram = delta@delta.T
    center = np.linalg.solve(gram, -delta@face[0])
    direction = np.linalg.solve(gram, m[idx][1:]-m[idx][0])
    slack = .03 - np.linalg.norm(face[0]+center@delta)**2
    y = center - np.sqrt(slack) * direction / np.linalg.norm(direction@delta)
    w = np.r_[1-y.sum(), y]
    if not np.isfinite(w).all() or w.min() < 0:
        raise ArithmeticError("face recovery failed")
    keys = [keys[i] for i in idx]
    raw = DEN*w
    floor = np.floor(raw).astype(int)
    balance = DEN - int(sum(floor))
    best, naive = None, None
    for up in combinations(range(len(keys)), balance):
        entries = [(int(v)+(j in up), key) for j, (v, key) in enumerate(zip(floor, keys))]
        moment, sq, _ = score(table, entries)
        if set(up) == set(np.argsort(floor-raw)[:balance]):
            naive = sq
        if 100*sq <= 3*(PROB*DEN)**2 and (best is None or moment < best[0]):
            best = moment, entries
    if best is None or naive is None:
        raise ArithmeticError("no feasible rounding on the proposed face")
    return dict(entries=best[1], dual_e12=[round(float(v)*1e12) for v in x[:-1]],
                largest_remainder_mmd2=naive/(PROB*DEN)**2)


def verify(case):
    sensor = tuple(case["sensor"])
    if (sensor not in SENSORS or type(case["depth"]) is not int
            or case["depth"] not in (0, 1, 2) or type(case["feedback"]) is not bool):
        raise ValueError("unsupported problem")
    table = rows(sensor)
    keys = list(menu(case["depth"], case["feedback"]))
    entries = [(n, tuple(k)) for n, k in case["entries"]]
    if (sum(n for n, _ in entries) != DEN
            or any(k not in keys or type(n) is not int or n <= 0 for n, k in entries)):
        raise ValueError("invalid policy")
    b = case["dual_e12"]
    if len(b) != 16 or any(type(x) is not int for x in b):
        raise ValueError("invalid dual")
    v, sq, error = score(table, entries)
    if 100*sq > 3*(PROB*DEN)**2:
        raise ValueError("law cap exceeded")
    # Common integer denominator for the dual. Round the norm term upwards.
    scale = 10**12
    intercept = min(table[k][0]*scale + 100**90*sum(
        x*y for x, y in zip(b, table[k][1])) for k in keys)
    norm = math.isqrt(3*sum(x*x for x in b)) + 1
    lower = Fraction(10*intercept - norm*MOM, 10*scale*MOM)
    upper = Fraction(v, DEN*MOM)
    if not 0 <= upper-lower < Fraction(1, 1000000):
        raise ArithmeticError("insufficient primal-dual precision")
    start = 0
    for n, (draft, first, lo, hi) in entries:
        for ticket, obs in product((start, start+n-1), range(16)):
            def read_bit(j):
                return bool(obs & (1 << j))
            y, visits = dispatch(entries, ticket, read_bit)
            m = first | (hi if obs & first else lo)
            if len(visits) != m.bit_count() or sum(visits) != m or y != draft ^ ((draft ^ obs) & m):
                raise ArithmeticError("online dispatch disagrees with menu")
        start += n
    return dict(plans=len(keys), ce_lower=math.log(lower)/ETA,
                ce_upper=math.log(upper)/ETA, moment_gap=float(upper-lower),
                mmd2=sq/(PROB*DEN)**2, joint_error=error/(PROB*DEN))


def bind_policy(cases, sensor, control_macs, feedback=True):
    """Validate once on the host, then expose only the integer policy."""
    depth = max_depth(control_macs)
    selected = [c for c in cases if tuple(c["sensor"]) == tuple(sensor)
                and c["depth"] == depth and c["feedback"] == (feedback and depth == 2)]
    if len(selected) != 1:
        raise ValueError("profile missing or ambiguous")
    case = selected[0]
    verify(case)
    entries = tuple((n, tuple(k)) for n, k in case["entries"])
    return partial(dispatch, entries)


def run():
    cases = []
    for sensor, (depth, feedback) in product(SENSORS, ((0, False), (1, False),
                                                     (2, False), (2, True))):
        case = dict(sensor=sensor, depth=depth, feedback=feedback)
        case.update(fit(rows(sensor), list(menu(depth, feedback))))
        case["metrics"] = verify(case)
        cases.append(case)
    return cases


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(run(), indent=2, allow_nan=False))
    else:
        with open(sys.argv[1], encoding="utf-8") as f:
            for item in json.load(f):
                if any(not math.isclose(v, item["metrics"][k], rel_tol=1e-14)
                       for k, v in verify(item).items()):
                    raise ArithmeticError("frozen metrics disagree")
                print(item["sensor"], item["depth"], item["feedback"], item["metrics"])
