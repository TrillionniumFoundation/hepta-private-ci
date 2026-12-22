"""Post-run cross-check, independent of the LP, interval and design implementations.
The legacy MP model checks pricing numerically. Exact rational arithmetic
replays both the rank/optimality tests and interval linear inequalities.
"""
from fractions import Fraction as F
from itertools import permutations, combinations
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
import mpmath as mp
from hx_direct_gain_edit.oracle_physical import PhysicalOracle
def test(x,msg):
    if not x: raise ValueError(msg)
def digest(x): return sha256(x.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_text())
def dot(a,b): return sum(x*y for x,y in zip(a,b,strict=True))
def det(A):
    n=len(A)
    val=F()
    for p in permutations(range(n)):
        term=F(1)
        for i,j in enumerate(p):
            term*=A[i][j]
            for k in p[:i]:
                if k>j: term*=-1
        val+=term
    return val
def full_rank(A):
    n=len(A[0])
    return any(det(B) for B in combinations(A,n))
def qlo(t): return F(int(t[0]),10**66)
def qhi(t): return F(int(t[1]),10**66)
def qabs(t): return max(abs(qlo(t)),abs(qhi(t)))
def dec(q):
    q=F(q)
    return mp.mpf(q.numerator)/q.denominator
def within(x,t,msg): test(dec(qlo(t))<=x<=dec(qhi(t)),msg)
def nstr(x): return mp.nstr(x,90)
V=[(F(1,16),F(1,16)),(F(14,16),F(1,16)),(F(1,16),F(14,16))]
REL=F(1,10**14)

def linear_checks(d,source):
    H=[[F(q) for q in r] for r in source["H"]]
    B=[[F(q) for q in r] for r in source["B"]]
    D=[h+b for h,b in zip(H,B)]
    z=list(map(F,source["z"]))
    for k in ("H","B","z"): test(d[k]==source[k],"original columns")
    for a in (H,D,[f+[y] for f,y in zip(D,z)]): test(full_rank(a),"nonzero minor")
    checks=[]
    for m in list(d["design"]["unregularized"].values())+[m["exact_ridge"] for m in d["design"]["ridge"]]:
        t=list(map(F,m["theta_exact"]))
        X=H if m["mode"]=="H" else D
        r=[y-dot(x,t) for y,x in zip(z,X)]
        lam=F(m["lambda_exact"])
        test(dot(r,r)==F(m["metrics"]["sse_exact"]),"SSE")
        g=[lam*a-dot(r,col) for a,col in zip(t,zip(*X))]
        if m["mode"]=="triangle":
            test(min(t[3:])>=F(1,16) and sum(t[3:])<=F(15,16),"triangle fit")
            test(not any(g[:3]),"free gradient")
            test(all(dot(g[3:],v)>=dot(g[3:],t[3:]) for v in V),"vertex normal cone")
            if lam==0:
                dual=dot(r,z)-max(sum(dot(b,v)*q for b,q in zip(B,r)) for v in V)
                test(dual==dot(r,r) and dual>0,"residual dual")
        else: test(not any(g),"normal equations")
        checks.append([m["mode"],str(lam),float(dot(r,r))])
    return checks

def audit_bands(d,source,o,bounds):
    es=mp.mpf(.75)/(o.lipschitz_sigmoid*mp.mpf(bounds["N_max"]))
    ns=mp.mpf(.75)/(o.lipschitz_sigmoid*mp.mpf(bounds["M_N"]))
    kstar=[]
    for i,r in enumerate(source["records"]):
        t=o.state(r["supplied_threshold"],r["active_state"])
        for key in ("cost","value","risk","threshold","x","rho"):
            within(t[key],d["targets"][i][key],"target "+key)
        kstar.append(t["cost"])
    report={}
    for label in ("lower","upper"):
        band=d["minimax"][label]
        width=o.delta*band["k"]/band["grid"]
        within(width,band["t"],"width")
        seen=set()
        for group in ["rows","omitted"]:
            for r in band[group]:
                i,s=r["index"],r["sign"]
                test((i,s) not in seen,"unique endpoint")
                seen.add((i,s))
                K=kstar[i]+s*width
                within(K,r["K"],"endpoint cost")
                if group=="omitted":
                    test((s==-1 and K<=o.cost_low) or (s==1 and K>=o.cost_low+o.delta),"saturated endpoint")
                    continue
                ref=source["records"][i]
                a,b=map(lambda f:dec(f(r["threshold"])),[qlo,qhi])
                test(o.reference.cost(a,"stationary")>K>o.reference.cost(b,"stationary"),"threshold bracket")
                c=o.reference.solve(K,"stationary",guess=(a+b)/2)
                state=o.state(c,ref["active_state"])
                within(c,r["threshold"],"threshold inverse")
                within(state["value"],r["U"],"endpoint U")
                within(state["risk"],r["N"],"endpoint N")
                within(s*state["value"]*es,r["B"][0],"B E")
                within(-s*state["risk"]*ns,r["B"][1],"B N")
                test([s*F(q) for q in source["H"][i]]==list(map(F,r["A"])),"A row")
                p=(K-o.cost_low)/o.delta
                within(s*mp.log(p/(1-p)),r["rhs"],"rhs")
        test(seen=={(i,s) for i in range(6) for s in [-1,1]},"coverage")
        rows=band["rows"]
        if label=="lower":
            y=list(map(F,band["dual"]["weights_exact"]))
            test(len(rows)==len(y) and min(y)>=0 and sum(y)==1,"nonnegative probability")
            for col in zip(*[r["A"] for r in rows]):
                test(dot(y,map(F,col))==0,"exactly zero feature direction")
            lower=[sum(t*(dot([qlo(b)-REL*qabs(b) for b in r["B"]],v)-qhi(r["rhs"]))
                       for t,r in zip(y,rows)) for v in V]
            test(min(lower)>0,"strict Farkas obstruction")
            report["dual_min_robust_vertex_gap"]=float(min(lower))
        else:
            t=band["primal"]["theta"]
            test(t==d["actual"]["minimax"]["theta"],"witness used")
            w=list(map(F,t[:3])); u=list(map(F,t[3:]))
            test(min(u)>F(1,16) and sum(u)<F(15,16),"interior")
            slack=[qlo(r["rhs"])-dot(map(F,r["A"]),w)-dot([qhi(b)+REL*qabs(b) for b in r["B"]],u) for r in rows]
            test(min(slack)>0,"upper edit")
            report["primal_min_robust_slack"]=float(min(slack))
        report[label+"_active_band_rows"]=len(rows)
    l,h=[F(d["minimax"][k]["k"],d["minimax"][k]["grid"]) for k in ("lower","upper")]
    test(0<l<h<1 and h-l<=F(1,10**5),"bracket")
    report["bracket_fractions"]=list(map(str,[l,h]))
    report["root_checks"]=[]
    for scenario,m in d["actual"].items():
        t=m["theta"]
        g=m["gains"]
        test([g["u_E"],g["u_N"]]==t[3:],"normalized gains")
        for a,q,u in [(es,"g_E",t[3]),(ns,"g_N",t[4])]:
            test(abs(mp.mpf(g[q])/(a*u)-1)<dec(REL),"materialization")
        test(o.q_materialized(g,bounds)<1,"contraction")
        for i,rr in enumerate(m["runs"]):
            result=o.solve_fixed_point(source["H"][i],t[:3],g,source["records"][i]["active_state"])
            test(result["converged"],"MP root")
            K=result["final"]["state"]["cost"]
            err=abs(K-mp.mpf(rr["original_interface"]["returned_cost"]))
            within(K-kstar[i],rr["continuous_root_minus_target"],"root agreement")
            test(err<=dec(qhi(rr["root_error_upper"]))<mp.mpf("1e-7"),"error guarantee")
            if scenario=="minimax": test(abs(K-kstar[i])<h.numerator*o.delta/h.denominator,"upper attained")
            report["root_checks"].append({"scenario":scenario,"row":i,"cost":nstr(K),"cost_target":nstr(kstar[i]),
               "gap":nstr(K-kstar[i]),"computed_vs_mp":nstr(err),"mp_iterations":result["iterations"]})
    test(len(report["root_checks"])==12,"root count")
    return report

def main():
    path=Path(sys.argv[1]).resolve()
    if path.parent!=HERE: raise ValueError("run directory")
    entry=path/"RESULT.json"
    out={"schema":"hepta.hx.reachability.audit.v1","audit_source_sha256":digest(Path(__file__)),
         "result_sha256":digest(entry),"mp_dps":110,"sets":[]}
    r=read(entry)
    test(r["status"]=="passed","successful run")
    manifest=HERE/"SOURCE_MANIFEST.json"
    test(r["source_manifest_sha256"]==digest(manifest),"source identity")
    m=read(manifest)
    for k,v in m["source_sha256"].items(): test(digest(HERE/k)==v,"source "+k)
    base=ROOT/"hx_direct_gain_edit"
    for k,v in m["original_sha256"].items(): test(digest(base/k)==v,"input "+k)
    for k,v in read(base/"SOURCE_MANIFEST.json")["source_sha256"].items(): test(digest(ROOT/k)==v,"original source "+k)
    orig=read(base/"RESULT.json")["physical"]
    with mp.workdps(110):
        bounds=orig["domain"]["returned_bounds"]
        o=PhysicalOracle(SimpleNamespace(**orig["financial_parameters"]),orig["frozen_configuration"],bounds)
        for d,s in zip(r["sets"],orig["data_sets"],strict=True):
            test(d["name"]==s["name"],"pairing")
            report={"name":d["name"],"exact_fits":linear_checks(d,s)}
            report.update(audit_bands(d,s,o,bounds))
            out["sets"].append(report)
        out["max_abs_computed_vs_mp"]=nstr(max(mp.mpf(x["computed_vs_mp"]) for s in out["sets"] for x in s["root_checks"]))
    out["status"]="passed"
    print(json.dumps(out,indent=2,allow_nan=False))
if __name__=="__main__": main()
