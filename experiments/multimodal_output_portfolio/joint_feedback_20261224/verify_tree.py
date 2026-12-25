"""Dependency-free checks on tree study accounting and every public decision."""
from itertools import product
from math import hypot, isfinite
from statistics import mean
from verify_spoken import require, sources, read

FITS = [list(s) for s in product((6101, 6102, 6103), ("leak", "paired"),
                                 ("mean", "constant", "terminal", "recursive"))]
MODELS = [[k, f] for k in ("empirical", "unknown") for f in (0., 1./512., 1./32., .25, 1.)
          if k == "empirical" or f > 0.]


def close(a, b, tol=3.e-12):
    require(isfinite(a) and isfinite(b) and abs(a-b) <= tol)


def u(x):
    return x-.45*(hypot(x-.6, .35)-.35)


def metric(row):
    require(len(row) == 13 and all(map(isfinite, row)))
    require(row[1] <= row[0]+1.e-12 and all(x <= 1. for x in row[:4]))
    require(0. <= row[4] <= 2./256. and min(row[5:]) >= 0. and max(row[9:]) <= 1.)
    require(sum(a*b for a, b in zip(row[9:], (4, 8, 8, 16))) <= 15.+1.e-12)
    require(row[0] <= 1.-sum(row[5:9])/8.-max(row[5:9])/2.-row[4]+1.e-12)


def study():
    spec = read("tree-source.json")
    sources(spec)
    run = read("tree-compute.json")
    require(run["source_sha256"] == spec["program"] and run["state"] == "REJECTED" and
            run["runtime_submit_attempts"] == run["kernel_submit_attempts"] == 0)
    r = read("tree-cpu.json")
    sources(r)
    require(r["fits"] == FITS and r["device"] == "cpu" and not r["actual_cuda"] and
            r["steps"] == 192 and len(r["start"]) == len(r["final"]) == len(FITS) and
            len(set(r["start"]+r["final"])) == 27 and r["draw"] == spec["array"])
    require([x["step"] for x in r["trace"]] == [1, 8, 32, 96, 192])
    for z in r["trace"]:
        require(len(z["losses"]) == 24 and all(isfinite(a+b) and b >= 0. for a, b in z["losses"]))
    for i in range(24):
        require(r["start"][i] == r["start"][8*(i//8)])
    for panel, n in zip(["train", "dev"], spec["samples"], strict=True):
        d = r[panel]
        require(d["n"] == n and d["prefix"] == 0. and len(d["nodes"]) == 4)
        require(min(d["movement"]) > 0. and d["checks"]["minimum"] > 0.)
        for x in ("constant", "explicit", "tangent"):
            require(d["checks"][x] < 2.e-4)
        for a, b, c in zip(d["on"], d["off"], d["retain"], strict=True):
            metric(a)
            metric(b)
            metric(c)
            require(c[9:] == [0.]*4 and a[9:] == b[9:] and a[4] == b[4] and c == d["retain"][0])
    return r


def policy(actions, codes):
    require(len(actions) == len(codes) == 3)
    for x, c in zip(actions, codes, strict=True):
        require(len(c) == len(set(c)) == len(x) and all(type(q) == int and 0 <= q <= 4 for q in x))


def plans(cpu):
    a, d = [read("tree-policy-"+k+".json") for k in ("plans", "evaluation")]
    for e, group in zip([a, d], ("train", "dev"), strict=True):
        ref = cpu[group]
        sources(e)
        require([len(z) for z in e["codes"]] == ref["nodes"][:3] and e["n"] == ref["n"])
        require(len(e["reports"]) == len(FITS))
        for i, report in enumerate(e["reports"]):
            rows = report["rows"]
            require(len(rows) == 8 and report["endpoints"] < 1.e-5)
            for key, z in rows.items():
                r = z["metrics"]
                metric(r)
                require(r[4] == rows["on"]["metrics"][4] and r[9:] == rows["on"]["metrics"][9:])
                require(z["movement"] >= 0.)
                if key in ("on", "off"):
                    for x, y in zip(r, ref[key][i], strict=True):
                        close(x, y, report["endpoints"]+1.e-14)
            require(rows["off"]["movement"] == 0.)
            if group == "dev":
                continue
            require(report["replay"] < 2.e-12)
            plan = e["plans"][i]
            for k, j in (("recursive", 3), ("constant", 1)):
                choice = plan[k]
                policy(choice["choices"], e["codes"])
                require(5 <= choice["count"] <= 125 and choice["fixed"] in range(0, 125, 31)
                        and choice["calendar"] in range(125) and choice["inverse_error"] < 5.e-12
                        and choice["prefix_error"] < 1.e-12)
                for t, z in enumerate(choice["states"]):
                    require(0 < z["feasible"] <= z["candidates"] == ref["nodes"][t]*min(125, 5**(1+t)))
                    if t < 3:
                        require(0 < z["viable"] <= z["states"] == z["candidates"]//5)
                require(choice["value"]+1.e-12 >= choice["calendar_value"] >= choice["fixed_value"]
                        >= max(rows["on"]["metrics"][j], rows["off"]["metrics"][j])-1.e-12)
                for suffix, field in (("", "value"), ("_fixed", "fixed_value"), ("_calendar", "calendar_value")):
                    close(rows[k+suffix]["metrics"][j], choice[field])
    require(d["missing"] == [[], [], []] and all(set(z) <= set(q) for q, z in zip(a["codes"], d["codes"])))
    return a, d


def transfers(r, x, y):
    close(r["mixed"][0], x)
    close(r["mixed"][-1], y)
    require(len(r["mixed"]) == 6 and len(r["differences"]) == 5)
    for i, d in enumerate(r["differences"]):
        close(r["mixed"][i+1]-r["mixed"][i], d)


def robust(books):
    a, d = [read("tree-safe-"+k+".json") for k in ("plans", "evaluation")]
    for z in (a, d):
        sources(z)
        require(len(z["models"]) == len(FITS))
    require(a["codes"] == books[0]["codes"] and d["missing"] == [0]*4)
    for k in d["support"]:
        require(0. < k["ess"] <= a["n"] and 0. <= k["tv"] <= 1. and 0. < k["retained"] <= 1.)
    for i, m in enumerate(a["models"]):
        ref = [z["reports"][i]["rows"] for z in books]
        g = d["models"][i]
        require(m["penalty_error"] < 3.e-12)
        transfers(g["empirical"], *(r["recursive"]["metrics"][3]-r["on"]["metrics"][3] for r in ref))
        prev = {}
        for p, q, kind in zip(m["plans"], g["cases"], MODELS, strict=True):
            policy(p["choices"], a["codes"])
            require([p["kind"], p["rho"]] == kind and p["residual"] < 3.e-12)
            require(-1.e-12 <= p["lower"] <= prev.get(p["kind"], 10.)+3.e-12)
            prev[p["kind"]] = p["lower"]
            close(p["lower"]/1.45, p["ce_floor"])
            require(p["lower"] <= p["price"]["utility_change"]+3.e-12 and
                    p["ce_floor"] <= p["price"]["gain"]+3.e-12)
            transfers(q["transfer"], p["price"]["gain"], q["gain"])
            for r, base, n in zip((p["price"], q), ref, (a["n"], d["n"]), strict=True):
                u0, u1 = base["on"]["metrics"], r["metrics"]
                metric(u1)
                require(u0[4] == u1[4] and u0[9:] == u1[9:])
                close(u1[3]-u0[3], r["gain"])
                close(u(u1[3])-u(u0[3]), r["utility_change"])
                require(max(r["dates"]) <= r["altered"] <= min(n, sum(r["dates"])))
                if not r["altered"]:
                    close(r["gain"], 0.)
    return a, d


def repeats():
    r = read("tree-reserve.json")
    sources(r)
    require(r["error"] < 2.e-12 and r["modes"] == MODELS)
    for x, n, h in zip(r["repeats"], (11732, 796), (20, 4), strict=True):
        require(x["n"] == n and x["people"] == h and len(x["models"]) == len(FITS)
                and x["missing"] == [0]*4 and x["minimum"] <= n/h <= x["maximum"])
        require(len(x["person"]) == 17)
        for key, v in x["person"].items():
            require(v["worst"] <= v["average"]+1.e-12 and v["average"] <= v["best"]+1.e-12
                    and v["wins"]+v["losses"] <= h)
            for m in x["models"]:
                row = m[key]
                old = m["on"]
                close(row["gain"], row["ce"]-old["ce"])
                close(row["gain"], row["history"]+row["target"])
                close(row["utility"], u(row["ce"])-u(old["ce"]))
                require(row["cost"] == old["cost"] and 0. <= row["changed"] <= 1.+1.e-12)
        print("additional", n, *(mean(a[k]["gain"] for a in x["models"]) for k in ("recursive", "stress5")))


if __name__ == "__main__":
    b = plans(study())
    safety = robust(b)
    print("policies", len(b[0]["plans"]), len(safety[0]["models"])*len(MODELS))
    repeats()
