"""Read committed maps and score the held-out calendar. No training or search."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from lineage_rule import D,GRID,fit,predict
from lineage_source import GEN,check,digest,wire
from metro_codec import lookup,seal
from metro_mix import SUPPORT
from reg50_source import SITES,sample,manifest

LOCK="33fcc9dc7bd9e1ed2e8838d8a36116adffa6e28de95701376d63f3f6be8b0ff5"
PRIMARY=("cache","relative","absolute","level","gap","mix","E","R","hard","Jeffreys","strict","single","uniform","oldmix")
SECONDARY=("previous","reset","pure","shuffle")


def readlock(path):
    raw=(path/"reg50_lock.json").read_bytes()
    check(sha256(raw).hexdigest()==LOCK)
    info=json.loads(raw)
    tables={}
    for fn,(size,h) in info["files"].items():
        content=(path/fn).read_bytes()
        check(sha256(content).hexdigest()==h and len(content)==size)
        for r in json.loads(content):
            key=r["site"],r["g"]
            check(fn==f"reg50_{key[0]}.json" and key not in tables)
            tables[key]=r
    check(len(tables)==24)
    return info,tables


def reconstruct(model,r):
    table={k:[] for k in r["maps"]}
    check(set(table)=={"new","endpoint",*PRIMARY,*SECONDARY})
    for t in SUPPORT:
        p=predict(model,t)
        for k,j in r["choice"].items():
            table[k].append(sum(a*b for a,b in zip(GRID[j],p,strict=True)))
        for k,(b,w) in r["mix"].items():
            n=sum(a*x for a,x in zip(p,b,strict=True))
            table[k].append((2*n+w)//(2*w))
        x,z=t[2:]
        table["hard"].append(D*x if x==z else 4608)
        table["Jeffreys"].append(1024*(2*x+2*z+1))
    stored={}
    for k,v in table.items():
        packet=seal(v)
        check(packet[0]==r["roots"][k] and digest(v)==r["maps"][k])
        stored[k]=lookup((r["roots"][k],packet[1]))
        check(list(stored[k])==v)
    return stored


def case(phase,record):
    check(digest({k:phase[k] for k in "AB"})==record["ab"])
    t=reconstruct(fit(phase["A"]),record)
    by_id={}
    for j,day in enumerate(phase["C"],56):
        for h,b,x,z,y in day:
            idx=((h*2+b)*2+x)*2+z
            check(SUPPORT[idx]==(h,b,x,z))
            by_id[24*j+h]=(y,{k:seq[idx] for k,seq in t.items()})
    return by_id,t


def summarize(stream):
    loss=Counter()
    changed=Counter()
    better=Counter()
    worse=Counter()
    p=0
    for y,r in stream.values():
        p+=y
        main=(r["new"]-D*y)**2
        for k,q in r.items():
            z=(q-D*y)**2
            loss[k]+=z
            changed[k]+=int(q!=r["new"])
            better[k]+=int(z>main)
            worse[k]+=int(z<main)
    return dict(n=len(stream),positive=p,loss=loss,changed=changed,better=better,worse=worse)


def total(rows,controls):
    def pooled(sub):
        sums={k:sum(r["loss"].get(k,0) for r in sub) for k in ("new",*controls)}
        return dict(n=sum(r["n"] for r in sub),positive=sum(r["positive"] for r in sub),
                    loss=sums,delta={k:sums[k]-sums["new"] for k in controls})
    base=pooled(rows)
    leave=[pooled([r for r in rows if r["site"]!=s]) for s in sorted({r["site"] for r in rows})]
    worst={k:min(r["delta"][k] for r in leave) for k in controls}
    ok=min(r["n"] for r in leave)>0 and min(base["delta"].values())>0 and min(worst.values())>0
    return dict(**base,worst=worst,strict=ok)


def comparison(rows):
    overall=total(rows,(*PRIMARY,*SECONDARY,"endpoint"))
    pred=total(rows,PRIMARY)
    stages={g:total([r for r in rows if r["g"]==g],SECONDARY) for g in GEN}
    coverage=all(r["ready"] for r in rows)
    return dict(overall=overall,stages=stages,coverage=coverage,ranking=pred["strict"],
                forecast=coverage and pred["strict"],
                transfer=coverage and all(stages[g]["strict"] for g in (2,3,4)))


PEERS=("300020241","300024007","300027723","300038506")


def repeated(current,prior,phase):
    all_records={**prior,**current}
    groups={}
    for fn,x in all_records.items():
        check(fn.endswith("-"+phase+".json"))
        groups.setdefault(x["normalized"],[]).append(fn)
    return sorted(sorted(v) for v in groups.values() if len(v)>1 and any(n in current for n in v))


def earlier():
    parent=Path(__file__).resolve().parent
    raw=(parent/"reg47_lock.json").read_bytes()
    ref=(parent/"reg47_results.json").read_bytes()
    check(sha256(raw).hexdigest()=="02dc2bb7191d335ea8964a18d656a99465627fee64825f92aa74f4aa2e5d12ff")
    check(sha256(ref).hexdigest()=="332a93bf74cb0dc60791ff748ac2ad4cf9ceaa4086b22fb624a069e567a4c18b")
    return json.loads(raw)["registry"],json.loads(ref)["calendar"]


def run(ab,c,path,dest):
    info,table=readlock(path)
    check(info["registry"]==manifest(ab,"AB"))
    calendar=manifest(c,"C")
    past,previous=earlier()
    overlap=dict(ab=repeated(info["registry"],past,"AB"),c=repeated(calendar,previous,"C"))
    check(len(overlap["ab"])==8 and len(set(PEERS))==4)
    dest.mkdir()
    rows=[]
    for s in SITES:
        for g in GEN:
            phase,threshold=sample(ab,s,g,c)
            r=table[s,g]
            check(threshold==r["threshold"])
            stream,t=case(phase,r)
            daily=Counter(d//24 for d in stream)
            valid=len(stream)>=378 and all(daily[d]>0 for d in range(56,77))
            summary=summarize(stream)
            summary.update(site=s,g=g,ready=valid and r["valid"] and not r["empty"],
                           hash=digest(stream),trained=not r["empty"],threshold=threshold[1],
                           changed_map={a:sum(x!=y for x,y in zip(seq,t["new"],strict=True))
                                        for a,seq in t.items()})
            rows.append(summary)
    name="reg50_rows.json"
    raw=wire(rows)
    with (dest/name).open("xb") as f:
        f.write(raw)
    return dict(lock=LOCK,calendar=calendar,files={name:[len(raw),sha256(raw).hexdigest()]},
                comparison=comparison(rows),sensitivity=comparison([r for r in rows if r['site'] in PEERS]),
                overlap=overlap,coverage=info["coverage"],within=info["within"],
                probes=info["probes"])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
