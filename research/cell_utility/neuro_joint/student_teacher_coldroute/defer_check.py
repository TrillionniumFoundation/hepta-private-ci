"""Verify deferred partitions from an independent archive parser and original C++ masks."""
from collections import Counter,defaultdict
from hashlib import sha256
from fractions import Fraction
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys

from .commit import elapsed
from .native import inventory,native,executable
from .orders import draws,seed_for
from .routes import HERE,CASES,SIZES,encode,valid
from .family_report import tables,baselines


def identify(rows,mode):
    side,yes,first,loc,prefix,allkeys,idx,seq=rows
    if mode=="occurrence":
        return seq
    if mode=="id":
        return side,idx
    if mode=="past":
        return side,prefix
    args={"Z":None,"Z+first":first,"Z+at":prefix[-1],"Z+past":prefix,
          "Z+oracle":(loc,allkeys),"Z+id":idx,"Z+id+past":(idx,prefix)}
    return side,yes,args[mode]


def paid(gross,units,overhead,case,original,benchmark):
    _,_,col,p,d,*_=CASES[case]
    ticks=[d*x-p*(u[0] if col==2 else u[5]+overhead) for x,u in zip(gross,units,strict=True)]
    return dict(ticks=sum(ticks),net=str(Fraction(sum(ticks),d)),
                wins=sum(x>b for x,b in zip(ticks,benchmark,strict=True)),
                over_Z=sum(x>y for x,y in zip(ticks,original,strict=True)),
                under_Z=sum(x<y for x,y in zip(ticks,original,strict=True)),
                positive=sum(x>0 for x in ticks),negative=sum(x<0 for x in ticks))


def reconstruct(history,ids,model,case,array,acc,ledger):
    if not model["packet"]:
        ledger.append([0]*6)
        return
    prefix=[[],[],[]]
    side=None
    n=0
    for idx,b in zip(ids,history,strict=True):
        if all(len(q)>=24 for q in prefix):
            if side is None:
                mode,t=CASES[case][5:7]
                i=len(history[:ids.index(idx)])
                side=int(not {"short":i<=t,"count":n>t,"long":i>t}[mode])
                valid(side==model["sides"][len(ledger)])
                head=model["heads"][side]
                a,k=divmod(head,12)
                f=list(map(int,array["fees"][a]))
                kind=k//2
                update=[0,f[3],f[4],f[4],f[3]+f[4],f[3]+f[4]][kind]
                writes=(f[3] if kind else 0)+(f[5] if kind>=2 else 0)
                units=[f[1],f[2],f[6] if kind>=2 else 0,update,writes,f[10+kind]]
            y=[bool((int(v)>>k)&1) for v in array["mask"][a][n:n+len(b)]]
            if any(y):
                loc=y.index(True)
                digits=tuple(sum(q[(2*j+1)*len(q)//(2*size)] for j in range(size))
                             for q,size in zip(prefix,SIZES[a],strict=True))
                keys=tuple(x[0] for x in b)
                values=Counter()
                for (_,_,unit,truth),on in zip(b,y,strict=True):
                    if on:
                        values[unit]+=5*truth-1
                tag=(side,digits,keys[0],loc,keys[:loc+1],keys,idx,len(acc))
                acc.append((tag,len(ledger),sum(values.values()),min(values.values())<0,sum(y)))
        for _,lane,_,truth in b:
            prefix[lane].append(truth)
        n+=len(b)
    ledger.append(units)


def u(v):
    return int(v).to_bytes(2,"little")


def code(case,model,mode,positions):
    if not positions:
        return b""
    style=CASES[case][5]
    flag={"count":2,"long":1,"short":0}[style]
    packet=bytes([flag,CASES[case][6]])+b"".join(map(u,model["heads"]))
    packet+=bytes([0,["","Z","Z+first","Z+at","Z+past"].index(mode)])
    for j,head in enumerate(model["heads"]):
        x,y,w=SIZES[head//12]
        ordered=[]
        for side,(a,b,c),other in positions:
            if side==j:
                value=a+(x+1)*(b+(y+1)*c)
                ordered.append((value,other))
        if mode=="Z":
            count=(x+1)*(y+1)*(w+1)
            packet+=sum(1<<v for v,_ in ordered).to_bytes((count+7)//8,"little")
        else:
            packet+=u(len(ordered))
            for z,keys in sorted(ordered):
                packet+=bytes([z])
                if mode=="Z+past":
                    packet+=u(len(keys))+b"".join(map(u,keys))
                else:
                    packet+=u(keys)
    return packet


def verify(model,case,panel,prices,result,bench,n):
    valid(result["units"]==list(map(sum,zip(*prices,strict=True))))
    valid(len(panel)==result["eligible"] and result["families"]==len(prices)*n)
    valid(len({x[0][2] for x in panel})==result["first"])
    valid(len({x[0][4][-1] for x in panel})==result["at"])
    valid(sum(x[0][3] for x in panel)==result["delay"])
    valid(max((x[0][3] for x in panel),default=0)==result["max_delay"])
    valid(sum(x[2] for x in panel if x[3])==result["gross_damaged"])
    scale=CASES[case][4]
    valid(scale==result["scale"])
    original=None
    C={}
    for mode in sorted(result["schemes"],key=lambda x:x!="Z"):
        groups=defaultdict(list)
        for tag,i,value,lost,alerts in panel:
            groups[identify(tag,mode)].append((i,value,lost,alerts))
        blocked={k for k,v in groups.items() if any(r[2] for r in v)}
        pos={k for k,v in groups.items() if k not in blocked and any(r[1] for r in v)}
        retained=[r for k in pos for r in groups[k]]
        gross=Counter()
        for i,v,_,_ in retained:
            gross[i]+=v
        scores=[gross[i] for i in range(len(prices))]
        if mode=="Z":
            m=len(bytes.fromhex(model["packet"]))
            _,_,col,rate,*_=CASES[case]
            original=[v*scale-rate*(f[0] if col==2 else f[5]+m)
                      for v,f in zip(scores,prices,strict=True)]
            valid(sum(scores)==result["gross_original"])
            valid(sum(original)==model["training"][0])
        alerts=sum(r[3] for r in retained)
        checked=dict(types=len(groups),banned=len(blocked),damaged=sum(r[3] for r in panel),
                     stored=len(pos),opening=len(retained),alerts=alerts,hits=(alerts+sum(scores))//5,
                     conflict=sum(v for _,_,v,b,_ in panel if not b)-sum(scores),gross=sum(scores),
                     relaxed=paid(scores,prices,8 if model["packet"] else 0,case,original,bench))
        if mode in ("Z","Z+first","Z+at","Z+past"):
            packet=code(case,model,mode,pos)
            charged=prices if packet else [[0]*6 for _ in prices]
            checked.update(bytes=len(packet),sha256=sha256(packet).hexdigest(),
                           paid=paid(scores,charged,len(packet),case,original,bench))
        valid(checked==result["schemes"][mode])
        C[mode]=len(groups)
    valid(len(C)==10)
    return dict(proposals=len(panel),partitions=len(C),classes=sum(C.values()))


def check(repo,out):
    resp=(HERE/"defer_score.json").read_bytes()
    scores=json.loads(resp)
    locked=(HERE/"defer_actions.json").read_bytes()
    valid(scores["receipt"]==sha256(locked).hexdigest())
    raw=(HERE/"adjacent_heads.json").read_bytes()
    valid(json.loads(locked)["source"]==sha256(raw).hexdigest())
    models=json.loads(raw)["cases"]
    binary=out/"defer_check"
    executable(binary)
    old=json.loads((HERE/"fresh_actions.json").read_bytes())
    bench={k:baselines(v)[0].tolist() for k,v in tables()}
    counts={}
    for topic,archive in inventory(repo).items():
        n=len(archive)
        cases=[k for k,v in CASES.items() if topic==v[0]]
        rows={k:[] for k in cases}
        price={k:[] for k in cases}
        streams=draws(n,topic,"fresh",seed_for("fresh"))
        for (ids,r),proof in zip(streams,old["cases"][topic][1],strict=True):
            history=[archive[j] for j in ids]
            digest,matrix=native(binary,history)
            valid(proof[:3]==[sha256(bytes(ids)).hexdigest(),r,digest])
            for case in cases:
                reconstruct(history,ids,models[case],case,matrix,rows[case],price[case])
        for case in cases:
            counts[case]=verify(models[case],case,rows[case],price[case],
                                scores["work"][case],bench[case],n)
    valid(set(counts)==set(scores["work"]))
    return dict(source=sha256(resp).hexdigest(),cases=counts)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    folder=Path(sys.argv[2])
    result=check(Path(sys.argv[1]),folder)
    for suffix,record in (("",result),("_time",elapsed(start,cpu))):
        with (folder/("defer_check"+suffix+".json")).open("xb") as f:
            f.write(encode(record))
