"""Verify selected new public evidence by recomputing aggregate quantities."""
from fractions import Fraction as F
import json
from math import comb
from pathlib import Path
import sys

from scan_steps import check, material


def total(parts, value):
    check(all(part.keys() >= value.keys() for part in parts))
    check({k: sum(part[k] for part in parts) for k in value} == value)


def tickets(cold, calibrated, audit, wide):
    results = {}
    count = 0
    for seed, arm in cold.items():
        r = calibrated[seed]
        scores = arm["prequential"]["scores"]
        for mode, value in scores.items():
            total([arm["prefixes"][str(i)][mode] for i in range(1, 16)], value)
        for mode, merged in r["combined"].items():
            pieces = [r["batches"][str(i)][mode] for i in range(1, 16)]
            for i in range(1, 17):
                t = r["batches"][str(i)][mode]
                reference = arm["prefixes"][str(i)][mode]
                check(all(t["summary"]["float"][k] == reference[k] for k in scores[mode]))
                check(sum(t["deficit"].values())+t["summary"]["trace"]["complete"]
                      == t["summary"]["trace"]["rows"])
                check(t["retrospective"][1] == t["deficit"]["selection"]
                      + t["summary"]["trace"]["complete"])
                count += 1
            total([p["deficit"] for p in pieces], merged["deficit"])
            for kind, values in merged["summary"].items():
                total([p["summary"][kind] for p in pieces], values)
            for name, change in merged["changes"].items():
                total([p["changes"][name] for p in pieces], change)
                hi, lo = [merged["summary"][k] for k in name.split("_minus_")]
                check(hi["complete"]-lo["complete"] == change["complete"]
                      == change["gained"]-change["lost"])
                check(hi["false_calls"]-lo["false_calls"] == change["extra_false"])
                check(hi["correct"]-lo["correct"] == change["api"]-change["extra_false"])
        inc = r["combined"]["increment"]
        fixed = r["combined"]["frozen"]["summary"]["trace"]
        v = inc["summary"]["trace"]
        gain = inc["changes"]["trace_minus_zero"]
        ceiling = v["complete"]+inc["deficit"]["selection"]
        check(v["rows"] == 17681 and v["steps"] == 176861 and v["calls"] == 63347)
        results[seed] = dict(online=scores["increment"]["complete"]-scores["frozen"]["complete"],
                             position=scores["increment"]["correct"]-scores["frozen"]["correct"],
                             added=gain["complete"], false=gain["extra_false"],
                             price=str(F(gain["complete"],gain["extra_false"])),
                             after_bias=v["complete"]-fixed["complete"],
                             upper=ceiling, single_bp=scores["once"]["complete"],
                             short=ceiling-scores["once"]["complete"])
    check(count == audit["counts"]["ceilings"] == audit["counts"]["fits"] == 240)
    for m in wide["scores"].values():
        total(m["files"], m["unique"])
    check(not wide["gate"]["passed"] and not wide["gate"]["quality"])
    check(len(wide["gate"]["full"]) == 6)
    check(not any(v["noninferior"] for v in wide["gate"]["full"].values()))
    return dict(seeds=results, fits=count, wide=len(wide["scores"]))


def credit(stats):
    check(not stats["payment"] and not stats["production"])
    result = {}
    for name, obj in stats["statistics"].items():
        row = obj["aggregate"]
        means = []
        for hist in row["distribution"]:
            check(sum(hist.values()) == 120)
            means.append(F(sum(int(k)*v for k, v in hist.items()),120))
        check(len(means) == 5 and means == list(map(F,row["order_mean"])))
        check(sum(means) == sum(row["orders"]) == row["net"])
        check(sum(row["leave"])-row["net"] == row["excess"])
        result[name] = [row["net"], sum(row["leave"]), sum(v>0 for v in means)]
    return result


def cross(data):
    check(not data["accepted"] and data["verified"])
    n, methods = data["campaigns"], data["methods"]
    result = {}
    for name, entry in data["results"].items():
        scores = entry["hits"]
        check(n == 128 and entry["cases"] == n*3*512)
        for field in ("by_device","by_stage","by_endpoint"):
            check(list(map(sum, zip(*entry[field], strict=True))) == scores)
        gaps = {}
        for base, p in entry["primary"].items():
            check(p["wins"]+p["losses"]+p["ties"] == n)
            check(scores[methods.index("shared")]-scores[methods.index(base)]
                  == sum(p["per_device"]) == sum(p["stage"]) == p["additional"])
            numer = sum(comb(n,k) for k in range(p["wins"],n+1))
            check(numer == p["sign_numerator"] and 2**n == p["sign_denominator"])
            gaps[base] = p["additional"]
        result[name] = gaps
    return result


def peer(work, value):
    full = value["aggregate"][255]
    base = value["aggregate"][15]
    check(len(work["reports"]) == len(value["groups"]) == 8)
    check(full == [sum(x[j] for x in work["reports"]) for j in (0,1,12,14)])
    check(sum(work["traffic"]) == full[2])
    delta = [a-b for a,b in zip(full,base)]
    check(delta == value["total"]["added"] ==
          list(map(sum, zip(*(r["added"] for r in value["groups"]), strict=True))))
    check(F(delta[0], delta[2]) == F(value["total"]["break_even"]))
    return dict(full=full, base=base, delta=delta)


def release(files):
    suite = files["settle_release_check.json"]
    check(sum(v["slots"] for v in suite["methods"].values()) == suite["controlled_slots"])
    batches = []
    for i in range(4):
        data = files[f"deferred_release{i}.json"]
        check(suite["image"] == data["binary"] and len(data["external"]) == 8)
        check(data["columns"][0] == "wall_ns")
        times = [x[0] for x in data["external"]]
        check(sum(v<=4000000000 for v in times) == data["passed"])
        batches.append([data["passed"],sum(times),max(times)])
    return batches


def pager(data):
    report = {}
    for name, rel in data["large_over_default"].items():
        pair = [data["stages"][name+"_"+n] for n in ("default","large")]
        a,b = [r["totals"] for r in pair]
        for t,row in zip((a,b),pair):
            check(t["realized"] == t["offered"] == row["overall"]["last"]-row["overall"]["first"]+1)
            check(row["overall"]["late_from_plan"] == t["late_plan"]["6"])
            check(0 <= t["late_plan"]["8"] <= t["late_plan"]["6"] <= t["realized"])
            check(t["on_time_positive"] <= t["all_positive"] == t["realized"]*160)
        for k,attr in (("wall","schedule_to_last_ns"), ("cpu","service_cpu_ns"),
                       ("rate","rate_planned"), ("timely","planned_on_time_rate")):
            check(abs(b[attr]/a[attr]-rel[k]) < 1e-7)
        for k,attr in (("native","admit_activate_ns"), ("misses","misses")):
            check(abs(pair[1]["overall"][attr]/pair[0]["overall"][attr]-rel[k])<1e-7)
        report[name] = [[t["late_plan"]["6"],t["on_time_positive"]] for t in (a,b)]
    return report


def recalc(f):
    check(len(f)==14)
    return dict(ticket=tickets(f["cold.json"],f["interval.json"],f["interval_check.json"],
                               f["wide_score.json"]),
                cross=cross(f["results.json"]), credit=credit(f["attribution.json"]),
                peer=peer(f["peer_four.json"], f["relay_value.json"]),
                release=release(f), pager=pager(f["summary.json"]), production=False)


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"99")), sort_keys=True, separators=(",",":")))
