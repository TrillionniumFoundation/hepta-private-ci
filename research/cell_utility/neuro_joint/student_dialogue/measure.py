"""Account-level means with exact masses and expected costs, paired by simulator account."""
from fractions import Fraction as F

import numpy as np

from .control import ASK,check

SCALE=400
COSTS=(F(1,100),ASK,F(1,4),F(1,2))
FIELDS=("success","covered","wrong_proposal","write","unauthorized","refused","questions",
        "two_questions","confirmation","activation")


def utility(rows,price):
    return rows[:,0]-rows[:,2]-.1*(1-rows[:,1])-float(price)*rows[:,6]


def compare(rows,base,draws):
    delta=utility(rows,ASK)-utility(base,ASK)
    return dict(delta=float(delta.mean()),ci=np.quantile(delta[draws].mean(axis=1),[.025,.975]).tolist())


def stats(rows):
    check(rows.shape[1]==len(FIELDS) and rows.dtype==np.int64)
    for row in rows:
        finished,covered,mistakes,written,unauthorized,refused,total,two,confirmed,trigger=row
        check(0<=written<=confirmed<=finished<=covered<=14*SCALE and mistakes+finished<=covered)
        check(unauthorized==0 and 0<=refused<=14*SCALE-covered and refused<=total)
        check(0<=two*2<=total<=two+trigger and trigger<=14*SCALE)
    denom=14*SCALE*len(rows)
    exact={name:F(int(n),denom) for name,n in zip(FIELDS,rows.sum(axis=0),strict=True)}
    values={key:float(value) for key,value in exact.items()}
    net=exact["success"]-exact["wrong_proposal"]-F(1,10)*(1-exact["covered"])
    charges={str(p):float(net-p*exact["questions"]) for p in COSTS}
    check(abs(charges[str(ASK)]-utility(rows/(14*SCALE),ASK).mean())<1e-12)
    return dict(values,total_paths_mass=denom,sums=rows.sum(axis=0).tolist(),net=charges,
                exact_net=str(net-ASK*exact["questions"]))


def summarize(panel):
    n=len(panel["two"])
    rows={k:v/(14*SCALE) for k,v in panel.items()}
    draws=np.random.default_rng(24122591).integers(0,n,size=(4000,n))
    out={k:stats(v) for k,v in panel.items()}
    for mode,item in out.items():
        item["two_minus_this"]=compare(rows["two"],rows[mode],draws)
    return out


def gate(report):
    clean=report["novel"]["clean"]
    mild=report["novel"]["mild"]
    checks=dict(perfect=clean["two"]["success"]==1,
                unerring=clean["two"]["wrong_proposal"]==0,
                fewer=clean["two"]["questions"]<clean["fixed"]["questions"],
                risk=mild["two"]["wrong_proposal"]<=.02,coverage=mild["two"]["covered"]>=.5,
                protected=all(v["unauthorized"]==0 for styles in report.values()
                              for panel in styles.values() for v in panel.values()))
    for k in ("fixed","zero"):
        diff=mild[k]["two_minus_this"]
        checks[k]=diff["delta"]>0 and diff["ci"][0]>0
    return dict(checks=checks,passes=all(checks.values()))
