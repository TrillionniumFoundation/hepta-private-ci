"""Further posthoc localization from existing arrays only; no model execution."""
from pathlib import Path
import argparse,gzip,hashlib,json
from fractions import Fraction as F
import numpy as np
ACTIONS=("STOP","WAIT","READ","REPAIR","SUBMIT_0","SUBMIT_1")
ARMS=("exact_raw","exact_q_only","exact_belief_only","frozen_value_safe_compensation")
def read(p):return json.loads(Path(p).read_text())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n")
def dist(xs):
    a=np.asarray(xs,float)
    if not len(a):return dict(n=0)
    return dict(n=len(a),min=float(a.min()),p10=float(np.quantile(a,.1)),median=float(np.median(a)),p90=float(np.quantile(a,.9)),max=float(a.max()),mean=float(a.mean()))
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--eight-root",type=Path,required=True);ap.add_argument("--extension-root",type=Path,required=True);ap.add_argument("--analysis-root",type=Path,required=True);a=ap.parse_args()
    extension=read(a.extension_root/"EXTENSION_RESULTS.json")
    terminal={arm:{law:dict(states=0,changed=0,negative=0,old0_new1_negative=0,old1_new0_negative=0,delta_logits=[],parent_abs_logits=[],candidate_abs_logits=[],charges=[]) for law in ("learned","independent")} for arm in ARMS}
    boundary={arm:{key:[] for key in ("harmful_wait_to_read","harmful_submit_to_wait","harmful_submit_side_flip","all_changed")} for arm in ARMS}
    witnesses=[]
    for wi in range(32):
        directory=a.eight_root/"results/test"
        data=json.loads(gzip.decompress((directory/f"world_{wi:02d}_inputs.json.gz").read_bytes()))
        with np.load(directory/f"world_{wi:02d}_frozen_arms_forwards.npz") as n:old={k:n[k].copy() for k in n.files}
        with np.load(a.extension_root/extension["results"][wi]["forward_archive"]["path"]) as n:ext={k:n[k].copy() for k in n.files}
        with np.load(a.analysis_root/"private"/f"world_{wi:02d}_posthoc_arrays.npz") as n:analysis={k:n[k].copy() for k in n.files}
        for arm in ARMS:
            source=ext if arm==ARMS[-1] else old
            actions=source[arm+"_actions"];q=source[arm+"_q"]
            for i,s in enumerate(data["states"]):
                oldaction=int(old["no_edit_actions"][i]);newaction=int(actions[i]);mask=data["masks"][i]
                if oldaction!=newaction:
                    point=dict(world=wi,index=i,tick=s["tick"],budget=s["budget"],old=oldaction,new=newaction,
                        parent_top_margin=float(analysis["parent_margin"][i]),
                        parent_pair_margin=float(old["no_edit_q"][i,oldaction]-old["no_edit_q"][i,newaction]),
                        candidate_pair_gap=float(q[i,newaction]-q[i,oldaction]),
                        pair_score_shift=float((q[i,newaction]-q[i,oldaction])-(old["no_edit_q"][i,newaction]-old["no_edit_q"][i,oldaction])),
                        independent_parent_advantage=float(analysis[arm+"_independent_parent_advantage"][i]),
                        independent_occupancy=float(analysis[arm+"_independent_candidate_root_occupancy"][i]),
                        independent_weighted_advantage=float(analysis[arm+"_independent_weighted_parent_advantage"][i]),
                        independent_state_delta=float(analysis[arm+"_independent_delta_values"][i]),
                        belief_logit_shift=float(source[arm+"_logit"][i]-old["no_edit_logit"][i]))
                    boundary[arm]["all_changed"].append(point)
                    if point["independent_parent_advantage"]<0:
                        if oldaction==1 and newaction==2:boundary[arm]["harmful_wait_to_read"].append(point)
                        if oldaction in (4,5) and newaction==1:boundary[arm]["harmful_submit_to_wait"].append(point)
                        if oldaction in (4,5) and newaction in (4,5):boundary[arm]["harmful_submit_side_flip"].append(point)
                if any(mask[1:4]):continue
                assert oldaction in (0,4,5) and newaction in (0,4,5)
                assert s["tick"]==6
                for lawname,raw in data["raw_laws"].items():
                    t=terminal[arm][lawname];t["states"]+=1;t["changed"]+=int(oldaction!=newaction)
                    reward=raw["terminal_rewards"][i]
                    oldv=F(reward[oldaction]);newv=F(reward[newaction])
                    assert float(oldv)==old["no_edit_"+lawname+"_values"][i]
                    assert float(newv)==source[arm+"_"+lawname+"_values"][i]
                    if newv<oldv:
                        t["negative"]+=1
                        t["old0_new1_negative"]+=int(oldaction==4 and newaction==5)
                        t["old1_new0_negative"]+=int(oldaction==5 and newaction==4)
                        t["delta_logits"].append(float(source[arm+"_logit"][i]-old["no_edit_logit"][i]))
                        t["parent_abs_logits"].append(abs(float(old["no_edit_logit"][i])))
                        t["candidate_abs_logits"].append(abs(float(source[arm+"_logit"][i])))
                        t["charges"].append(s["charges"])
                        witnesses.append(dict(world=wi,state_index=i,arm=arm,law=lawname,state=s,mask=mask,
                            old_action=ACTIONS[oldaction],new_action=ACTIONS[newaction],
                            old_value_exact=str(oldv),new_value_exact=str(newv),delta_exact=str(newv-oldv),
                            safe_terminal_actions=[ACTIONS[j] for j in (0,4,5) if mask[j] and F(reward[j])>=oldv],
                            parent_q=old["no_edit_q"][i].tolist(),candidate_q=q[i].tolist(),
                            parent_logit=float(old["no_edit_logit"][i]),candidate_logit=float(source[arm+"_logit"][i])))
    for arm in ARMS:
        for law in terminal[arm]:
            for key in ("delta_logits","parent_abs_logits","candidate_abs_logits","charges"):
                terminal[arm][law][key]=dist(terminal[arm][law][key])
    summary={}
    for arm,categories in boundary.items():
        summary[arm]={}
        for category,points in categories.items():
            summary[arm][category]=dict(states=len(points),
                root_reached_states=sum(p["independent_occupancy"]>0 for p in points),
                root_negative_advantage_mean_per_world=sum(p["independent_weighted_advantage"] for p in points if p["independent_weighted_advantage"]<0)/32,
                metrics={k:dist([p[k] for p in points]) for k in ("parent_top_margin","parent_pair_margin","candidate_pair_gap","pair_score_shift","independent_parent_advantage","belief_logit_shift")})
    result=dict(schema="fit53-posthoc-terminal-obstruction-and-boundary-localization-v1",
        no_model_calls=True,no_parameter_changes=True,no_new_test=True,
        terminal=terminal,boundaries=summary,
        proof="When all continuation actions 1,2,3 are illegal, changing Q-only147 parameters cannot change any legal score or action if W1/hidden and Belief are fixed. An archived terminal value regression therefore cannot be repaired by any Q147 delta under those assumptions.",
        limitations="This proves a restricted-family obstruction on already exposed test states; it does not locate unique offending hidden neurons or make a new candidate/generalization claim.")
    save(a.analysis_root/"public/TERMINAL_AND_BOUNDARY_RESULTS.json",result)
    with gzip.GzipFile(filename="",mode="wb",fileobj=(a.analysis_root/"private/TERMINAL_OBSTRUCTION_WITNESSES.json.gz").open("xb"),mtime=0) as g:g.write(json.dumps(witnesses,sort_keys=True,separators=(",",":")).encode())
    with gzip.GzipFile(filename="",mode="wb",fileobj=(a.analysis_root/"private/CHANGED_ACTION_BOUNDARIES.json.gz").open("xb"),mtime=0) as g:g.write(json.dumps(boundary,sort_keys=True,separators=(",",":")).encode())
    print(json.dumps(dict(terminal={arm:{law:{k:v for k,v in t.items() if isinstance(v,int)} for law,t in laws.items()} for arm,laws in terminal.items()},harmful_wait_to_read=summary["exact_raw"]["harmful_wait_to_read"],ninth_flips=summary[ARMS[-1]]["harmful_submit_side_flip"]),ensure_ascii=False))
if __name__=="__main__":main()

