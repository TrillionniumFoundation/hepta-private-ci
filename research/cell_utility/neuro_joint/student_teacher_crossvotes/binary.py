"""Binary common gate certificates. Relaxations propose splits and prices only."""
from fractions import Fraction as F
from base64 import b64decode, b64encode
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
from itertools import product
import json
import resource
import sys
import zlib
import numpy as np
from scipy.optimize import linprog

from .margin import apply, fraction, need
from .solve import project, to_blocks, HERE, freeze, QUOTAS


def bits(mask):
    return int.from_bytes(np.packbits(mask,bitorder="little").tobytes(),"little")


class IntegerGate:
    def __init__(self,a,receipt,budget):
        self.n,self.k,self.dim=a.shape
        need(self.n==2 and self.k==87)
        self.h=a.reshape(-1,self.dim)
        self.r=a.sum(axis=1)
        self.full=np.vstack([self.r,self.h])
        self.budget=budget
        self.used=0
        self.best=self.policy=0
        self.cap=int(F(receipt[1]))
        word=int.from_bytes(b64decode(receipt[2]),"little")
        p=np.asarray([float((word>>i)&1) for i in range(self.dim)])
        for i,v in receipt[3]:
            p[i]=float(F(v))
        self.try_points(p)

    def try_points(self,p):
        interior=np.flatnonzero((p>1e-8)&(p<1-1e-8))
        test=(p>0.5).astype(np.int64)
        solutions=[test.copy()]
        if len(interior):
            if len(interior)<=8:
                trials=product((0,1),repeat=len(interior))
            else:
                trials=([0]*len(interior),[1]*len(interior))
            for choice in trials:
                test[interior]=choice
                solutions.append(test.copy())
        z=np.array(solutions)
        safe=(self.h@z.T).min(axis=0)>=0
        gain=(self.r@z.T).min(axis=0)
        gain[~safe]=-1
        i=int(np.argmax(gain))
        if gain[i]>self.best:
            self.best=int(gain[i])
            self.policy=bits(z[i])
            need(self.best<=self.cap)
        return interior

    def split(self,off,on,old):
        if old<=self.best or self.used>=2048 or not self.budget[0]:
            return old,None
        self.budget[0]-=1
        self.used+=1
        need(not off&on)
        fixed=off|on
        rate=1+int(np.abs(self.h).sum())
        bounds=[((1,1) if on>>j&1 else (0,0) if off>>j&1 else (0,1)) for j in range(self.dim)]
        # A slack penalty prices each infeasible row. Every feasible point retains its score.
        # The extracted multipliers are used only after nonnegative rational normalization.
        m=len(self.h)
        rows=np.column_stack([-self.full,np.r_[1,1,np.zeros(m)],np.vstack([np.zeros((2,m)),-np.eye(m)])])
        costs=np.r_[np.zeros(self.dim),-1,np.ones(m)*rate]
        res=linprog(costs,A_ub=rows,b_ub=np.zeros(m+2),
                    bounds=bounds+[(None,None)]+[(0,None)]*m,method="highs-ds",
                    options={"primal_feasibility_tolerance":1e-9,"dual_feasibility_tolerance":1e-9})
        if not res.success:
            return old,None
        dual=[fraction(v) for v in -res.ineqlin.marginals]
        den=sum(dual[:2])
        if not den:
            return old,None
        wt=[x/den for x in dual]
        v,denom=apply(self.full.T,wt)
        raw=sum(int(z) for j,z in enumerate(v) if (on>>j)&1 or ((fixed>>j)&1==0 and z>0))
        cap=min(old,raw//denom)
        price=[str(wt[0]),[[i,str(v)] for i,v in enumerate(wt[2:]) if v]]
        interior=self.try_points(res.x[:self.dim])
        if cap<=self.best or not len(interior) or self.used>=2048 or not self.budget[0]:
            return cap,price
        j=int(min(interior,key=lambda i:abs(res.x[i]-0.5)))
        need(not fixed>>j&1)
        a,left=self.split(off|(1<<j),on,cap)
        b,right=self.split(off,on|(1<<j),cap)
        return max(a,b),[price,j,left,right]

    def answer(self):
        upper,proof=self.split(0,0,self.cap)
        need(self.best<=upper<=self.cap)
        return [self.best,upper,str(self.policy),self.used,proof]


def certify(repo,out):
    start,cpu=perf_counter_ns(),process_time_ns()
    source=(HERE/"certificate.json").read_bytes()
    reference=json.loads(source)
    (h,bank,unit,values),events=project(repo)
    need(events==reference["events"])
    previous=json.loads(zlib.decompress(b64decode(reference["proofs"],validate=True)))
    budget=[30000]
    answers=[]
    for q,(quota,_,pooled,detail) in zip(QUOTAS,previous,strict=True):
        need(list(q)==quota)
        visible=np.column_stack([bank[:,t,k,:] for t,k in enumerate(q)])
        aggregate=visible.reshape(len(h),3,2).sum(axis=1)
        result=[]
        for fields,record in zip((aggregate,visible),(pooled,detail)):
            if not record:
                continue
            key=h.astype(np.int64)
            for x in fields.T:
                key=key*13+x
            a=to_blocks(key,unit,values)
            need(a.shape[2]==record[0])
            result.append(IntegerGate(a,record[1][5],budget).answer())
        answers.append([quota,*result])
    count=sum(item[0]!=item[1] for _,*both in answers for item in both)
    body=freeze(answers)
    data=dict(solver="binary-v1",reference=sha256(source).hexdigest(),
              visited=30000-budget[0],intervals=count,proofs=b64encode(zlib.compress(body,9)).decode())
    with (out/"binary.json").open("xb") as f:
        f.write(freeze(data)+b"\n")
    elapsed=dict(wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu,
                 peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    with (out/"binary_runtime.json").open("xb") as f:
        f.write(freeze(elapsed)+b"\n")
    print("nodes",data["visited"],"intervals",count,elapsed)


if __name__=="__main__":
    certify(Path(sys.argv[1]),Path(sys.argv[2]))
