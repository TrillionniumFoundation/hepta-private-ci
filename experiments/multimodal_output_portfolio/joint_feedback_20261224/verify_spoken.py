"""Reconstruct timing coverage, paired comparisons and contamination from published aggregates."""
from hashlib import sha256
import json
from math import comb, exp, expm1, log, log1p
from verify_ewt import sha, read


def require(value):
    if not value:
        raise ValueError("GRID aggregate conflict")


def small(value):
    require(abs(value) <= 2.e-10)


def sources(record):
    require(all(sha(k) == v for k, v in record["sources"].items()))


def moment(v, eta, bounded):
    if not bounded:
        return exp(-eta*v)/eta
    d = .6-v
    speed = 4.*eta/1.2
    return exp(-.6*eta)*(1./eta+.4*d+1.2*(log1p(exp(speed*d))-log(2.))/speed)


def inferred(scores, bounded):
    # Both root equations must identify the same mean of the external preference signal.
    v = scores["bounded_ce" if bounded else "exp_ce"]
    target = scores["bounded"] if bounded else exp(scores["exp_log"])
    lo, hi = (moment(v, eta, bounded) for eta in (.4, 2.))
    p = (target-lo)/(hi-lo)
    require(0. <= p <= 1.)
    return p


def panel(stage):
    r = read("spoken-"+stage+"-panel.json")
    sources(r)
    c = r["counts"]
    require(r["total"] == 1000*r["people"] == c["absent"]+c["errors"]+c["short"]+c["full"])
    require(c["short"]+c["errors"] == c["recovered"]+c["failed"])
    require(c["failed"] == c["early"]+c["incomplete"]+c["unstable"])
    require(c["video"] == c["full"]+c["recovered"] and c["audio"]+c["unavailable"] == r["total"])
    require(c["video"]+c["audio"]-r["total"] <= c["paired"] <= min(c["video"], c["audio"]))
    require(c["gap"] <= c["paired"]*32 and r["smallest"]*r["people"] <= c["paired"] <= r["largest"]*r["people"])
    return r


def stress(row, base):
    a = row["scores"]
    ref = row["stress"]
    for group in ("speakers", "recordings"):
        for key, data in ref[group].items():
            d = a[key]-base[key]
            if key == "exp_log":
                d = exp(base[key]-ref["exp_log_scale"])*expm1(d)
            small(data["average"]-d)
            v, m = data["average"], data["worst"]
            require(v < m+1.e-10)
            small(data["stress"]-(v+(m-v)/512.))
            radius = data["radius"]
            if v > 0.:
                require(radius is None)
            elif m <= 0.:
                require(radius == 1.)
            else:
                small(radius+v/(m-v))
                require(0 <= radius <= 1.)
            if key in ("bounded", "exp_log"):
                k = "bounded_ce" if key == "bounded" else "exp_ce"
                require(v*row["paired"][k]["pooled"] <= 1.e-13)


def verify():
    t, a, sync = [read("spoken-"+k+".json") for k in ("text", "energy", "sync")]
    require(t["assigned"] == a["totals"]["samples"] == 34000 and a["displacement"] == 20)
    require(a["totals"]["unavailable"]+a["totals"]["eligible"] == 34000)
    require(a["totals"]["total_input"] == 34000*32 and sync["checked"] == 38)
    require(t["source"] == sha("spoken_text.py") and a["source"] == sha("spoken_energy.py"))
    require(sync["source"] == sha("spoken_sync.py") and sync["assumptions"] == a["timing"] == sha("SPOKEN_TIMING.md"))
    for i in (1, 4):
        r = read(f"spoken-recheck-{i}.json")
        require(r["source"] == sha("spoken_decode_check.py") and r["decoder"] == sha("spoken_video.py"))
        require(r["short_decode_failed"]+r["short_decode_passed"] == r["full_failures"])
        require(r["max_roundoff"] < 1.e-12)
    d = panel("train")
    require(panel("dev")["counts"]["paired"] == 3868)
    live, results = [read("spoken-train-"+k+".json") for k in ("live", "results")]
    for r in (live, results, read("spoken-train-offers.json"), read("spoken-train-rate.json"),
              read("spoken-train-ceiling.json")):
        sources(r)
    require(live["source"] == sha256(json.dumps(live["sources"], sort_keys=True).encode()).hexdigest())
    require(results["n"] == d["counts"]["paired"] == 19412 and d["people"] == results["actors"] == 20)
    reference = None
    seen = paid = 0
    for name in ("leak", "centered"):
        v = live["models"][name]
        t = v["served_per_arm"]
        require(sum(t) == results["n"]*12 and sum(t)*7 == v["deliveries"])
        require(v["calls"] == 28*sum((j+1)*x for j, x in enumerate(t)) and v["max_error"] < 1.e-10)
        paid += v["calls"]
        seen += v["deliveries"]
        group = results["models"][name]
        require(set(group) == set(live["arms"]) and len(group) == 7)
        base = group["original"]["scores"]
        for tag, row in group.items():
            a = row["scores"]
            for bounded in (False, True):
                p = inferred(a, bounded)
                if reference is None:
                    reference = p
                small(p-reference)
            require(a["cost"] == base["cost"] and 0. <= a["exact"] <= a["accuracy"] <= 1.)
            losses = [a[k] for k in ("text", "image", "energy", "motion")]
            require(-a["negative_return"] <= 1.-sum(losses)/8.-max(losses)/2.-a["cost"]+1.e-10)
            if tag == "original":
                continue
            for k, r in row["paired"].items():
                small(r["pooled"]-(a[k]-base[k]))
                x, y = r["wins"], r["losses"]
                require(x+y+r["ties"] == d["people"])
                require(r["p"] == min(1., 2.*sum(comb(x+y, j) for j in range(min(x, y)+1))/2**(x+y)))
                require(r["minimum"]-1.e-12 <= r["average"] <= r["maximum"]+1.e-12)
            stress(row, base)
    require(results["primary"] == results["models"]["centered"]["joint"]["paired"]["bounded_ce"])
    require(seen == 3261216 and paid == 23515968)
    print(seen, paid, "common preference", reference)


if __name__ == "__main__":
    verify()
