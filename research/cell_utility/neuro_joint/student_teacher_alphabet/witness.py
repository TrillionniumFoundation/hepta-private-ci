"""Construct feasible but rare paths where original and rounded binary choices may diverge."""
from functools import lru_cache
from fractions import Fraction as Q
from math import log
import json

from . import base as a

g,b,x,m,np,check=a.g,a.b,a.x,a.m,a.np,a.check
HORIZON=m.N-m.B-1
Z=(1,95)
FILES=("witness.py","test_witness.py","correction.json","../student_teacher_exchange/projection.json",
       "../student_teacher_stopping/selection.json","../student_teacher_exchange/evaluate.py")


def identity():
    return {name:x.digest((a.HERE/name).read_bytes()) for name in FILES}


def prefix(hist,allowed):
    # Try each legal teacher. At fixed remaining counts the current teacher
    # is determined by teacher zero, elapsed time and the sum of seen codes.
    @lru_cache(None)
    def search(teacher,left):
        if not sum(left):
            return ()
        for i,n in enumerate(left):
            if n and allowed[teacher,i]:
                remaining=left[:i]+(n-1,)+left[i+1:]
                result=search((teacher+1+x.ALPHABET[i])%len(allowed),remaining)
                if result is not None:
                    return (i,)+result
        return None
    for actor in range(len(allowed)):
        path=search(actor,hist)
        if path is not None:
            return actor,path
    raise ArithmeticError("prefix impossible")


def greedy(start,length,allowed):
    actor=start
    result=[]
    for _ in range(length):
        code=next(i for i in range(4) if allowed[actor,i])
        result.append(code)
        actor=(actor+1+x.ALPHABET[code])%len(allowed)
    return tuple(result)


def end(actor,tape):
    return (actor+sum(1+x.ALPHABET[i] for i in tape))%132


def log_mass(fn,law,z,actor,tape):
    # Construct one sequence of exact integer draws lying in every required CDF interval.
    den,cdf=law
    index=actor
    uniforms=[]
    weight=1
    for i in tape:
        edges=(0,*map(int,cdf[z,index]),den)
        check(edges[i]<edges[i+1])
        uniforms.append(edges[i])
        weight*=edges[i+1]-edges[i]
        index=(index+1+x.ALPHABET[i])%132
    realized,after=g.simulate(fn,law,np.asarray([z],dtype=np.int32),np.asarray([actor],dtype=np.int32),
                              np.array([uniforms],dtype=np.uint64))
    check(tuple(realized[0])==tape and int(after[0])==end(actor,tape))
    return (log(weight)-len(tape)*log(int(den))-log(132))/log(10)


def first(rules,token,events):
    if token==0:
        return 0
    arm,price=(token&7)-1,token>>3
    check(0<=arm<7 and price>0)
    row=rules[arm]
    score=0
    for j,symbol in enumerate(events,1):
        score+=row["steps"][symbol]
        if score+row["cutoff"][HORIZON+1-j]>=price:
            return m.B+j
    return 0


def run():
    files=identity()
    changes=json.loads((a.HERE/"correction.json").read_bytes())["changed"]
    record,_,(old,_,_)=a.bit.r.sources()
    rules=old["methods"]["dynamic"]
    law=g.tables(record)
    den,cdf=law
    edges=np.zeros((132,6),dtype=np.int64)
    edges[:,-1]=int(den)
    allowed=np.ones((132,5),dtype=bool)
    for z in Z:
        edges[:,1:5]=cdf[z]
        allowed &= np.diff(edges,axis=1)>0
    check(allowed[:,:4].any(axis=1).all() and allowed[:,4].all())
    rows=[]
    with g.library() as (fn,compiler):
        check(compiler==record["compiler"])
        low=greedy(0,m.B,allowed)
        high=(4,)*m.B
        for h,j,exact,rounded in changes:
            counts=b.q.c.unpack(h.to_bytes(2,"little"))
            actor,head=prefix(counts,allowed)
            check(tuple(np.bincount(head,minlength=5))==counts)
            tape=greedy(end(actor,head),HORIZON,allowed)
            hit,other=(first(rules,t,tape) for t in (exact,rounded))
            left=lambda t: m.N-t if t else 0
            scenarios={}
            for z in Z:
                # Fixed ordered peer sequence and initial actors. All other suffixes unrestricted.
                own=log_mass(fn,law,z,actor,head+tape)
                positive=log_mass(fn,law,z,0,high)
                negative=log_mass(fn,law,z,0,low)
                gap=Q(2048-55*z,614400)*(left(other)-left(hit))
                scenarios[z]=dict(own_log10=own,joint_log10=own+j*positive+(47-j)*negative,
                                  rounded_minus_original=str(gap))
            rows.append(dict(h=h,j=j,actor=actor,prefix=[x.ALPHABET[i] for i in head],
                             suffix=x.digest(bytes(x.ALPHABET[i] for i in tape)),first=[hit,other],
                             conditional_on_common_z=scenarios))
    check(files==identity())
    return dict(files=files,changed=sum(row["first"][0]!=row["first"][1] for row in rows),keys=rows)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
