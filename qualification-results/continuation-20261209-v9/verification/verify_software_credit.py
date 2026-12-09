"""Run a prospectively registered finite-panel verification experiment using repository code."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

import numpy as np

def canonical(x):
    return (json.dumps(x, sort_keys=True, separators=(",",":"), allow_nan=False, ensure_ascii=True)+"\n").encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def put(path, data):
    body=data if isinstance(data, bytes) else canonical(data)
    with path.open("xb") as f:
        if f.write(body)!=len(body):
            raise OSError("short write")
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes()!=body:
        raise OSError("evidence readback")
    return sha(body)

def seed(tag):
    return int.from_bytes(hashlib.sha256(("hepta-verify-credit-20261209-"+tag).encode()).digest()[:8],"little")

def features(source):
    vec=np.zeros(128)
    for node in ast.walk(ast.parse(source)):
        parent=type(node).__name__
        tags=["node:"+parent]+["edge:"+parent+"/"+type(child).__name__ for child in ast.iter_child_nodes(node)]
        for tag in tags:
            bucket=int.from_bytes(hashlib.sha256(tag.encode()).digest()[:8],"little")%128
            vec[bucket]+=1.
    return np.append(vec / np.linalg.norm(vec),1.)

def cost():
    cp=resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"wall_ns":time.perf_counter_ns(),"parent_cpu_ns":time.process_time_ns(),
            "child_user_s":cp.ru_utime,"child_system_s":cp.ru_stime}

def difference(before):
    return {k:v-before[k] for k,v in cost().items()}

def main(repo,out):
    sys.path.insert(0,str(repo))
    from experiments.verification_cell_verify1 import software_pair_protocol as pairs, software_tasks as tasks, paired_ips as ips,model_protocol
    rootcost=cost()
    original={m.__name__:sha(Path(m.__file__).read_bytes()) for m in (pairs,tasks,ips,model_protocol)}
    training=cost()
    raw_training=pairs.pair_cases(seed("train"),8,32,"verifier-credit-train")
    seen=("affine_clip","interval_count","stable_unique","window_sum")
    inputs=[case for pair in raw_training if pair[0]["family"] in seen for case in pair]
    assert len(inputs)==64
    frows,ys,trainrec=[],[],[]
    for case in inputs:
        z=features(case["public"]["source"])
        receipt=tasks.execute(case)
        assert receipt["returncode"]==0 and receipt["operation_id"]==model_protocol.digest({k:v for k,v in receipt.items() if k!="operation_id"})
        trainrec.append(receipt)
        frows.append(z)
        ys.append(float(not receipt["goal_error"]))
    design=np.stack(frows)
    reg=np.eye(129)
    reg[-1,-1]=0
    beta=np.linalg.solve(design.T@design+reg,design.T@np.asarray(ys))
    fit=put(out/"TRAINING.json",{"receipts":trainrec,"targets":ys,"shape":list(design.shape),"weights_fp64_le_hex":beta.astype("<f8").tobytes().hex(),
                                "features_sha256":sha(design.astype("<f8").tobytes()),"sources":original,"cost":difference(training)})
    planstart=cost()
    panel=pairs.pair_cases(seed("panel"),16,64,"verifier-credit-panel")
    assert len(panel)==96 and len({p[0]["source_group"] for p in panel})==96
    entries=[]
    policy=[]
    masks={g:[] for g in ("pooled","seen","unseen")}
    for idx,pair in enumerate(panel):
        pub=[r["public"] for r in pair]
        start=cost()
        ids=[model_protocol.digest(p) for p in pub]
        baseline=min(range(2),key=lambda i:ids[i])
        baseline_cost=difference(start)
        start=cost()
        scores=[float(features(p["source"])@beta) for p in pub]
        choice=min(range(2),key=lambda i:(-scores[i],ids[i]))
        candidate_cost=difference(start)
        fam=pair[0]["family"]
        stratum="seen" if fam in seen else "unseen"
        frozen={"id":pair[0]["source_group"],"public":pub,"scores":scores,"baseline":baseline,"candidate":choice,"stratum":stratum,
                "baseline_cost":baseline_cost,"candidate_cost":candidate_cost,"fit":fit}
        policy.append(frozen)
        probs=lambda i:[ips.Q if j==i else 0 for j in range(2)]
        item={"decision_id":frozen["id"],"candidate_ids":ids,"public_request_sha256":sha(canonical(pub)),
              "predecision_evidence_sha256":sha(canonical(frozen)), "baseline_probabilities_q32":probs(baseline),
              "candidate_probabilities_q32":probs(choice),"behavior_probabilities_q32":[ips.Q//2]*2}
        entries.append(item)
        masks["pooled"].append(idx)
        masks[stratum].append(idx)
    plans={s:ips.freeze_plan([entries[i] for i in indexes],look_sizes=[len(indexes)],family_alpha_ppm=50000,simultaneous_metrics=3,
           assumptions_sha256=sha(b"independent fair action drawn after panel commit; fixed finite panel; three confidence intervals"),policy_artifact_sha256={"baseline":sha(b"lexical-public-sha"),"candidate":fit}) for s,indexes in masks.items()}
    frozen=put(out/"BEFORE-ACTIONS.json",{"protocol":"0cc5a2a50aa053e99a58b08fbc30f2326d6ff39e","plans":plans,
                        "policy":policy,"input_panel":panel,"cost":difference(planstart),"new_panel_outcomes":0})
    # Independent operating-system draws take place after all plans and choices are durable.
    bits=os.urandom(12)
    actions=[(bits[i//8]>>(i%8))&1 for i in range(96)]
    put(out/"ASSIGNMENTS.json",{"frozen_sha256":frozen,"bits_le":bits.hex(),"actions":actions})
    factual=cost()
    observed=[]
    rewards=[{} for _ in panel]
    auditrows=[]
    times=[{} for _ in panel]
    for i,(pair,action) in enumerate(zip(panel,actions,strict=True)):
        obs=tasks.execute(pair[action])
        assert obs["task_id"]==entries[i]["candidate_ids"][action] and obs["returncode"]==0
        observed.append(obs)
        win=int(not obs["goal_error"])
        rewards[i][action]=win
        times[i][action]=obs["wall_ns"]
        auditrows.append({"decision_id":entries[i]["decision_id"],"chosen_index":action,"reward_q32":win*ips.Q,
                 "behavior_probability_q32":ips.Q//2,"predecision_evidence_sha256":entries[i]["predecision_evidence_sha256"],
                 "outcome_evidence_sha256":sha(canonical(obs))})
    estimates={s:ips.estimate(plans[s],[auditrows[i] for i in indexes]) for s,indexes in masks.items()}
    before_census=put(out/"FACTUAL-ONLY.json",{"assignments_sha256":sha((out/"ASSIGNMENTS.json").read_bytes()),"receipts":observed,
                   "rows":auditrows,"estimates":estimates,"cost":difference(factual),"complementary_observations":0})
    census=cost()
    complement=[]
    for i,(pair,action) in enumerate(zip(panel,actions,strict=True)):
        alt=1-action
        obs=tasks.execute(pair[alt])
        assert obs["task_id"]==entries[i]["candidate_ids"][alt] and obs["returncode"]==0
        complement.append(obs)
        rewards[i][alt]=int(not obs["goal_error"])
        times[i][alt]=obs["wall_ns"]
    census_hash=put(out/"COMPLEMENTARY-ORIGINALS.json",{"after_factual":before_census,"receipts":complement,"cost":difference(census)})
    groups={}
    for stratum,indexes in masks.items():
        n=len(indexes)
        base=sum(rewards[i][policy[i]["baseline"]] for i in indexes)
        cand=sum(rewards[i][policy[i]["candidate"]] for i in indexes)
        exact=(cand-base)/n
        est=estimates[stratum]
        estimate=est["point"]["numerator"]/est["point"]["denominator"]
        lower,upper=[q/ips.Q for q in est["interval_q32"]]
        values=[(policy[i]["scores"][j],rewards[i][j]) for i in indexes for j in range(2)]
        calibrated=[(float(np.clip(p,0,1)),y) for p,y in values]
        bins=[[(p,y) for p,y in calibrated if min(4,int(5*p))==b] for b in range(5)]
        ece=sum(abs(sum(p-y for p,y in b)) for b in bins)/len(calibrated)
        strong={}
        for label in ("baseline","candidate"):
            replay_calls=0
            replay_wall=0
            for i in indexes:
                j=policy[i][label]
                for a in (j,1-j):
                    replay_calls+=1
                    replay_wall+=times[i][a]
                    if rewards[i][a]:
                        break
            strong[label]={"replayed_program_calls":replay_calls,"sum_recorded_executor_wall_ns":replay_wall,
                 "successful_pairs_with_check":sum(max(rewards[i].values()) for i in indexes),
                 "measured_policy_decision_wall_ns":sum(policy[i][label+"_cost"]["wall_ns"] for i in indexes)}
        groups[stratum]={"n":n,"unverified_first_choice_correct":{"sha":base,"ridge":cand},"census_effect":exact,
                  "paired_ipw":estimate,"simultaneous_interval":[lower,upper],"contains_census":lower<=exact<=upper,
                  "credit_gate":lower>0 and exact>0,"policy_disagreements":sum(policy[i]["candidate"]!=policy[i]["baseline"] for i in indexes),
                  "raw_score_range":[min(p for p,y in values),max(p for p,y in values)],"census_clipped_brier":sum((p-y)**2 for p,y in calibrated)/len(calibrated),
                  "census_clipped_ece_5":ece,"strong_ordinary_and_order_control":strong}
    result={"groups":groups,"actual_executions":{"train":64,"selected_factual":96,"independent_complementary_benchmark":96},
            "original_checked_cases":sum(o["checked_cases"] for group in (trainrec,observed,complement) for o in group),
            "generator":"six original templated public contract families; parameter-held-out and family-held-out strata",
            "training_sha256":fit,"frozen_panel_sha256":frozen,"selected_evidence_sha256":before_census,"census_archive_sha256":census_hash,
            "source_sha256":original,"elapsed":difference(rootcost),"mechanism":"ridge on public syntax, randomized factual credit and exhaustive independent executable audit",
            "native_organ_observations":0,"adoption":False}
    print(json.dumps({"result_sha256":put(out/"RESULT.json",result),**result},allow_nan=False),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(mode=0o700)
    try:main(args.repo.resolve(),args.out)
    except BaseException as exc:
        put(args.out/"FAILURE.json",{"error":repr(exc),"traceback":traceback.format_exc()})
        raise
