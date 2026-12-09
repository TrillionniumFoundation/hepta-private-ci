"""Audit coordinate splitting and its equivalent regularizer on existing real program outcomes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_software_credit import features,put,sha

def main(root,repo):
    sys.path.insert(0,str(repo))
    from experiments.verification_cell_verify1 import software_pair_protocol as pairs,model_protocol as mp
    from verify_software_credit import seed
    t=time.perf_counter_ns();cpu=time.process_time_ns()
    train=(root/"verification-panel-run/TRAINING.json").read_bytes()
    assert sha(train)=="21ef39f8821834c9f1cb3c619642b5cb25355ebd471872e5077dc12b78775f65"
    old=json.loads(train)
    gen=pairs.pair_cases(seed("train"),8,32,"verifier-credit-train")
    cases=[r for pair in gen if pair[0]["family"] in ("affine_clip","interval_count","stable_unique","window_sum") for r in pair]
    assert [mp.digest(x["public"]) for x in cases]==[q["task_id"] for q in old["receipts"]]
    X=np.stack([features(r["public"]["source"]) for r in cases]);Y=np.asarray(old["targets"])
    assert sha(X.astype("<f8").tobytes())==old["features_sha256"]
    # Predefined diagnostic coordinate: greatest across-row variance on TRAIN, omit intercept.
    j=int(np.argmax(X[:,:-1].var(axis=0)))
    def expand(a,mode):
        if mode in ("old","regularizer"):return a
        column=a[:,j:j+1]*(.5 if mode=="isometric" else 1.)
        return np.concatenate((a[:,:j],np.repeat(column,4,axis=1),a[:,j+1:]),axis=1)
    fits={}
    cost={}
    weights={}
    for mode in ("old","isometric","duplicate","regularizer"):
        wall=time.perf_counter_ns();xc=expand(X,mode);pen=np.eye(xc.shape[1]);pen[-1,-1]=0
        if mode=="regularizer":pen[j,j]=.25
        weights[mode]=np.linalg.solve(xc.T@xc+pen,xc.T@Y)
        cost[mode]=time.perf_counter_ns()-wall
        fits[mode]={"dimension":xc.shape[1],"train_mse":float(np.mean((xc@weights[mode]-Y)**2)),
                    "penalty":float(weights[mode]@pen@weights[mode]),"checksum":sha(weights[mode].astype("<f8").tobytes())}
    assert weights["old"].astype("<f8").tobytes().hex()==old["weights_fp64_le_hex"]
    panels=[];scores=[]
    for dirname in ("verification-panel-run","verification-confirmation-run"):
        d=root/dirname
        before=json.loads((d/"BEFORE-ACTIONS.json").read_bytes())
        historical=json.loads((d/"RESULT.json").read_bytes())
        original=before["policy"];inputs=[p for pair in original for p in pair["public"]]
        des=np.stack([features(p["source"]) for p in inputs])
        estimate={k:(expand(des,k)@w).reshape(-1,2) for k,w in weights.items()}
        original_fp=np.asarray([r["scores"] if "scores" in r else r["policy_scores"] for r in original])
        replay_err=float(np.max(abs(estimate["old"]-original_fp)))
        assert replay_err<1e-12
        assignments=json.loads((d/"ASSIGNMENTS.json").read_bytes())["actions"]
        fact=json.loads((d/"FACTUAL-ONLY.json").read_bytes())
        comp=json.loads((d/"COMPLEMENTARY-ORIGINALS.json").read_bytes())
        chosen=fact["receipts"] if "receipts" in fact else fact["chosen"]
        other=comp["receipts"] if "receipts" in comp else comp["census_complement"]
        label={k:[] for k in fits};picks={k:[] for k in fits}
        for i,(r,idx,o,u) in enumerate(zip(original,assignments,chosen,other,strict=True)):
            ids=[mp.digest(v) for v in r["public"]]
            assert o["task_id"]==ids[idx] and u["task_id"]==ids[1-idx] and all(v["returncode"]==0 for v in (o,u))
            outcome={idx:int(not o["goal_error"]),1-idx:int(not u["goal_error"])}
            for k,a in estimate.items():
                jj=min((0,1),key=lambda v:(-a[i,v],ids[v]))
                picks[k].append(jj);label[k].append(outcome[jj])
        info={"panel":dirname,"pairs":len(original),"n_original_predictions":len(inputs),"original_row_vs_batch_max_abs":replay_err,
              "max_abs":{"isometric_minus_old":float(np.max(abs(estimate["isometric"]-estimate["old"]))),
                         "duplicate_minus_penalty_control":float(np.max(abs(estimate["duplicate"]-estimate["regularizer"]))),
                         "naive_duplicate_minus_old":float(np.max(abs(estimate["duplicate"]-estimate["old"])))},
              "actual_label_first_choice_successes":{k:sum(v) for k,v in label.items()},
              "different_decisions":{"isometric_vs_old":sum(a!=b for a,b in zip(picks["isometric"],picks["old"])),
                           "duplicate_vs_penalty_control":sum(a!=b for a,b in zip(picks["duplicate"],picks["regularizer"])),
                           "duplicate_vs_old":sum(a!=b for a,b in zip(picks["duplicate"],picks["old"]))},
              "score_words":{k:sha(v.astype("<f8").tobytes()) for k,v in estimate.items()}}
        panels.append(info)
    result={"fit":fit_info if (fit_info:=fits) else {}, "fit_wall_ns":cost,"coordinate":j,"preregistered_independent_confirmation":False,
            "source_model_sha256":sha(train),"original_train_executions":64,"new_fits":4,"new_program_oracle_calls":0,"panels":panels,
            "proof":"For a repeated scalar x with four coefficients beta_i, effective w=sum_i beta_i (unscaled) or w=sum_i beta_i/2 (half amplitude). By Cauchy-Schwarz the minimum squared norm is w^2/4 or w^2 respectively. All other columns and the unpenalized intercept are unchanged. A ridge fit with four duplicated parameters is therefore a fixed-topology diagonal penalty change. Assumes exact arithmetic; actual solver residuals are reported.",
            "wall_ns":time.perf_counter_ns()-t,"cpu_ns":time.process_time_ns()-cpu,"adoption":False}
    print(json.dumps({"sha256":put(root/"SPLIT-REAL-RESULT.json",result),"panels":panels},allow_nan=False))
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--repo",type=Path,required=True);ap.add_argument("--work",type=Path,required=True)
    a=ap.parse_args();main(a.work,a.repo.resolve())
