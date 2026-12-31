"""Independent verifier of frozen F32 readouts. No optimizer imports."""
from pathlib import Path
from fractions import Fraction as F
import math
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from frozen import ROOT, SOURCE, check, sha, tasks, get, np, json

N = 60
BUDGET = 4
GAMMA = F(2*N + 3, 2**53 - (2*N + 3))
TINY = F(4*N + 4, 2**1074)


def q(v):
    return F.from_float(float(v))


def dot(x, y):
    check(len(x) == len(y))
    return sum((a*b for a, b in zip(x, y)), F(0))


def away(x, direction):
    y = float(x)
    if direction*(q(y) - x) < 0:
        y = math.nextafter(y, direction*math.inf)
    check(direction*(q(y) - x) >= 0)
    return y


def upper_sqrt(x):
    y = math.sqrt(away(x, 1))
    while q(y)**2 < x:
        y = math.nextafter(y, math.inf)
    return y


def decode(items, n):
    out = {}
    for i, x in items:
        check(type(i) == int and 0 <= i < n and i not in out)
        out[i] = q(float.fromhex(x))
    return out


def check_minor(h, matching):
    # Independent fraction-free Bareiss elimination on the claimed square minor.
    rows, cols = zip(*matching)
    size = len(h[0])
    check(len(rows) == len(set(rows)) == size and list(cols) == list(range(size)))
    check(min(rows) >= 0 and max(rows) < len(h))
    a = []
    for i in rows:
        unit = max(x.denominator for x in h[i])
        row = [v*unit for v in h[i]]
        check(all(z.denominator == 1 for z in row))
        a.append([int(z) for z in row])
    divisor = 1
    for j in range(size-1):
        pivot = a[j][j]
        check(pivot != 0)
        for i in range(j+1, size):
            for c in range(j+1, size):
                v, rem = divmod(a[i][c]*pivot - a[i][j]*a[j][c], divisor)
                check(rem == 0)
                a[i][c] = v
        divisor = pivot
    check(a[-1][-1] != 0)
    return dict(exact_rank=size, cleared_minor_det_bits=a[-1][-1].bit_length())


class Audit:
    def __init__(self, p):
        self.p = p
        self.h = [list(map(q, row)) for row in p["h"]]
        self.r = list(map(q, p["r"]))
        self.y = p["y"].tolist()
        self.m = list(map(q, p["m"]))
        self.v = [2*q(w) for w in p["prior"][1]]
        self.z = [dot(row, self.v) for row in self.h]
        self.sel = p["chosen"].tolist()
        self.old = p["old"].tolist()
        check(all(self.y[i]*self.z[i] < 0 for i in self.sel))
        check(all(self.y[i]*self.z[i] >= self.m[i] for i in self.old))

    def dual(self, k, lam, factor):
        # Any nonnegative ray gives valid bounds on the 354-row problem.
        check(all(v >= 0 for v in lam.values()))
        c = [sum((u*self.y[i]*self.h[i][j] for i, u in lam.items()), F(0))/self.r[j]
             for j in range(k, N)]
        d = max(F(0), sum((u*(factor*self.m[i] - self.y[i]*self.z[i]) for i, u in lam.items()), F(0)))
        square = dot(c, c)
        check(square or not d)
        return (d/max([F(1)] + list(map(abs, c))), d**2/(4*square) if square else F(0))

    def drift(self, k, audit):
        h_old = [self.h[i][k:] for i in self.old]
        out = check_minor(h_old, audit["old346_rank"]["minor"])
        lower = F(0)
        for i in self.sel:
            rec = audit["reconstruction"][str(i)]
            if rec["status"] != 0:
                continue
            coeff = decode(rec["coeff"], len(self.old))
            residual = max(abs(self.h[i][j] - sum(u*h_old[l][j-k] for l, u in coeff.items()))/self.r[j]
                           for j in range(k, N))
            size = sum(map(abs, coeff.values()))
            gain = self.m[i] - self.y[i]*self.z[i]
            required = (gain - BUDGET*residual)/size
            if required > lower:
                lower = required
                out.update(selected=i, residual_inf=away(residual, 1), expansion_l1=away(size, 1))
        out["max_old_score_change_lower"] = away(lower, -1)
        return out

    def verify(self, tag, v):
        k = v["lock"]
        check(k == (24 if tag.startswith("lock24_") else 0))
        w = get(v["stored"], "<f4").reshape(2, N)
        check(np.isfinite(w).all() and np.array_equal(w[0], -w[1]))
        locked = w[:, :24].tobytes() == self.p["prior"][:, :24].tobytes()
        check(not k or locked)
        if tag == "reference_l1":
            check(w.tobytes() == self.p["reference"].tobytes())
        if tag == "prior":
            check(w.tobytes() == self.p["prior"].tobytes())
        eff = [2*q(x) for x in w[1]]
        edit = [(a-b)*s for a, b, s in zip(eff, self.v, self.r)]
        cost = sum(map(abs, edit))
        energy = dot(edit, edit)/4
        actual = self.p["h"] @ w.astype(float).T
        actual = list(map(q, actual[:, 1] - actual[:, 0]))
        exact = [dot(row, eff) for row in self.h]
        mag = list(map(abs, eff))
        radius = [GAMMA*dot(list(map(abs, row)), mag) + TINY for row in self.h]
        observed = [abs(a-b) for a, b in zip(actual, exact)]
        check(all(e <= b for e, b in zip(observed, radius)))
        gaps = [s*z - m - b for s, z, m, b in zip(self.y, exact, self.m, radius)]
        failed = [i for i, g in enumerate(gaps) if g < 0]
        def signs(ids):
            return sum((actual[i] > 0) != (self.y[i] == 1) for i in ids)
        lam = decode(v["dual"], len(self.h))
        lo1, lo2 = self.dual(k, lam, F(1))
        b1, b2 = self.dual(k, lam, q(v["multiplier"]))
        if not failed:
            check(cost >= lo1 and energy >= lo2)
        drift = max(abs(exact[i]-self.z[i]) for i in self.old)
        measured = dict(field_sha=sha(w.tobytes()), columns_changed=sum(bool(x) for x in edit),
            locked_24_bytes=locked, cost_l1=away(cost, 1), energy=away(energy, 1),
            exact_cost_l1=str(cost), exact_energy=str(energy),
            max_old_score_change=away(drift, 1), old_exact_unchanged=sum(exact[i]==self.z[i] for i in self.old),
            failed_margins=failed, certified=354-len(failed), valid_with_budget=not failed and cost <= BUDGET,
            excess_min=away(min(gaps), -1), max_dot_error=away(max(observed), 1),
            max_dot_bound=away(max(radius), 1), failed_requested_including_guard=sum(
                g < (q(v["multiplier"])-1)*m for g, m in zip(gaps, self.m)),
            repair_wrong=signs(self.sel), old_sign_flip=signs(self.old),
            old_dynamic_flip=signs(np.flatnonzero(self.p["roles"] == "dynamic_old_sign")),
            dual_l1_lower=away(lo1, -1), dual_energy_lower=away(lo2, -1),
            buffered_l1_lower=away(b1, -1), buffered_energy_lower=away(b2, -1))
        return measured, (lo1, lo2), (cost, energy), drift

    def case(self, case):
        stats = {}
        cert = {}
        for k in (0, 24):
            lock = "lock" + str(k)
            v = {key: self.verify(key, rec) for key, rec in case["variants"].items() if rec["lock"] == k}
            best1 = max(x[1][0] for x in v.values())
            best2 = max(x[1][1] for x in v.values())
            d = self.drift(k, case["audit"][lock])
            for key, (r, _, (cost, energy), drift) in v.items():
                if r["certified"] == 354:
                    check(cost >= best1 and energy >= best2)
                    r["dist_to_unique_energy_optimum_upper"] = upper_sqrt(4*(energy - best2))
                    if cost <= BUDGET:
                        check(drift >= q(d["max_old_score_change_lower"]))
                stats[key] = r
            valid = [x[2] for x in v.values() if x[0]["valid_with_budget"]]
            check(valid)
            d.update(l1_lower=away(best1, -1), l1_upper=away(min(x for x, y in valid), 1),
                     energy_lower=away(best2, -1), energy_upper=away(min(y for x, y in valid), 1))
            cert[lock] = d
        return dict(certificate=cert, measurements=stats)


def main():
    raw = (ROOT / "EDITS.json").read_bytes()
    package = json.loads(raw)
    check(package["upstream"] == SOURCE)
    report = dict(edits_sha=sha(raw), cases={})
    for name, p in tasks():
        case = Audit(p).case(package["cases"][name])
        report["cases"][name] = case
        print(name, case["certificate"], flush=True)
        for tag, v in case["measurements"].items():
            print(tag, v["certified"], v["repair_wrong"], v["old_sign_flip"],
                  "%.10g %.10g %.10g" % (v["cost_l1"], v["energy"], v["max_old_score_change"]), flush=True)
    result = (json.dumps(report, indent=1, sort_keys=True, allow_nan=False) + "\n").encode()
    dest = ROOT / "RESULTS.json"
    if sys.argv[1:] == ["--write"]:
        with dest.open("xb") as f:
            f.write(result)
    else:
        check(not sys.argv[1:] and result == dest.read_bytes(), "verifier replay mismatch")
    print(dest.name, len(result), sha(result), flush=True)


if __name__ == "__main__":
    main()
