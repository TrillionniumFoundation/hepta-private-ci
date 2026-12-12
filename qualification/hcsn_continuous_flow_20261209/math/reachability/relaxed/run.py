"""Uniform contraction with cancellation on an enlarged gain domain."""
import sys,json,datetime,traceback
from types import SimpleNamespace
from pathlib import Path
from itertools import combinations
from hashlib import sha256
HERE=Path(__file__).resolve().parent
MAIN=HERE.parent
ROOT=MAIN.parent
sys.path[0:0]=[str(MAIN),str(ROOT)]
def digest(p): return sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads(p.read_text())
def clock(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def identities():
    p=HERE/"SOURCE_MANIFEST.json"
    for k,v in load(p)["sha256"].items():
        if digest(HERE/k)!=v: raise ArithmeticError("identity "+k)
    from qualify import inputs
    return inputs()[1]

from enclosures import I,F,S,exp,positive,IntervalHX
from bands import make_bands,restore,ensure,unpack,GRID,TOL
from design import dot,trans,mv,diff,linear
from scipy.optimize import linprog
import mpmath as mp
from hx_direct_gain_edit.oracle_physical import PhysicalOracle

def slope(h,c):
    g=h.g
    q1=(1+g)*h.b*exp(c)
    q2=h.eta*(h.eta+g)*h.ap*exp(h.eta*c)
    Q=positive(q1+q2)
    rho=positive(h.rho(c))
    D=g*g/(rho*rho*Q)
    LN=h.widthK/4*exp(-g*(h.xmin-c))/rho
    f=LN*(-h.es)
    j=LN*h.ns*D
    # N'/N=g/rho, D'/D=2g(1-rho)/rho-Q'/Q.
    lp=(q1+h.eta*q2)/Q
    t=2*g*(1-rho)/rho-lp
    return f,j,f*g/rho,j*(g/rho+t)

def outer(h,r):
    endpoints=[h.invert(h.high),h.invert(h.low)]
    rows=[([F(-1),F(0)],F(0)),([F(0),F(-1)],F(0))]
    r["threshold_endpoints"]=endpoints
    exact=[]
    for c in endpoints:
        B=slope(h,c)[:2]
        exact.append(B)
        for sign in [-1,1]:
            rows.append(([(sign*b).flo() for b in B],F(1)))
    r["slope_at_endpoints"]=exact
    ensure(rows[2][0][0]>0>rows[2][0][1] and rows[5][0][1]>0>rows[5][0][0],"slope signs")
    # Nonnegative recession directions cannot satisfy both of these constraints.
    ensure(rows[2][0][0]*rows[5][0][1]>rows[2][0][1]*rows[5][0][0],"bounded polygon")
    vertices=[]
    for a,b in combinations(rows,2):
        try: v=linear([a[0],b[0]],[a[1],b[1]])
        except ArithmeticError: continue
        if all(dot(v,row)<=rhs for row,rhs in rows) and v not in vertices: vertices.append(v)
    ensure(len(vertices)>=3,"full dimensional")
    r["rows"]=rows
    r["vertices"]=vertices
    return rows,vertices,endpoints

def propose(band,domain):
    A=[[float(x) for x in r["A"]]+[b.mid() for b in r["B"]]+[1] for r in band["rows"]]
    b=[r["rhs"].mid() for r in band["rows"]]
    for a,y in domain:
        A.append([0,0,0]+list(map(float,a))+[1])
        b.append(float(y))
    lp=linprog([0]*5+[-1],A_ub=A,b_ub=b,bounds=[(None,None)]*6,method="highs",options=TOL)
    item={"k":band["k"],"grid":GRID,"status":lp.status,"message":lp.message,"A":A,"b":b}
    if lp.success: item.update({"theta":lp.x[:5].tolist(),"slack":float(lp.x[-1])})
    return item

def dual(band,vertices):
    rows=band["rows"]; m=len(rows)
    A=trans([r["A"] for r in rows])+[[F(1)]*m]
    b=[F(0)]*3+[F(1)]
    matrix=[[dot(r["B"],list(map(I,v)))-r["rhs"] for r in rows] for v in vertices]
    lp=linprog([0]*m+[-1],
        A_ub=[[-x.mid() for x in row]+[1] for row in matrix],b_ub=[0]*len(vertices),
        A_eq=[[float(x) for x in row]+[0] for row in A],b_eq=list(map(float,b)),
        bounds=[(0,None)]*m+[(None,None)],method="highs",options=TOL)
    band["dual_lp"]={"message":lp.message,"status":lp.status}
    ensure(lp.success,"dual LP")
    y0=lp.x[:-1].tolist()
    band["dual_lp"].update({"y":y0,"minimum":float(lp.x[-1])})
    for indices in combinations(sorted(range(m),key=lambda j:-y0[j]),4):
        y=[F(0) if j in indices else F(max(0.,y0[j])) for j in range(m)]
        try: basis=linear([[row[j] for j in indices] for row in A],diff(b,mv(A,y)))
        except ArithmeticError: continue
        for j,a in zip(indices,basis): y[j]=a
        if min(y)<0 or mv(A,y)!=b: continue
        gaps=mv(matrix,list(map(I,y)))
        if min(g.l for g in gaps)<=0: continue
        band["dual"]={"y":y,"equalities":mv(A,y),"vertex_gaps":gaps,"minimum_gap":min(g.l for g in gaps)/S}
        return
    raise ArithmeticError("could not verify continuous lower at outer polygon")

def slopetest(h,u,endpoints):
    a,b=endpoints
    c=I.raw(a.l,b.h)
    f,j,df,dj=slope(h,c)
    der=df*u[0]+dj*u[1]
    if der.l>0 or der.h<0:
        tests=[dot(slope(h,T)[:2],u) for T in endpoints]
        n=2
        method="monotone"
    else:
        method="subdivision"
        for n in [16,128,1024,8192]:
            tests=[]
            for i in range(n):
                C=I.raw(c.l+(c.h-c.l)*i//n,c.l+(c.h-c.l)*(i+1)//n)
                tests.append(dot(slope(h,C)[:2],u))
                if max(abs(tests[-1].l),abs(tests[-1].h))>=S: break
            if max(abs(tests[-1].l),abs(tests[-1].h))<S: break
    q=max(max(abs(t.l),abs(t.h)) for t in tests)
    return {"derivative_of_signed_slope_bound":der,"method":method,"n":n,"tests":tests,
            "absolute_upper":I.raw(q,q),"q":q/S,"passed":q<S}

def check_upper(h,band,endpoints,source,oracle,targets):
    t=band["lp"]["theta"]
    ensure(min(t[3:])>0,"positive gains")
    w=list(map(F,t[:3]))
    u=list(map(I,t[3:]))
    ge,gn=(h.es*u[0]).mid(),(h.ns*u[1]).mid()
    gains={"g_E":ge,"g_N":gn}
    ureal=[I(ge)/h.es,I(gn)/h.ns]
    pr=band["primal"]={"theta":t,"binary_physical_gains":gains,"checks":[],"roots":[]}
    for vals in [u,ureal]:
        slopes=slopetest(h,vals,endpoints)
        slacks=[row["rhs"]-I(dot(row["A"],w))-dot(row["B"],vals) for row in band["rows"]]
        info={"slopes":slopes,"slacks":slacks,"minimum_row_slack":min(x.l for x in slacks)/S}
        pr["checks"].append(info)
        ensure(slopes["passed"] and min(x.l for x in slacks)>0,"uniform contraction or band slack")
    with mp.workdps(110):
        for i,row in enumerate(source["records"]):
            x=row["active_state"]
            original=oracle.state(row["supplied_threshold"],x)
            sol=oracle.solve_fixed_point(source["H"][i],t[:3],gains,x)
            K=sol["final"]["state"]["cost"]
            gap=K-original["cost"]
            rec={"index":i,"K":mp.nstr(K,100),"K_target":mp.nstr(original["cost"],100),
                "signed_error":mp.nstr(gap,100),"error_ratio":float(abs(gap)/oracle.delta),
                "iterations":sol["iterations"],"residual":mp.nstr(sol["residual_normalized"],100)}
            pr["roots"].append(rec)
            ensure(sol["converged"] and abs(gap)*GRID<oracle.delta*band["k"],"MP root")
    return {"candidate":t,"physical":gains,"q_upper_diagnostic":max(d["slopes"]["q"] for d in pr["checks"]),
            "min_band_slack":min(d["minimum_row_slack"] for d in pr["checks"]),
            "achieved_ratio":max(d["error_ratio"] for d in pr["roots"])}

def run(r):
    src=identities()
    p=src["physical"]
    h=IntervalHX(p)
    with mp.workdps(110):
        oracle=PhysicalOracle(SimpleNamespace(**p["financial_parameters"]),p["frozen_configuration"],p["domain"]["returned_bounds"])
    r.update({"domain":{},"sets":[],"summary":[]})
    domain,vertices,endpoints=outer(h,r["domain"])
    main=load(MAIN/"run002/SUMMARY.json")
    for j,d in enumerate(p["data_sets"]):
        item={"name":d["name"],"trials":[]}
        r["sets"].append(item)
        targets=restore(h,d,p["edits"][2*j:2*j+2])
        lo,hi=0,GRID
        while hi-lo>1:
            k=(lo+hi)//2
            trial=propose(make_bands(h,d,targets,k),domain)
            item["trials"].append(trial)
            ensure(trial["status"]==0,"proposal")
            if trial["slack"]>0: hi=k
            else: lo=k
        ensure(1<lo<hi<GRID-1,"resolution")
        l=item["lower"]=make_bands(h,d,targets,lo-1)
        u=item["upper_attempt"]=make_bands(h,d,targets,hi+1)
        l["lp"]=propose(l,domain)
        u["lp"]=propose(u,domain)
        dual(l,vertices)
        summary={"name":d["name"],"lower_ratio":l["k"]/GRID,"lower":l["t"].mid(),
                 "min_vertex_gap":l["dual"]["minimum_gap"]}
        r["summary"].append(summary)
        try:
            candidate=check_upper(h,u,endpoints,d,oracle,targets)
            summary.update({"upper_verified":True,"upper_ratio":u["k"]/GRID,"upper":u["t"].mid(),**candidate})
        except Exception as e:
            item["failed_upper"]=traceback.format_exc()
            summary.update({"upper_verified":False,"error":str(e),"primary_upper_ratio":main["sets"][j]["bounds"]["upper_ratio"]})

def main():
    p=HERE/sys.argv[1]
    if p.resolve().parent!=HERE or p.exists(): raise ValueError("new output file inside relaxed/")
    r={"schema":"hepta.hx.uniform-contraction-exploratory.v1","started":clock(),
       "manifest_sha256":digest(HERE/"SOURCE_MANIFEST.json"),"status":"running"}
    try:
        run(r)
        r["status"]="passed" if all(s["upper_verified"] for s in r["summary"]) else "partial"
    except BaseException:
        r.update({"status":"failed","error":traceback.format_exc()})
        raise
    finally:
        r["finished"]=clock()
        with p.open("x") as f:
            json.dump(r,f,indent=2,default=unpack,allow_nan=False)
            f.write("\n")
        print(r["status"],digest(p),json.dumps(r.get("summary",[]),indent=2))
if __name__=="__main__": main()
