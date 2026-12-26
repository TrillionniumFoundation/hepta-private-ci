"""Exact objective-gap estimates at the stored linear heads, independent of float residuals."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import time

import numpy as np

from slot_cert import dyadic,norm
import anchor_cost as c
from anchor_cost import check,a,s


def prepare(x,y):
    X,q = dyadic(x)
    check(y.dtype==np.float64 and np.isin(y,(-1.,0.,1.)).all(),"integral labels")
    return X,q,np.array([int(v) for v in y],object)


def terms(data,w,reg):
    X,q,Y = data
    W,r = dyadic(w.astype(float))
    p,m = reg.numerator,reg.denominator
    residual = X@W-(q*r)*Y
    obj = F(norm(residual),(q*r)**2)+reg*F(norm(W),r*r)
    half = (X.T@residual)*m+W*(p*q*q)
    return obj,F(norm(half),(q*q*r*m)**2)


def certify(prepared,weights,r):
    reg = F(str(r))
    values = [terms(item,w,reg) for item,w in zip(prepared,weights)]
    cost,g = (sum(items) for items in zip(*values))
    check(cost>0 and g>=0 and reg>0,"objective")
    return dict(cost=str(cost),lower=str(cost-g/reg),ratio=str(g/(cost*reg)),
                passed=10000*g<=cost*reg)


def verify(root):
    raw = json.loads((a.HERE/"anchor_cost.json").read_bytes())
    engine = s.h.Engine(root)
    out = {}
    for kind,blocks in raw.items():
        batch,_ = a.data(engine,kind)
        start = time.process_time_ns()
        prepared = [prepare(x,y) for x,y in zip(batch.design,batch.targets())]
        pre = time.process_time_ns()-start
        result = []
        for case in blocks:
            proofs = {}
            for key,record in case["arms"].items():
                w,*_ = c.at(batch,case["reg"],key,record["steps"])
                check(a.digest(w)==record["hash"],"weights")
                start = time.process_time_ns()
                proof = certify(prepared,w,case["reg"])
                proof.update(cpu_ns=time.process_time_ns()-start,hash=record["hash"])
                proofs[key] = proof
            result.append(dict(reg=case["reg"],arms=proofs))
        out[kind] = dict(prepare_cpu_ns=pre,cases=result)
        print(kind,sum(arm["passed"] for r in result for arm in r["arms"].values()),
              file=sys.stderr,flush=True)
    return out


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
