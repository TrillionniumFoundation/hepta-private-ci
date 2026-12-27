"""Recheck accepted integer coordinates and protection against both raw and deployed summaries."""
from math import floor
from verify_ewt import read
from verify_spoken import sources, small, require
from verify_filtered import UNIT, PRICE


def code(spec, leaf):
    if spec["mode"] == "shared":
        return spec["x"]
    require(spec["mode"] == "adaptive" and len(spec["x"]) == 30)
    return [spec["x"][2**(j+1)-2+(leaf >> (3-j))] for j in range(4)]


def verify(stage="dev"):
    first, choice, raw, live = [read(k) for k in ("shield-dev.json", "shield-round.json",
                                      "filtered-plans.json", f"shield-{stage}-live.json")]
    for r in (first, choice, raw, live):
        sources(r)
    delivered = paid = 0
    for b in ("leak", "centered", "gru"):
        a, v = first["models"][b], choice["models"][b]
        require(a["upper"] < 0. and a["decision"] == "adopt")
        require(v["lower"] >= a["lower"] and v["upper"] <= a["upper"] and
                -1.e-10 <= v["upper"]-v["lower"] < 1.e-9)
        small(v["result"]["criterion"]-v["upper"])
        require(max(v["result"]["constraints"]) <= 0.)
        for j in range(16):
            rows = code(v["plan"], j)
            ref = code(a["reference"], j)
            old = code(raw["plans"][b]["shared"], j)
            for row, baseline, source in zip(rows, ref, old):
                require(row[4:] == [0., 1.] and baseline[4:] == [0., 1.])
                for q, r, s in zip(row[:4], baseline[:4], source[:4]):
                    require(0 <= q <= 1. and q*UNIT == floor(q*UNIT) and r*UNIT == floor(s*UNIT))
            u = [sum(q[i] for q in rows) for i in range(4)]
            require(max(u) <= 1. and sum(x*p for x, p in zip(u, PRICE)) <= 15.)
        r = live["booked"][b]["controls"]["protected"]
        require(r["deliveries"] == live["n"]*12 and r["calls"] == live["n"]*120 and r["gap"] < 1.e-8)
        paid += r["calls"]
        delivered += r["deliveries"]
        compare = live["pairs"][b][b+"_shared"]
        if stage == "dev":
            z = v["result"]
            reported = compare["stress"]["recording"]
            small(reported["bounded"]["stress"]-v["upper"])
            for i, name in enumerate(("bounded", "text", "image", "energy", "motion")):
                row = reported[name]
                small(row["average"]-z["nominal"][i])
                small(row["worst"]-z["worst"][i])
                small(row["stress"]-(511.*row["average"]+row["worst"])/512.)
                require(row["stress"] <= 0.)
            small(compare["worst_speaker_loss"]-max(z["constraints"][4:]))
            require(compare["worst_speaker_loss"] <= 0. and compare["paired"]["ce"]["pooled"] > 0.)
    print(stage, delivered, paid)


if __name__ == "__main__":
    verify()
