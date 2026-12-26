"""Recompute the four study comparisons from their pinned per-source records."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import json
import sys
from .changes1115 import HERE,changes,need,git


def edit(get):
    summary = get("ALL20_RAW_SUMMARY")
    need(summary["all_raw_fit_receipts_complete"] and not summary["test_worlds"])
    rows = summary["rows"]
    need(len({r["label"] for r in rows})==len(rows)==20)
    need(set(summary["selected"].values())=={"e6"})
    times = defaultdict(Counter)
    signs = Counter()
    for r in rows:
        f = get("FIT_"+r["label"])
        need(f["label"]==r["label"] and f["status"]==r["fit_status"])
        need(f["optimizer"]["CPU_seconds"]==r["solver_CPU_seconds"])
        need(f["CPU_seconds"]==r["fit_stage_CPU_seconds"])
        need(not (f["selection_worlds_generated"] or f["test_worlds_generated"]))
        delta = F(r["selection_J_gain_exact"])
        need(abs(delta-r["selection_J_gain"])<1.e-12)
        q = r["selection_gates"]
        need(q["selection_J_strictly_improves"]==(delta>0))
        need(q["selection_safe_all_states"]==(r["selection_unsafe_all_states"]==0))
        signs["gain" if delta>0 else "equal" if not delta else "loss"] += 1
        if not r["anchor_available"]:
            need(f["status"]=="no_anchor_zero_edit" and not delta)
            signs["no_anchor"] += 1
            continue
        a = times[r["family"]]
        a["solver"] += F(str(r["solver_CPU_seconds"]))
        a["fit"] += F(str(r["fit_stage_CPU_seconds"]))
        a["train_pass"] += int(q["train_safe_and_improves"])
        a["selection_pass"] += int(all(q.values()))
        a["nonzero"] += 1
    need(len(times)==5 and all(t["nonzero"]==3 for t in times.values()))
    for v in times.values():
        for t in ("solver","fit"):
            v[t+"_over_direct"] = str(v[t]/times["direct"][t])
    for v in times.values():
        for t in ("solver","fit"):
            v[t] = str(v[t])
    return dict(rows=signs,totals=times)


def cost(old,public):
    doc = public["direct_vs_matched"]
    out = {}
    for name,s in doc.items():
        a,b,w = (old["methods"][k][name] for k in ("direct","coefficients","wide"))
        x = a["false_call"]-b["false_call"]
        y = a["miss"]-b["miss"]
        need([x,y]==[s["delta_false"],s["delta_miss"]] and x<0<y)
        p = F(y,-x)
        need(s["interval"]==[str(p),None])
        need(all(w[k]<min(a[k],b[k]) for k in ("false_call","miss")))
        out[name] = str(p)
    return out


def wire(get,oldfit):
    def pair(tag):
        a,b = [get(tag+str(i)).copy() for i in (1,2)]
        for d in [a,b]:
            d.pop("ns")
        need(a==b)
        return a
    a = pair("interval")
    c = pair("certify")
    need(len(a["peers"])==26)
    need([p["rows"] for p in a["peers"]]==c["rows"] and sum(c["rows"])==a["rows"]==164982)
    for k,r in a["totals"].items():
        need(a["receiver"]["models"][k]==oldfit["methods"]["direct"]["digest"])
        for key,v in r.items():
            need(v==sum(p["arms"][k][key] for p in a["peers"]))
    raw,small = [a["totals"][k]["sent"] for k in ["raw","polarity"]]
    need(c["limit"]==small and len(c["methods"])==36)
    bounds = []
    gaps = []
    for i,v in enumerate(c["methods"]):
        need(v["bytes"]<=small)
        gaps.append((v["relative_gap"],i))
        for t in ("projected","isotropic"):
            b = v[t]
            lower = F(v["obj"])-F(b["absolute"])
            if lower<=0:
                need(b["relative"] is None)
            else:
                val = F(b["absolute"])/lower
                need(val==F(b["relative"]) and val>F(1,100))
                bounds.append((val,i))
    need(min(gaps)[1]!=min(bounds)[1])
    return dict(raw=raw,sent=small,saved=raw-small,best_observed=min(gaps),best_certified=str(min(bounds)[0]),
                certificate_index=min(bounds)[1])


def control(prefix,limit):
    out = Counter()
    for k,row in prefix.items():
        out["below"] += row["arms"]["learn"]["below_stop"]
        q = limit[k]
        x = q["values"]["32"]["learn"]
        out["decisions"] += x["n"]
        for v in ("calls","retries","win","expired"):
            out[v] += x[v]
        need(x["calls"]<=32*x["retries"])
        for a in ("pair","reserve250","frozen"):
            need(q["passed"][a]==(F(x["J"])>F(q["values"]["32"][a]["J"])))
        baseline = F(row["arms"]["stop"]["J"])
        need(baseline==F(-1,100))
        need(q["passed"]["stop"]==(F(x["J"])>baseline))
        out["stop_wins"] += int(q["passed"]["stop"])
        out["below32"] += x["below_stop"]
        prev = q["values"]["250"]["learn"]
        for tag in ("J","calls","win","retries","below_stop"):
            need(prev[tag]==row["arms"]["learn"][tag])
        need(q["passed"]["old"]==(F(x["J"])>F(prev["J"])))
        out["extra_calls"] += x["calls"]-prev["calls"]
        out["extra_wins"] += x["win"]-prev["win"]
    return out


def main(hepta,chain):
    refs = json.loads((HERE/"changes1520_refs.json").read_bytes())
    h,data = changes(hepta,refs["hepta"],"47801e5b")
    c,other = changes(chain,refs["chain"],"bdcbea8d")
    def get(key,tag):
        doc = data if key in h else other
        r, = [v for (k,p),v in doc.items() if k==key and p.endswith("/"+tag+".json")]
        return r
    previous = json.loads((HERE/"changes1445_refs.json").read_bytes())["hepta"]["b23d1738"][1]
    def saved(name):
        return json.loads(git(hepta,"show",previous+":research/cell_routing_20261226/quadratic_"+name+".json"))
    return dict(hepta=h,chain=c,edits=edit(lambda n:get("d4f35325",n)),
                cost=cost(saved("results"),get("685b7439","call_prices")),
                wire=wire(lambda n:get("03a65f7f",n),saved("fit1")),
                routing=control(get("1c0b1dbd","prefix_score"),get("1c0b1dbd","limit_score")))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True,indent=2))
