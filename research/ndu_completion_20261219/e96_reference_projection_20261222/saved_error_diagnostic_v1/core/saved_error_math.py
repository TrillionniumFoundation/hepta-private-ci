"""Saved moment/CE identities and all fixed contamination vertices; no logarithm."""
from saved_error_budget import GRID,need,record,pair_record

N=512
DEN=N*N
ETA=5
EPSILON=(1,512)


def fractions(parts,w):
    return tuple(w.ratio(x,GRID) for x in parts)


def subtract(a,b,w):
    return w.sub(a[0],b[1]),w.sub(a[1],b[0])


def mean_grid(parts,w):
    need(len(parts)==N,"all_512_interval_rows")
    totals=[w.isum(x[j] for x in parts) for j in (0,1)]
    lo,_=w.iop("divmod",totals[0],N)
    hi,rem=w.iop("divmod",totals[1],N)
    return lo,w.iop("add",hi,int(rem!=0))


def decompose(m0,m1,gain,conditional,p,w):
    need(m0[0]>0 and m1[0]>0 and p>0,"positive_saved_moment_lower_and_prediction")
    zero,one=w.ratio(0),w.ratio(1)
    Y=(w.sub(w.ratio(m1[0],m0[1]),one),w.sub(w.ratio(m1[1],m0[0]),one))
    G,C=fractions(gain,w),fractions(conditional,w)
    linear=(w.sub(w.div(w.sub(zero,Y[1]),ETA),p),
            w.sub(w.div(w.sub(zero,Y[0]),ETA),p))
    Kraw=(w.add(G[0],w.div(Y[0],ETA)),w.add(G[1],w.div(Y[1],ETA)))
    K=(max(zero,Kraw[0]),Kraw[1])
    a=max(w.absolute(Y[0]),w.absolute(Y[1]));curvature=None
    if a<one:
        curvature=w.div(w.mul(a,a),w.mul(w.sub(one,a),10))
        K=(K[0],min(K[1],curvature))
    need(K[0]<=K[1],"saved_log_identity_has_nonempty_nonnegative_enclosure")
    threshold=w.div(p,4)
    return {"moment_relative_change":pair_record(Y),"root_prediction":record(p),
        "actual_root_gain":pair_record(G),"actual_minus_prediction":pair_record((w.sub(G[0],p),w.sub(G[1],p))),
        "moment_linear_minus_prediction":pair_record(linear),
        "log_transform_remainder_raw":pair_record(Kraw),"log_transform_remainder":pair_record(K),
        "log_remainder_quadratic_upper":None if curvature is None else record(curvature),
        "mean_conditional_gain":pair_record(C),"risk_penalty_change":pair_record(subtract(C,G,w)),
        "Armijo_deficit":pair_record((w.sub(G[0],threshold),w.sub(G[1],threshold))),
        "identity":"DeltaJ-p=(-Y/5-p)+(Y-log(1+Y))/5",
        "reference_curvature_separated":False,"reference_to_actual_bridge_separated":False,
        "new_exp_log_calls":0}


def hard_support(values,w):
    need(len(values)==N,"all_512_signed_hard_values")
    total=w.ratio(0)
    for value in values:total=w.add(total,value)
    highest=max(values)
    numerator=w.add(w.mul(total,N-1),w.mul(highest,N))
    support=w.div(numerator,DEN)
    return {"sum":record(total),"maximum":record(highest),"support":record(support),
        "maximizing_input_indices":[i for i,value in enumerate(values) if value==highest],
        "nonincrease":support<=0}


def robust(moments,signed,w):
    need(set(signed)=={"negative_quality_delta","pixel_delta","MAC_delta"},"fixed_three_hard_signs")
    hard={name:hard_support(values,w) for name,values in signed.items()}
    answer={"epsilon":list(EPSILON),"eta":ETA,"context_count":N,
        "context_set":"(511/512)*uniform_512+(1/512)*simplex_512",
        "TV_ball_substitution":False,"hard":hard,"root":None,
        "all_four_conditions":False if any(not v["nonincrease"] for v in hard.values()) else None,
        "new_exp_log_calls":0}
    if moments is None:
        answer["root_status"]="not_evaluated"
        return answer
    need(len(moments)==N and all(set(v)=={"baseline","candidate"} for v in moments),
         "complete_paired_root_moments")
    sums={role:[w.isum(v[role][j] for v in moments) for j in (0,1)]
          for role in ("baseline","candidate")}
    upper=[];lower=[]
    for i,row in enumerate(moments):
        if i%32==0:w.checkpoint()
        b,c=row["baseline"],row["candidate"]
        need(0<b[0]<=b[1] and 0<c[0]<=c[1],"positive_lower_for_same_weight_ratio")
        parts=[]
        for side in (0,1):
            ci=side;bi=1-side
            numerator=w.iop("add",w.iop("mul",N-1,sums["candidate"][ci]),w.iop("mul",N,c[ci]))
            denominator=w.iop("add",w.iop("mul",N-1,sums["baseline"][bi]),w.iop("mul",N,b[bi]))
            need(numerator>0 and denominator>0,"positive_vertex_moment_sums")
            parts.append(w.ratio(numerator,denominator))
        lower.append(parts[0]);upper.append(parts[1])
    rL,rU=max(lower),max(upper)
    need(0<rL<=rU,"ordered_worst_ratio_enclosure")
    one=w.ratio(1)
    Glo=w.div(w.sub(one,rU),ETA)
    Ghi=w.div(w.sub(w.div(one,rL),one),ETA)
    need(Glo<=Ghi,"ordered_log_free_gain_bounds")
    strict=True if rU<one else False if rL>=one else None
    answer.update(root_status="certified_strict" if strict is True else
                  "certified_not_strict" if strict is False else "unresolved_enclosure",
        root={"maximum_ratio_lower":record(rL),"maximum_ratio_upper":record(rU),
            "vertex_ratio_lower":[record(v) for v in lower],"vertex_ratio_upper":[record(v) for v in upper],
            "maximizing_lower_input_indices":[i for i,v in enumerate(lower) if v==rL],
            "maximizing_upper_input_indices":[i for i,v in enumerate(upper) if v==rU],
            "gain_lower_without_new_log":record(Glo),"gain_upper_without_new_log":record(Ghi),
            "strict":strict},
        all_four_conditions=(False if any(not v["nonincrease"] for v in hard.values()) or strict is False
                             else True if strict is True else None))
    return answer
