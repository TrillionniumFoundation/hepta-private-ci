"""Replay the four inherited searches by integer weighted risk, without the training module."""
from hashlib import sha256
from itertools import combinations_with_replacement,product
from pathlib import Path
from collections import Counter
import json,sys
from lineage_source import check,digest,wire

HERE=Path(__file__).resolve().parent
S=1048576
Q=16777216
GRID=sorted({tuple(row.count(i) for i in range(4)) for row in combinations_with_replacement(range(4),16)})
check(len(GRID)==969)


def read(key):
    return json.loads((HERE/("reg108_"+key+".json")).read_bytes())


def vectors(indices,rows,y):
    cnt=Counter()
    hits=Counter()
    for i in indices:
        a,b=rows[i]
        for tag in ((a,b),("R",a),("L",b),"G"):
            cnt[tag]+=1
            hits[tag]+=int(y[i])
    num=hits["G"]+1
    den=cnt["G"]+2
    def group(key,k=16):
        return (den*hits[key]+k*num,den*(cnt[key]+k))
    def rounded(n,d,q=S):
        z,r=divmod(n*q,d)
        return z+(r+r>=d)
    def x(i):
        a,b=rows[i]
        r,h=group(("R",a))
        l,j=group(("L",b))
        total=hits[a,b]*h*j+4*(r*j+l*h)
        base=(cnt[a,b]+8)*h*j
        return ((rounded(num,den),rounded(r,h),rounded(l,j),rounded(total,base)),
                rounded(*group(("R",a),64),q=Q))
    return x


def code(w):
    return w[0]|(w[1]<<5)|(w[2]<<10)|(w[3]<<15)


def predict(x,w):
    return sum(a*b for a,b in zip(x,w,strict=True))


def next_rules(origin,samples,previous):
    if not samples:
        return [origin]*3
    # Direct increments at old prefixes, grouped by identical x.
    table=Counter()
    for x,e in previous:
        table[x]+=e*e
    scale=max(len(previous),1)*Q**2
    rank=[]
    for w in GRID:
        offset=[w[i]-origin[i] for i in range(4)]
        distance=sum(u*u for u in offset)
        shifted=sum(f*predict(x,offset)**2 for x,f in table.items())
        friction=distance*(Q**2>>16)*scale+4*shifted
        fit=sum((predict(x,w)-target)**2 for x,target in samples)
        rank.append((4*fit*scale,len(samples)*friction,distance,w))
    return [origin]+[min((l+k*r,d,w) for l,r,d,w in rank)[2] for k in (1,16)]


def stages(frame):
    cursor=0
    for groups in frame["calendar"]:
        items=[]
        for n in groups:
            items.append(list(range(cursor,cursor+n)))
            cursor+=n
        yield items
    check(cursor==731)


def audit(fn=None):
    frame=read("frame")
    train=read("mask")
    runs=read("clock")
    xy=[(g,sum(z<=n for z in (700,900,1100,1300,1600,2000))) for g,n,v in frame["codes"]]
    rules=["inherit","zeroH","zeroU","zeroBoth"]
    leaf=["uniform","global","repo","length","joint","fixed64"]
    total=updates=matches=predictions=replays=adopts=0
    for method in rules+leaf:
        result=read(method)
        check(digest(result)==runs[method]["sha"])
        for entry,line in zip(result["models"],train["masked"],strict=True):
            origin=(4,4,4,4)
            previous=[]
            def known(ids):
                return [i for i in ids if line[i] in "01"]
            cumulative=[]
            first_c=None
            for t,(a,d,b,c) in enumerate(stages(frame)):
                cumulative+=known(a)
                if t==0:first_c=c
                v0=vectors(cumulative,xy,line)
                a2=known(d)
                verify=known(b)
                count=len(cumulative)
                cumulative+=a2
                model=vectors(cumulative,xy,line)
                traces=entry["trace"][t]
                if method in ("zeroH","zeroBoth"):previous=[]
                if method in ("zeroU","zeroBoth"):origin=(4,4,4,4)
                check(traces[:4]==[count,len(a2),len(verify),len(previous)])
                if method in rules:
                    examples=[(v0(i)[0],int(line[i])*Q) for i in a2]
                    if fn:
                        # The native replay independently checks every output, including the B panel.
                        menu=list(map(tuple,traces[4]))
                    else:
                        menu=next_rules(origin,examples,previous)
                        check([list(w) for w in menu]==traces[4])
                    updates+=1
                else:
                    menu=[(4,4,4,4) if method=="uniform" else tuple(16*int(j==leaf.index(method)-1) for j in range(4))]
                def emit(i,w):
                    x,fixed=model(i)
                    if method=="fixed64":return fixed
                    val=predict(x,w)
                    if fn:check(val==fn(code(w),*x))
                    return val
                values=[[emit(i,w) for i in verify] for w in menu]
                check(traces[7]==digest(values))
                scores=[sum((int(line[i])*Q-z)**2 for z,i in zip(col,verify,strict=True)) for col in values]
                ix=min(range(len(menu)),key=scores.__getitem__)
                check(scores==traces[5] and ix==traces[6])
                matches+=len(menu)*len(verify)
                selected=menu[ix]
                if method in rules:
                    check(menu[0]==origin)
                    previous.extend((model(i)[0],z-Q*int(line[i])) for i,z in zip(verify,values[0],strict=True))
                    origin=selected
                    adopts+=int(ix>0)
                check([emit(i,selected) for i in c]==entry["guesses"][23*t:23*(t+1)])
                predictions+=len(c)
                cumulative+=verify
                total+=1
            check([emit(i,selected) for i in first_c]==entry["replay"])
            replays+=len(first_c)
    return dict(stages=total,searches=updates,adopts=adopts,b=matches,c=predictions,retained=replays)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(audit()))
