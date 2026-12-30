"""Frozen two-locale development replay and diagnostic upper bounds. Never exports examples."""
import argparse
from collections import defaultdict,Counter
import json
from pathlib import Path
import numpy as np
if __package__:
    from .proof import require,digest,publish,mx,s
else:
    from proof import require,digest,publish,mx,s
from bilingual.lex import encode, ROLES
from bilingual.evaluate import load, grade
from tier_check.audit import by_length

LANG=("en-US","zh-CN")
REQUIRED=("clock","no_theta","write_off","reset_pair","reset_source","mismatch","static","transformer")
PREVIOUS={"clock":"hia48","static":"flat","transformer":"transformer"}


def state_report(x,full):
    d=s.dynamics
    q,counts,undo=d._pack(x)
    token,z,h,r,u=s._trajectory(q,counts,"full",True)
    host=d._pool(token,counts)[undo]
    native,calls=by_length(token,[np.arange(n) for n in counts])
    require(host.tobytes()==native[undo].tobytes()==full.tobytes(),"native/host mismatch")
    k,p=s.matrices()
    starts=np.cumsum(counts)-counts
    first=np.concatenate([np.arange(base,base+n) for base,n in zip(starts[:-1],counts[1:])])
    second=np.arange(counts[0],len(q))
    stacked=np.vstack([p,p@k])
    observations=np.column_stack([r[first],r[second]-z[second]@p.T])
    estimate=np.linalg.lstsq(stacked,observations.T,rcond=None)[0].T
    error=mx(estimate-h[first])
    require(error<1e-12,"observable state reconstruction")
    source_without_memory=s._write(q,counts,"reset_source")
    written=np.any(z!=0,axis=1)
    dependent=np.any((z!=0)&(source_without_memory==0),axis=1)
    total=np.zeros(len(x),int)
    separated=np.zeros(len(x),int)
    for base,n in zip(starts,counts):
        total[:n]+=written[base:base+n]
        separated[:n]+=dependent[base:base+n]
    return dict(tokens=len(q),native_calls=calls,bit_identical=True,
        max_abs_z=mx(z),max_abs_hidden=mx(h),max_abs_drive=mx(u),max_abs_output=mx(token),
        observed_adjacent=len(first),max_recovery_error=error,
        token_writes=int(written.sum()),sentence_writes=int((total>0).sum()),
        separated_token_writes=int(dependent.sum()),separated_sentence_writes=int((separated>0).sum()),
        edge_positive_writes=(z>0).sum(0).tolist(),edge_negative_states=(h<0).sum(0).tolist())


def grouped_upper_bound(keys,y,legal):
    # Label-dependent oracle. No learned choice or per-observation table leaves this function.
    valid=legal[np.arange(len(y)),y]&(y>=0)
    per_group=defaultdict(Counter)
    fp_cost=Counter()
    for key,good,label in zip(keys,valid,y):
        if label<0:
            fp_cost[key]+=1
        elif good:
            per_group[key][int(label)]+=1
    budget=int((y<0).sum())//100
    optimum=np.zeros(budget+1,int)
    unlimited=0
    for key,c in per_group.items():
        gain=max(c.values())
        unlimited+=gain
        penalty=fp_cost[key]
        if penalty<=budget:
            old=optimum.copy()
            optimum[penalty:]=np.maximum(old[penalty:],old[:budget+1-penalty]+gain)
    return dict(each_row=int(valid.sum()),each_class=np.bincount(y[valid],minlength=7).tolist(),
        same_input_same_prediction=unlimited,fp_budget=budget,
        same_input_at_1pct_fp=int(optimum[-1]),same_input_at_zero_fp=int(optimum[0]))


def ceilings(x,y,score,pred):
    p=s.params()
    v=np.stack([a.max(0) for a in x])
    obj=v[:,:3]>=p["minimum_object"]
    ok=((obj.sum(1)==1)&(v[:,6]<p["outside"])&
        ((v[:,6]<p["veto"])|(v[:,:3].max(1)>v[:,6])))
    cue=v[:,3:6]>=p["minimum_action"]
    regular=cue.copy()
    regular[~cue.any(1),0]=True
    arbitrary=regular.copy()
    arbitrary[:,0]=True
    collapse=ok&~obj[:,2]&cue.any(1)&~np.any(cue&(score[:,3:6]!=0),axis=1)
    keys=[np.ascontiguousarray(a,dtype='<f4').tobytes() for a in x]
    def options(mask):
        return np.c_[obj[:,0,None]&mask,obj[:,1,None]&mask,obj[:,2]]&ok[:,None]
    regimes=dict(nondegenerate=options(regular),allow_zero=options(arbitrary),
                 object_only=options(np.ones_like(cue)),unrestricted=np.ones((len(y),7),bool))
    feasible=regimes["allow_zero"][np.arange(len(y)),pred]|(pred<0)
    require(feasible.all(),"gate inconsistency")
    multi=regimes["nondegenerate"].sum(1)>1
    return dict(eligible_positive=int((ok&(y>=0)).sum()),eligible_negative=int((ok&(y<0)).sum()),
        multi_action_positive=int((multi&(y>=0)).sum()),multi_action_negative=int((multi&(y<0)).sum()),
        evidence_groups=len(set(keys)),full_zero_with_active_cue=int(collapse.sum()),
        oracle={name:grouped_upper_bound(keys,y,allowed) for name,allowed in regimes.items()})


def compare(full,base,y,a,b):
    changed=full!=base
    gain=changed&(full==y)
    loss=changed&(base==y)
    return dict(changed=int(changed.sum()),positive_changed=int((changed&(y>=0)).sum()),
        negative_changed=int((changed&(y<0)).sum()),positive_fixed=int((gain&(y>=0)).sum()),
        positive_regressed=int((loss&(y>=0)).sum()),negative_fixed=int((gain&(y<0)).sum()),
        negative_regressed=int((loss&(y<0)).sum()),score_rows_changed=int(np.any(a!=b,axis=1).sum()),
        max_role_score_difference=mx(a-b))


def evaluate(rows,reference):
    p=s.params()
    x=[encode(t,p) for _,t,_ in rows]
    require(all(np.all(np.rint(a)==a) for a in x),"noninteger evidence")
    scores={name:s.score_batch(x,name) for name in s.ARMS}
    scores["prior"]=s.dynamics.score_batch(x)
    require(np.array_equal(scores["write_off"],scores["read_off"]),"disconnected read/write")
    pred={name:np.array([s.choose(a,b,p) for a,b in zip(x,v,strict=True)],dtype="i1")
          for name,v in scores.items()}
    require(np.array_equal(pred["full"],s.predict_batch(x)),"prediction API")
    diagnostics=state_report(x,scores["full"])
    y=np.array([s.LABELS.index(t) if t in s.LABELS else -1 for _,_,t in rows])
    outcomes={name:grade(c,y) for name,c in pred.items()}
    for name,old in PREVIOUS.items():
        require(outcomes[name]==reference[old],"previous score mismatch "+name)
    pairs={name:compare(pred["full"],b,y,scores["full"],scores[name]) for name,b in pred.items()
           if name!="full"}
    h=outcomes["full"]
    bounds=ceilings(x,y,scores["full"],pred["full"])
    kind="allow_zero" if bounds["full_zero_with_active_cue"] else "nondegenerate"
    require(h["correct"]<=bounds["oracle"][kind]["same_input_same_prediction"],"ceiling")
    strict={name:h["macro"]>outcomes[name]["macro"] for name in REQUIRED}
    fp=h["false_positive"]<=outcomes["clock"]["false_positive"]
    return dict(state=diagnostics,outcomes=outcomes,full_vs=pairs,ceilings=bounds,
        criteria=dict(macro_higher=strict,fp_lte_clock=fp,joint=all(strict.values()) and fp,
            at_least_70pct=10*h["correct"]>=7*h["n"],fp_within_1pct=100*h["false_positive"]<=h["negative"]))


def run(path):
    require(tuple(ROLES)==s.ROLES,"role order")
    sources={file:digest(s.HERE/file) for file in ("semantic.py","WEIGHTS.json","PROOF.json",
             "PROTOCOL_ZH.md","weights.py","proof.py","evaluate.py")}
    sources.update({file:digest(s.ROOT/file) for file in ("tier_check/audit.py","intent_fast/fast.py",
                    "bilingual/RESULTS.json","intent/route.py","hia_theta.py")})
    data=load(path)
    require(set(data)==set(LANG) and all(len(data[l])==2974 for l in LANG),"view")
    reference=json.loads((s.ROOT/"bilingual/RESULTS.json").read_bytes())["language"]
    result={}
    for loc in LANG:
        result[loc]=evaluate(data[loc],reference[loc]["outcomes"])
        print(loc,[(k,e["correct"],e["false_positive"],round(e["macro"],6))
                    for k,e in result[loc]["outcomes"].items()],flush=True)
    return dict(version=s.VERSION,source=sources,role_order=s.ROLES,
            class_order=[*s.LABELS,"unsupported_or_rejected"],language=result,
            joint=all(e["criteria"]["joint"] for e in result.values()),authority="DENY_ALL",executed=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("view",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    publish("RESULTS.json",run(args.view),args.save)
