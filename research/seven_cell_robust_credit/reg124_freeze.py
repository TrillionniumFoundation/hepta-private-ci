"""Confirm text order, binary decisions, costs and task separation without scoring the panels."""
from hashlib import sha256
from pathlib import Path
import json,sys
from reg124_pair import FRAME,PRIOR,MODEL,PIN,COUNT,SHARD
from reg121_freeze import read
from lineage_source import check,wire,digest

PANEL=1026
GEN=range(1,9)
AREAS={"f":(0,224),"l":(224,360),"b":(360,680),"c":(680,1200)}


def ids(g,name):
    check(g in GEN)
    a,b=AREAS[name]
    start=PANEL+(g-1)*1200
    return list(range(start+a,start+b))


def data(name):
    raw=Path(name+".json").read_bytes()
    v=json.loads(raw)
    check(wire(v)==raw)
    return v


def rows():
    index=data("reg124_frozen")
    check(index["frame"]==FRAME and index["prior"]==PRIOR and index["model"]==MODEL and index["pin"]==PIN)
    check(index["fixed"]==read("frozen")["fixed"])
    out=[]
    for k,(name,n,h) in enumerate(index["parts"]):
        check(name=="reg124_data"+str(k)+".json")
        block=data(name[:-5])
        check(digest(block)==h and len(block)==n==min(COUNT-len(out),SHARD) and n>0)
        out.extend(block)
    check(len(out)==COUNT)
    return out


def confirm(f):
    check(digest(f)==FRAME)
    index=data("reg124_frozen")
    cost=data("reg124_cost")
    check(cost["frozen"]==digest(index) and cost["begin"]==0 and cost["end"]==COUNT)
    ordered=[key for key,text in f["tasks"]]
    check(sorted(set(ordered))==ordered and digest(ordered)==index["orders"])
    scores=rows()
    journal=sha256()
    for i,(key,v) in enumerate(zip(ordered,scores,strict=True)):
        p,x,q,y,miss,t,k=v
        check(all(type(a) is int for a in v) and {p,q,miss}<={0,1})
        check(0<=min(x,y) and max(x,y)<=16_000_000 and (not miss or y==16_000_000))
        check(0<t<16384 and k==1)
        journal.update(wire([i,key,*v]))
    check(journal.hexdigest()==index["journal"])
    clock=cost["clock"]
    check(len(clock)==6 and all(a[0]<b[0] and a[1]<=b[1] and a[2]<=b[2] for a,b in zip(clock,clock[1:])))
    groups={"T":list(range(PANEL))}
    for g in GEN:
        for k in AREAS:
            groups[str(g)+k]=ids(g,k)
    check([i for v in groups.values() for i in v]==list(range(COUNT)))
    def describe(v):
        return [len(v),sum(scores[i][0]!=scores[i][2] for i in v),sum(scores[i][4] for i in v)]
    return dict(frame=FRAME,orders=index["orders"],frozen=digest(index),omitted=f["omitted"],
                partition=digest(groups),panels={k:describe(v) for k,v in groups.items()},
                population=describe(range(COUNT)),tokens_in=sum(r[-2] for r in scores),
                tokens_out=sum(r[-1] for r in scores),clock_ns=clock[-1][0]-clock[0][0],
                cpu_us=sum(clock[-1][1:])-sum(clock[0][1:]),server_us=clock[-1][2]-clock[0][2],
                text_us=clock[2][1]-clock[1][1])


if __name__=="__main__":
    if len(sys.argv)>1:
        frame=json.loads(Path(sys.argv[1]).read_bytes())
    else:
        from reg124_source import archive,prepare,fetch
        frame,_=prepare(archive(24576),fetch())
    sys.stdout.buffer.write(wire(confirm(frame)))
