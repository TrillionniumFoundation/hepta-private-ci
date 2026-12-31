"""Independent saved-score audit: stdlib only, no scientific/native/RNG imports."""
import argparse, gzip, hashlib, json, math, os
from pathlib import Path

FAMILIES=("static_iid","markov_iid","forced_iid","static_long_shift","markov_high_hazard","double_switch")
REPS=("hcsn","ewma")
MODES=("erase_fast","erase_slow","erase_both","reset_belief","erase_both_reset_belief")
BASELINE_PARENTS={"hcsn_fast":"hcsn_parent","hcsn_slow":"hcsn_parent","hcsn_equal":"hcsn_parent","clock_gate":"hcsn_parent","unknown_bayes":"hcsn_parent","known_process_bayes":"hcsn_parent","ewma_fast":"ewma_parent","ewma_slow":"ewma_parent","last":"hcsn_parent","majority":"hcsn_parent","uniform":"hcsn_parent"}
PARENTS={r:r+"_parent" for r in REPS}
CONTROLS={r:r+"_mixed_sign_control" for r in REPS}
PRIMARY={r:r+"_nonnegative_residual" for r in REPS}
METHODS=set(BASELINE_PARENTS)|set(PARENTS.values())|set(CONTROLS.values())|set(PRIMARY.values())|{PRIMARY[r]+"_"+m for r in REPS for m in MODES}
COMPARISONS=set(BASELINE_PARENTS.items())
for r in REPS:
    COMPARISONS.update((PRIMARY[r],b) for b in (PARENTS[r],CONTROLS[r],"unknown_bayes","known_process_bayes"))
    COMPARISONS.update((CONTROLS[r],b) for b in (PARENTS[r],"unknown_bayes","known_process_bayes"))
    COMPARISONS.update((PRIMARY[r]+"_"+m,PRIMARY[r]) for m in MODES)
COMPARISONS.add((PRIMARY["hcsn"],PRIMARY["ewma"]))
PREFIX_SHA="a8295272853f7eb65e5e97c36f4485f9e4d6a09279ccd8c0321a2da7bcbc2cfd"
PREFIX_BYTES=6549448

def digest(raw): return hashlib.sha256(raw).hexdigest()
def need(value,message):
    if not value: raise ValueError(message)
def obj(items):
    result={}
    for k,v in items:
        need(k not in result,"duplicate JSON key")
        result[k]=v
    return result
def strict(raw):
    def bad(v): raise ValueError("nonfinite JSON constant: "+v)
    return json.loads(raw,object_pairs_hook=obj,parse_constant=bad)
def comparison(a,b):
    changes=[x-y for x,y in zip(a,b)]
    return dict(repairs=sum(x==1 for x in changes),regressions=sum(x==-1 for x in changes),
        both_correct=sum(x and y for x,y in zip(a,b)),both_wrong=sum(not x and not y for x,y in zip(a,b)),
        mean_accuracy_change=sum(changes)/256,
        paired_accuracy_change=[(changes[j]+changes[j+1])/2 for j in range(0,256,2)])

def review(episodes_path,results_path,prefix_path):
    episode_raw=Path(episodes_path).read_bytes()
    raw=gzip.decompress(episode_raw)
    prefix=Path(prefix_path).read_bytes()
    need(len(prefix)==PREFIX_BYTES and digest(prefix)==PREFIX_SHA,"Original prefix identity changed")
    need(raw.startswith(prefix),"Complete panel does not preserve original prefix bytes")
    lines=raw.splitlines(keepends=True)
    need(len(lines)==1536 and all(x.endswith(b"\n") for x in lines),"Exactly 1536 complete lines required")
    rows=[strict(x) for x in lines]
    result_raw=Path(results_path).read_bytes()
    result=strict(result_raw)
    need(result["status"]=="completed" and result["completed_episodes"]==1536,"Logical complete-panel result required")
    need(set(result["summaries"])==set(FAMILIES),"All six family summaries required")
    for i,row in enumerate(rows):
        g,p,m=i//256,(i%256)//2,1 if i%2==0 else -1
        seed=2026123100+100000*g+p
        need((row["scenario"],row["scenario_index"],row["pair"],row["seed"],row["mirror"],row["row_id"])==
             (FAMILIES[g],g,p,seed,m,2*seed+int(m==-1)),"Frozen row identity/order changed")
        need(type(row["row_id"]) is int and type(row["label"]) is int and row["label"] in (-1,1),"Integer identity/label required")
        need(set(row["scores"])==METHODS,"All and only 27 frozen scores required")
        need(all(type(v) in (int,float) and math.isfinite(v) for v in row["scores"].values()),"Invalid saved score")
        need(row["core_calls"]==2*((64,64,64,128,64,96)[g]+1)+2,"Per-history core count changed")
        if m==-1: need(row["label"]==-rows[i-1]["label"],"Mirror labels changed")
    out=dict(schema="hepta.independent-saved-score-review.bd7197.v1",review_pass=False,
        scope="Independent finite saved-score classifications; numerical admission comes from the separately bound original checker",
        bindings=dict(episodes=dict(bytes=len(episode_raw),sha256=digest(episode_raw)),
                      logical_results=dict(bytes=len(result_raw),sha256=digest(result_raw)),
                      prefix=dict(bytes=len(prefix),sha256=digest(prefix))),
        unique_episodes=1536,independent_pairs=768,preserved_prefix_rows=1472,new_suffix_rows=64,
        methods=sorted(METHODS),method_count=len(METHODS),comparisons_checked=0,families={},
        known_process_bayes_is_privileged=True,all_primary_task_gates_pass=False,production_adoptions=0,
        calls=dict(model=0,generator=0,rng=0,original_checker=0,native=0,lp=0))
    task_gates={r:{} for r in REPS}
    for g,name in enumerate(FAMILIES):
        group=rows[256*g:256*(g+1)]
        correct={m:[int((1 if row["scores"][m]>0 else -1)==row["label"]) for row in group] for m in sorted(METHODS)}
        metrics={m:dict(correct=sum(v),accuracy=sum(v)/256,zero_scores=sum(row["scores"][m]==0 for row in group)) for m,v in correct.items()}
        actual=result["summaries"][name]
        need(actual["methods"]==metrics,"Saved method summary mismatch: "+name)
        need(set(actual["comparisons"])=={a+"__vs__"+b for a,b in COMPARISONS},"Fixed comparison inventory changed")
        recomputed={}
        for key,old in actual["comparisons"].items():
            a,b=key.split("__vs__"); c=comparison(correct[a],correct[b])
            need(all(old[k]==v for k,v in c.items()),"Saved comparison mismatch: "+name+"/"+key)
            recomputed[key]=c
        need(len(recomputed)==36,"Exactly 36 frozen comparisons per family required")
        out["comparisons_checked"]+=len(recomputed)
        gates={}
        for rep in REPS:
            c=comparison(correct[PRIMARY[rep]],correct[PARENTS[rep]])
            net=c["repairs"]-c["regressions"]; threshold=13 if name in ("static_iid","static_long_shift") else -5; gate=net>=threshold
            need(result["task_admission"][rep]["gates"][name] is gate,"Task gate mismatch")
            gates[rep]=dict(**c,net_repairs=net,required_net_repairs=threshold,pass_gate=gate)
            task_gates[rep][name]=gate
        ordinary=[m for m in BASELINE_PARENTS if m!="known_process_bayes"];best=max(metrics[m]["correct"] for m in ordinary)
        out["families"][name]=dict(episodes=256,pairs=128,methods=metrics,primary_gates=gates,all_comparisons=recomputed,
            nonprivileged_strongest_baselines=[m for m in ordinary if metrics[m]["correct"]==best],
            nonprivileged_strongest_correct=best,privileged_known_process_bayes=metrics["known_process_bayes"],
            new_vs_strongest_nonprivileged={r:dict(correct_delta=metrics[PRIMARY[r]]["correct"]-best,accuracy_delta=(metrics[PRIMARY[r]]["correct"]-best)/256) for r in REPS},
            five_terminal_ablations={r:{m:comparison(correct[PRIMARY[r]+"_"+m],correct[PRIMARY[r]]) for m in MODES} for r in REPS},
            old_vs_parent={r:comparison(correct[CONTROLS[r]],correct[PARENTS[r]]) for r in REPS},
            new_vs_old={r:comparison(correct[PRIMARY[r]],correct[CONTROLS[r]]) for r in REPS})
    for rep in REPS:
        need(result["task_admission"][rep]["finite_panel_budget_pass"] is all(task_gates[rep].values()),"Aggregate task gate mismatch")
        need(result["task_admission"][rep]["deployment_adopted"] is False,"Production must remain unadopted")
    out.update(review_pass=True,all_primary_task_gates_pass=all(all(v.values()) for v in task_gates.values()),task_gates=task_gates,
               unique_main_core_calls=sum(r["core_calls"] for r in rows))
    need(out["unique_main_core_calls"]==251904,"Logical main core count changed")
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(allow_abbrev=False)
    for name in ("episodes","results","prefix","output"): p.add_argument("--"+name,required=True)
    a=p.parse_args(); result=review(a.episodes,a.results,a.prefix)
    raw=(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n").encode();path=Path(a.output)
    with path.open("xb") as f: f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps(dict(path=str(path),bytes=len(raw),sha256=digest(raw),review_pass=result["review_pass"],
                         all_primary_task_gates_pass=result["all_primary_task_gates_pass"])))
