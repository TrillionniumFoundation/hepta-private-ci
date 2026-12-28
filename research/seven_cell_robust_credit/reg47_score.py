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
from reg47_source import SITES,events,manifest,records

LOCK="02dc2bb7191d335ea8964a18d656a99465627fee64825f92aa74f4aa2e5d12ff"
PRIMARY=("cache","relative","absolute","level","gap","mix","E","R","hard","Jeffreys","strict","single")
SECONDARY=("previous","reset","pure","shuffle")


def readlock(path):
    raw=(path/"reg47_lock.json").read_bytes()
    check(sha256(raw).hexdigest()==LOCK)
    info=json.loads(raw)
    tables={}
    for fn,(size,h) in info["files"].items():
        content=(path/fn).read_bytes()
        check(sha256(content).hexdigest()==h and len(content)==size)
        for r in json.loads(content):
            key=r["mode"],r["site"],r["g"]
            check(fn==f"metro_{key[0]}_{key[1]}.json" and key not in tables)
            tables[key]=r
    check(len(tables)==96)
    return info,tables


def reconstruct(model,r):
    table={k:[] for k in r["maps"]}
    check(set(table)=={"new",*PRIMARY,*SECONDARY})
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


def case(data,pin,record):
    phase,ids=events(data,*pin,test=True)
    check(digest({k:phase[k] for k in "AB"})==record["ab"])
    check(digest({k:v for k,v in ids.items() if k!="C"})==record["keys"])
    check(list(data[3])==record["history"])
    t=reconstruct(fit(phase["A"]),record)
    by_id={}
    for j,day in enumerate(phase["C"],56):
        for h,b,x,z,y in day:
            idx=((h*2+b)*2+x)*2+z
            check(SUPPORT[idx]==(h,b,x,z))
            by_id[24*j+h]=(y,{k:seq[idx] for k,seq in t.items()})
    check(list(by_id)==ids.get("C",[]))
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
    overall=total(rows,(*PRIMARY,*SECONDARY))
    pred=total(rows,PRIMARY)
    stages={g:total([r for r in rows if r["g"]==g],SECONDARY) for g in GEN}
    coverage=all(r["ready"] for r in rows)
    return dict(overall=overall,stages=stages,coverage=coverage,ranking=pred["strict"],
                forecast=coverage and pred["strict"],
                transfer=coverage and all(stages[g]["strict"] for g in (2,3,4)))


def run(ab,c,mask,path,dest):
    info,table=readlock(path)
    check(info["registry"]==manifest(ab,"AB"))
    calendar=manifest(c,"C")
    dest.mkdir()
    logs={k:[] for k in info["sets"]}
    for s in SITES:
        for g in GEN:
            frame=records(ab,mask,s,g,c)
            scored={}
            for k,pin in info["sets"].items():
                r=table[k,s,g]
                stream,t=case(frame,pin,r)
                daily=Counter(d//24 for d in stream)
                valid=len(stream)>=378 and all(daily[d]>0 for d in range(56,77))
                summary=summarize(stream)
                summary.update(site=s,g=g,ready=valid and r["valid"] and not r["empty"],
                               hash=digest(stream),trained=not r["empty"],threshold=20 if pin[1] else frame[3][1],
                               changed_map={a:sum(x!=y for x,y in zip(seq,t["new"],strict=True))
                                            for a,seq in t.items()})
                logs[k].append(summary)
                scored[k]=stream
            for left,right in (("full","masked"),("fixed","both")):
                a,b=scored[left],scored[right]
                check(b.keys()<=a.keys() and all(a[t][0]==b[t][0] for t in b))
                logs[right][-1]["paired"]={k:sum((a[t][1][k]-D*a[t][0])**2 for t in b)
                                          for k in ("new",*PRIMARY,*SECONDARY)}
    files={}
    comparisons={}
    for mode,rows in logs.items():
        f=f"reg47_{mode}_scores.json"
        raw=wire(rows)
        with (dest/f).open("xb") as h:
            h.write(raw)
        files[f]=[len(raw),sha256(raw).hexdigest()]
        extra=[r for r in rows if r["site"] in list(SITES)[2:]]
        comparisons[mode]=dict(six=comparison(rows),four=comparison(extra))
    return dict(lock=LOCK,calendar=calendar,files=files,comparison=comparisons,
                coverage=info["coverage"],within=info["within"],probes=info["probes"])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
