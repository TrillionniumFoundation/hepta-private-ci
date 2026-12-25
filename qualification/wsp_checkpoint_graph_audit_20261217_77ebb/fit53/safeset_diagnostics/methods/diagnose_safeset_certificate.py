"""Posthoc existing-data diagnostics; no new models, weights, or worlds."""
from pathlib import Path
from fractions import Fraction as F
import collections,gzip,hashlib,json,math,time
import numpy as np
from joint196_exact_compiler import decode_rows,dot
from safeset_q147_compiler import norm_separation_squared
from diagnose_joint196_infeasibility import solve_exact
ROOT=Path(__file__).resolve().parents[1];out=ROOT/"safeset_q147_v1"
def save(p,x):
    with p.open("x") as f:json.dump(x,f,sort_keys=True,indent=2);f.write("\n")
cpu=time.process_time()
enc=json.loads(gzip.decompress((out/"COMPILED_SAFESET_CONSTRAINTS.json.gz").read_bytes()))
var=[row for row in enc if row["coeff"]]
lam=np.load(out/"INFEASIBILITY_MULTIPLIERS.npy")
parent=json.loads(gzip.decompress((ROOT/"private/source/private/fit_53_A.json.gz").read_bytes()))
q0=np.c_[parent["network"]["w2"],parent["network"]["b2"]].ravel()[:147]
pre=json.loads((out/"PRE_SOLVER_RECEIPT.json").read_text());r2=F(pre["remaining_q_squared_radius_exact"])
protocol=json.loads((ROOT/"SAFESET_Q147_PROTOCOL_FROZEN.json").read_text());m=F(protocol["strict_score_margin"])
support=[(i,decode_rows([row])[0],F(float(lam[i]))) for i,row in enumerate(var) if lam[i]>0]
M=sum((y*m for _,row,y in support if row["strict_lower_index"]),F(0))
T=sum((y*(row["rhs"]-(m if row["strict_lower_index"] else 0)) for _,row,y in support),F(0))
g={}
for _,row,y in support:
    for j,c in row["coeff"].items():g[j]=g.get(j,F(0))+y*c
P=-sum((v*F(float(q0[j])) for j,v in g.items()),F(0))
zero=[{**row,"rhs":row["rhs"]-(m if row["strict_lower_index"] else 0)} for _,row,_ in support]
zero_certificate=norm_separation_squared(zero,q0,r2,[y for _,_,y in support])
result=dict(schema="safe-set-Q-infeasibility-posthoc-v1",positive_support=len(support),
    action_pair_counts=dict(collections.Counter(str((row["witness"],row["unsafe"])) for _,row,_ in support)),
    strict_margin_contribution=float(M),strict_margin_contribution_exact=str(M),
    terminal_constants_contribution=float(T),terminal_constants_contribution_exact=str(T),
    center_term=float(P),center_term_exact=str(P),L_exact=str(M+T+P),
    original_multipliers_zero_margin_certificate=zero_certificate,
    warning="A failed zero-margin certificate is not a feasible zero-margin witness. Contributions can cancel; this is diagnostic, not a quality improvement.")
# Independent exact Farkas support reconstruction of this frozen witness system.
indices=[i for i,_,_ in support]
matrix=[[row["coeff"].get(j,F(0)) for _,row,_ in support] for j in range(147)]+[[F(1)]*len(support)]
start=time.process_time();answer,info=solve_exact(matrix,[F(0)]*147+[F(1)])
result["rational_reconstruction"]=info;result["rational_reconstruction_cpu_seconds"]=time.process_time()-start
if answer is not None:
    exact_rhs=sum((v*row["rhs"] for (_,row,_),v in zip(support,answer)),F(0))
    exact_zero=sum((v*row["rhs"] for row,v in zip(zero,answer)),F(0))
    nonnegative=all(v>=0 for v in answer)
    cert=dict(indices=indices,multipliers=[str(v) for v in answer],lambda_nonnegative=nonnegative,sum_exact=str(sum(answer,F(0))),
        balance_exact=["0"]*147,rhs_exact=str(exact_rhs),zero_margin_rhs_exact=str(exact_zero),
        certified_fixed_margin_infeasible=nonnegative and exact_rhs>0,
        certified_zero_margin_infeasible=nonnegative and exact_zero>0,
        constraints_sha256=hashlib.sha256((out/"COMPILED_SAFESET_CONSTRAINTS.json.gz").read_bytes()).hexdigest())
    save(out/"EXACT_FARKAS_SUPPORT_PRIVATE.json",cert)
    result.update(certified_no_any_norm_Q_for_fixed_margin=cert["certified_fixed_margin_infeasible"],
                  certified_no_any_norm_Q_for_zero_margin=cert["certified_zero_margin_infeasible"],
                  exact_Farkas_rhs=str(exact_rhs),exact_zero_margin_Farkas_rhs=str(exact_zero))
save(out/"CERTIFICATE_MARGIN_DECOMPOSITION.json",result)
# Expected proper scores under stored posterior probabilities; all states are design-only.
arrays=np.load(out/"FROZEN_FULL_CALIBRATION_FORWARD.npz")
pp=(arrays["parent_q"][:,5]+1)/2;bp=(arrays["hybrid_q"][:,5]+1)/2
assert np.all((pp>0)&(pp<1)) and np.all((bp>0)&(bp<1))
worlds=json.loads((ROOT/"results/design33/PRE_SOLVER_RECEIPT.json").read_text())["inputs"]
offset=0;metrics=[];aggregate=collections.defaultdict(lambda:dict(n=0,parent_brier=0.,fixed_belief_brier=0.,parent_logloss=0.,fixed_belief_logloss=0.))
for w in worlds:
    d=json.loads(gzip.decompress((ROOT/"private/worlds"/f"{w['phase']}_{w['index']:02d}_inputs.json.gz").read_bytes()))
    n=len(d["states"]);p=pp[offset:offset+n];b=bp[offset:offset+n]
    for law,raw in d["raw_laws"].items():
        t=np.asarray(raw["posterior"]);base_b=(p-t)**2+t*(1-t);new_b=(b-t)**2+t*(1-t)
        base_l=-t*np.log(p)-(1-t)*np.log1p(-p);new_l=-t*np.log(b)-(1-t)*np.log1p(-b)
        row=dict(phase=w["phase"],world=w["index"],law=law,states=n,parent_brier=float(base_b.mean()),fixed_belief_brier=float(new_b.mean()),
            parent_logloss=float(base_l.mean()),fixed_belief_logloss=float(new_l.mean()))
        metrics.append(row);key=(w["phase"],law);agg=aggregate[key];agg["n"]+=n
        for name,values in [("parent_brier",base_b),("fixed_belief_brier",new_b),("parent_logloss",base_l),("fixed_belief_logloss",new_l)]:agg[name]+=float(values.sum())
    offset+=n
assert offset==len(pp)
aggrows=[]
for (phase,law),row in aggregate.items():
    aggrows.append(dict(phase=phase,law=law,states=row["n"],**{k:v/row["n"] for k,v in row.items() if k!="n"}))
cal=dict(schema="fixed-belief-sign-witness-design-calibration-diagnostic-v1",
    original_parent_probability_min=float(pp.min()),original_parent_probability_max=float(pp.max()),
    fixed_belief_probability_min=float(bp.min()),fixed_belief_probability_max=float(bp.max()),
    group_aggregates=aggrows,per_world=metrics,
    target="Expected Brier and log-loss under each frozen law posterior, uniform over enumerated design states. Not an iid population estimate; no standard-error/generalization claim.",
    probability_reconstruction="(stored Actor q_SUBMIT1+1)/2; finite probabilities strictly between0and1, no clipping used.",
    source_forward_sha256=hashlib.sha256((out/"FROZEN_FULL_CALIBRATION_FORWARD.npz").read_bytes()).hexdigest(),
    model_calls=0,new_seed_draws=0,test_worlds_read=0)
save(out/"FIXED_BELIEF_CALIBRATION_DIAGNOSTIC.json",cal)
print(json.dumps(dict(certificate=result,probability_range=[float(bp.min()),float(bp.max())],calibration=aggrows,cpu_seconds=time.process_time()-cpu)))

