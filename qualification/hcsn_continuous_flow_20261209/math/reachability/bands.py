"""Band optimization. Floating linear programs propose witnesses only."""
from itertools import combinations
from math import nextafter
from scipy.optimize import linprog
from enclosures import I,S,positive
from design import E,CAP,V,F,linear,trans,mv,dot,diff

GRID=1<<20
# Larger than the three binary64 roundoff factors in the materialized gains.
REL=F(1,10**14)
TOL={"dual_feasibility_tolerance":1e-9,"primal_feasibility_tolerance":1e-9}

def ensure(x,label):
    if not x: raise ArithmeticError(label)
def mag(x):
    return I.raw(max(abs(x.l),abs(x.h)),max(abs(x.l),abs(x.h)))
def unpack(x):
    if isinstance(x,I): return x.save()
    if isinstance(x,F): return str(x)
    raise TypeError(type(x).__name__)

def restore(hx,data,edits):
    out=[]
    for i,row in enumerate(data["records"]):
        x,c=row["active_state"],I(row["supplied_threshold"])
        cost=hx.curve(c)[0]
        positive(cost-hx.low); positive(hx.high-cost)
        U,N=hx.channels(c,x)
        fields={"cost":cost,"value":U,"risk":N,"threshold":c,"x":I(x),"rho":hx.rho(c)}
        for edit in edits:
            old=edit["fixed_points"][i]["true_at_target"]["state"]
            for k,v in fields.items():
                ensure(v.contains(old[k]),"target check "+k+" "+str(v.save())+" vs "+old[k])
        out.append(fields)
    ensure(len(out)==6,"frozen rows")
    return out

def make_bands(hx,data,targets,k):
    t=hx.widthK*I(F(k,GRID))
    rows=[]
    omitted=[]
    for i,(row,target) in enumerate(zip(data["records"],targets,strict=True)):
        for s in [-1,1]:
            K=target["cost"]+t*s
            if (s<0 and K.h<=hx.low.l) or (s>0 and K.l>=hx.high.h):
                omitted.append({"index":i,"sign":s,"K":K})
                continue
            positive(K-hx.low); positive(hx.high-K)
            c=hx.invert(K)
            U,N=hx.channels(c,row["active_state"])
            rows.append({"index":i,"sign":s,"K":K,"threshold":c,"U":U,"N":N,
                         "A":[s*F(a) for a in data["H"][i]],"B":[s*hx.es*U,-s*hx.ns*N],
                         "rhs":s*hx.z(K)})
    return {"k":k,"grid":GRID,"t":t,"rows":rows,"omitted":omitted}

def propose(band):
    A=[[float(x) for x in r["A"]]+[b.mid() for b in r["B"]]+[1] for r in band["rows"]]
    B=[r["rhs"].mid() for r in band["rows"]]
    A+=[[0,0,0,-1,0,1],[0,0,0,0,-1,1],[0,0,0,1,1,1]]
    B+=[-float(E),-float(E),float(CAP)]
    res=linprog([0]*5+[-1],A_ub=A,b_ub=B,bounds=[(None,None)]*6,method="highs",options=TOL)
    rec={"k":band["k"],"grid":GRID,"count":len(A)-3,"message":res.message,"status":res.status,
         "lp_A":A,"lp_b":B}
    if res.success: rec.update({"theta":res.x[:5].tolist(),"slack":float(res.x[-1])})
    return rec

def vertex_gap(r,v,robust):
    val=dot(r["B"],list(map(I,v)))-r["rhs"]
    if robust: val=val-I(REL)*dot([mag(b) for b in r["B"]],list(map(I,v)))
    return val

def dual(band):
    rows=band["rows"]
    m=len(rows)
    A=trans([r["A"] for r in rows])+[[F(1)]*m]
    b=[F(0)]*3+[F(1)]
    lp=linprog([0]*m+[-1],
        A_ub=[[-vertex_gap(r,v,False).mid() for r in rows]+[1] for v in V],b_ub=[0]*3,
        A_eq=[[float(a) for a in row]+[0] for row in A],b_eq=list(map(float,b)),
        bounds=[(0,None)]*m+[(None,None)],method="highs",options=TOL)
    band["dual_lp"]={"message":lp.message,"status":lp.status}
    ensure(lp.success,"dual LP failed")
    y0=lp.x[:-1].tolist()
    band["dual_lp"].update({"multipliers":y0,"min_gap":float(lp.x[-1])})
    order=sorted(range(m),key=lambda j:-y0[j])
    for indices in combinations(order,4):
        y=[F(0) if j in indices else F(max(y0[j],0.)) for j in range(m)]
        try:
            basis=linear([[row[j] for j in indices] for row in A],diff(b,mv(A,y)))
        except ArithmeticError: continue
        for j,a in zip(indices,basis): y[j]=a
        if min(y)<0 or mv(A,y)!=b: continue
        gaps=[dot(list(map(I,y)),[vertex_gap(r,v,False) for r in rows]) for v in V]
        robust=[dot(list(map(I,y)),[vertex_gap(r,v,True) for r in rows]) for v in V]
        if min(g.l for g in robust)<=0: continue
        band["dual"]={"weights_exact":y,"basis":indices,"equality_checks":mv(A,y),
                      "gaps":gaps,"materialized_gaps_lower_surrogate":robust,
                      "gap_lower":min(g.l for g in robust)/S}
        return
    raise ArithmeticError("no exact nonnegative weighted contradiction")

def exact_triangle(theta):
    e,n=map(F,theta[3:])
    slacks=[e-E,n-E,CAP-e-n]
    ensure(min(slacks)>=0,"gain triangle")
    return slacks

def upper(hx,band,fb):
    theta=band["lp"]["theta"]
    tri=exact_triangle(theta)
    ensure(min(tri)>0,"strict upper triangle")
    u=list(map(I,theta[3:]))
    gains=fb.materialize_gains(theta[3:])
    g=[I(gains[k]) for k in ("g_E","g_N")]
    slacks=[]
    for row in band["rows"]:
        r=row["rhs"]-I(dot(row["A"],list(map(F,theta[:3]))))
        a=positive(r-dot(row["B"],u))
        b=positive(r-row["sign"]*(row["U"]*g[0]-row["N"]*g[1]))
        c=positive(a-I(REL)*dot([mag(x) for x in row["B"]],u))
        slacks.append({"ideal":a,"actual_binary_gains":b,"robust":c})
    band["primal"]={"theta":theta,"triangle_slack":tri,"gains":gains,"signed_slacks":slacks,
        "min_robust_row_slack":min(row["robust"].l for row in slacks)/S}

def minimize(hx,data,targets,fb,record):
    lo,hi=0,GRID
    record["search"]=[]
    while hi-lo>1:
        k=(lo+hi)//2
        trial=propose(make_bands(hx,data,targets,k))
        record["search"].append(trial)
        ensure(trial["status"]==0,"primal LP")
        if trial["slack"]>0: hi=k
        else: lo=k
    ensure(0<lo-1<hi+1<GRID and F(hi-lo+2,GRID)<=F(1,10**5),"grid")
    l=record["lower"]=make_bands(hx,data,targets,lo-1)
    h=record["upper"]=make_bands(hx,data,targets,hi+1)
    l["lp"]=propose(l)
    h["lp"]=propose(h)
    ensure(l["lp"]["status"]==h["lp"]["status"]==0,"endpoint LP")
    dual(l)
    upper(hx,h,fb)
    record["bounds"]={"unit":"absolute stationary cost K",
                      "lower":l["t"].mid(),"upper":h["t"].mid(),
                      "lower_ratio":l["k"]/GRID,"upper_ratio":h["k"]/GRID,
                      "ratio_width":(h["k"]-l["k"])/GRID}
    return h["primal"]["theta"]

def actual(hx,data,targets,theta,fb,record):
    theta=list(theta)
    record["initial_theta"]=theta.copy()
    if sum(map(F,theta[3:]))>CAP:
        j=3+int(theta[4]>theta[3])
        theta[j]=nextafter(theta[j],0.)
    triangle=exact_triangle(theta)
    gains=fb.materialize_gains(theta[3:])
    g=[I(gains[k]) for k in ("g_E","g_N")]
    ideal=[I(theta[3])*hx.es,I(theta[4])*hx.ns]
    relative=[mag(a/b-1) for a,b in zip(g,ideal)]
    ensure(all(x.h<I(REL).l for x in relative),"materialized gain error")
    q=hx.widthK/4*(hx.Nmax*g[0]+hx.MN*g[1])
    positive(1-q)
    record.update({"theta":theta,"triangle_slack":triangle,"gains":gains,"q_bound":q,
                   "relative_gain_error_bounds":relative,"runs":[]})
    for i,(row,target) in enumerate(zip(data["records"],targets,strict=True)):
        x=row["active_state"]
        result=fb.solve_record(data["H"][i],x,theta[:3],gains)
        saved={"index":i,"original_interface":result}
        record["runs"].append(saved)
        ensure(result["root_converged"],"convergence")
        K=I(result["returned_cost"])
        c=hx.invert(K)
        U,N=hx.channels(c,x)
        lin=I(dot(list(map(F,data["H"][i])),list(map(F,theta[:3]))))
        residual=lin+g[0]*U-g[1]*N-hx.z(K)
        err=hx.widthK/4*mag(residual)/positive(1-q)
        positive(I(F(1,10**7))-err)
        gap=K-target["cost"]
        exact_gap=gap+I.raw(-err.h,err.h)
        saved.update({"K":K,"computed_minus_target":gap,"independent_threshold":c,
                      "independent_value":U,"independent_risk":N,"independent_logit_residual":residual,
                      "root_error_upper":err,"continuous_root_minus_target":exact_gap,
                      "abs_computed_error":mag(gap).mid()})
    abs_max=max(row["abs_computed_error"] for row in record["runs"])
    bound=max(row["root_error_upper"].h for row in record["runs"])/S
    record.update({"max_abs_computed_cost_error":abs_max,
                   "max_computed_error_ratio":abs_max/hx.widthK.mid(),
                   "computed_vs_exact_binary_max_bound":bound})
