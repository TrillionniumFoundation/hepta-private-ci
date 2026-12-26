"""Direct path scan. No grouping of prefixes or favorable laws, and no fitter."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from ..student_teacher_masks import verify as prior
from ..student_teacher_reserve.mass import t

HERE=Path(__file__).parent
G,S,W,check=prior.G,prior.S,prior.W,prior.check
C,N=34256,34512
ORDER=("hidden","one","independent","sizes")
A=["M"+str(i) for i in range(256)]
T=[f"T{u}"+(f"@{s}" if s else "") for s in [0,*range(-8,0),*range(1,8)] for u in range(-1605,536)]
LABEL=A+T
PAIRS=(["sizes","hidden",32],["hidden","sizes",37])


def update(best,idx,values,i):
    # Called in ascending order, never replace an equal-valued point.
    if not best:
        best.extend(values)
        idx.extend([i]*len(best))
        return
    check(len(values)==len(best))
    for j,x in enumerate(values):
        if x<best[j]:
            best[j]=x
            idx[j]=i


def rows(paths,charges,base,terms,table,entry):
    fee=prior.read("pilot","price")
    b,c,k=base["prices"][charges]
    fixed=-((-(Q(26*b,k)+Q(64*c,100))*W)//10**6)
    step=Q(c,100)*Q(fee["extra_choice"])
    report=Q(145*b,48*10**6)+Q(c,100)*Q(fee["tree"])
    local=prior.read("renewal","results")["methods"]["exact"]["records"]
    best=[[],[]]
    witness=[[],[]]
    kept={}
    count=0
    for i,((old,new,cut),masks) in enumerate(zip(paths,terms["values"],strict=True)):
        event=int(old in ("independent","sizes") and cut==32)
        bounds=local[old+"_to_"+new]["rows"][cut][10:13]
        paid=[Q(base["proof"][kind])-step for kind in (old,new)]+[-report]
        unit,_=prior.corners(paid,bounds)
        sequence=[ORDER.index(old)]*cut+[ORDER.index(new)]*(64-cut)
        leaf=entry["streams"].index(sequence[:7])
        payload=memoryview(table)[16*C*leaf:16*C*(leaf+1)]
        # Test both products on every policy and every path, even for repeated rows.
        policy=masks+[min(low*unit,high*unit)-fixed for low,high in struct.iter_unpack("<QQ",payload)]
        check(len(policy)==N)
        update(best[event],witness[event],policy,i)
        count+=N
        if paths[i] in PAIRS:
            check(event not in kept)
            kept[event]=policy
    lines=[[min(x,y),max(0,x-y),u,v] for x,y,u,v in zip(*reversed(best),*reversed(witness),strict=True)]
    return lines,kept,count


def full(lines,x,dual):
    a,b=x.denominator,x.numerator
    scores=[s*a+t*b for s,t,_,_ in lines]
    score=max(scores)
    upper=max(s*a+t*b for s,t in dual)
    check(upper>=score)
    return scores.index(score),score,upper


def compare(lines,known,record):
    check(sha256(json.dumps(lines,separators=(",",":")).encode()).hexdigest()==record["lines"])
    choice=dict(zip(LABEL,range(N),strict=True))
    check(len(choice)==N)
    costs=[(Q(-a,b),i) for i,(a,b,_,_) in enumerate(lines) if a+b>0]
    if costs:
        x,i=min(costs)
        check(0<=x<1 and record["first"]==[str(x),LABEL[i]])
        check(x>=Q(record["necessary"]))
    else:
        check(record["first"] is None)
    dual=[(v,u-v) for u,v in zip(known[1],known[0],strict=True)]
    seen={}
    for i,name in enumerate(LABEL):
        first,second=lines[i][:2]
        seen.setdefault((first,second),name)
    for name,value in record["winning"].items():
        check(value==lines[choice[name]])
    for label,probe in record["survey"].items():
        p=Q(int(label),100)
        top,idx=prior.point(lines,p)
        previous,_=prior.point(lines[:2397],p)
        w=p.denominator*64*G
        check(probe["label"]==LABEL[idx] and top//w==probe["lower"] and previous//w==probe["existing"])
        check(probe["existing"]<=probe["lower"]<=min(probe["upper"],probe["shared"]))
    points=[]
    for x,leader in record["knots"]:
        p=Q(x)
        i,top,upper=full(lines,p,dual)
        check(LABEL[i]==leader and leader in record["winning"])
        points.append((p,top,upper))
    check(points[0][0]==0 and points[-1][0]==1)
    same=0
    maximum=Q(0)
    for left,right,leader in zip(points[:-1],points[1:],record["segments"],strict=True):
        check(left[0]<right[0] and leader in record["winning"])
        row=lines[choice[leader]]
        check(seen[tuple(row[:2])]==leader)
        # Dominance at both endpoints implies dominance on the closed segment.
        for p,top,upper in (left,right):
            check(prior.at(row,p)==top)
            maximum=max(maximum,Q(upper-top,p.denominator*64*W))
        same+=int(left[1]==left[2] and right[1]==right[2])
    return dict(segments=len(points)-1,supported=same,gap=str(maximum))


def run(raw):
    start=t.start()
    path=(HERE/"selection.json").read_bytes()
    selection=json.loads(path)
    check(all(sha256((HERE/f).read_bytes()).hexdigest()==z for f,z in selection["files"].items()))
    check(selection["summary_grid"]==S and selection["coefficient_grid"]==64*W and selection["candidates"]==N)
    entry=prior.read("slope","mass")
    check(entry["binary"]==sha256(raw).hexdigest() and len(raw)==16*52*C)
    base=prior.read("masks","prior")
    paths,bills,_=prior.table("prior",base)
    check(selection["confidence"]==base["confidence"])
    outcomes={}
    total=0
    clocks=dict(prepare=t.elapsed(start),sets={})
    for key,cost in bills.items():
        begin=t.start()
        lines,known,n=rows(paths,key,base,cost,raw,entry)
        total+=n
        outcomes[key]=compare(lines,known,selection["results"][key])
        clocks["sets"][key]=t.elapsed(begin)
        print(key,outcomes[key],file=sys.stderr,flush=True)
    check(total==selection["represented"]==89731200)
    clocks["total"]=t.elapsed(start)
    return dict(source=sha256(path).hexdigest(),count=total,pair=PAIRS,results=outcomes),clocks


if __name__=="__main__":
    result,clock=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
