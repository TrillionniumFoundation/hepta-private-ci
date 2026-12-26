"""Uncompressed verification of every proposed simple-pair obstruction."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from ..student_teacher_joint import check as c

HERE=Path(__file__).parent
check=c.check
FILES=("mixtures.json","bound.py","test_bound.py","../student_teacher_joint/check.py",
       "../student_teacher_joint/invert.cc","../student_teacher_overlap/power.py",
       "../student_teacher_overlap/poly.cc","../student_teacher_joint/check.json")


def create(rows,labels,weights):
    # Column sums correspond to the second board. Each row is a first-board source.
    check(len(weights)==2 and len(labels)==12 and len(set(labels))==12)
    K=1<<46
    matrices=[]
    for w,f in zip(weights,(75,95),strict=True):
        check(len(w)==12 and all(type(x)==int and x>=0 for x in w))
        matrix=[[0]*4 for _ in range(4)]
        for label,value in zip(labels,w,strict=True):
            i,j=map(c.SOURCES.index,label.split("_"))
            check(i==j or (i<2)!=(j<2))
            matrix[i][j]=value*(f if i>=2>j else 100-f)
        check(sum(map(sum,matrix))==100*K and sum(sum(z[:2]) for z in matrix[2:])==f*K)
        matrices+=list(zip(*matrix,strict=True))
    first=[[sum(a*b for a,b in zip(row,weights,strict=True))*c.S//(100*K*c.T) for weights in matrices] for row in rows]
    second=[[a*c.S//c.T for a in row] for row in rows]
    return np.asarray(first,np.uint64),np.asarray(second,np.uint64)


def obstruction(raw,packet):
    start=c.tick()
    digest={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    candidates=json.loads((HERE/"mixtures.json").read_bytes())
    check(all(sha256((HERE/k).read_bytes()).hexdigest()==v for k,v in candidates["files"].items()))
    check(candidates["scale"]==1<<46)
    data=c.observations(raw,packet)
    old=c.read("check")["results"]
    edge=c.ladder()
    outcomes={}
    clocks=dict(prepare=c.clock(start))
    with c.program() as (join,meta),c.gmp.compiled() as (apply,detail):
        for name in ("integer","histogram"):
            table=data[name]
            trials={}
            initial=old[name]["necessary"]
            best=initial
            for exponent in ("50","60"):
                stamp=c.tick()
                choice=candidates["results"][name]["profiles"][exponent]["choices"]
                arrays=create(table,candidates["labels"],choice)
                hist=join(edge,*arrays)
                laws,record=c.project(hist,edge)
                times=dict(aggregate=c.clock(stamp))
                stamp=c.tick()
                lo,hi=1,1024
                evidence={}
                def probe(n):
                    if n not in evidence:
                        evidence[n]=c.excluded(n,laws,apply)
                    return evidence[n]["excluded"]
                check(probe(lo) and not probe(hi))
                while hi-lo>1:
                    mid=(hi+lo)//2
                    if probe(mid):
                        lo=mid
                    else:
                        hi=mid
                check(probe(lo) and not probe(hi))
                trials[exponent]=dict(excluded=evidence[lo],next_trial=evidence[hi],necessary=hi,
                                      tested=len(evidence),**record)
                times["proof"]=c.clock(stamp)
                clocks[name+"_"+exponent]=times
                best=max(best,hi)
                print(name,exponent,hi,file=sys.stderr,flush=True)
            outcomes[name]=dict(old=initial,necessary=best,trials=trials)
    clocks["total"]=c.clock(start)
    return dict(files=digest,compiler=meta,gmp=detail,unit=c.U,scale=c.S,results=outcomes),clocks


if __name__=="__main__":
    record,times=obstruction(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(times,indent=2,sort_keys=True),file=out)
    print(json.dumps(record,indent=2,sort_keys=True))
