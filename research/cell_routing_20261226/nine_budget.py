"""Post-hoc empirical cost ceiling. No claims about unseen worlds or payments."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

SOURCE=Path(__file__).resolve().parents[1]/"wsp_continuation_20261226_29b5"/"nine_readout"
PINS={"NINE_RESULT_SUMMARY.public":"e36c5b7c145af98c3fc700fd5fe940856f2d8275f0112aff72f13ecec0671b9c",
      "PAIRED_STATISTICS":"3db41c81437f315226a2c7692ca66ce13d50fbff3f0852d24debc95fefcc800e",
      "NINE_HOLDOUT_DESIGN":"1859ad074ba71599c2529a7a5fe532037453fac2ce4fb71dcc99a073812bb36e"}
COHORTS=("iid","ood","pooled")
LAWS=("learned","independent")
ARMS=("ball_adam","ball_direct","full_mlp_adam","q46","naive_q46_b17",
      "analytic_terminal","b17","joint_b17_q")
METRICS=("mean","risk","calls")
# Supports found by exploring the historical diagnostic table. Only linear
# systems on these supports are solved here; all inequalities are then checked.
BASIS={
    "iid":(("full_mlp_adam","naive_q46_b17"),("iid learned calls","iid independent risk")),
    "ood":(("q46","analytic_terminal"),("ood learned mean","ood learned risk")),
    "pooled":(("q46","analytic_terminal"),("pooled learned mean","pooled learned risk")),
    "all":(("full_mlp_adam","q46","naive_q46_b17"),
           ("iid learned calls","iid independent risk","pooled learned risk")),
}


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def load(key,root=SOURCE):
    raw=(root/(key+".json")).read_bytes()
    need(sha256(raw).hexdigest()==PINS[key],"source")
    return json.loads(raw)


def verify(b,d,s):
    need(b["completed"] is True and b["strict_quality_passes"]==0 and b["passing_groups"]==[],
         "public status")
    groups=s["summaries"]
    expected=set(product(COHORTS,LAWS,map(tuple,d["comparisons"])))
    found={(r["cohort"],r["law"],(r["candidate"],r["parent"])) for r in groups}
    need(found==expected and len(expected)==len(groups)==216,"statistics support")
    for r in groups:
        lb={k:F(x) for k,x in r["lower_bounds"].items()}
        passing=all(lb[k]>=0 for k in METRICS) and lb["J"]>0
        need(not passing and r["finite_sample_inequalities_pass"] is False and
             r["independent_observations"]==512,"qualification")
    need(d["statistics"]["tail_mass"]=="1/20" and s["current_population_qualification"] is False,
         "tail or population status")
    rows={}
    for r in b["empirical_baseline_comparisons"]:
        key=(r["cohort"],r["law"],r["candidate"])
        need(key not in rows and r["parent"]=="e6" and r["population_confidence_interval"] is False,
             "baseline comparison")
        bounds={k:tuple(map(F,x)) for k,x in r["improvement_intervals"].items()}
        need(set(bounds)==set(METRICS)|{"J"} and all(len(t)==2 and t[0]<=t[1] for t in bounds.values()),
             "bounds")
        j=[bounds["mean"][i]+bounds["risk"][i]/4+bounds["calls"][i]/100 for i in (0,1)]
        need(j[0]<=bounds["J"][1] and j[1]>=bounds["J"][0],"objective")
        need(r["empirical_joint_pass"] is (all(bounds[k][0]>=0 for k in METRICS) and bounds["J"][0]>0),
             "empirical status")
        rows[key]=bounds
    need(set(rows)==set(product(COHORTS,LAWS,ARMS)),"coverage")
    return rows


def solve(a,b):
    n=len(b)
    need(len(a)==n and all(len(row)==n for row in a),"shape")
    aug=[list(map(F,row))+[F(z)] for row,z in zip(a,b,strict=True)]
    for j in range(n):
        pivot=next((i for i in range(j,n) if aug[i][j]),None)
        need(pivot is not None,"singular")
        aug[j],aug[pivot]=aug[pivot],aug[j]
        aug[j]=[x/aug[j][j] for x in aug[j]]
        for i in range(n):
            if i!=j:
                aug[i]=[x-aug[i][j]*y for x,y in zip(aug[i],aug[j],strict=True)]
    return [row[-1] for row in aug]


def matrix(rows,group):
    cohorts=COHORTS if group=="all" else (group,)
    return {" ".join((c,l,f)):{a:rows[c,l,a][f][1] for a in ARMS}
            for c,l,f in product(cohorts,LAWS,METRICS)}


def charged(k):
    return int(k.split()[2]!="calls")


def check_witness(table,p,y,ceiling):
    need(ceiling>0 and set(p)<=set(ARMS) and set(y)<=set(table),"variables")
    need(sum(p.values())==1 and min(p.values())>=0,"simplex")
    need(sum(y[k]*charged(k) for k in y)==1 and min(y.values())>=0,"normalization")
    for k,row in table.items():
        need(sum(row[a]*p[a] for a in p)>=ceiling*charged(k),"primal")
    for a in ARMS:
        need(sum(table[k][a]*y[k] for k in y)<=ceiling,"dual")


def certificate(rows,group):
    table=matrix(rows,group)
    arms,coords=BASIS[group]
    n=len(arms)
    primal=[[table[k][a] for a in arms]+[-charged(k)] for k in coords]+[[1]*n+[0]]
    dual=[[table[k][a] for k in coords]+[-1] for a in arms]+[[charged(k) for k in coords]+[0]]
    x=solve(primal,[0]*n+[1])
    z=solve(dual,[0]*n+[1])
    p=dict(zip(arms,x[:-1],strict=True))
    y=dict(zip(coords,z[:-1],strict=True))
    need(x[-1]==z[-1],"gap")
    check_witness(table,p,y,x[-1])
    return dict(ceiling=x[-1],relaxation_primal=p,dual=y)


def standalone(rows,arm,charge):
    need(type(charge) is F and charge>=0,"fee")
    residual={}
    for c,l in product(COHORTS,LAWS):
        b=rows[c,l,arm]
        r={f:b[f][0]-charge*charged(c+" "+l+" "+f) for f in METRICS}
        r["J"]=b["J"][0]-5*charge/4
        residual[c+" "+l]=r
    passed=all(min(r[f] for f in METRICS)>=0 and r["J"]>0 for r in residual.values())
    return passed,residual


def read_sources():
    return verify(load("NINE_RESULT_SUMMARY.public"),load("NINE_HOLDOUT_DESIGN"),load("PAIRED_STATISTICS"))


def report():
    rows=read_sources()
    arm="analytic_terminal"
    amount=F(1,20000)
    pure=[a for a in ARMS if standalone(rows,a,F(0))[0]]
    need(pure==[arm],"unique robust pure empirical policy")
    good,residual=standalone(rows,arm,amount)
    need(good and rows["iid","independent",arm]["risk"][1]<F(52,10**6),"bracket")
    min_gain=min(rows[c,l,arm][f][0] for c,l,f in product(COHORTS,LAWS,("mean","risk")))
    need(standalone(rows,arm,min_gain)[0],"boundary")
    return {"sources":PINS,"joint_finite_sample_passes":0,"comparison_groups":216,
            "fixed_charge":amount,"standalone_empirical":arm,"certified_empirical_to":min_gain,
            "standalone_residual_lower":residual,"production_qualified":False,
            "upper_relaxation":{k:certificate(rows,k) for k in BASIS}}


def serialize():
    return (json.dumps(report(),sort_keys=True,ensure_ascii=False,indent=2,default=str)+"\n").encode()


if __name__=="__main__":
    sys.stdout.buffer.write(serialize())
