"""Read-only arithmetic audit of the frozen persistent-C public evidence; no Torch."""
import collections
import hashlib
import json
import math
import os
import resource
from pathlib import Path
import sys
import traceback

C=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
W=C/"execution/persistent_context_actual_rog_v1/persistent_context_work"
OUT=C/"general_solver_reviews_v1/persistent_context_public_v1/results"
EXPECTED=dict(model_forward_entries=0,stem_forward_entries=0,input_projection_entries=56,input_projection_completed=56,
 head_entries=54,head_completed=54,block_entries=3870,block_completed=3870,decoder_entries=48,decoder_completed=48,
 completed_block_events=16200,completed_dense_macs=125575168,completed_output_tensor_bytes=3747840)
GROUPS=("input_encoder","context_head","recurrent_body","output_decoder")
NAMES=("advance_before_encode","decode_before_encode","reset_before_encode","input_float32","input_shape","input_nonfinite",
 "invalid_length_type","head_float32","model_float32","inference_mode","second_encode","changed_context_version",
 "changed_state_version","changed_length_version","changed_parameter_version","projection_post_failure","block_post_failure",
 "trace_exhaustion","bad_generation","bad_head_seed","parameter_nonfinite","speech_length_zero","speech_length_4097","speech_length_shape")
stats=collections.Counter();failures=[];identities={};fd_rows=[];summary={}

def check(name,value,detail=None):
    stats[name.split(":")[0]]+=1
    if not value:failures.append(dict(name=name,detail=detail))
def identity(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def read(name,expected=None):
    p=W/name;raw=p.read_bytes()
    if len(raw)>8*1024*1024:raise ValueError("bounded public evidence")
    identities[name]=identity(raw)
    if expected is not None:check("original_identity:"+name,identities[name]==expected)
    return raw
def doc(name,expected=None):return json.loads(read(name,expected))
def close(a,b):return type(a) in (int,float) and math.isfinite(a) and math.isclose(a,b,rel_tol=1e-13,abs_tol=1e-300)
def group(name):
    if name in ("raw_input","actual_context"):return name
    if name.startswith("stem.input_projection."):return GROUPS[0]
    if name.startswith("context_head."):return GROUPS[1]
    return GROUPS[3] if name.startswith("decoder.") else GROUPS[2]
def delta(a,b):return {k:b[k]-a[k] for k in a}
def save(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (OUT/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return identity(raw)

def main():
    q=doc("results/QUALIFICATION.json",dict(bytes=1766225,sha256="2388405c54554697f39822fb3433a20be9ee531365aed3669577c99a78d7f7fa"))
    run=doc("RUN_RECEIPT.json",dict(bytes=30502,sha256="4e576d1b4cc10abf9269c328113e42bc4350de06c0f3b5fc04325199ad5aa0c7"))
    sup=doc("SUPERVISOR_RECEIPT.json");child=doc("CHILD_PREFLIGHT.json")
    artifact=doc("artifacts/persistent_context_artifact_manifest.json",dict(bytes=35297,sha256="14e20779942705bd1090a3f20ada3ddc3664bddf8e72c10c5a248251632f4a64"))
    check("schema",q["schema"]=="hepta.persistent-context-content-qualification.v1")
    for key in ("passed","execution_complete","functional_passed","explicit_chain_passed","fixed_direction_signal_and_accuracy_passed",
                "rejection_and_poison_passed","forward_counts_match","per_modality_cost_match","scalar_and_call_budget_match",
                "sources_unchanged","inputs_unchanged","priors_unchanged"):
        check("root_gate:"+key,q[key] is True)
    for key in ("weak_signal_observed","quality_improvement_claim","full_network_contraction_claim","information_recoverability_lower_bound_claim","owner_or_native_memory_integration_claim"):
        check("scope:"+key,q[key] is False)
    check("identities_before_after",all(q[a]==q[b] for a,b in (("source_before","source_after"),("input_before","input_after"),("prior_before","prior_after"))))
    check("source_count",len(q["source_before"])==21 and q["source_freeze_sha256"]=="e1d698ad475fd3d048c6ae5eba869faea4debca962fbb1bb11662ff37b8d83ca")
    check("no_updates",q["scientific_launches"]==1 and all(q[k]==0 for k in ("training_updates","optimizer_steps","native_calls")))
    check("transport_complete",run["passed"] and run["transport_invariants_passed"] and run["scientific_entry_attempts"]==1)
    check("supervision",sup["passed"] and sup["complete_tree_quiescent"] and sup["scientific_exit_code"]==0 and not sup["scientific_timeout"] and not sup["adopted_descendants"])
    check("child_version",child["passed"] and child["torch"]=="2.9.1+cpu" and child["torch_cuda"] is None)
    for name,r,as_key in (("scientific",q["resources"],"address_space"),("child",child,"address_space"),("driver",run["resources"],"per_process_rlimit_as")):
        check("actual_resources:"+name,len(r["affinity"])==1 and r[as_key]==[17179869184]*2 and r["memory_max"]=="2147483648" and r["own_pid_present"])
    check("same_cgroup",len({q["resources"]["cgroup_path"],child["cgroup_path"],run["resources"]["cgroup_path"]})==1)
    check("thread_contract",q["environment"]["threads"]==q["environment"]["interop"]==1 and q["environment"]["torch"]=="2.9.1+cpu")
    check("no_retention_failure",q["retention_errors"]==[] and q["two_separate_modality_laws"] is True)
    hooks=[json.loads(x) for x in read("results/HOOK_ROWS.jsonl").splitlines()]
    totals={k:0 for k in EXPECTED};by_kind={k:dict(totals) for k in ("image","speech")};by_stage={}
    entry={"model":"model_forward_entries","stem":"stem_forward_entries","projection":"input_projection_entries","head":"head_entries","block":"block_entries","decoder":"decoder_entries"}
    completed={"projection":"input_projection_completed","head":"head_completed","block":"block_completed","decoder":"decoder_completed"}
    for i,row in enumerate(hooks):
        check("hook_structure",len(row)==6 and row[0]==i and row[1] in by_kind)
        index,kind,stage,site,event,amount=row;add={}
        if event=="enter":add[entry[site]]=1;check("hook_enter_amount",amount is None)
        elif event=="dense_complete":
            check("hook_dense_integer",type(amount) is int and amount>0);add["completed_dense_macs"]=amount
            steps,dim,output=(28,28,784) if kind=="image" else (64,64,4096)
            allowed={"stem.input_projection":{4*steps*dim*32},"context_head.linear":{4*steps*32*32},"decoder.0":{4*128*64},"decoder.2":{4*64*output}}
            check("hook_dense_shape_formula",amount in (allowed[site] if site in allowed else {4*32*32,4*steps*32*32}) and (site in allowed or site.startswith("stem.blocks.")))
        elif event=="complete":
            add[completed[site]]=1
            if site=="block":add["completed_block_events"]=amount;check("hook_block_integer",type(amount) is int and amount in (4,112 if kind=="image" else 256))
            elif site=="decoder":add["completed_output_tensor_bytes"]=amount;check("hook_output_bytes",amount==4*(784 if kind=="image" else 4096)*8)
            else:check("hook_complete_amount",amount is None)
        else:raise ValueError("unknown original hook event")
        aggregate=by_stage.setdefault(stage,{k:0 for k in EXPECTED})
        for key,value in add.items():totals[key]+=value;by_kind[kind][key]+=value;aggregate[key]+=value
    check("hook_identity",identities["results/HOOK_ROWS.jsonl"]=={k:q["observed_hook_rows"]["raw_rows"][k] for k in ("bytes","sha256")})
    check("hook_totals",len(hooks)==23742==q["observed_hook_rows"]["rows"] and totals==EXPECTED==q["actual_forward_counts"]==q["observed_hook_rows"]["counts"])
    check("hook_modality_totals",by_kind==q["observed_hook_rows"]["by_kind"])
    partial=[json.loads(x) for x in read("results/PARTIAL.jsonl").splitlines()]
    check("partial_indices",len(partial)==174 and [r["index"] for r in partial]==list(range(174)))
    stages={r["stage"]:r for r in partial};check("partial_unique",len(stages)==174)
    ep=doc("results/EPISODES.json");check("episode_identity",identities["results/EPISODES.json"]==q["episode_evidence"])
    episodes={e["label"]:e for e in ep["episodes"]};check("episode_count",len(episodes)==len(ep["episodes"])==81)
    trace=doc("results/IMPLICIT_TRACE.json");check("trace_identity",identities["results/IMPLICIT_TRACE.json"]==q["implicit_trace_evidence"])
    forwards=[r for r in trace if r["phase"]=="forward"];backwards=[r for r in trace if r["phase"]=="backward"]
    check("trace_counts",len(forwards)==38 and len(backwards)==2 and len(trace)==40 and q["explicit_chain_backward_calls"]==2)
    for row in trace:check("trace_status",row["atoms"]==4 and row["status"]=="SUCCEEDED")
    check("root_iterations",all(r["scalar_iterations"]==80 for r in forwards) and sum(r["scalar_iterations"] for r in trace)==3040==q["scalar_iterations"])
    check("reported_residual_finite",all(math.isfinite(r["residual"]) and r["residual"]>=0 for r in forwards))
    summary["maximum_reported_scalar_residual"]=max(r["residual"] for r in forwards)
    summary["root_residual_scope"]="Reported scalar diagnostics only; Y tensors were not deserialized, no equation root was recomputed."
    for mi,m in enumerate(q["modalities"]):
        kind=m["kind"];steps,dim,output=(28,28,784) if kind=="image" else (64,64,4096)
        enc=4*steps*(dim*32+32*32);body=steps*4*2*4*32*32;dec=4*(128*64+64*output)
        f,g,rejs=m["functional"],m["gradients"],m["rejections"]
        check("modality_parameter_count:"+kind,(m["allocated_parameters"],m["active_parameters"])==((97296,95184) if kind=="image" else (350592,348480)))
        check("independent_cost_formula:"+kind,by_kind[kind]["completed_dense_macs"]==19*(enc+body+dec)+enc+3*body+5*dec+7*enc+4*steps*dim*32+4*4*32*32 and by_kind[kind]["block_completed"]==42*steps+3 and by_kind[kind]["completed_block_events"]==176*steps+4)
        fe=episodes[kind+".functional"];fv=fe["attempts"]
        check("functional_attempt_sequence:"+kind,len(fv)==2*steps+7 and collections.Counter(r["phase"] for r in fv)==dict(encode=1,advance=2*steps+1,decode=4,reset_fast_preserve_C=1) and all(r["status"]=="SUCCEEDED" for r in fv[:-1]) and fv[-1]["status"]=="FAILED" and fv[-1]["kernel_started"] is False and fe["slot"]==steps and fe["poisoned"])
        check("functional_reference_separately_charged:"+kind,sum(r["declared_dense_macs_for_completed_call"] for r in fv[:-1])==enc+2*body+4*dec and f["terminal_guard"]["learned_meter_unchanged"] and f["terminal_guard"]["one_failed_attempt_only"] and [r["type"] for r in f["terminal_guard"]["exceptions"]]==["ValueError","RuntimeError"])
        check("functional_gates:"+kind,f["passed"] and f["reference_is_separate_charged_path"] and all(f["reset"].values()) and all(f["step_vs_whole"][k] for k in ("slot1","slotT","decoder")))
        check("functional_tolerances:"+kind,f["step_vs_whole"]["absolute_tolerance"]==2e-12 and f["step_vs_whole"]["relative_tolerance"]==2e-10)
        check("functional_actual_meter:"+kind,delta(f["meter_before"],f["meter_after"])==by_stage[kind+".functional.enter"])
        check("functional_mac_formula:"+kind,by_stage[kind+".functional.enter"]["completed_dense_macs"]==enc+3*body+5*dec)
        check("logical_sizes:"+kind,f["named_storage"]["context_bytes"]==1024 and f["named_storage"]["fast_state_bytes"]==4096 and f["named_storage"]["valid_metadata_bytes"]==32 and f["named_storage"]["whole_reference_cache_bytes"]==4*steps*4*32*8)
        check("gradient_gates:"+kind,g["passed"] and g["same_primal"] and all(g["restore"].values()) and m["original_plus_context_parameters_unchanged"])
        rows=g["chain"]["rows"];check("gradient_row_count:"+kind,len(rows)==22 and len({r["name"] for r in rows})==22)
        grouped={}
        for r in rows:
            grouped.setdefault(group(r["name"]),[]).append(r)
            check("reported_gradient_row:"+kind,r["passed"] and r["finite"] and all(math.isfinite(r[k]) for k in ("ad_l2","chain_l2","difference_l2","max_abs_difference")) and r["ad_l2"]==r["chain_l2"] and r["difference_l2"]==r["max_abs_difference"]==0)
        check("gradient_tensor_groups:"+kind,[len(grouped[k]) for k in GROUPS]==[2,2,12,4])
        for key,items in grouped.items():
            old=g["chain"]["groups"][key]
            check("gradient_group_aggregation:"+kind,close(old["ad_l2"],math.hypot(*(x["ad_l2"] for x in items))) and old["difference_l2"]==old["max_abs_difference"]==0 and old["passed"] and old["ad_l2"]>0)
        check("speech_padding_public_flag:"+kind,g["chain"]["padding_gradient_exactly_zero"] is (True if kind=="speech" else None))
        pairs=g["finite_differences"];check("fixed_fd_cases:"+kind,len(pairs)==8 and {(r["group"],r["step"]) for r in pairs}=={(k,2.**-h) for k in GROUPS for h in (10,12)})
        for pair in pairs:
            check("fd_signs:"+kind,[r["sign"] for r in pair["endpoints"]]==[1,-1])
            up,um=[r["utility"] for r in pair["endpoints"]];h=pair["step"];ad=pair["ad"];value=(up-um)/(2*h)
            error=abs(value-ad);scale=max(abs(value),abs(ad));relative=error/scale if scale else None
            raw=abs(up-um);floor=max(64*sys.float_info.epsilon*max(1.,abs(up),abs(um)),8e-12);weak=raw<=floor
            good=math.isfinite(value) and error<=2e-8+2e-4*scale and relative is not None and relative<=.002 and not weak
            check("fd_recompute:"+kind,all(pair[k]==v for k,v in dict(fd=value,absolute_error=error,relative_error=relative,raw_utility_difference=raw,raw_signal_floor=floor,weak_signal=weak,passed=good,status="WEAK_SIGNAL_UNRESOLVED" if weak else "PASS" if good else "FAIL").items()))
            for endpoint in pair["endpoints"]:
                label=kind+".FD_"+pair["group"]+"_h"+("10" if h==2.**-10 else "12")+("_plus" if endpoint["sign"]==1 else "_minus")
                check("fd_partial_binding:"+label,stages[label+".done"]["detail"]==dict(utility=endpoint["utility"],generation=endpoint["generation"],artifact=endpoint["artifact"]))
            fd_rows.append(dict(kind=kind,group=pair["group"],step=h,ad=ad,fd=value,absolute_error=error,relative_error=relative,raw_difference=raw,raw_signal_floor=floor,signal_multiple=raw/floor,passed=good,weak=weak))
        labels=[kind+"."+x for x in ("AD","CHAIN","RESTORE")]+[kind+".FD_"+k+"_h"+str(h)+"_"+side for k in GROUPS for h in (10,12) for side in ("plus","minus")]
        for label in labels:
            e=episodes[label];ev=e["attempts"]
            check("gradient_episode:"+label,len(ev)==steps+2 and [r["phase"] for r in ev]==["encode"]+["advance"]*steps+["decode"] and all(r["status"]=="SUCCEEDED" for r in ev) and e["slot"]==steps and not e["poisoned"])
            check("gradient_episode_cost:"+label,sum(r["declared_dense_macs_for_completed_call"] for r in ev)==enc+body+dec and by_stage[label+".enter"]["completed_dense_macs"]==enc+body+dec)
        ad_u=stages[kind+".AD.done"]["detail"]["utility"]
        check("backward_mass:"+kind,close(backwards[mi]["continuation_mass"],1/(1.02+.005*math.tanh(ad_u))) and backwards[mi]["logit_gradient_sum"]==0)
        check("primal_restore_utility:"+kind,ad_u==stages[kind+".CHAIN.done"]["detail"]["utility"]==stages[kind+".RESTORE.done"]["detail"]["utility"])
        check("rejection_count:"+kind,len(rejs["records"])==(21 if kind=="image" else 24) and rejs["passed"])
        for k,r in enumerate(rejs["records"],1):
            d={key:0 for key in EXPECTED}
            if 11<=k<=15 or k in (17,18):
                for key in ("input_projection_entries","input_projection_completed","head_entries","head_completed"):d[key]=1
                d["completed_dense_macs"]=enc
            if k==16:d.update(input_projection_entries=1,input_projection_completed=1,completed_dense_macs=4*steps*dim*32)
            if k==17:d.update(block_entries=1,block_completed=1,completed_block_events=4,completed_dense_macs=enc+4*4*32*32)
            check("rejection_identity:"+kind,r["index"]==k and r["name"]==NAMES[k-1] and r["before"]==r["after"] and r["restored"] and r["passed"] and r["expected_rejection"] and r["target_entered"])
            check("rejection_cost:"+kind,delta(r["meter_before"],r["meter_after"])==d==r["meter_delta"]==r["expected_meter_delta"]==by_stage.get(kind+".reject."+r["name"]+".enter",{key:0 for key in EXPECTED}))
            calls=258 if k==18 else 1 if k in (19,20) else 3 if 11<=k<=15 or k==17 else 2
            check("rejection_attempts:"+kind,r["interface_attempts"]==calls)
            if k not in (19,20):
                e=episodes[kind+".reject."+r["name"]]
                check("poison_retry:"+kind,r["poisoned_after_rejection"] and r["poison_retry"]["expected"] and r["poison_retry"]["error"]=="poisoned stream cannot retry" and r["retry_no_work"] and e["poisoned"])
                if k in (16,17):check("charged_fault:"+kind,r["fault"]["calls"]==1 and all(v for n,v in r["fault"].items() if n!="calls") and e["attempts"][-1]["declared_dense_macs_for_completed_call"] is None and e["attempts"][-1]["kernel_started"])
                if k==18:check("trace_exhaustion:"+kind,r["trace_cap_exact"] and len(e["attempts"])==256 and all(x["status"]=="SUCCEEDED" for x in e["attempts"]))
        summary[kind]=dict(terminal_utility=ad_u,group_norms=g["chain"]["groups"],fixed_fd_passed=all(x["passed"] for x in fd_rows if x["kind"]==kind),rejection_interface_calls=sum(r["interface_attempts"] for r in rejs["records"]),actual_cost=by_kind[kind])
    check("all_fd_signal",len(fd_rows)==16 and all(r["passed"] and not r["weak"] for r in fd_rows))
    check("private_inventory_count",len(q["private_tensor_files"])==48 and len(run["private_tensor_names_present"])==48)
    check("archive_cap_accounting",artifact["delivery_caps_satisfied"] and artifact["archive_collection_complete"] and artifact["delivery_file_count_including_manifest"]==12 and artifact["total_delivery_bytes_including_manifest"]==26120517 and artifact["manifest_bytes"]==identities["artifacts/persistent_context_artifact_manifest.json"]["bytes"])
    summary.update(actual_hooks=totals,hook_rows=len(hooks),episodes=len(episodes),partial_rows=len(partial),fd_count=len(fd_rows),
      maximum_fd_relative_error=max(r["relative_error"] for r in fd_rows),minimum_raw_signal_multiple=min(r["signal_multiple"] for r in fd_rows),
      source_scientific_passed=q["passed"],source_weak_signal=q["weak_signal_observed"],scientific_seconds=q["elapsed_seconds"],
      tensor_scope="No PT loaded; Tensor equality/AD values/padding are reported public evidence, not an independent Tensor recomputation.",
      claim_scope="Fixed4 training inputs per modality and frozen random context heads; no optimizer update, no quality/generalization/owner/native-memory claim.")
    save("FD_REVIEW.json",fd_rows)

if __name__=="__main__":
    os.umask(0o077);OUT.mkdir(mode=0o700,parents=True,exist_ok=False)
    error=None
    try:main()
    except BaseException as exc:error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    result=dict(schema="hepta.persistent-context-public-arithmetic-review.v1",passed=not failures and error is None,
       total_checks=sum(stats.values()),check_groups=dict(stats),failures=failures,error=error,input_identities=identities,summary=summary,
       new_model_calls=0,new_root_solves=0,new_backward_calls=0,native_calls=0,tensor_deserializations=0,audit_resources=dict(affinity=sorted(os.sched_getaffinity(0)),address_space=list(resource.getrlimit(resource.RLIMIT_AS))))
    result_id=save("REVIEW.json",result);print(json.dumps(dict(passed=result["passed"],checks=result["total_checks"],failures=failures,error=error,review=result_id),sort_keys=True))
    raise SystemExit(0 if result["passed"] else 1)
