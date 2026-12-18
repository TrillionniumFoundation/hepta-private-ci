"""Conservative six-action Q147+Belief49 cells and exact rational checks.
This module uses no trained model, neural forward, gradient, or random seed.
It certifies a declared inner approximation, never the full nonlinear family.
"""
from fractions import Fraction as F
from functools import lru_cache
import argparse,json,math
from pathlib import Path

def frac(x):
    if isinstance(x,F):return x
    if isinstance(x,float):
        if not math.isfinite(x):raise ValueError("nonfinite scalar")
        return F(x)
    return F(x)
def floor_dyadic(x,bits=52):
    x=frac(x);n=x.numerator*(1<<bits)//x.denominator
    return F(n,1<<bits)
def ceil_dyadic(x,bits=52):
    return -floor_dyadic(-frac(x),bits)
def exp_nonnegative_interval(x,bits=96,max_terms=2048):
    """Positive Taylor terms with rigorous geometric remainder, exact rationals."""
    x=frac(x)
    if not 0<=x<=32:raise ValueError("declared constant domain is [0,32]")
    total=F(1);term=F(1);target=F(1,1<<bits)
    for n in range(max_terms):
        omitted=term*x/(n+1);ratio=x/(n+2)
        if ratio<1:
            remainder=omitted/(1-ratio)
            if remainder<=target:return total,total+remainder,n
        total+=omitted;term=omitted
    raise ArithmeticError("exact exp enclosure budget exhausted")
@lru_cache(maxsize=32768)
def tanh_half_interval(z):
    z=frac(z)
    lo,hi,n=exp_nonnegative_interval(abs(z))
    a=(lo-1)/(lo+1);b=(hi-1)/(hi+1)
    if z<0:a,b=-b,-a
    return floor_dyadic(a),ceil_dyadic(b),n

def add_terms(*weighted):
    out={}
    for scale,row in weighted:
        scale=frac(scale)
        for k,v in row.items():out[k]=out.get(k,F(0))+scale*frac(v)
    return {k:v for k,v in out.items() if v}
def dot(row,x):
    return sum((v*frac(x[k]) for k,v in row.items()),F(0))
def margin(a,b,strict_margin):
    return frac(strict_margin) if b<a else F(0)
def compile_cell(hidden,selected,legal,z_anchor=0,terminal_upper=2,
                 strict_margin=F(1,1<<20),tag=None):
    """Compile C theta >= rhs with theta=(WAIT,READ,REPAIR,logit) row-major.
    Hidden includes the bias coordinate. All coefficients are exact rationals.
    The uniform positive margin applies ONLY to lower-index competitors.
    """
    h=tuple(map(frac,hidden));d=len(h);legal=tuple(map(bool,legal))
    if len(legal)!=6 or not 0<=selected<6 or not legal[selected]:raise ValueError("legal selected action")
    if frac(strict_margin)<=0:raise ValueError("strict margin must be positive")
    q={a:{(a-1)*d+i:v for i,v in enumerate(h) if v} for a in (1,2,3)}
    z={3*d+i:v for i,v in enumerate(h) if v};rows=[]
    def emit(row,rhs,kind,competitor=None):
        rows.append(dict(coeff=row,rhs=frac(rhs),kind=kind,selected=selected,
                         competitor=competitor,tag=tag))
    def eps(b):return margin(selected,b,strict_margin)
    if selected==0:
        for b in (1,2,3):
            if legal[b]:emit(add_terms((-1,q[b])),0,"stop_vs_continuation",b)
        if legal[4]:emit(z,0,"stop_vs_submit0",4)
        if legal[5]:emit(add_terms((-1,z)),0,"stop_vs_submit1",5)
    elif selected in (1,2,3):
        for b in (0,1,2,3):
            if not legal[b] or b==selected:continue
            emit(q[selected] if b==0 else add_terms((1,q[selected]),(-1,q[b])),
                 eps(b),"continuation_vs_linear",b)
        terminals=[b for b in (4,5) if legal[b]]
        if terminals:
            z0=frac(z_anchor);lo,hi,terms=tanh_half_interval(z0)
            upper=max((-lo if b==4 else hi) for b in terminals)
            m=max(eps(b) for b in terminals)
            emit(add_terms((1,q[selected]),(-F(1,2),z)),
                 upper-z0/2+m,"continuation_terminal_lipschitz_plus",terminals)
            emit(add_terms((1,q[selected]),(F(1,2),z)),
                 upper+z0/2+m,"continuation_terminal_lipschitz_minus",terminals)
    else:
        s=F(-1 if selected==4 else 1);y=add_terms((s,z));U=frac(terminal_upper)
        if not 0<U<=32:raise ValueError("terminal interval upper in (0,32]")
        lo,hi,terms=tanh_half_interval(U)
        c=floor_dyadic(lo/U)
        if c<=0:raise ValueError("positive certified chord slope required")
        emit(y,0,"terminal_interval_nonnegative")
        emit(add_terms((-1,y)),-U,"terminal_interval_upper")
        for b in range(6):
            if b==selected or not legal[b]:continue
            if b==0:emit(add_terms((c,y)),eps(b),"terminal_vs_stop",b)
            elif b in (1,2,3):emit(add_terms((c,y),(-1,q[b])),eps(b),"terminal_vs_continuation",b)
            else:emit(add_terms((2*c,y)),eps(b),"terminal_vs_opposite",b)
    return rows

def check_linear(theta,rows):
    theta=tuple(map(frac,theta));slacks=[dot(r["coeff"],theta)-r["rhs"] for r in rows]
    bad=[i for i,s in enumerate(slacks) if s<0]
    return dict(passed=not bad,constraints=len(rows),failed_indices=bad,
                minimum_slack_exact=str(min(slacks)) if slacks else None)
def check_norm(theta,center,radius):
    sq=sum(((frac(a)-frac(b))**2 for a,b in zip(theta,center)),F(0))
    r2=frac(radius)**2
    return dict(passed=sq<=r2,squared_norm_exact=str(sq),squared_radius_exact=str(r2))
def norm_separation_certificate(rows,center,radius,multipliers):
    """L=lambda^T(rhs-C center)>rho||C^T lambda||, checked without sqrt."""
    if len(rows)!=len(multipliers):raise ValueError("multiplier extent")
    center=tuple(map(frac,center));rho=frac(radius)
    if rho<0:raise ValueError("radius nonnegative")
    lam=tuple(map(frac,multipliers))
    if any(v<0 for v in lam):raise ValueError("nonnegative multipliers required")
    L=F(0);g={}
    for r,y in zip(rows,lam):
        if not y:continue
        L+=y*(r["rhs"]-dot(r["coeff"],center))
        g=add_terms((1,g),(y,r["coeff"]))
    g2=sum((v*v for v in g.values()),F(0))
    separation=L>0 and L*L>rho*rho*g2
    dual=L-g2/2
    return dict(certified_infeasible_within_declared_ball=separation,
        lambda_nonnegative=True,L_exact=str(L),g_squared_exact=str(g2),
        squared_gap_exact=str(L*L-rho*rho*g2),
        min_norm_dual_lower_bound_exact=str(dual),
        dual_bound_exceeds_radius=dual>rho*rho/2,
        scope="Declared conservative linear action cells and norm ball only; not the full nonlinear196 family.")
def encode_rows(rows):
    return [{**{k:v for k,v in r.items() if k not in ("coeff","rhs")},
             "coeff":[[k,str(v)] for k,v in sorted(r["coeff"].items())],
             "rhs":str(r["rhs"])} for r in rows]
def decode_rows(rows):
    return [{**{k:v for k,v in r.items() if k not in ("coeff","rhs")},
             "coeff":{int(k):F(v) for k,v in r["coeff"]},"rhs":F(r["rhs"])} for r in rows]

def self_test():
    records=[];h=[F(1)]+[F(0)]*48
    def theta(wait=0,read=0,repair=0,z=0):
        t=[F(0)]*196
        for k,v in enumerate((wait,read,repair,z)):t[k*49]=frac(v)
        return t
    def test(name,condition,detail=None):
        if not condition:raise AssertionError(name)
        records.append(dict(name=name,passed=True,detail=detail))
    legal=[True]*6;m=F(1,1<<20)
    stop=compile_cell(h,0,legal)
    test("STOP exact six-way tie remains feasible",check_linear(theta(),stop)["passed"])
    test("STOP rejects a positive continuation",not check_linear(theta(read=m),stop)["passed"])
    wait=compile_cell(h,1,legal,z_anchor=0)
    test("WAIT cannot tie lower-index STOP",not check_linear(theta(),wait)["passed"])
    test("WAIT may tie higher-index READ",check_linear(theta(wait=m,read=m),wait)["passed"])
    read=compile_cell(h,2,legal,z_anchor=0)
    test("READ must beat lower-index WAIT",not check_linear(theta(wait=m,read=m),read)["passed"])
    test("READ positive strict margin accepted",check_linear(theta(wait=m,read=2*m),read)["passed"])
    submit0=compile_cell(h,4,legal,terminal_upper=2)
    submit1=compile_cell(h,5,legal,terminal_upper=2)
    test("SUBMIT0 negative logit wins",check_linear(theta(z=-1),submit0)["passed"])
    test("SUBMIT1 positive logit wins",check_linear(theta(z=1),submit1)["passed"])
    test("terminal zero logit cannot beat STOP",not check_linear(theta(),submit1)["passed"])
    test("terminal declared interval is enforced",not check_linear(theta(z=3),submit1)["passed"])
    # A true-safe point can fail the conservative chord cell; not nonlinear infeasibility.
    lo,hi,n=tanh_half_interval(F(1))
    test("nonlinear feasible point is outside inner approximation",
         lo>F(42,100) and not check_linear(theta(wait=F(42,100),z=1),submit1)["passed"],
         "tanh(1/2)>0.42, while the [0,2] chord lies below 0.42 at y=1")
    only0=[True,False,False,False,True,False]
    test("STOP with only SUBMIT0 does not force z=0",check_linear(theta(z=1),compile_cell(h,0,only0))["passed"])
    lipschitz_checks=0
    for anchor in (F(-3),F(0),F(7,10)):
        a,b,n=tanh_half_interval(anchor);A=max(abs(a),abs(b))
        for z in (F(-6),F(-2),F(-1,2),F(0),F(1,2),F(2),F(6)):
            lo,hi,n=tanh_half_interval(z)
            upper=A+abs(z-anchor)/2
            test("certified_global_lipschitz_"+str(anchor)+"_"+str(z),
                 upper>=max(abs(lo),abs(hi))-F(2,1<<52))
            # The displayed tolerance concerns independently outward-rounded
            # enclosure endpoints, not any LP or candidate acceptance rule.
            lipschitz_checks+=1
    rows=[dict(coeff={0:F(1)},rhs=F(2))]
    c=norm_separation_certificate(rows,[0],1,[1])
    test("norm separation impossible request",c["certified_infeasible_within_declared_ball"],c)
    c=norm_separation_certificate([dict(coeff={0:F(1)},rhs=F(1,2))],[0],1,[1])
    test("norm separation does not reject feasible request",not c["certified_infeasible_within_declared_ball"],c)
    e=F(1,1<<40)
    c=norm_separation_certificate([dict(coeff={0:F(1)},rhs=F(1)),dict(coeff={0:-1-e},rhs=F(1))],[0],1000,[1,1])
    test("approximate Farkas balance with exact ball proof",c["certified_infeasible_within_declared_ball"],c)
    test("row serialization is exact",decode_rows(encode_rows(submit1))==submit1)
    return dict(schema="joint196-exact-compiler-synthetic-checks-v1",
        checks=len(records),records=records,hidden_dimension=49,parameter_dimension=196,
        neural_model_calls=0,real_checkpoint_quality_claim=False,new_seed_draws=0,
        rounding="Taylor/geometric exp enclosures and dyadic outward tanh bounds use Fraction only; no libm tanh is trusted.")
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test-output",type=Path,required=True);a=p.parse_args()
    a.self_test_output.parent.mkdir(parents=True,exist_ok=True)
    with a.self_test_output.open("x") as f:json.dump(self_test(),f,sort_keys=True,indent=2);f.write("\n")
    print(json.dumps(dict(passed=True,output=str(a.self_test_output))))
if __name__=="__main__":main()
