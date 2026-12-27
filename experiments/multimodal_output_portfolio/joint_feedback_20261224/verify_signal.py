"""Fast cross-check of table behavior, physical integrations, integer enclosures and source bindings."""
import json
import math
import hashlib
import numpy as np
from merton_signal import condition, density
from signal_dyadic import U, q, cdf, exponential, PI
from signal_exact import portfolio
from signal_table import read as tables, quantities, slot, action, COUNT, UNIT
from signal_quadratic import cell
from spread import workload
from verify_extension import check, close, read, sha
import verify_extension as ev


def tables_check(t):
    for kind, rows in t.items():
        check(action(rows) == quantities(rows[0]), "first")
        check(action(rows, -100) == quantities(rows[1]) and action(rows, 100) == quantities(rows[-1]), "tail")
    for i in range(COUNT):
        left = -9+18*i/COUNT
        check(slot(left) == slot(left+9/COUNT) == i+1, "half-open grid")
        if i:
            check(slot(math.nextafter(left, -math.inf)) == i, "previous cell")
    for i in (0, 256, 13730, 28008, 32240, 32767, 32768, 33901, 36000, 45001, COUNT-1):
        rows = t["dynamic"]
        loss, grad, weight, r, p = cell(i, portfolio(rows[0]), portfolio(rows[i+1]))
        u, b = [np.array(quantities(rows[j]))/UNIT for j in (0, i+1)]
        a, w = np.polynomial.legendre.leggauss(12)
        x = (2*i+1-COUNT+a)*(9./COUNT)
        v, g, _ = condition(x, x, u, np.tile(b, (len(a), 1)))
        estimates = ((w*density(x)) @ np.column_stack((v, g, np.ones_like(x))))*(9./COUNT)
        for bound, y in zip((loss, *grad, p), estimates):
            tol = 5.e-14*max(abs(y), 1.e-17)
            check(bound.l/U-tol <= y <= bound.h/U+tol, "independent quadrature")
        check(weight.l > 0 and r.l >= 0, "curvature")


def verify():
    ref, live, a, b = map(read, ("signal-results", "spread-results", "signal-exact", "signal-quadratic"))
    for d in (ref, live, a, b):
        for k, h in d["sources"].items():
            check(sha(k) == h, k)
    build = read("spread-build")
    payload = (json.dumps(workload(), separators=(",", ":"))+"\n").encode()
    check(build["source"] == sha("spread.hia") and build["shared"] == live["elf"] and
          build["workload"] == hashlib.sha256(payload).hexdigest() and not build["adopted"] and
          build["backend"] == "hia-direct" and len(build["checks"]) == 3 and
          all(v["status"] == "proved" and not v["global_safety_proved"] for v in build["checks"]), "ELF")
    check(live["tests"] == dict(calls=33152, rejected=13864) and
          live["calls"] == sum(p["calls"] for p in live["plans"].values()) == 524312, "native")
    for name, p in live["plans"].items():
        check(p["max_ticks"] <= 1. and p["calls"] == 4*p["rows"], "capacity")
    for entries in ref["candidates"].values():
        check([e["order"] for e in entries] == [16, 32, 64], "orders")
        for e in entries:
            close(sum(e["first"]), 1., "initial")
            check(min(e["first"]) >= 0 and e["gap"] < 5.e-7, "candidate")
    for row in ref["outcomes"]:
        check(row["n"] == row["rows"]*row["refine"] and row["lower"] <= row["upper"] and
              row["ce"][0] <= row["ce"][1], "integration")
    check(a["bins"] == b["bins"] == COUNT and a["precision"] == b["precision"] == 192
          and a["scale"] == b["scale"] == 10**14, "arithmetic")
    r = a["results"]
    check(r["dynamic"]["ce"][0] > r["commit"]["optimal_ce"][1] and
          r["commit"]["ce"][0] > r["equal"]["ce"][1] and
          r["equal"]["ce"][0] > r["independent"]["ce"][1], "strict comparisons")
    check(b["gain"] == b["ce"][0]-r["commit"]["optimal_ce"][1] and
          b["regret"] == b["optimal_ce"][1]-b["ce"][0] and 0 <= b["regret"] < 60000, "global gap")
    check(b["ce"][0] <= b["ce"][1] <= b["optimal_ce"][1] <= r["dynamic"]["optimal_ce"][1] and
          b["gain"] > 181000000000, "strict gain")
    for k in ("commit", "equal"):
        v = live["plans"][k]["exact"]
        check(r[k]["ce"][0]/a["scale"] <= v <= r[k]["ce"][1]/a["scale"], "constant rule")
    close(PI.l/U, math.pi, "pi")
    for j in range(-100, 101):
        z = q(j, 10)
        close(cdf(z).l/U, math.erfc(-j/10./math.sqrt(2.))/2., "cdf")
        close(exponential(z).h/U/math.exp(j/10.), 1., "exp")
    tables_check(tables())
    print(ev.count)


if __name__ == "__main__":
    verify()
