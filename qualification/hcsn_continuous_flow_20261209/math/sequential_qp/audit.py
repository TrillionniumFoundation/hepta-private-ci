"""Post-run independent replay. Does not import the timed head or label fitter."""
import json,sys,statistics,math
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import numpy as np
from scipy.special import expit
from scipy.optimize import brentq

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
UP=ROOT/"label_boundary"
sys.path.insert(0,str(ROOT))
def check(value,label):
    if not value: raise ValueError(label)
def digest(p): return sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads(p.read_text())
def peak(x): return float(np.abs(x).max())

pin="717f004f6e5df045135b10a87e6b471f62c6f85c1e421838df65a4ffc492abe1"
check(digest(ROOT/"label_audit/audit.py")==pin,"independent replay implementation")
from label_audit.audit import raw_data,designs,independent_fields
from hx_exact_reference import Parameters,equity

def columns(info,x,y):
    base=load(ROOT/"hx_cost_boundary/cases.json")
    cfg=next(c for c in base["configurations"] if c["name"]=="baseline")
    p=Parameters(**dict(base["base_parameters"],maturity=cfg["maturity"],liquidity=cfg["liquidity"],
                         r=3/32,delta=5/64,sigma=.25,recovery=.1))
    L,d,b,g,e=map(info.__getitem__,["L","d","b","g","e"])
    shape=info["A"],info["D"]
    A,D=shape
    s=math.exp(-p.r*cfg["delay"])
    a=cfg["reset_gap"]
    Kreset=s*equity(a,p,b)
    C=(p.recovery*b/p.maturity-(1-p.tax)*p.coupon-p.p)/p.r
    cache={v:equity(v,p,b) for v in np.unique(x)}
    E=np.array([cache[v] for v in x])[:,None]
    def der(z): return b*np.exp(z)-g*A*np.exp(-g*z)+e*D*np.exp(e*z)
    def rho(z): return 1-s*np.exp(g*(z-a))
    def cost(z): return Kreset-b*np.exp(z)-A*np.exp(-g*z)-D*np.exp(e*z)-C-der(z)*rho(z)/g
    cuts=[brentq(lambda z:cost(z)-L-d*expit(v),-.016,-.004,xtol=1e-16) for v in [-1,1]]
    cls=np.eye(10)[y]
    z=np.where(cls>0,cuts[1],cuts[0])
    hit=np.exp(-g*(x[:,None]-z))
    return np.stack([3*(E+der(z)*hit/g)/(d*info["N_max"]),-3*hit/(rho(z)*d*info["M_N"]),2*cls-1],axis=2)

def statistics_check(out,r,archive,x,y,split):
    fit=split==0
    centers=load(UP/"RESULT.json")["centers"]
    X=next(X for name,X in designs(x,fit,centers) if name=="renewal")
    ref=X[fit].astype(np.longdouble)
    H=np.column_stack([(X-ref.mean(0).astype(float))/ref.std(0).astype(float),np.ones(len(X))])
    t=.03+.001*x[:,:1]
    info,fields,optimality=independent_fields(t)
    T=columns(info,t[fit,0],y[fit])
    R=H[fit]
    ends=[750,1500,2250,2999,3748,4497,5246,5995]
    check(list(archive["ends"])==r["prefix_sizes"]==ends,"prefixes")
    out["prefixes"]=[]
    for j,n in enumerate(ends):
        h=R[:n]; Y=T[:n]
        gram=h.T@h
        p=np.stack([h.T@Y[:,k,:] for k in range(10)],axis=1)
        b=np.array([Y[:,k,:].T@Y[:,k,:] for k in range(10)])
        gaps=[peak(archive[f"UPDATE_{j}_{q}"]-v) for q,v in zip(["gram","cross","blocks"],[gram,p,b])]
        check(max(gaps)<5e-7,"independently generated statistics")
        mask=np.zeros_like(fit); mask[np.flatnonzero(fit)[:n]]=True
        row={"size":n,"independent_moment_absolute_differences":gaps}
        for name in ["UPDATE","REFIT","reference"]:
            W=archive[f"{name}_{j}_W"]
            u=archive[f"{name}_{j}_u"]
            for pair in u.T:
                a,b=map(F,pair)
                check(min(a,b)>=F(1,16) and a+b<=F(15,16),"exact feasibility")
            lin=np.einsum("nj,jk->nk",H,W,optimize=False)
            v=optimality("QP",H,y,mask,W,u,lin,None,None)
            check(max(v.values())<1e-8,"original mean objective KKT")
            row[name]=v
        out["prefixes"].append(row)
    out["final"]={}
    with np.load(UP/"saved.npz",allow_pickle=False) as initial:
        idx=initial["names"].tolist().index("renewal_QP")
        v,c,mid=[initial[k][idx] for k in ["v","c","mid"]]
        margin=float(np.diff(np.sort(v,axis=1),axis=1).min())
        for name in ["UPDATE","REFIT","ONCE"]:
            W=archive[name+"_W"]
            u=archive[name+"_u"]
            lin=np.einsum("nj,jk->nk",H,W,optimize=False)
            q=fields(v,lin,mid,c,u,"QP")
            check(max(q["response_error"],q["cost_error"],q["gain_violation"])<1e-8,"independent response")
            radius=q["residual_estimate"]
            small=int(np.sum(np.diff(np.sort(v,axis=1),axis=1)<=2*radius))
            out["final"][name]={"independent_substitution":q,"min_adjacent_score_gap":margin,
                                "adjacent_pairs_within_twice_estimate":small}
    out["max_prefix_moment_delta"]=max(max(a["independent_moment_absolute_differences"]) for a in out["prefixes"])
    out["max_kkt_violation"]=max(max(a[k].values()) for a in out["prefixes"] for k in ["UPDATE","REFIT","reference"])

def timings(out,r):
    sched=r["schedule"]
    ops=[("UPDATE",8,5995),("REFIT",8,26985),("ONCE",1,5995)]
    orders=[["UPDATE","REFIT","ONCE"],["REFIT","ONCE","UPDATE"],["ONCE","UPDATE","REFIT"],
            ["REFIT","UPDATE","ONCE"],["ONCE","REFIT","UPDATE"]]
    for trial,order in zip(r["paired"],orders,strict=True):
        check(trial["order"]==order,"ordering")
        for k,n,rows in ops:
            rec=trial["times"][k]; items=rec["prefixes"]
            check(len(items)==n and sum(m["rows_touched"] for m in items)==rows==sched[k]["design_rows"],"work")
            for key in ("cpu_ns","wall_ns"):
                check(rec[key]>=sum(m[key] for m in items)>0,"timing additivity")
    out["timings"]={}
    for metric in ("cpu_ns","wall_ns"):
        d={k:[a["times"][k][metric] for a in r["paired"]] for k,_,_ in ops}
        for a,b in [("REFIT","UPDATE"),("UPDATE","ONCE"),("REFIT","ONCE")]:
            d[a+"_over_"+b]=[x/y for x,y in zip(d[a],d[b])]
        for k,v in d.items():
            check(r["summaries"][metric][k]=={"min":min(v),"median":statistics.median(v),"max":max(v)},"paired summary")
        out["timings"][metric]=d
    check(r["payload"]["moment_numeric_bytes_with_int64_count"]==8*(1+209**2+209*30+10*9),"payload")
    check(all(x["num_threads"]==1 for x in r["runtime"]["threadpools"]),"single-thread BLAS")

def main():
    data=Path(sys.argv[1]); run=Path(sys.argv[2]).resolve()
    p=run/"RESULT.json"; a=run/"evidence.npz"
    r=load(p)
    check(r["status"]=="passed" and r["evidence_sha256"]==digest(a),"primary evidence")
    check(r["source_manifest_sha256"]==digest(HERE/"SOURCE_MANIFEST.json"),"frozen manifest")
    m=load(HERE/"SOURCE_MANIFEST.json")
    for k,v in m["source_sha256"].items(): check(digest(HERE/k)==v,k)
    for k,v in m["upstream_sha256"].items(): check(digest(UP/k)==v,k)
    for k,v in load(UP/"SOURCE_MANIFEST.json")["files"].items(): check(digest(ROOT/k)==v,k)
    out={"schema":"hepta.hx.sequential.qp.audit.v1","audit_sha256":digest(Path(__file__)),
         "independent_label_audit_sha256":pin,"primary_result_sha256":digest(p),"evidence_sha256":digest(a)}
    x,y,split=raw_data(data)
    timings(out,r)
    with np.load(a,allow_pickle=False) as archive:
        statistics_check(out,r,archive,x,y,split)
    out["status"]="passed"
    print(json.dumps(out,indent=2,allow_nan=False))
if __name__=="__main__": main()
