"""Order-aware safe-witness selection; scores compared as exact stored words.
One selected witness is sufficient, not an optimal union over all safe policies.
"""
from fractions import Fraction as F
from joint196_exact_compiler import frac,add_terms,check_linear
from safeset_q147_compiler import compile_safe_witness as highest_score_compiler
from safeset_q147_compiler import norm_separation_squared
Q_ACTIONS=(1,2,3)
def compile_safe_witness(hidden,safe,legal,hybrid_scores,strict_margin=F(1,1<<20),tag=None):
    h=tuple(map(frac,hidden));safe=set(safe);legal=tuple(map(bool,legal));scores=tuple(map(frac,hybrid_scores))
    margin=frac(strict_margin);d=len(h)
    if len(legal)!=6 or len(scores)!=6 or not safe or any(not legal[a] for a in safe) or margin<=0:
        raise ValueError("safe/mask/score domain")
    unsafe=[a for a in range(6) if legal[a] and a not in safe]
    if not unsafe:return min(safe),[]
    def eps(w,u):return margin if u<w else F(0)
    eligible=[]
    for w in sorted(safe):
        if w in Q_ACTIONS or all(u in Q_ACTIONS or scores[w]-scores[u]>=eps(w,u) for u in unsafe):
            eligible.append(w)
    if not eligible:raise ValueError("NO_FIXED_B_SAFE_WITNESS")
    def worst_slack(w):return min(scores[w]-scores[u]-eps(w,u) for u in unsafe)
    witness=min(eligible,key=lambda w:(-worst_slack(w),w))
    q={a:{(a-1)*d+i:x for i,x in enumerate(h) if x} for a in Q_ACTIONS}
    def linear(a):return q[a] if a in q else {}
    def fixed(a):return F(0) if a in q else scores[a]
    rows=[dict(coeff=add_terms((1,linear(witness)),(-1,linear(u))),rhs=eps(witness,u)+fixed(u)-fixed(witness),
               tag=tag,kind="order_aware_safe_witness_vs_unsafe",witness=witness,unsafe=u,
               strict_lower_index=u<witness) for u in unsafe]
    # On this actual-data fixed-only pattern, every unsafe is a continuation.
    # The selection attains the exact simultaneous union threshold max(0,c-margin).
    if safe=={0,4,5}:
        if any(u not in Q_ACTIONS for u in unsafe):raise AssertionError("fixed-safe pattern")
        threshold=max(F(0),max(scores[4],scores[5])-margin)
        assert all(row["rhs"]==-threshold for row in rows)
    return witness,rows

def self_test():
    import itertools
    h=[F(1)]+[F(0)]*48;legal=[True]*6;records=[];m=F(1,1<<20)
    def ck(name,test):
        if not test:raise AssertionError(name)
        records.append(dict(name=name,passed=True))
    scores=[0,0,0,0,-m/2,m/2]
    old,oldrows=highest_score_compiler(h,{0,4,5},legal,scores,m)
    new,rows=compile_safe_witness(h,{0,4,5},legal,scores,m)
    zero=[F(0)]*147
    ck("positive_margin_highest_score_counterexample",old==5 and not check_linear(zero,oldrows)["passed"])
    ck("STOP_order_aware_witness_retains_safe_argmax",new==0 and check_linear(zero,rows)["passed"])
    ck("empty_unsafe_uses_lowest_safe_ID",compile_safe_witness(h,set(range(6)),legal,[0,10,20,30,-.1,.1],m)[0]==0)
    w,rows=compile_safe_witness(h,{0,1,4},legal,[0,-100,-200,-200,-F(1,4),F(1,4)],m)
    ck("impossible_fixed_witnesses_filtered_before_selection",w==1 and all(row["coeff"] for row in rows))
    cases=0
    for c in (F(0),m/2,m,2*m,F(1,4)):
        for qvalues in itertools.product((-1,0,1),repeat=3):
            scores=[0,*qvalues,-c,c];w,rows=compile_safe_witness(h,{0,4,5},legal,scores,m)
            K=max(F(0),c-m)
            ckval=all(row["rhs"]==-K for row in rows)
            if not ckval:raise AssertionError("fixed-safe union threshold")
            cases+=1
    ck("all_fixed_safe_union_grid",True)
    return dict(schema="order-aware-safe-witness-compiler-qualification-v1",checks=len(records),
                fixed_safe_union_cases=cases,records=records,model_calls=0,new_seed_draws=0,
                scope="The maximal current minimum-slack witness is a deterministic heuristic among adjustable witnesses, not a globally optimal safe policy.")

