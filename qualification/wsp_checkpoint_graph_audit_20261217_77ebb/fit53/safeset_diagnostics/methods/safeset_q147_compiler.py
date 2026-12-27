"""Exact Q147 safety-witness inequalities with frozen actual terminal scores."""
from fractions import Fraction as F
from joint196_exact_compiler import frac,add_terms,dot

def compile_safe_witness(hidden,safe,legal,hybrid_scores,strict_margin=F(1,1<<20),tag=None):
    h=tuple(map(frac,hidden));safe=set(safe);legal=tuple(map(bool,legal))
    scores=tuple(map(frac,hybrid_scores));m=frac(strict_margin);d=len(h)
    if len(scores)!=6 or len(legal)!=6 or not safe or any(not legal[a] for a in safe) or m<=0:
        raise ValueError("safe/score/mask domain")
    witness=min(safe,key=lambda a:(-scores[a],a))
    q={a:{(a-1)*d+i:x for i,x in enumerate(h) if x} for a in (1,2,3)}
    def row(a):return q[a] if a in q else {}
    def constant(a):return F(0) if a in q else scores[a]
    rows=[]
    for unsafe in range(6):
        if not legal[unsafe] or unsafe in safe:continue
        eps=m if unsafe<witness else F(0)
        rows.append(dict(coeff=add_terms((1,row(witness)),(-1,row(unsafe))),
            rhs=eps+constant(unsafe)-constant(witness),tag=tag,kind="safe_witness_vs_unsafe",
            witness=witness,unsafe=unsafe,strict_lower_index=unsafe<witness))
    return witness,rows

def norm_separation_squared(rows,center,radius_squared,multipliers):
    center=tuple(map(frac,center));r2=frac(radius_squared);lam=tuple(map(frac,multipliers))
    if len(rows)!=len(lam) or r2<0 or any(x<0 for x in lam):raise ValueError("certificate domain")
    L=F(0);g={}
    for row,y in zip(rows,lam):
        if not y:continue
        L+=y*(row["rhs"]-dot(row["coeff"],center));g=add_terms((1,g),(y,row["coeff"]))
    g2=sum((x*x for x in g.values()),F(0))
    return dict(certified_infeasible_within_remaining_ball=L>0 and L*L>r2*g2,
                L_exact=str(L),g_squared_exact=str(g2),radius_squared_exact=str(r2),
                squared_gap_exact=str(L*L-r2*g2),lambda_nonnegative=True,
                scope="Frozen Belief and chosen safe-witness inequalities only; other safe witnesses/head choices are not excluded.")

def self_test():
    from joint196_exact_compiler import check_linear
    h=[F(1)]+[F(0)]*48;legal=[True]*6;m=F(1,1<<20)
    out=[]
    def ck(name,b):
        if not b:raise AssertionError(name)
        out.append(dict(name=name,passed=True))
    scores=[0,F(1,10),F(1,10),-1,-F(1,4),F(1,4)]
    w,r=compile_safe_witness(h,{1,2},legal,scores)
    ck("witness_ties_choose_lowest_safe_ID",w==1)
    ck("other_safe_action_is_not_constrained",all(x["unsafe"]!=2 for x in r))
    t=[F(0)]*147;t[0]=F(1);t[49]=F(2);t[98]=-1
    ck("higher_other_safe_action_may_win",check_linear(t,r)["passed"])
    w,r=compile_safe_witness(h,{2},legal,scores)
    ck("lower_unsafe_requires_strict_margin",next(x["rhs"] for x in r if x["unsafe"]==1)==m)
    w,r=compile_safe_witness(h,{0,4,5},legal,[0,-1,-1,-1,-F(1,4),F(1,4)])
    ck("no_artificial_safe_terminal_or_STOP_comparison",all(x["unsafe"] in (1,2,3) for x in r))
    w,r=compile_safe_witness(h,{4},legal,[0,-1,-1,-1,-F(1,4),F(1,4)])
    ck("fixed_incompatible_terminal_produces_exact_constant_failure",any(not x["coeff"] and x["rhs"]>0 for x in r))
    cert=norm_separation_squared([dict(coeff={0:F(1)},rhs=F(3))],[0],4,[1])
    ck("squared_norm_certificate_avoids_sqrt_rounding",cert["certified_infeasible_within_remaining_ball"])
    # Exhaustive action-order property, independent of model/data: a witness beating
    # every unsafe action with strictness for earlier IDs implies safe argmax.
    import itertools
    cases=0
    for safe in ({0,4,5},{1,2},{2},{4},{0,1,4}):
        for values in itertools.product((-1,0,1),repeat=6):
            for witness in safe:
                valid=all(values[witness]>values[u] if u<witness else values[witness]>=values[u]
                          for u in range(6) if u not in safe)
                if valid:
                    winner=min(range(6),key=lambda a:(-values[a],a));ckval=winner in safe
                    if not ckval:raise AssertionError("safe argmax theorem counterexample")
                cases+=1
    ck("exhaustive_safe_argmax_tie_property",True)
    return dict(schema="safe-set-witness-compiler-qualification-v1",checks=len(out),tie_property_cases=cases,
                records=out,model_calls=0,new_seed_draws=0)

