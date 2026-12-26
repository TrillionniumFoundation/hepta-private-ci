"""Switch at an exogenous time and inspect future usage. No samples used."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import choose as c

M,N,S,t,d,l,s,check,HERE=c.M,c.N,c.S,c.t,c.d,c.l,c.s,c.check,c.HERE
CUTS=(1,4,8,16,24,32,40,48,56,63)
FILES=("selection.json","change.py","test_change.py","choose.py","life.py",
       "../student_teacher_likelihood/drift.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def prefix(row,admitted,n,width):
    # State at position h has completed h boards. Include newly admitted branches at score zero.
    ready=[0]*width
    series=[]
    radius=len(row)//2
    for h in range(n+1):
        if h<=M:
            ready[0]+=admitted[h]
        check(sum(ready)<=S)
        series.append(ready)
        if h<n:
            raw=d.mul(ready,row[::-1])
            ready=[sum(raw[:radius+1])//S]+[u//S for u in raw[radius+1:radius+width]]
    return series


def suffix(row,n,width):
    # Value in remaining active boards from each current score.
    p,r,above=l.tails(row,width)
    out=[[0]*width]
    for h in range(n):
        v=out[-1]
        raw=d.mul(v,p)
        expected=[S+(raw[r+j]+above[j]*v[0])//S for j in range(width)]
        check(max(expected)<=(h+1)*S)
        out.append(expected)
    return out


def segment(old,new,n,cut,trace,width,loss,eps):
    check(0<=cut<=n)
    yes,no,gap=trace
    pilot0=pilot1=0
    for j,(a,b) in enumerate(zip(yes,no,strict=True)):
        pilot0+=min(j,cut)*(a+b)
        pilot1+=max(0,j-cut)*(a+b)
    first,then=old["forward"],new["backward"]
    before=sum(sum(v) for v in first[:cut])
    later=sum(a*b for a,b in zip(first[cut],then[n-cut],strict=True))
    later+=sum(yes[j]*then[n-j][0] for j in range(cut+1,M+1))
    # Prefix movement loses <= loss+width units per step. Suffix expectation
    # loses <= n*(loss+1) per step. Gap covers all admission and pilot mass.
    correction=Q(gap+n*(2*loss+width+1),S)+n*eps
    def bound(value,limit):
        check(0<=value<=limit)
        return max(Q(0),value-limit*n*eps),min(Q(limit),value+limit*correction)
    return dict(before=bound(Q(before,S),cut),after=bound(Q(later,S*S),n-cut),
                past_sent=bound(Q(before+pilot0,S),cut),future_sent=bound(Q(later+S*pilot1,S*S),n-cut),
                pilot=bound(Q(pilot0+pilot1,S),M),active=bound(Q(before*S+later,S*S),n))


def combine(parts,cut):
    values={key:tuple(sum(v[key][j] for v in parts) for j in (0,1)) for key in parts[0]}
    values["future_fraction"]=tuple(v/(N-cut) for v in values["after"])
    return t.encode(values)


def blocked(policy,k,row,width,n):
    # An admitted state after one probe can start at zero. Then draw one T under the new law
    # and repeat it until the end, including across the optional reset.
    total=sum(row)
    usage=0
    first=0
    for slot,mass in enumerate(row):
        j=slot-2*k
        if not mass:
            continue
        duration=n if j>=0 else (width-j-1)//-j
        pilot,allowed=s.event(policy,k,j)
        check(not allowed or j>0)
        if allowed and pilot==1:
            first+=mass
        following=min(n-pilot,duration)*allowed if n<N else 0
        usage+=mass*(min(n-1,duration)+following)
    check(first>0)
    lo=Q(usage,total)-(N-1)*c.EPS
    hi=Q(usage,total)+(N-1)*c.EPS
    return dict(future=c.span((lo,hi)),first_reachable=True)


def scenario(policy,k,laws,selection,tests,n,width):
    records={}
    loss=max(S-sum(item["digits"]) for item in laws.values())
    for key,record in laws.items():
        row=record["digits"]
        trace=tests[key,key,0]
        state=dict(forward=prefix(row,trace[0],n,width),backward=suffix(row,n,width))
        # Both extreme cuts must reproduce the separately selected stable duration.
        benchmark=selection["laws"][key]
        for cut in (0,n):
            fixed=segment(state,state,n,cut,trace,width,loss,c.EPS)
            for label in ("active","pilot"):
                low,high=c.span(tuple(v*(N//n) for v in fixed[label]))
                check(low<=benchmark[label][1] and high>=benchmark[label][0])
        records[key]=state
    shifts={}
    for x,y in pairs():
        output={}
        for cut in CUTS:
            measures=[]
            for offset in range(0,N,n):
                at=min(n,max(0,cut-offset))
                trace=tests[x,y,min(M,at)]
                measures.append(segment(records[x],records[y],n,at,trace,width,loss,c.EPS))
            output[cut]=combine(measures,cut)
            if y in c.CONDITIONS:
                check(output[cut]["after"][1]<=(c.FOCUS*t.GRID))
        shifts[x+"_to_"+y]=output
    repeat={key:blocked(policy,k,laws[key]["whole"],width,n) for key in c.CONDITIONS}
    return dict(width=width,loss=loss,shifts=shifts,repeated_after_first=repeat)


def pairs():
    for a in ("hidden","one"):
        for b in c.CONDITIONS:
            yield a,b
            yield b,a


def run(raw,packet):
    files=identity()
    selection=json.loads((HERE/"selection.json").read_bytes())
    check(selection["files"]==c.identity() and selection["primary"]==c.FOCUS)
    policy,k,laws=s.arrays(raw,packet)
    traces={}
    for key,item in laws.items():
        traces[key,key,0]=d.trace(policy,k,[item["digits"]]*M)
    for x,y in pairs():
        for at in range(M+1):
            if at in (0,M):
                old=y if at==0 else x
                traces[x,y,at]=traces[old,old,0]
            elif at in {v%32 for v in CUTS}:
                traces[x,y,at]=d.trace(policy,k,[laws[x]["digits"]]*at+[laws[y]["digits"]]*(M-at))
    results={}
    for count in (1,2):
        n=N//count
        case=selection["intervals"][str(count)]["budgets"][str(c.FOCUS)]
        results[count]=scenario(policy,k,laws,case["watch"],traces,n,case["threshold"])
    check(files==identity())
    return dict(files=files,focus=c.FOCUS,scale=t.GRID,results=results)


if __name__=="__main__":
    result=run(*(Path(v).read_bytes() for v in sys.argv[1:3]))
    print(json.dumps(result,indent=2,sort_keys=True))
