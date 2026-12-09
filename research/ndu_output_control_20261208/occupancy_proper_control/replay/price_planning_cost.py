"""Trace actual planner calls to a budgeted simplex program and independently test the dual bound."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def solve_face(G, h):
    n=len(h)
    best=None
    for k in range(1,n+1):
        for support in itertools.combinations(range(n),k):
            ix=list(support)
            a=np.block([[G[np.ix_(ix,ix)],np.ones((k,1))],[np.ones((1,k)),np.zeros((1,1))]])
            z=np.linalg.lstsq(a,np.r_[h[ix],1.],rcond=1e-12)[0][:-1]
            if z.min() < -1e-10 or abs(z.sum()-1)>1e-10:
                continue
            p=np.zeros(n)
            p[ix]=np.maximum(z,0)
            p/=p.sum()
            f=p@G@p-2*p@h
            if best is None or f<best[0]:
                best=(f,p)
    return best[1]


def run(replay,originals):
    obj=json.loads(replay.read_bytes())
    if digest(replay)!="e38a08e5620efacdc193b8874ed280d09a76f649c5e3176c7b28a4b1b54ae443":
        raise ValueError("original replay")
    methods=obj["arms"]
    curves={}
    for resource in ("planner_codecs","planner_core"):
        classes=[]
        for row in obj["per_visible_input"]:
            fees=[]
            for b in row["blocks"]:
                raw=json.loads((originals/f"BLOCK-{b:02d}/RAW/RESULT.json").read_bytes())
                if raw["public_id"]!=row["public_id"]:
                    raise ValueError("input mismatch")
                rout={r["policy"]:r for r in raw["rows"] if r["metric"]=="deployed"}
                fees.append([rout[a][resource] for a in methods])
            classes.append((row["mass"],np.array(row["G"]),np.array(row["h"]),np.mean(fees,axis=0)))
        def optimize(lam):
            q=cost=lagrangian_gap=0.
            chosen=[]
            for mass,G,h,c in classes:
                p=solve_face(G,h-3*lam*c)
                q+=mass*(5+p@G@p-2*p@h)/6
                cost+=mass*(c@p)
                gradient=(G@p-h)/3+lam*c
                lagrangian_gap+=mass*(p@gradient-gradient.min())
                chosen.append(p.tolist())
            return q,cost,chosen,max(0.,lagrangian_gap)
        free=optimize(0)
        rows=[]
        for B in [0.,.125,.25,.5,1.,1.5,2.,3.,4.]:
            lo=0.
            hi=1.
            if free[1]<=B:
                hi=0.
            else:
                for _ in range(50):
                    middle=(lo+hi)/2
                    if optimize(middle)[1]>B:
                        lo=middle
                    else:
                        hi=middle
            q,cost,p,gap=optimize(hi)
            if cost>B+1e-10:
                raise ValueError("infeasible resource use")
            lower=q+hi*(cost-B)-gap
            if not -1e-12 <= q-lower < 1e-7:
                raise ValueError("duality gap")
            rows.append({"budget":B,"cost":cost,"q":q,"H":1/q,"lambda":hi,
                         "numerical_primal_dual_q_gap":q-lower,"class_weights":p})
        curves[resource]=rows
    return {"scope":"Retrospective finite replay law. Costs are original deployment planner counts averaged only within identical visible classes. Each constraint is a separate expected per-request budget; neither is a joint hard physical-time constraint. Statistical transport to new trajectories unverified.",
            "replay_sha256":digest(replay),"arms":methods,"curves":curves}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("replay",type=Path)
    p.add_argument("originals",type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.replay,args.originals),sort_keys=True,indent=2))
