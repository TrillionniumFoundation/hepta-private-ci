"""Audit a shared-window trial, weekly model selection and fixed-price routing."""
from fractions import Fraction as F
import json
from pathlib import Path
from statistics import median
import sys
from .changes1115 import changes,need

HERE=Path(__file__).resolve().parent


def windows(receipt,docs):
    need(not receipt["production"] and not docs["paid"])
    count=docs["schedule"]["total"]
    need(count==122880 and docs["schedule"]["windows"]==225)
    all_rows=receipt["cases"]
    need(sum(x["received"] for x in all_rows)==receipt["observations"])
    need(sum(x["advance"] for x in all_rows)==receipt["continuing"])
    need(len({(x["phase"],x["role"]) for x in receipt["packets"]})==8)
    need(F(docs["formal"])<F(1,1000) and F(docs["power"])>F(19,20))
    by={}
    for x in all_rows:
        more=x["advance"]
        n=sum(x["full"])
        need(n==64 and 0<=x["all_target"]<=x["any_target"]<=n)
        need(x["received"]==count*more+240*(n-more))
        key=x["scope"]
        y=by.setdefault(key,dict(strong=0,any_boundary=0,full_boundary=0,
                                 negative_strong=0,fair_stop=0))
        p=F(x["truth"])
        if max(p,1-p)==F(293,330):
            y["strong"]+=x["all_target"]
            y["negative_strong"]+=x["training"]["negative_members"]
        elif p==F(1,2):
            y["fair_stop"]+=n-more
        else:
            need(max(p,1-p)==F(243934234,277063967))
            y["any_boundary"]+=x["any_target"]
            y["full_boundary"]+=n-x["full"][0]
    return dict(count=receipt["observations"],by=by,lower_power=float(F(docs["power"])),
                formal=float(F(docs["formal"])),
                packet_bytes=sum(x["packet"] for x in receipt["packets"]))


def weekly(verification,dev,service):
    def best(rows):
        return min((v["loss"],k) for k,v in rows.items() if k!="oracle")
    def check(rows,totals):
        need(len(rows)==10)
        for k,v in totals.items():
            for field in ("loss","hits","reads"):
                need(sum(x[k][field] for x in rows)==v[field])
    check([t["results"] for t in dev["trials"]],dev["totals"])
    check(verification["groups"],verification["total"])
    z=verification["total"]
    need(service["new_process_equal"] and all(z[k]["reads"]==x==20823
         for k,x in service["one_run"]["billing"].items()))
    k=verification["gate"]["primary"]
    l,w=best(z)
    ref=z[k]
    need(w==verification["gate"]["strongest_tree"])
    return dict(dev=best(dev["totals"]),final=[l,w],chosen=k,extra=ref["loss"]-l,
                hits=ref["hits"]-z[w]["hits"],saved=z["parent"]["loss"]-ref["loss"],
                better=sum(t[k]["loss"]<t["parent"]["loss"] for t in verification["groups"]))


def dispatch(e,replicas):
    summary={}
    for k,t in e["arms"].items():
        a=t["policies"]
        for p in a.values():
            need(p["exact"]+p["wrong"]+p["fn"]==13239 and
                 p["wrong"]+p["total"]+p["fn"]+p["fp"]==42297)
        before=a["selected"]
        summary[k]={label:[p[part]-before[part] for part in ("requests","exact","perfect")]
                    for label,p in a.items()}
    one,two=replicas
    need({k:v for k,v in one.items() if k!="ns"}=={k:v for k,v in two.items() if k!="ns"})
    clocks=[]
    for run in replicas:
        raw=run["ns"]
        for part in raw.values():
            need(median(part["samples"])==part["median"])
        clocks.append([raw[k]["median"] for k in ("cpp","hia")])
    return dict(deltas=summary,ns=clocks,frames=one["frames"],events=one["events"])


def coordinator(report,sensitivity):
    groups=report["receipts"]
    need(len(groups)==3 and sum(sensitivity["counts"])==sensitivity["draws"]==32768)
    records=[e for w in groups.values() for e in w["results"].values()]
    totals={k:sum(x[k] for x in records) for k in ("files","bytes")}
    need(all(x==report["totals"][k] for k,x in totals.items()))
    need(len(records)==len({x["archive"] for x in records})==9)
    return dict(**totals,receipts=len(records),draws=sensitivity["draws"])


def run(h,c):
    refs=json.loads((HERE/"changes1851_refs.json").read_bytes())
    left,docs=changes(h,refs["hepta"],"c4b7831f")
    right,more=changes(c,refs["chain"],"a0d93b3a")
    docs.update(more)
    def take(end):
        item,=[v for (k,name),v in docs.items() if name.endswith("/"+end+".json")]
        return item
    return dict(hepta=left,chain=right,
                windows=windows(take("window_receipt"),take("window_bound")),
                weekly=weekly(*(take("weekly_"+k) for k in ("verify","compare","service"))),
                dispatch=dispatch(take("edge_credit_eval"),
                                  [take("edge_credit_native"+k) for k in ("1","2")]),
                coordinator=coordinator(take("outcomes_v1"),take("sensitivity_v1")))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
