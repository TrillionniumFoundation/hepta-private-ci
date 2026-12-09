"""Post hoc reduction of fixed catalog H2/R64 original events and policy tensors.
No model is imported, constructed or executed. No coin, trajectory or gradient is resampled.
"""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import traceback

def require(v,s):
    if not v:raise ValueError(s)

def sha(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def read(p):
    return json.loads(Path(p).read_bytes())

def write(p,v):
    with Path(p).open("x") as f:json.dump(v,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())

def reduce_one(torch,root,manifest,ancestor,index,output):
    d=root/f"ESTIMATE-{index:02d}";n=d/"NATIVE";checks=set()
    def checked(path):
        rel=path.relative_to(root).as_posix();row=manifest[rel]
        require(not path.is_symlink() and row["bytes"]==path.stat().st_size and row["sha256"]==sha(path),"Original item changed: "+rel)
        checks.add(rel);return path
    def j(path):return read(checked(path))
    def packet(path):return torch.load(checked(path),map_location="cpu",weights_only=True)
    est=j(d/"QUALIFICATION.json"); cb=j(n/"CALLBACKS.json")
    require(est["horizon"]==2 and est["declared_primitive_cap"]==64 and est["estimate_index"]==index
            and est["outcome_status"] in ("complete_fixed_boundary","complete_auxiliary_kill","primitive_cap_zero_gradient"),"Different original estimate")
    event_names=sorted(x for x in manifest if x.startswith((n/"EVENTS").relative_to(root).as_posix()+"/"))
    events=[j(root/k) for k in event_names]
    require([x.name for x in sorted((n/"EVENTS").glob("*.json"))]==[Path(x).name for x in event_names]
        and all(v["sequence"]==i for i,v in enumerate(events)) and len(events)==cb["engine_events"]
        and events[0]["kind"]=="global_path_started" and events[-1]["kind"]=="global_path_finished","Incomplete event stream")
    starts={};children=defaultdict(list);bit={};outcome={};attempts=[];phase="root";now=None;fresh=[];returned=[];work=0
    for v in events:
        k=v["kind"]
        if k=="primitive_started":
            i=v["call_id"];op=v["operation"];parent=v["parent_call_id"];work+=1
            require(i==work==v["primitive_count"] and i not in starts,"Missing/duplicate primitive")
            starts[i]=v
            if op=="public_root":
                require(phase=="root" and now is None and parent is None and v["remaining"]==3,"Illegal public-root start")
                now={"root_id":i,"disposition":"unfinished","ids":[],"score_ids":[]};attempts.append(now)
            if parent is not None:require(parent<i and parent in starts,"Unknown parent");children[parent].append(i)
            if phase=="root":
                require(now is not None and op in ("public_root","oracle_proposal","leaf"),"Outer or dangling work in root")
                require(op=="public_root" or parent in now["ids"],"An internal query escaped its own root")
                now["ids"].append(i)
                if op=="oracle_proposal":now["score_ids"].append(i)
            else:
                require(op!="public_root","Second accepted root");fresh.append(i)
        elif k in ("public_root_rejected","public_root_accepted"):
            require(now and now["root_id"]==v["call_id"] and phase=="root","Bad root ending")
            now["disposition"]="failed_complete" if k.endswith("rejected") else "accepted"
            now["qualifying_bit"]=k.endswith("accepted");now=None
            if k.endswith("accepted"):phase="fresh_outer"
        elif k=="coin_returned":
            key=(v["call_id"],v["role"]);require(key not in bit and type(v["result"]) is bool,"Duplicate/invalid coin")
            coin=packet(n/"COINS"/f"{key[0]:06d}-{key[1]}.pt")
            num,den=v["probability"].as_integer_ratio()
            require((coin["numerator"],coin["denominator"])==(num,den) and 0<=coin["integer_draw"]<den
                    and v["result"]==(coin["integer_draw"]<num),"Original cached coin differs")
            bit[key]=v["result"]
        elif k in ("oracle_returned","oracle_retry"):
            i=v["call_id"];require(i not in outcome,"Duplicated conditional result");outcome[i]=None if k.endswith("retry") else v["result"]
        elif k=="outer_edge_returned":returned.append(v["call_id"])
        require(v["primitive_count"]==work,"Event work clock is inconsistent")
    def query(parent,remaining):
        cs=children[parent];require(bool(cs),"Missing completed child query")
        if remaining==0:
            require(len(cs)==1 and starts[cs[0]]["operation"]=="leaf" and starts[cs[0]]["remaining"]==0,"Invalid terminal tree")
            return bit[cs[0],"leaf"]
        for a,i in enumerate(cs):
            require(starts[i]["operation"]=="oracle_proposal" and starts[i]["remaining"]==remaining,"Invalid content level")
            nested=query(i,remaining-1)
            if nested:res=True
            elif bit[i,"oracle_failure_stop"]:res=False
            else:res=None
            require(outcome[i] is res and ((res is not None)==(a==len(cs)-1)),"Recursive bit/retry differs from original")
            if res is not None:return res
        raise ValueError("Unfinished branch treated as complete")
    for att in attempts:
        if att["disposition"]!="unfinished":require(query(att["root_id"],2) is att["qualifying_bit"],"Complete root reconstructed different bit")
    k=("actor.2.weight","actor.2.bias"); dims=((7,32),(7,));scores={};autograd_scores={};analytic_diff=autograd_diff=0.
    for i,row in starts.items():
        op=row["operation"]
        if op not in ("oracle_proposal","outer_proposal"):continue
        folder=n/"QUERIES"/f"{i:06d}-content";receipt=j(folder/"RESULT.json");p=packet(folder/"POLICY.pt")
        require(receipt["policy_packet"]["file_sha256"]==manifest[(folder/"POLICY.pt").relative_to(root).as_posix()]["sha256"]
                and receipt["outer_proposal"]==(op=="outer_proposal"),"Policy packet identity or mode changed")
        a=p["selected_action_index"];h=p["hidden"][0];prob=p["probabilities"][0]
        require(tuple(prob.shape)==(7,) and tuple(h.shape)==(32,) and 0<=a<5 and p["legal"].tolist()==[[True]*5+[False]*2]
                and bool((prob[:5]>0).all()) and bool((prob[5:]==0).all()),"Invalid original actor law")
        local=-prob.clone();local[a]+=1;re={k[0]:local[:,None]*h[None,:],k[1]:local}
        for key,shape in zip(k,dims,strict=True):
            require(re[key].dtype==torch.float64 and tuple(re[key].shape)==shape and bool(torch.isfinite(re[key]).all()),"Score shape/dtype")
            er=float((re[key]-p["analytic_score"][key]).abs().max());analytic_diff=max(analytic_diff,er)
            require(torch.equal(re[key],p["analytic_score"][key]),"Analytic score round-trip differs")
            if op=="outer_proposal":
                er=float((re[key]-p["outer_score"][key]).abs().max());autograd_diff=max(autograd_diff,er)
                require(er<=128*torch.finfo(torch.float64).eps,"Recorded original autograd disagrees with analytic reconstruction")
        require((p["outer_score"] is None)==(op!="outer_proposal"),"Missing original autograd or fabricated inner token")
        scores[i]=re
        if op=="outer_proposal":autograd_scores[i]=p["outer_score"]
    def total(ids,sgn=1,other=None):
        out={key:torch.zeros(shape,dtype=torch.float64) for key,shape in zip(k,dims,strict=True)}
        for i in ids:
            for key in k:
                if sgn==1:out[key]+= (scores if other is None else other)[i][key]
                else:out[key]-= (scores if other is None else other)[i][key]
        return out
    finished=events[-1];accepted=[a for a in attempts if a["disposition"]=="accepted"];require(len(accepted)<=1,"Multiple accepted public roots")
    failed=[a for a in attempts if a["disposition"]=="failed_complete"];unfinished=[a for a in attempts if a["disposition"]=="unfinished"]
    require(len(unfinished)<=1 and all((a is attempts[-1]) for a in unfinished),"Unfinished nonfinal root")
    require(len(accepted)==1 or (not fresh and finished["status"]=="primitive_cap_zero_gradient"),"Unaccepted root without registered cap")
    nroot=sum(len(a["ids"]) for a in attempts);require(nroot+len(fresh)==work<=64 and work==est["audit"]["primitives"],"Phase charging differs")
    require(work<=64 and (not unfinished or work==64),"Unfinished root without mathematical cap")
    gs=total(accepted[0]["score_ids"],-1) if accepted else total([])
    gc=total([sid for a in failed for sid in a["score_ids"]]) if accepted else total([])
    outer=total([] if finished["status"]=="primitive_cap_zero_gradient" else returned,-1,autograd_scores)
    original=packet(d/"LOG_U_ASCENT_GRADIENT.pt")
    require(all(torch.equal(outer[key],original[key]) for key in k),"Original independent fresh outer aggregate not reproduced")
    require(len(starts)==len(set(starts)) and len(scores)==est["native_counts"]["content_proposals"]
            and len(autograd_scores)==est["native_counts"]["outer_score_autograd_calls"] and len(bit)==est["native_counts"]["coin_calls"],
            "Science census differs")
    def by_ids(ids):return dict(Counter(starts[i]["operation"] for i in ids))
    def norm(v):return math.sqrt(math.fsum(float(x.square().sum()) for x in v.values()))
    vectors={"G_failed_root_cycle_R":gc,"G_negative_first_accepted_root_R":gs,"original_fresh_outer":outer}
    vecname=f"{ancestor}-estimate-{index:02d}-vectors.json"
    write(output/vecname,{n:{t:y.tolist() for t,y in v.items()} for n,v in vectors.items()})
    return {"ancestor":ancestor,"estimate":index,"R":64,"status":finished["status"],"all_primitives":work,
        "complete_first_root_acceptance_work":nroot if accepted else None,"root_phase_charges_observed":nroot,"outer_stage_charges":len(fresh),
        "root_attempts":[{**a,"work":len(a["ids"]),"by_primitive":by_ids(a["ids"])} for a in attempts],"fresh_outer_phase_by_primitive":by_ids(fresh),
        "fresh_outer_returned_live_proposal_ids":returned,"root_phase_cap_whole_zero":not accepted,"original_outer_global_cap":finished["status"]=="primitive_cap_zero_gradient",
        "all_internal_and_retry_scores_included":True,"all_cached_coins_checked_without_redraw":len(bit),"analytic_scores_checked":len(scores),
        "original_outer_autograd_vectors_checked":len(autograd_scores),"root_inner_new_or_original_autograd_vectors":0,
        "max_absolute_analytic_error":analytic_diff,"max_absolute_against_available_autograd":autograd_diff,
        "original_fresh_outer_aggregate_bit_equal":True,"vector_norms":{n:norm(v) for n,v in vectors.items()},
        "vectors_file":vecname,"vectors_sha256":sha(output/vecname),"input_files_bytes_and_hash_checked":len(checks)}

def main():
    a=argparse.ArgumentParser()
    for arg in ("origin","protocol","seal","output"):a.add_argument("--"+arg,required=True,type=Path)
    a=a.parse_args();out=a.output.resolve();out.mkdir(exist_ok=False);origin=a.origin.resolve()
    require(not out.is_relative_to(origin),"Postprocessing output overlaps original evidence")
    try:
        cfg=read(a.protocol);seal=read(a.seal);require(sha(a.protocol)==seal["protocol_sha256"] and sha(__file__)==seal["source_sha256"],"Post hoc source was not sealed")
        gates={key:read(origin/"full_original_collection"/key) for key in cfg["gate_pins"]}
        require(all(sha(origin/"full_original_collection"/key)==pin for key,pin in cfg["gate_pins"].items()),"Original gate changed")
        write(out/"CLAIM.json",{"analysis_type":"post_hoc_on_complete_existing_sample","source_sha256":sha(__file__),"protocol_sha256":sha(a.protocol),
            "new_neural_generations":0,"new_random_draws":0,"new_autograd_or_optimizer_calls":0})
        import torch
        torch.set_num_threads(1);torch.set_num_interop_threads(1)
        initial_rng=torch.get_rng_state().clone();rows=[]
        with torch.no_grad():
            for t in cfg["sources"]:
                root=origin/"retained"/f"task-{t['task']:02d}"/"raw/scientific_result"
                require(all(sha(root/k)==v["sha256"] and (root/k).stat().st_size==v["bytes"] for k,v in t["pins"].items()),"Original task/index changed")
                kval=read(root/"QUALIFICATION.json");manifest=read(root/"ALL_FILES.json")["files"]
                require(kval["ancestor"]==t["ancestor"] and len(kval["estimates"])==2,"Original ancestor or population changed")
                for i in t["estimates"]:rows.append(reduce_one(torch,root,manifest,t["ancestor"],i,out))
        require(len(rows)==8 and torch.equal(initial_rng,torch.get_rng_state()),"Population missing or global Torch randomness consumed")
        summary={"schema":cfg["profile"],"status":"complete_posthoc_reduction_of_four_qualified_original_tasks",
            "original_gate_pins":cfg["gate_pins"],"original_task_pins":cfg["sources"],"per_original_estimate":rows,
            "total_analytic_scores":sum(x["analytic_scores_checked"] for x in rows),
            "total_original_outer_autograd_scores":sum(x["original_outer_autograd_vectors_checked"] for x in rows),
            "root_and_fresh_outer_costs_separated":True,"no_within_or_across_ancestor_covariance_advantage_claimed":True,
            "cap_branch_not_forced_or_imputed":True,"tensor_arithmetic_runtime":torch.__version__,"original_Kaggle_execution_not_repeated":True,
            "new_neural_generations":0,"new_coin_or_RNG_draws":0,"new_autograd_calls":0,"new_optimizer_updates":0,"new_provider_calls":0}
        write(out/"POSTHOC.json",summary)
    except BaseException as e:
        write(out/"FAILED.json",{"type":type(e).__name__,"error":str(e),"traceback":traceback.format_exc(),"no_substitute_population":True})
        raise
    finally:
        write(out/"COMPLETE_TREE.json",{"files":{p.name:{"bytes":p.stat().st_size,"sha256":sha(p)} for p in sorted(out.iterdir()) if p.is_file()}})
if __name__=="__main__":main()
