"""Recalculate station-years, graph recovery, and conditional edit contrasts from pinned upstream data."""
from pathlib import Path
import json
import sys
from scan_steps import check,material


def metro(get):
    m,s,v = map(get,["metro_scored","metro_summary","metro_verify"])
    rows = m["records"]
    check(len(rows)==50 and m["actions"]==v["actions"])
    n = sum(a["raw"] for a in rows.values())
    check(n==v["counts"]["raw"]==v["counts"]["tasks"])
    check(n*len(s["sums"])==v["counts"]["decisions"])
    def totals(lines):
        return list(map(sum,zip(*lines,strict=True)))
    for method,u in s["sums"].items():
        check(totals(r["scores"][method] for r in rows.values())==u)
    check(sum(a[2] for a in s["sums"].values())==v["counts"]["reads"])
    result = {}
    for pair,item in s["pairs"].items():
        left,right = pair.split("-")
        delta = {}
        for label,r in rows.items():
            a,b = r["scores"][left],r["scores"][right]
            delta[label] = [(a[j]-b[j])*(-1 if j%3==1 else 1) for j in range(6)]
        check(totals(delta.values())==item["all"])
        for level in ("site","year","block"):
            for key,t in item[level].items():
                def match(z):
                    site,year = z.split("_")
                    return str(dict(site=site,year=year,block=(int(year)-2016)//2)[level])==key
                check(totals(r for lab,r in delta.items() if match(lab))==t)
        win = sum(t[1]>0 for t in delta.values())
        loss = sum(t[1]<0 for t in delta.values())
        check((win,loss,50-win-loss)==(item["win"],item["lose"],item["ties"]))
        result[pair] = [win,loss,*item["all"][:2]]
    return dict(tasks=n,decisions=v["counts"]["decisions"],pairs=result)


def recovery(get):
    nets,cycles,bills = map(get,["desk_discover","desk_cycles","desk_packets"])
    check(len(nets)==300 and len(cycles)>0)
    for panel in [nets,cycles]:
        for row in panel.values():
            check(row["net"]==100*row["wins"]-row["calls"])
            check(row["curve"][-1]==[576]+[row[k] for k in ("wins","calls","grouped","invalid","useful","bytes")])
    rows = {}
    for key in ["forward","reverse","2601","2602","2603"]:
        hdr = "7.distinct."+key
        base = [nets[hdr+".0."+r+".clique"]["wins"] for r in ["private","ring","direct"]]
        changed = [nets[hdr+"."+str(q)+".ring."+method]["wins"] for method in ("clique","component") for q in (0,1)]
        fast = [cycles[hdr+".0.ring."+method]["wins"] for method in ("short","triangle")]
        other = [nets[f+"."+key+".0.ring.clique"]["wins"] for f in ("7.bp","4.ridge")]
        r = bills["results"][key]
        check(sum(r["groups"])==r["shared_gain"])
        rows[key] = dict(private_ring_direct=base,clean_noisy=changed,cycles=fast,bp_one=other,
                         shared=r["shared_gain"],relative=r["relative"])
    return dict(counts=[len(nets),len(cycles)],rows=rows)


def edits(get):
    r = get("fwsp_study/routes")
    cases = {k.split("/")[0]:v for k,v in r.items() if k.endswith("/lower") and max(v["scores"])>4}
    check(len(cases)==6 and all(v["top"]=="w"+k[-1] for k,v in cases.items()))
    stats = []
    for code in ("fwsp_study/results","fisher_results"):
        source = get(code)
        rows = source["rows"]
        check(source["n"]==512)
        opposite = 0
        for k,v in rows.items():
            case,method,cond = k.split("/")
            initial = rows[case+"/raw/"+cond]["J"]
            for u,old,g in zip(v["J"],initial,v["gain"],strict=True):
                check(abs(u-old-g)<1e-11)
            if cond=="fault":
                opposite += int(min(v["gain"])<0<max(v["gain"]))
        stats.append([len(rows),opposite])
    a,b = rows["bias/pfg/fault"],rows["small/pfg/fault"]
    check(a["J"]==b["J"] and min(a["gain"])>0>max(b["gain"]))
    group = get("webench/report")["groups"]["all"]
    check(group["grades"]["direct"]==group["grades"]["step64"])
    return dict(arithmetic=stats,located=len(cases),pfg=[a["gain"],b["gain"]],
                original=[group["n"],group["grades"]["direct"]["ok"],group["grades"]["direct"]["original_bytes"]])


def preliminary(get):
    panel = get("massive_panel")
    ids = [set(i for i,_ in panel["ids"][s]) for s in ("train","dev","test")]
    check(len(set.union(*ids))==sum(map(len,ids)))
    sizes = [len(ids[k])*t for k,t in enumerate([1,4,10])]
    check(sizes==[panel["samples"][s]["rows"] for s in ("train","dev","test")])
    n = sum(sizes)
    calls = {}
    for code in ("m","s"):
        r = get("massive_"+code)
        first,second = r["profile"]["usage"]
        check(sum(r["calibration"])==sizes[0])
        check(first["calls"]==n and second["calls"]+second["shared"]+second["single"]==2*n)
        check(r["streams"]["features"]["shape"]==[n,63])
        calls[code] = [first["calls"],second["calls"]]
    return dict(sizes=sizes,calls=calls)


def review(d):
    def get(key):
        v = [a for k,a in d.items() if k.endswith("/"+key+".json") or k==key+".json"]
        check(len(v)==1)
        return v[0]
    return dict(stations=metro(get),routing=recovery(get),edits=edits(get),teacher=preliminary(get))


if __name__=="__main__":
    print(json.dumps(review(material(Path(sys.argv[1]),"182")),sort_keys=True,separators=(",",":")))
