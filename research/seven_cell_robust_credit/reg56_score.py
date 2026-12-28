"""Score a fixed panel and every registered control on exactly the same eligible C inputs."""
from collections import Counter
import json
from pathlib import Path
import sys

from lineage_source import GEN,check,digest,wire
from reg56_a import P,Q,groups,rowkey
from reg56_b import A_LOCK
from reg56_source import SITES,item,manifest,values

HERE=Path(__file__).resolve().parent
B_LOCK="2f1d521bb93886211a4ed67eddadfe92c5c48f6b0b483f35ae114ab9375dde9e"
CONTROLS=("mae","parent","A","single1","single2","pair","mean","Jeffreys","iid","binary")


def batch(s,g,folder,a,b):
    key=rowkey(s,g)
    source=a["rows"][key]
    cuts,t=source["calibration"]
    pack=b["rows"][key]
    future=values(folder,s,g,"C")
    check(len(future)==336 and len(pack["row"])==168)
    seen=[]
    matches=[]
    hist=Counter()
    tally=Counter()
    loss=Counter()
    for i,digit in enumerate(pack["row"]):
        if digit=="-":
            continue
        idx=int(digit)
        check(idx//4==int(source["bits"][i]) and 0<=idx<8)
        v=b["table"][idx]
        check(set(v)=={"panel",*CONTROLS} and all(0<=x<=Q for x in v.values()))
        seen.append([s,g,i,idx,v])
        c=item(future,i,t)
        if c is None:
            continue
        matches.append([s,g,i,idx,c,v])
        hist[2*idx+c]+=1
        tally["positive"]+=c
        tally["kept"]+=int(v["panel"]==P)
        tally["split"]+=int(idx%4 in (1,2))
        winner=(v["panel"]-Q*c)**2
        reference=(P-Q*c)**2
        tally["win"]+=int(winner<reference)
        tally["lose"]+=int(winner>reference)
        for k,x in v.items():
            loss[k]+=(x-Q*c)**2
    check(digest(seen)==pack["used"] and len(seen)==pack["n"])
    n=len(matches)
    check(tally["win"]+tally["lose"]+tally["kept"]==n)
    return dict(site=s,g=g,n=n,ready=cuts>=252 and n>=126,loss=loss,
                pattern=[hist[i] for i in range(16)],tally=tally,proof=digest(matches))


def total(rows):
    loss={k:sum(r["loss"].get(k,0) for r in rows) for k in ("panel",*CONTROLS)}
    n=sum(r["n"] for r in rows)
    tally=sum((Counter(r["tally"]) for r in rows),Counter())
    delta={k:loss[k]-loss["panel"] for k in CONTROLS}
    return dict(loss=loss,n=n,tally=tally,delta=delta,strict=n>0 and min(delta.values())>0)


def summarize(data,sites):
    rows=[r for r in data if r["site"] in sites]
    check(len(rows)==4*len(sites))
    pooled=total(rows)
    drop={s:total([r for r in rows if r["site"]!=s]) for s in sites}
    worst={k:min((r["delta"][k],s) for s,r in drop.items()) for k in CONTROLS}
    passing=pooled["strict"] and all(r["strict"] for r in drop.values())
    ready=all(r["ready"] for r in rows) and len(sites)>=2
    return dict(sites=sites,pooled=pooled,worst=worst,pass_all=passing and ready,coverage=ready,
                windows={g:total([r for r in rows if r["g"]==g]) for g in GEN})


def run(folder):
    a=json.loads((HERE/"reg56_a.json").read_bytes())
    b=json.loads((HERE/"reg56_b.json").read_bytes())
    check(digest(a)==b["a"]==A_LOCK and digest(b)==B_LOCK)
    check(a["canonical"]==b["canonical"])
    registry=manifest(folder,"C")
    rows=[batch(s,g,folder,a,b) for s in sorted(SITES) for g in GEN]
    return dict(lock=B_LOCK,registry=registry,clusters=groups(registry,"C"),rows=rows,
                main=summarize(rows,sorted(SITES)),unique=summarize(rows,b["canonical"]),
                diagnostic=summarize(rows,["300038509","300040736","300041240","300042336"]))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
