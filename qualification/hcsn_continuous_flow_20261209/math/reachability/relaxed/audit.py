"""Post-run checks using the legacy pricing oracle and exact half-plane geometry."""
import sys
from pathlib import Path
from types import SimpleNamespace
from itertools import combinations,product
from fractions import Fraction as F
from hashlib import sha256
import json
import mpmath as mp

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
sys.path.insert(0,str(ROOT))
from hx_direct_gain_edit.oracle_physical import PhysicalOracle

def read(p): return json.loads(p.read_text())
def digest(p): return sha256(p.read_bytes()).hexdigest()
def test(x,msg):
    if not x: raise ArithmeticError(msg)
def cv(x):
    q=F(x)
    return mp.mpf(q.numerator)/q.denominator
def qlo(x): return F(int(x[0]),10**66)
def qhi(x): return F(int(x[1]),10**66)
def encloses(t,x): test(cv(qlo(t))<=x<=cv(qhi(t)),"high precision outside interval")
def dot(a,b): return sum(x*y for x,y in zip(a,b,strict=True))

def check_domain(o,result,bounds):
    d=result["domain"]
    xmin=mp.mpf(bounds["active_x_interval"][0])
    L=o.delta/4
    e=mp.mpf(.75)/L/mp.mpf(bounds["N_max"])
    n=mp.mpf(.75)/L/mp.mpf(bounds["M_N"])
    c=[]
    rules=[(F(-1),F(),F()),(F(),F(-1),F())]
    for i,K in enumerate([o.cost_low+o.delta,o.cost_low]):
        c.append(o.reference.solve(K,"stationary",guess=sum(o.wide)/2))
        encloses(d["threshold_endpoints"][i],c[-1])
        vals=o.state(c[-1],xmin)
        coefs=[e*L*vals["value_cost_derivative"],-n*L*vals["risk_cost_derivative"]]
        intervals=d["slope_at_endpoints"][i]
        for t,q in zip(intervals,coefs): encloses(t,q)
        for sign in [-1,1]:
            a,b=(qlo(t) if sign==1 else -qhi(t) for t in intervals)
            rules.append((a,b,F(1)))
    for (a,b),x in zip(d["rows"],rules,strict=True):
        test(tuple(map(F,a+[b]))==x,"outer row")
    verts=set()
    for (a,b,f),(c1,d1,g) in combinations(rules,2):
        det=a*d1-b*c1
        if det==0: continue
        x,y=(f*d1-b*g)/det,(a*g-f*c1)/det
        if all(r*x+s*y<=v for r,s,v in rules): verts.add((x,y))
    test(verts==set(tuple(map(F,v)) for v in d["vertices"]),"vertices")
    # Bound both coordinates by positive combinations of the half-planes.
    test(any(a>0 and b<0 and j>0 and i<0 and a*j>b*i for a,b,f in rules for i,j,g in rules),"bounded")
    return c,e,n,verts,xmin

def audit_item(it,orig,o,domain):
    c,e,n,verts,xmin=domain
    t=it["upper_attempt"]["primal"]["theta"]
    g=it["upper_attempt"]["primal"]["binary_physical_gains"]
    test(min(t[3:])>0 and min(g.values())>0,"positive")
    targets=[o.state(r["supplied_threshold"],r["active_state"])["cost"] for r in orig["records"]]
    out={"name":it["name"]}
    for key in ["lower","upper_attempt"]:
        band=it[key]
        tol=o.delta*band["k"]/band["grid"]
        visited=set()
        for mode in ["rows","omitted"]:
            for row in band[mode]:
                i,s=row["index"],row["sign"]
                test((i,s) not in visited,"duplicate endpoint")
                visited.add((i,s))
                K=targets[i]+s*tol
                encloses(row["K"],K)
                if mode=="omitted":
                    test((s==-1 and K<=o.cost_low) or (s==1 and K>=o.cost_low+o.delta),"invalid omission")
                    continue
                test(list(map(F,row["A"]))==[s*F(v) for v in orig["H"][i]],"signed row")
                z=o.reference.solve(K,"stationary",guess=sum(o.wide)/2)
                encloses(row["threshold"],z)
                state=o.state(z,orig["records"][i]["active_state"])
                encloses(row["U"],state["value"])
                encloses(row["N"],state["risk"])
                encloses(row["B"][0],s*e*state["value"])
                encloses(row["B"][1],-s*n*state["risk"])
                encloses(row["rhs"],s*mp.log((K-o.cost_low)/(o.cost_low+o.delta-K)))
        test(visited==set(product(range(6),[-1,1])),"endpoints")
        rows=band["rows"]
        if key=="lower":
            y=list(map(F,band["dual"]["y"]))
            test(min(y)>=0 and sum(y)==1,"weight signs")
            for j in range(3):
                test(dot(y,[F(row["A"][j]) for row in rows])==0,"cancellation")
            gap=min(sum(tau*(dot([qlo(q) for q in row["B"]],v)-qhi(row["rhs"]))
                        for tau,row in zip(y,rows,strict=True)) for v in verts)
            test(gap>0,"separation")
            out["minimum_rational_lower_gap"]=float(gap)
        else:
            def hi(t,coef): return max(qlo(t)*coef,qhi(t)*coef)
            slack=[]
            for r in rows:
                base=qlo(r["rhs"])-dot(map(F,t[:3]),map(F,r["A"]))
                v=dot(map(F,t[3:]),map(qhi,r["B"]))
                v2=hi(r["U"],r["sign"]*F(g["g_E"]))+hi(r["N"],-r["sign"]*F(g["g_N"]))
                slack.extend([base-v,base-v2])
            test(min(slack)>0,"primal")
            out["minimum_rational_upper_slack"]=float(min(slack))
    # A separate monotonicity check uses simple endpoint bounds for rho,Q,N
    # plus 1 < Q'/Q < eta. No differentiation of a rounded objective.
    a,b=c
    lo=o.state(a,xmin); hi=o.state(b,xmin)
    rho0,rho1=hi["rho"],lo["rho"]
    alpha=o.reference.gamma
    Dlo=alpha**2/rho1**2/hi["Q"]; Dhi=alpha**2/rho0**2/lo["Q"]
    dlo=1+2*(1-rho1)-rho1*o.reference.eta/alpha
    dhi=1+2*(1-rho0)-rho0/alpha
    test(o.reference.eta>1 and o.reference.positive>0 and dlo>0,"Q derivative")
    out["whole_interval_derivative_sign"]=[]
    for A,B in [(e*t[3],n*t[4]),(mp.mpf(g["g_E"]),mp.mpf(g["g_N"]))]:
        # sign G' = sign(-A+B*D*(1+2(1-rho)-rho/alpha Q'/Q)).
        dmin,dmax=-A+B*Dlo*dlo,-A+B*Dhi*dhi
        test(dmin>0 or dmax<0,"monotonicity")
        qmax=max(abs((A*r["value_cost_derivative"]-B*r["risk_cost_derivative"])*o.delta/4) for r in (lo,hi))
        test(qmax<1,"contractive")
        out["whole_interval_derivative_sign"].append({"scaled_Gprime_range":[float(dmin),float(dmax)],
                                                     "max_abs_slope":mp.nstr(qmax,48)})
    # Recheck each root by evaluating the state at the saved MP cost after a new inversion.
    discrepancies=[]
    for i,r in enumerate(it["upper_attempt"]["primal"]["roots"]):
        K=mp.mpf(r["K"])
        z=o.reference.solve(K,"stationary",guess=sum(o.wide)/2)
        v=o.controller(orig["H"][i],t[:3],g,z,orig["records"][i]["active_state"])
        discrepancies.append(abs(K-v["controller_cost"]))
        test(abs(K-targets[i])<tol,"inside upper band")
    test(len(discrepancies)==6 and max(discrepancies)<mp.mpf("1e-50"),"MP residual")
    out["max_saved_root_residual"]=mp.nstr(max(discrepancies),55)
    return out

def main():
    p=HERE/sys.argv[1]
    r=read(p)
    test(r["status"]=="passed" and r["manifest_sha256"]==digest(HERE/"SOURCE_MANIFEST.json"),"status/identity")
    for k,v in read(HERE/"SOURCE_MANIFEST.json")["sha256"].items():
        test(digest(HERE/k)==v,"source hash")
    for k,v in read(HERE.parent/"SOURCE_MANIFEST.json")["original_sha256"].items():
        test(digest(ROOT/"hx_direct_gain_edit"/k)==v,"original input hash")
    orig=read(ROOT/"hx_direct_gain_edit/RESULT.json")["physical"]
    b=orig["domain"]["returned_bounds"]
    with mp.workdps(110):
        o=PhysicalOracle(SimpleNamespace(**orig["financial_parameters"]),orig["frozen_configuration"],b)
        domain=check_domain(o,r,b)
        sets=[audit_item(s,t,o,domain) for s,t in zip(r["sets"],orig["data_sets"],strict=True)]
    print(json.dumps({"source_sha256":digest(Path(__file__)),"result_sha256":digest(p),"mp_dps":110,
                      "status":"passed","sets":sets},indent=2))
if __name__=="__main__": main()
