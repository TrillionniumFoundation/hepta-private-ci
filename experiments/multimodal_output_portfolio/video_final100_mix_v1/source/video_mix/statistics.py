"""F64 post-rollout statistics; no model calls and no validation fitting."""
import math
import struct
import torch
from .config import TOLERANCE

def scalar(value):
    value=float(value)
    if not math.isfinite(value):raise ValueError("finite statistic")
    return value

def triple(error,direction):
    axes=tuple(range(1,error.ndim))
    per=[x.mean(dim=axes) for x in (error.square(),direction.square(),error*direction)]
    return dict(zip(("L0","A","B"),(scalar(x.mean()) for x in per))),per

def describe(anchor,prediction,target,ids,captures,evidence,label):
    a,b,t=anchor.double(),prediction.double(),target.double()
    evidence.require(a.shape==b.shape==t.shape and list(t.shape[1:])==[4,3,32,32],
                     label+":pixel shape")
    error,direction=a-t,b-a
    aggregate,per=triple(error,direction)
    rows=[]
    for j,name in enumerate(captures):
        mask=ids==j
        evidence.require(int(mask.sum())==17,label+":capture count:"+name)
        item,unused=triple(error[mask],direction[mask])
        item.update(capture=name,windows=17,capture_weight=1.0/len(captures))
        item["per_horizon"]=[dict(horizon=h+1,**triple(
            error[mask,h:h+1],direction[mask,h:h+1])[0]) for h in range(4)]
        rows.append(item)
    for key in ("L0","A","B"):
        evidence.require(abs(aggregate[key]-sum(r[key] for r in rows)/len(rows))<=TOLERANCE,
                         label+":capture averaging:"+key)
    return {"aggregate":aggregate,"per_capture":rows,
        "per_window":[dict(capture=captures[i//17],start=i%17,
           **{key:scalar(x[i]) for key,x in zip(("L0","A","B"),per)}) for i in range(len(t))],
        "identical_to_COPY":bool(torch.equal(a,b)),
        "weights":"equal windows; equal four horizons, three channels and 32x32 pixels per window",
        "overlap_preserved":True}

def fit_train(stats,identical,evidence):
    L0,A,B=(stats[k] for k in ("L0","A","B"))
    evidence.require(A>=0 and L0>=0,"nonnegative training square means")
    if A==0:
        evidence.require(identical and B==0,"A=0 implies identical positive-weight pixels and B=0")
        gamma,branch=0.0,"identical_choose_COPY"
    elif B>=0:gamma,branch=0.0,"nonnegative_directional_derivative"
    elif B<=-A:gamma,branch=1.0,"right_endpoint"
    else:gamma,branch=-B/A,"interior"
    evidence.require(math.isfinite(gamma) and 0<=gamma<=1,"gamma closed domain")
    return {"gamma":gamma,"gamma_binary64_word":struct.pack(">d",gamma).hex(),"branch":branch,
        "fit_split":"train","training_triple":dict(stats),"basis":"fixed final100 post-rollout output",
        "NDU_optimality_claim":False,"exact_machine_optimality_certificate":False}

def mixture(anchor,prediction,gamma):
    a,b=anchor.double(),prediction.double()
    if gamma==0:return a
    if gamma==1:return b
    return a+gamma*(b-a)

def ndu_contract(split,rows,policy):
    atoms=[{"capture":r["capture"],"probability_numerator":1,"probability_denominator":len(rows),
        "negative_loss_coefficients":[-r["L0"],-2*r["B"],-r["A"]],
        "loss_triple":{k:r[k] for k in ("L0","A","B")}} for r in rows]
    return {"schema":"ndu.video-mixture.capture-law-input.v1","split":split,"atoms":atoms,
        "gamma_from_train":policy["gamma"],"gamma_domain":[0.0,1.0],
        "law_role":"fixed experiment-level empirical capture law; not identified conditional hidden law",
        "atom_semantics":"capture mean of 17 overlapping window losses",
        "clock_h":None,"rho":None,"lambda":None,"beta":None,"quality_unit_conversion":None,
        "COPY_full_cost":None,"positive_gamma_full_activation_cost":None,
        "driver_cost_location":"once in H right-hand side",
        "threshold_expression":"F_h(Y(gamma))-F_h(Y(0)) > cost1-cost0; h*(rate1-rate0) for rates",
        "positive_marginals_sufficient_condition":"h>0 and 0<=beta<1 throughout Y in [-1,0]",
        "NDU_evaluations":0,"root_calls":0,"NDU_optimal_gamma":None,
        "cross_modality_pixel_addition":False}
