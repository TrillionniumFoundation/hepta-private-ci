"""Read recorded process sections and independently check selection, transfers and endpoints."""
from collections import Counter
import json

from calendar_report import CONTROLS,YEARS
from fremont_reference import recorded
from scale_audit import check


def add(v):
    amounts = list(v)
    check(amounts and all(len(t)==2 and all(type(x)==int and x>=0 for x in t) for t in amounts))
    return [sum(x) for x in zip(*amounts,strict=True)]


def summarize(host):
    log = recorded(f"calendar_time_{host}.json")
    check(sorted(log)==list(map(str,YEARS)))
    out = {}
    for t in ("H","E"):
        groups = {}
        for phase in ("fit","refit","predict"):
            rows = []
            for yearly in log.values():
                part = yearly["fit"] if phase=="fit" else yearly["act"]["fit" if phase=="refit" else "predict"]
                rows.extend(part["candidates"][t+str(i)] for i in range(6))
            check(len(rows)==36)
            groups[phase] = add(rows)
        for op in ("optimizer","recovery","policy"):
            groups[op] = add(yearly["sel"][t][op] for yearly in log.values())
        groups["total"] = add(groups.values())
        out[t] = groups
    shared = []
    for y in log.values():
        for section in (y["fit"],y["act"]["fit"],y["act"]["predict"]):
            shared.append(section["shared"])
            if "archive" in section:
                shared.append(section["archive"])
    return dict(shared=add(shared),by_path=out)


def compare():
    totals = {k:[0]*3 for k in (*CONTROLS,"H0","parent","X")}
    fit = recorded("calendar_report.json")
    cache = recorded("calendar_cache.json")
    cost = Counter()
    rows = {}
    for y in YEARS:
        stage = recorded(f"calendar_stage{y}.json")
        record = recorded(f"calendar_release{y}.json")
        rows[y] = {}
        for k in totals:
            now = [sum(r["scores"][k][i] for r in record["sites"].values()) for i in range(3)]
            rows[y][k] = now
            if y>2020:
                totals[k] = [x+t for x,t in zip(now,totals[k],strict=True)]
        if y<2025:
            r = cache["rows"][y-2020]
            check(r["unique"]==60 and r["requests"]==84 and r["original_unique"]+r["extra"]==60)
            for k in ("original_unique","original_requests","unique","requests","extra"):
                cost[k] += r[k]
        else:
            check(cache["lock"]["models"]["X"]==stage["models"]["H0"])
            check(cache["lock"]["program"]==stage["incoming"]["H"])
    a,b,c = totals["H0"]
    for name,(loss,hits,reads) in totals.items():
        check(c==reads)
        if name!="H0":
            check(fit["transfers"][name][:2]==[loss-a,b-hits])
    study = recorded("calendar_graph2025.json")
    check(all(totals[k][:2]==v for k,v in study["reference"].items()))
    check(study["counts"]["all"]==6**5 and sum(study["streaks"].values())==6**5)
    for group in study["filters"].values():
        check(group["both"]<=min(group["consecutive"],group["versus_E"]))
    loss,negative,seq,details = study["best"]["fixed_controls"]
    check(loss==sum(d[1] for d in details) and negative==-sum(d[2] for d in details))
    check(all(loss<totals[k][0] and -negative>=totals[k][1] for k in CONTROLS))
    check(all(d[1]<=rows[y]["E0"][0] for y,d in zip(range(2021,2026),details,strict=True)))
    past = [(v["cost"],v["hits"]) for v in cache["rows"][1:]]
    past.append(rows[2025]["H0"][:2])
    return dict(transfers=totals,cache_totals=add(past),cache_query=cost,development_best=seq,
                hosts={t:summarize(t) for t in ("rog","pocket")},units=["wall_ns","cpu_ns"])


if __name__=="__main__":
    print(json.dumps(compare(),sort_keys=True,indent=2))
