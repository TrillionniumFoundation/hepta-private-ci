"""Exact rational linear least squares and triangular gain constraint diagnostics."""
from fractions import Fraction as F
from itertools import combinations

E=F(1,16)
CAP=1-E
V=[(E,E),(CAP-E,E),(E,CAP-E)]

def dot(a,b):
    if len(a)!=len(b): raise ValueError("dimension mismatch")
    return sum((x*y for x,y in zip(a,b)),0)
def trans(A): return [list(r) for r in zip(*A,strict=True)]
def mv(A,x): return [dot(a,x) for a in A]
def diff(a,b): return [x-y for x,y in zip(a,b,strict=True)]
def add(a,b): return [x+y for x,y in zip(a,b,strict=True)]
def mul(k,x): return [k*y for y in x]
def elimination(A,b):
    m,n=len(A),len(A[0])
    if m!=len(b): raise ValueError("rhs")
    aug=[list(map(F,row))+[F(y)] for row,y in zip(A,b)]
    piv=[]
    for j in range(n):
        k=len(piv)
        idx=next((i for i in range(k,m) if aug[i][j]),None)
        if idx is None: continue
        aug[k],aug[idx]=aug[idx],aug[k]
        aug[k]=mul(1/aug[k][j],aug[k])
        for i in range(m):
            if i!=k and aug[i][j]: aug[i]=diff(aug[i],mul(aug[i][j],aug[k]))
        piv.append(j)
    if any(row[-1] for row in aug[len(piv):]): return None,piv
    z=[F(0)]*n
    for i,j in enumerate(piv): z[j]=aug[i][-1]
    return z,piv
def linear(A,b):
    x,piv=elimination(A,b)
    if x is None or len(piv)!=len(A[0]) or mv(A,x)!=b: raise ArithmeticError("singular linear solve")
    return x
def rank(A): return len(elimination(A,[0]*len(A))[1])

def norms(r):
    sse=dot(r,r)
    return {"sse_exact":str(sse),"sse":float(sse),"l2":float(sse)**.5,
            "rms":(float(sse)/len(r))**.5,"linf":float(max(map(abs,r)))}

def optimum(H,B,z,lam=F(0),mode="triangle"):
    D=[h+b for h,b in zip(H,B)]
    if mode=="H": D=H
    P=trans(D)
    gram=[[dot(a,b)+(lam if i==j else 0) for j,b in enumerate(P)] for i,a in enumerate(P)]
    rhs=mv(P,z)
    theta=linear(gram,rhs)
    candidates=[theta]
    if mode=="triangle":
        if min(theta[-2:])<E or sum(theta[-2:])>CAP: candidates=[]
        for a,b in combinations(V,2):
            direction=diff(b,a)
            offset=[F(0)]*3+list(a)
            basis=[[F(int(i==j)) for j in range(5)] for i in range(3)]+[[F(0)]*3+direction]
            normal=[[dot(x,mv(gram,y)) for y in basis] for x in basis]
            free=linear(normal,mv(basis,diff(rhs,mv(gram,offset))))
            free[-1]=min(F(1),max(F(0),free[-1]))
            # Conditional optimum for w at the possibly clamped point.
            u=add(a,mul(free[-1],direction))
            w=linear([r[:3] for r in gram[:3]],diff(rhs[:3],mv([r[-2:] for r in gram[:3]],u)))
            candidates.append(w+u)
    def objective(x):
        r=diff(z,mv(D,x))
        return dot(r,r)+lam*dot(x,x)
    x=min(candidates,key=objective)
    r=diff(z,mv(D,x))
    # For any point in the triangle the objective increment is the sum of
    # squared displacement and twice a linear term minimized at a vertex.
    g=diff(mv(gram,x),rhs)
    if any(g[:3]): raise ArithmeticError("unconstrained gradient")
    if mode=="triangle":
        if min(x[-2:])<E or sum(x[-2:])>CAP: raise ArithmeticError("triangle primal")
        gap=[dot(g[-2:],diff(v,x[-2:])) for v in V]
        if min(gap)<0: raise ArithmeticError("triangle variational inequality")
    else:
        if any(g): raise ArithmeticError("free normal equations")
        gap=[]
    record={"mode":mode,"lambda_exact":str(lam),"theta":list(map(float,x)),"theta_exact":list(map(str,x)),
            "residual_z_minus_design_exact":list(map(str,r)),
            "residual_z_minus_design":list(map(float,r)),"metrics":norms(r),
            "full_objective_times_two_exact":str(objective(x)),
            "half_objective_gradient_exact":list(map(str,g)),
            "variational_gap_at_three_vertices_exact":list(map(str,gap))}
    if lam==0 and mode=="triangle":
        # y=r. y^T H=0. y^T z - support_{B*T}(y) = r^T r.
        if any(mv(trans(H),r)): raise ArithmeticError("dual H")
        dual=dot(r,z)-max(dot(r,mv(B,v)) for v in V)
        if dual!=dot(r,r) or dual<=0: raise ArithmeticError("no strict distance witness")
        record["residual_dual_gap_exact"]=str(dual)
        record["dual_lower_logit_linf"]=float(dual/sum(map(abs,r)))
    return record

def analyze_design(data,edits):
    H=[[F(v) for v in r] for r in data["H"]]
    B=[[F(v) for v in r] for r in data["B"]]
    D=[h+b for h,b in zip(H,B)]
    z=list(map(F,data["z"]))
    ranks=[rank(H),rank(D),rank([r+[t] for r,t in zip(D,z)])]
    if ranks!=[3,5,6]: raise ArithmeticError("unexpected rank, retain failure")
    fits={mode:optimum(H,B,z,mode=mode) for mode in ["H","free","triangle"]}
    base=F(fits["free"]["metrics"]["sse_exact"])
    tri=F(fits["triangle"]["metrics"]["sse_exact"])
    if not (tri>=base>0): raise ArithmeticError("rank or inclusion")
    ridge=[]
    for edit in edits:
        lam=F(edit["lambda"])
        exact=optimum(H,B,z,lam)
        theta=list(map(F,edit["qp"]["candidate"]["theta"]))
        residue=norms(diff(z,mv(D,theta)))
        achieved=F(residue["sse_exact"])
        paid=F(exact["metrics"]["sse_exact"])
        parts={"free_column_floor":base,"triangle_increment":tri-base,
               "positive_ridge_increment":paid-tri,"saved_solver_difference":achieved-paid}
        if paid<tri or sum(parts.values())!=achieved: raise ArithmeticError("SSE decomposition")
        ridge.append({"lambda":float(lam),"exact_ridge":exact,"saved_residual":residue,
                      "sse_decomposition_exact":{k:str(v) for k,v in parts.items()},
                      "sse_decomposition":{k:float(v) for k,v in parts.items()},
                      "saved_actual_max_cost_error":max(float(pt["error_budget"]["actual_cost_target_error"]) for pt in edit["fixed_points"])})
    return {"ranks_H_D_augmented":ranks,"unregularized":fits,"ridge":ridge}
