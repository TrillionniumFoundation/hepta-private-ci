"""Post-hoc analysis of free-route selection. Each validation cycle is removed in turn."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
from pathlib import Path
import json
import struct
import sys
from quarter_replay import ROOT,RESULT,FROZEN,FIT,DETAIL,N,need,digest,raw,winner


def choices(row,head,model):
    n=len(row)
    d=n//4
    k=d//4
    den=sum((row[i+1]-row[i])**2 for i in range(d)) or d*10**12
    def error(t,x):
        return min(1024,256*d*(row[t+1]-x)**2//den)
    j,cut=head
    weight=(0,1,2,4,8,16,32,64,65)[j]
    start=n-d-2
    a=[[] for _ in range(4)]
    for t in range(d+1,start-1):
        a[t%4].append(error(t,row[t-1])-error(t,row[t])-64)
    g=Q(sum(map(sum,a)),sum(map(len,a)))
    read=[int((g if weight==65 else (sum(q)+weight*g)/(len(q)+weight))>cut) for q in a]
    cycles=[]
    for i in range(k):
        scores=[0]*4
        for t in range(start+4*i,start+4*i+4):
            old=error(t,row[t-1])
            scores[1]+=old-error(t,row[t-3])
            scores[2]+=old-error(t,3*row[t-1]-2*row[t-2])
            scores[3]+=read[t%4]*(old-error(t,row[t])-64)
        cycles.append(scores)
    totals=list(map(sum,zip(*cycles)))
    best=winner(totals[:3])
    margin=totals[3]-totals[best]
    need(best==model[6] and int(margin>0)==model[8])
    penalty=flips=0
    for values in cycles:
        held=winner([totals[r]-values[r] for r in range(3)])
        change=values[best]-values[held]
        need(change>=0)
        penalty+=change
        flips+=int(held!=best)
    return k,margin,penalty,flips


def contrast(entries):
    changes=[r[4] for r in entries]
    gross=sum(changes)
    return dict(new=len(entries),better=sum(d>0 for d in changes),worse=sum(d<0 for d in changes),
                same=changes.count(0),net=gross,buys=sum(r[5] for r in entries),
                groups=[sum(r[4] for r in entries if r[6]==i) for i in range(8)],
                capped=sum(max(-512,min(512,v)) for v in changes))


def run(repo,trained,results):
    frozen=(ROOT/"quarter_lock.json").read_bytes()
    score=(ROOT/"quarter_score.json").read_bytes()
    need(digest(frozen)==FROZEN and digest(score)==RESULT)
    book=json.loads(frozen)
    result=json.loads(score)
    params=(trained/"heads.bin").read_bytes()
    need(digest(params)==book["records"])
    def details(name):
        b=(results/(name+".bin")).read_bytes()
        need(digest(b)==result["records"][name])
        return DETAIL.iter_unpack(b)
    rows=[]
    gates=defaultdict(int)
    levels=Counter()
    for i,(row,rec,paid,free) in enumerate(zip(raw(repo,"Train","94ce474ab74463e3db3edb616b5948be6af5079c"),
            FIT.iter_unpack(params),details("inherited"),details("free"),strict=True)):
        k,m,j,f=choices(row,book["groups"][i//3000]["current"]["inherited"],rec)
        levels[k]+=1
        delta=paid[0]-free[0]
        rows.append((k,m,j,f,delta,paid[2],i//3000))
        if m<=0 and j>0:
            gates[Q(-m,j)]+=delta
    # Strict >. At an exact tie the whole block stays. Immediately above
    # the same ratio all tied rows switch together.
    peak=total=0
    opt="zero"
    path=[]
    for x,v in sorted(gates.items()):
        if x>=1:
            break
        total+=v
        if total>peak:
            peak=total
            opt=str(x)
        path.append((str(x),total))
    values={}
    for a in (Q(0),Q(1,4),Q(1,2),Q(3,4),Q(1)):
        candidates=[r for r in rows if r[1]<=0 and r[1]+a*r[2]>0]
        stats=contrast(candidates)
        stats["absolute"]=result["arms"]["combined"]["net"]+stats["net"]
        values[str(a)]=stats
    need(values["1"]["net"]==total)
    split={}
    for k,n in levels.items():
        selected=[r for r in rows if r[0]==k]
        v=contrast([r for r in selected if r[1]<=0 and r[1]+r[2]>0])
        split[k]=dict(count=n,positive=sum(r[2]>0 for r in selected),
                      penalty=sum(r[2] for r in selected),switches=sum(r[3] for r in selected),result=v)
    lost=sum(r[4] for r in rows if r[1]<=0 and r[4]>0)
    recovered=sum(max(r[4],0) for r in rows if r[1]<=0 and r[1]+r[2]>0)
    need(lost==5459839 and len(rows)==N)
    return dict(parent=RESULT,alternatives=values,by_length=split,missed=lost,recoverable=recovered,
                ceiling=peak,strictly_after=opt,levels=len(path),curve=digest(json.dumps(path).encode()),
                source=digest(Path(__file__).read_bytes()))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
