"""Independent exact ceiling after training. Arbitrary nonnegative rate weights, strict threshold."""
from collections import defaultdict
from hashlib import sha256
from itertools import product,permutations
from pathlib import Path
import json,sys


def check(x):
    if not x:
        raise ValueError("invalid reconstitution")


def wire(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()


def tag(x):
    return sha256(wire(x)).hexdigest()


def read(name):
    return json.loads(Path(name+".json").read_bytes())


def votes(v):
    return bytes(int(2*sum(w for j,w in enumerate(v) if m>>j&1)>sum(v)) for m in range(1<<len(v)))


def options():
    simple=[(4,0,0),(0,4,0),(0,0,4),(3,3,2)]
    edge=list(sorted(set(permutations((2,1,1)))))
    corner=list(sorted(set(permutations((2,2,0)))))
    all_votes=[votes(v) for v in simple+edge+corner]
    check(len(set(all_votes))==10)
    census=0
    for q in range(1,65):
        for i in range(q+1):
            for j in range(q-i+1):
                check(votes((i,j,q-i-j)) in all_votes)
                census+=1
    return simple+edge+corner,all_votes,census


def routes(lookup):
    seeds=read("reg124_frozen")
    rows=[]
    for key,n,pin in seeds["parts"]:
        block=read(key[:-5])
        check(len(block)==n and tag(block)==pin)
        rows.extend(block)
    check(len(rows)==10626)
    b=read("reg125_b")
    c=read("reg125_c")
    sel=read("reg125_selection")
    cold=read("reg125_cold")
    check(tag(rows)==sel["source"]==b["input"]==c["input"])
    check(tag(sel["training"])==b["frozen"] and tag([sel["training"],sel,cold])==c["frozen"])
    check(len(b["labels"])==len(c["labels"])==8)
    scans=[list(range(1386+1200*t,2226+1200*t)) for t in range(8)]
    for x,orders in [(b,[o[:320] for o in scans]),(c,[o[320:] for o in scans])]:
        check(tag(orders)==x["positions"])
    population=[rows[j] for sub in scans for j in sub]
    desired="".join(x+y for x,y in zip(b["labels"],c["labels"],strict=True))
    check(len(desired)==6720 and set(desired)<={"0","1"})
    details=[]
    archive={}
    for g in range(1,9):
        z=read(f"reg125_g{g}")
        check(tag(z)==sel["training"][g-1] and z["g"]==g)
        masks=bytes.fromhex(z["bank"]["masks"])[136:]
        check(len(masks)==len(desired))
        start=bytes(m&1 for m in masks)
        check(start==archive.setdefault(0,start) and tag("".join(map(str,start)))==z["actions"]["old_lr"])
        w,top=z["models"]["carry"]["weights"]
        check(len(w)==3 and all(len(v)==8 and sum(v)==2**20 and min(v)>=0 for v in w))
        check(votes(top)==lookup[3] and votes(z["models"]["reset_rate"]["weights"][1])==lookup[3])
        tables=[votes(v) for v in w]
        rate=bytes(sum(t[m]<<i for i,t in enumerate(tables)) for m in masks)
        for k,table in enumerate(lookup):
            archive[g*10+k]=bytes(table[m] for m in rate)
        switch=archive[g*10+3]
        check(tag("".join(map(str,switch)))==z["actions"]["carry"]==z["actions"]["reset_rate"])
        sub=rate[(g-1)*840:g*840]
        def describe(v):
            return dict(distinct=len(set(bytes(row[m] for m in v) for row in lookup)),
                        unequal=sum(m not in (0,7) for m in v),hist=[v.count(m) for m in range(8)])
        details.append({"b":describe(sub[:320]),"c":describe(sub[320:])})
    scores={}
    for key,seq in archive.items():
        guessed="".join(str(row[2*bit]) for row,bit in zip(population,seq,strict=True))
        win=[int(p==y) for p,y in zip(guessed,desired,strict=True)]
        scores[key]=[(sum(win[t:t+320]),sum(win[t+320:t+840])) for t in range(0,6720,840)]
        for t,versions in enumerate(cold["versions"]):
            if key==(versions["carry"]*10+3 if versions["carry"] else 0):
                k=t*840+320
                joint=["".join(map(str,seq[k:k+520])),guessed[k:k+520]]
                check(tag([key//10,joint])==cold["consumed"][t]["carry"])
                check(versions["reset_rate"]==versions["carry"])
    return scores,details,sel


def transition(rows,t,parent,act):
    candidate=(t+1)*10+act
    return candidate if rows[candidate][t][0]>rows[parent][t][0] else parent


def path(rows,acts,free=False):
    prev=0
    history=[]
    gains=[]
    for t,rule in enumerate(acts):
        if free:
            cur=prev if rule==-1 else 10*(t+1)+rule
        else:
            cur=transition(rows,t,prev,rule)
        history.append(cur)
        gains.append(rows[cur][t][1])
        prev=cur
    return dict(total=sum(gains),used=history,by=gains,policy=list(acts),
                retention=sum(y for x,y in rows[prev][:len(acts)-1]))


def maximum(rows,limit,n,free):
    rules=range(-int(free),n)
    states={0:(0,())}
    counts={0:1}
    widths=[]
    for t in range(limit):
        out={}
        new=defaultdict(int)
        for p,(s,acts) in states.items():
            for k in rules:
                if free:
                    cur=p if k<0 else (t+1)*10+k
                else:
                    cur=transition(rows,t,p,k)
                new[cur]+=counts[p]
                val=(s+rows[cur][t][1],acts+(k,))
                if cur not in out or val>out[cur]:
                    out[cur]=val
        states,counts=out,new
        widths.append(len(out))
        check(sum(counts.values())==len(rules)**(1+t))
    best,policy=max(states.values())
    check(len(policy)==limit and best<=520*limit)
    r=path(rows,policy,free)
    check(r["total"]==best)
    return dict(**r,widths=widths,histories=sum(counts.values()))


def run():
    choices,lookup,census=options()
    scores,details,s=routes(lookup)
    m=path(scores,[3]*8)
    for t,p in enumerate(m["used"]):
        old=m["used"][t-1] if t else 0
        row=s["path"][t]["carry"]
        check(row[:4]==[old//10,scores[old][t][0],scores[(t+1)*10+3][t][0],p//10])
        check(row[:4]==s["path"][t]["reset_rate"][:4])
    every=[path(scores,[k]*8) for k in range(10)]
    results={}
    enumerated=0
    for n in [4,7,10]:
        for free in [False,True]:
            key=str(n)+("_free" if free else "_B")
            values=[path(scores,r,free)["total"] for r in product(range(-int(free),n),repeat=4)]
            enumerated+=len(values)
            check(max(values)==maximum(scores,4,n,free)["total"])
            results[key]=maximum(scores,8,n,free)
        check(results[str(n)+"_free"]["total"]>=results[str(n)+"_B"]["total"]>=max(x["total"] for x in every[:n]))
    return dict(census=census,crosscheck=enumerated,weights=choices,outputs=[list(v) for v in lookup],
                coverage=details,actual=m,unchanged=every,limits=results,
                direct=path(scores,[3]*8,True),scores={str(k):v for k,v in scores.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
