"""Weighted Bellman upper bounds under a pathwise average of conditional event chances."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import pair as p

HERE,check,t,np,a,S=p.HERE,p.check,p.t,p.np,p.a,p.S
FILES=("PLAN.md","AVERAGE.md","envelope.cc","kernel.py","scan.py","pair.py","average.py","test_average.py",
       "../student_teacher_overlap/scan.json","../student_teacher_overlap/verified.json",
       "../student_teacher_round/rechecked.json")
R=a.R
D=10**24
B=1<<160


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def up(x):
    return -((-x)//1)


def tilt(moves,groups,s,side):
    low=min(moves)
    high=max(moves)
    check(low<0<high)
    r,q=s.numerator,s.denominator
    den=r**(-low)*q**high
    h=[r**(j-low)*q**(high-j) for j in moves]
    extra=2*a.E*Q(max(h),den)
    scaled=[]
    for row in groups:
        values=[mass*mult for mass,mult in zip(row,h,strict=True)]
        total=den*sum(row)
        scaled.append((values,total,up((Q(sum(values),total)+extra)*D)))
    upper=[max(x[-1] for x in items) for items in (scaled[:8],scaled[8:])]
    u,v=upper
    check((u<v)==(side==75))
    cap=Q((100-side)*u+side*v,100*D)
    check(0<cap<1)
    bias=[up(extra*S*D/j) for j in upper]
    rows=[]
    for i,(values,total,_) in enumerate(scaled):
        scale=total*upper[int(i>=8)]
        w=[-((-j*S*D)//scale) for j in values]
        check(sum(w)+bias[int(i>=8)]<=S+len(moves)+1)
        rows.append(w)
    kernel=np.asarray(moves,dtype=np.int32),np.ascontiguousarray(np.array(rows,np.uint64).T)
    return kernel,bias,upper,cap


def boundary(s,width):
    pos=[S]
    for _ in range(width):
        pos.append(-((-pos[-1]*s.denominator)//s.numerator))
    return np.array([0]*width+pos,dtype=np.uint64)


def start(rows,labels,grid,side):
    s=Q(2*grid+2,2*grid+1)
    moves,groups=a.group(rows,labels if side==75 else [-v for v in labels])
    kernel,bias,top,cap=tilt(moves,groups,s,side)
    width=72*grid
    return dict(info=dict(grid=grid,width=width,side=side,step=str(s),moments=top,cap=str(cap),
                          bias=bias,terms=len(moves)),kernel=kernel,state=boundary(s,width),cap=cap,
                power=B)


def advance(fn,row):
    no,yes=fn(True,row["kernel"],row["state"])
    x,y=row["info"]["bias"]
    row["state"]=np.minimum(np.maximum(no+x,yes+y),S)
    q=row["cap"]
    row["power"]=-((-row["power"]*q.numerator)//q.denominator)


def multipliers(s,limit):
    result=[B]*(2*limit+1)
    for i in range(1,limit+1):
        result[limit+i]=-((-result[limit+i-1]*s.numerator)//s.denominator)
        result[limit-i]=-((-result[limit-i+1]*s.denominator)//s.numerator)
    return result


def risk(row,x,mult):
    j=row["info"]["width"]+x
    z=int(row["state"][j])
    c=Q(mult[x+len(mult)//2]*row["power"],B*B)
    bound=min(Q(1),c*Q(z,S))
    return dict(upper=up(bound*R),coefficient=z,power=row["power"],valid=bound<=a.GOAL[row["info"]["side"]])


def point(entries,cut,mult):
    rows=[risk(row,x,mult) for row,x in zip(entries,(-cut,cut-1),strict=True)]
    return dict(cut=cut,bounds=rows,valid=all(row["valid"] for row in rows))


def proposal(entries,estimate):
    # Only rank candidates here. Upper acceptance is recomputed with integers.
    high=len(estimate)//2
    first,second=entries
    edge=first["info"]["width"]
    shape=slice(edge-high,edge+high)
    f=(float(first["power"])/B*1024/S)*first["state"][shape][::-1]*estimate[:-1][::-1]
    g=(float(second["power"])/B*20/S)*second["state"][shape]*estimate[:-1]
    return int(np.argmin(np.maximum(f,g)))+1-high


def run(raw,packet,grid,high):
    stamp=t.start()
    files=identity()
    check(grid in a.SIZES and 944<=high<=2048)
    labels,reference=a.source(grid)
    rows=a.original(raw,packet)
    entries=[start(rows,labels,grid,side) for side in a.SIDES]
    factors=multipliers(Q(entries[0]["info"]["step"]),grid*16)
    estimates=np.array([x/B for x in factors])
    snapshots={}
    log=sha256()
    earliest=None
    with p.compiled() as (fn,meta):
        for n in range(1,high+1):
            for record in entries:
                advance(fn,record)
            if n<944:
                continue
            cut=proposal(entries,estimates)
            test=point(entries,cut,factors)
            log.update(json.dumps(test,sort_keys=True,separators=(",",":")).encode())
            if n in (944,1024,1161,1200,1300,1400,1500,1600,1649,high):
                snapshots[n]=test
            if n==1161 and grid==64:
                snapshots[n]["per_step"]=point(entries,236,factors)
            if test["valid"]:
                earliest=n
                snapshots[n]=test
                if n>944:
                    snapshots[n-1]=previous
                break
            previous=test
    check(files==identity())
    return dict(files=files,unit=R,scale=S,moment_unit=D,power_unit=B,variation=str(a.E),
                grid=grid,n=earliest,through=n,reference=reference,rows=snapshots,compiler=meta,
                digest=log.hexdigest(),settings=[row["info"] for row in entries],
                fees=None if earliest is None else p.first.fee(earliest)),dict(total=t.elapsed(stamp))


if __name__=="__main__":
    result,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes(),
                     int(sys.argv[4]),int(sys.argv[5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
