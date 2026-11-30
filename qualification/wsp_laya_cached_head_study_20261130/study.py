"""Private actual-checkpoint study; every arm is sealed before holdout metrics."""
import copy,hashlib,importlib.metadata,json,os,pathlib,resource,time,traceback
import numpy as np
import torch
from tensor_words import same_bits
from safetensors.torch import load
from original.integrity import digest
from original.model import load_verified_laya,tensor_hash
from original.resident_model import ResidentDecisionCell
from original.resident_row_accounting import batches,row_id
from original.resident_price_input import RAW,COMPACT
from historical_rows import split_rows
from direct_math import metrics,frozen_prior
from cached_features import Cache
from bounded_arms import ARMS,direct,proxy_gradient,gauge,train,unchanged_action
from capsule_io import Store,read_original

PROFILES=(RAW,COMPACT)
INPUT_ROLES=("job","base_manifest","parent_manifest","current_manifest",
             "parent_adapter","current_adapter","dataset")
WORK_KEYS=("full_forward_attempts","full_forward_rows_attempted","full_forward_completed",
    "cache_parity_checked","selected_full_verifications","direct_svd_attempts",
    "direct_svd_completed","proxy_gradient_steps","neural_backward_attempts",
    "neural_backward_completed","optimizer_steps_attempted","optimizer_steps_applied",
    "optimizer_steps_rolled_back","optimizer_steps_completed","optimizer_exception_rollbacks")

def state_identical(a,b):
    return set(a)==set(b) and all(same_bits(a[n],b[n]) for n in a)

def state_hashes(state):
    return {n:tensor_hash(t) for n,t in sorted(state.items())}

def measured(cache,profile,rows):
    price,act=cache.price_and_action(profile,rows)
    probs=price.softmax(-1).double().numpy()
    labels=np.array([r["target_class"] for r in rows],dtype=np.int64)
    result=metrics(probs,labels)
    raw=cache.single_logits(RAW,rows).argmax(-1).numpy()
    selected=act.argmax(-1).numpy()
    # ACT/ESCALATE is a predictive-cost diagnostic, never a financial action.
    cost=np.where(selected==1,.5,np.where(raw==labels,0.,3.))
    result.update(price_logits=price.tolist(),action_logits=act.tolist(),
        action_input_profile=RAW,action_choice=selected.tolist(),
        action_cost_by_row=cost.tolist(),mean_predictive_action_cost=float(cost.mean()),
        action_semantics=["ACT","ESCALATE"],financial_profit_measured=False)
    return result

def historical_parity(cache,current,parent,parent_state,current_state):
    out={}
    for label,manifest,state,field in (
        ("parent",parent,parent_state,"parent_price_forward_receipts"),
        ("current",current,current_state,"final_price_raw_forward_receipts")):
        cache.cell.restore_trainable(state)
        rows=cache._study_train_rows
        observed=cache.single_logits(RAW,rows).softmax(-1).double().numpy()
        reference=np.array([r["raw_probs"] for r in current[field]],dtype=np.float64)
        if reference.shape!=(32,7) or not np.isfinite(reference).all():
            raise ValueError("whole old forward receipt probabilities")
        out[label]={"max_abs_probability_error":float(np.abs(observed-reference).max()),
            "argmax_equal":bool(np.array_equal(observed.argmax(1),reference.argmax(1))),
            "allclose_atol_1e_4_rtol_0":bool(np.allclose(observed,reference,atol=1e-4,rtol=0)),
            "reference_source":"ORIGINAL_COMPLETED_ROCM_JOB"}
    cache.cell.restore_trainable(current_state)
    return {"comparison":out,"cpu_capsule_is_new":True,
        "historical_bitwise_equivalence_claimed":False,
        "portability_failure_does_not_relabel_cpu_measurements_as_rocm":True}

def execute(protocol,inputs,output):
    began=time.monotonic();cpu=time.process_time()
    store=Store(output);work={k:0 for k in WORK_KEYS}
    result={"schema":"hepta-laya-actual-cached-head-study-v1","status":"FAILED",
        "work":work,"production_adoptions":0,"broker_orders_sent":0,
        "new_prospective_examples":0,"financial_profit_claimed":False,
        "private_artifacts_may_not_be_published":True}
    cell=current_state=None
    try:
        if set(inputs)!={"schema","files","base_directory"} or inputs["schema"]!="hepta-laya-private-study-inputs-v1":
            raise ValueError("exact private input interface")
        if set(inputs["files"])!=set(INPUT_ROLES):raise ValueError("complete seven original inputs")
        originals={}
        for role in INPUT_ROLES:
            spec=inputs["files"][role]
            originals[role]=read_original(spec["path"],protocol["original_inputs"][role],64<<20)
        parsed={role:json.loads(value) for role,value in originals.items() if not role.endswith("adapter")}
        job=parsed["job"];base=parsed["base_manifest"];parent=parsed["parent_manifest"];current=parsed["current_manifest"]
        train_rows,purged,split=split_rows(parsed["dataset"],job,current,parent)
        if train_rows!=sorted(train_rows,key=lambda r:(r["anchor_ms"],r["horizon_sec"])):
            raise ValueError("old chronological two-row order")
        store.json("SPLIT.private.json",split);result["split"]=split
        labels=np.array([r["target_class"] for r in train_rows],dtype=np.int64)
        prior=frozen_prior(labels)
        result["train_only_prior"]=prior.tolist()
        result["baseline_scope"]="32_TRAIN_10_PURGED_HISTORICAL_ZERO_PROSPECTIVE"
        torch.set_num_threads(2);torch.set_num_interop_threads(1)
        torch.set_float32_matmul_precision("highest")
        torch.use_deterministic_algorithms(True)
        torch.manual_seed(20261007)
        print(json.dumps({"phase":"LOAD_ORIGINAL_FULL_BASE","model_forwards":0}),flush=True)
        load_start=time.monotonic();load_cpu=time.process_time()
        raw,tokenizer,base_id=load_verified_laya(pathlib.Path(inputs["base_directory"]),base,enforce_gpu=False)
        if base_id!=current["base_id"] or base_id!=parent["base_id"]:
            raise ValueError("old base commitment identity")
        total=sum(p.numel() for p in raw.parameters())
        state=raw.state_dict()
        named_parameters=dict(raw.named_parameters(remove_duplicate=False))
        named_buffers=dict(raw.named_buffers(remove_duplicate=False))
        inventory={"state_dict":{n:{"shape":list(v.shape),"dtype":str(v.dtype),
            "numel":v.numel(),"kind":"parameter" if n in named_parameters else
            "persistent_buffer" if n in named_buffers else "unclassified"}
            for n,v in sorted(state.items())},
            "unique_parameter_elements":total,
            "named_parameter_elements_including_aliases":sum(v.numel() for v in named_parameters.values()),
            "nonpersistent_buffers":{n:{"shape":list(v.shape),"dtype":str(v.dtype),"numel":v.numel()}
                for n,v in named_buffers.items() if n not in state}}
        inventory["state_dict_elements"]=sum(v.numel() for v in state.values())
        inventory["state_dict_tensors"]=len(state)
        result["base_state_inventory"]=store.json("BASE_STATE_INVENTORY.json",inventory)
        expected=protocol["base_checkpoint_state_layout"]
        if (len(state)!=170 or inventory["state_dict_elements"]!=321908998
                or set(state)!=set(expected) or any(list(state[n].shape)!=spec["shape"]
                or state[n].numel()!=spec["numel"] or str(state[n].dtype)!="torch.float32"
                for n,spec in expected.items())
                or any(v["kind"]=="unclassified" for v in inventory["state_dict"].values())):
            raise ValueError("original complete checkpoint state layout after explicit FP32 loading")
        result["base_state_counts"]={k:inventory[k] for k in ("unique_parameter_elements",
            "named_parameter_elements_including_aliases","state_dict_elements","state_dict_tensors")}
        cell=ResidentDecisionCell(raw,base_id)
        cell.restore_parent(load(originals["parent_adapter"]),allow_scorer_only=True)
        parent_state=cell.trainable_state()
        cell.restore_trainable(load(originals["current_adapter"]))
        current_state=cell.trainable_state()
        if sum(v.numel() for v in current_state.values())!=2379:
            raise ValueError("original current adapter mask")
        if cell.norm_report()["within_profile"] is not True:
            raise ValueError("original incumbent outside parent norm budget")
        cell.assert_frozen()
        result["loading"]={"wall_seconds":time.monotonic()-load_start,
            "self_cpu_seconds":time.process_time()-load_cpu,"parameters":total,
            "adapter_parameters":2379,"base_id":base_id}
        result["original_current_state"]=state_hashes(current_state)
        result["original_parent_state"]=state_hashes(parent_state)
        result["original_current_norm"]=cell.norm_report()
        result["runtime"]={"python":__import__("sys").version,
            "versions":{n:importlib.metadata.version(n) for n in ("torch","numpy","transformers","tokenizers","safetensors","huggingface-hub")},
            "torch_configuration":torch.__config__.show(),
            "numpy_configuration":np.__config__.show(mode="dicts"),
            "torch_intraop_threads":torch.get_num_threads(),"torch_interop_threads":torch.get_num_interop_threads(),
            "cpu_affinity":sorted(os.sched_getaffinity(0)),"device":"cpu",
            "gpu_initialized":torch.cuda.is_initialized(),"deterministic_algorithms":True,
            "float32_matmul_precision":torch.get_float32_matmul_precision()}
        cache=Cache(cell,tokenizer,store.journal,work,store.adapter);cache._study_train_rows=train_rows
        cache_start=time.monotonic();cache_cpu=time.process_time()
        all_rows=train_rows+purged
        for profile in PROFILES:
            for row in all_rows:cache.capture(profile,[row],False)
            for pair in batches(train_rows):cache.capture(profile,pair,True)
            print(json.dumps({"phase":"CACHE_CAPTURE_COMPLETE","renderer":profile,
                "full_forward_completed":work["full_forward_completed"]}),flush=True)
        if len(cache.entries)!=116 or work["cache_parity_checked"]!=116:
            raise ValueError("exact84 singles and32 training pairs")
        # Every original feature prefix was already persisted before its parity gate.
        result["shared_feature_capture"]={"wall_seconds":time.monotonic()-cache_start,
            "self_cpu_seconds":time.process_time()-cache_cpu,
            "full_forward_calls":116,"forward_rows":148,
            "cost_accounted_once_and_separately_from_each_arm":True,
            "grad_and_no_grad_and_batch_shape_keys_separate":True}
        result["original_rocm_comparison"]=historical_parity(cache,current,parent,parent_state,current_state)
        arms=[];sealed_states={};selected={}
        for profile_index,profile in enumerate(PROFILES):
            for arm in ARMS:
                name="R%d_%s"%(profile_index,arm)
                cell.restore_trainable(current_state)
                record={"name":name,"renderer":profile,"arm":arm,
                    "status":"ABSTAIN","objective_used_for_selection":"TRAIN_MEAN_NLL_ONLY",
                    "purged_labels_used_for_proposal_or_selection":False}
                start=time.monotonic();start_cpu=time.process_time()
                try:
                    if arm=="DIRECT_LAST_ROW":
                        direct(cell,cache,profile,train_rows,record,work)
                    elif arm=="GD_PROXY_64":
                        proxy_gradient(cell,cache,profile,train_rows,record,work)
                    elif arm=="GAUGE_ADAMW_LAST_ROW_64":
                        record["gauge"]=gauge(cell,cache,PROFILES,train_rows)
                        train(cell,cache,profile,train_rows,True,record,work,store.journal,
                            lambda state,reason:store.failed_state(state,{"arm":name,**reason}))
                    elif arm in ("ADAMW_LAST_ROW_64","ADAMW_PRICE_64"):
                        train(cell,cache,profile,train_rows,arm=="ADAMW_LAST_ROW_64",
                            record,work,store.journal,
                            lambda state,reason:store.failed_state(state,{"arm":name,**reason}))
                    elif arm!="KEEP":raise ValueError("unknown frozen arm")
                    candidate=cell.trainable_state();unchanged_action(current_state,candidate)
                    if cell.norm_report()["within_profile"] is not True:
                        raise ArithmeticError("original effective-parent norm gate")
                    record["norm"]=cell.norm_report()
                    record["train"]=measured(cache,profile,train_rows)
                    record["adapter"]=store.adapter(name+".safetensors",candidate)
                    record["state_hashes"]=state_hashes(candidate)
                    record["status"]="SEALED_HISTORICAL_CANDIDATE"
                    sealed_states[name]=candidate
                except BaseException as exc:
                    store.failed_state(cell.trainable_state(),{"arm":name,
                        "type":type(exc).__name__,"reason":str(exc)})
                    record["error"]={"type":type(exc).__name__,"message":str(exc)}
                    if not isinstance(exc,(ValueError,ArithmeticError)):raise
                finally:
                    cell.restore_trainable(current_state)
                    if not state_identical(current_state,cell.trainable_state()):
                        raise ArithmeticError("per-arm incumbent restoration failed")
                    for p in cell.parameters():p.grad=None
                record["whole_arm_wall_seconds"]=time.monotonic()-start
                record["whole_arm_self_cpu_seconds"]=time.process_time()-start_cpu
                store.json(name+".candidate.private.json",record);arms.append(record)
                print(json.dumps({"phase":"ARM_SEALED","arm":name,"status":record["status"],
                    "optimizer_steps_attempted":work["optimizer_steps_attempted"]}),flush=True)
            eligible=[r for r in arms if r["renderer"]==profile and r["status"]=="SEALED_HISTORICAL_CANDIDATE"]
            # ARMS order breaks exact TRAIN ties in favor of KEEP.
            selected[profile]=min(eligible,key=lambda r:r["train"]["mean_nll"])["name"]
        seal={"schema":"hepta-laya-all-arms-before-historical-label-metrics-v1",
            "candidate_count":len(arms),"selected_by_train":selected,
            "arms":[{k:r.get(k) for k in ("name","status","adapter","state_hashes")} for r in arms],
            "test_metric_calls_before_this_seal":0}
        result["all_arms_seal"]=store.json("ALL_ARMS_SEALED.private.json",seal)
        # First use of the ten purged labels for any quality metric occurs here.
        for record in arms:
            if record["status"]!="SEALED_HISTORICAL_CANDIDATE":continue
            cell.restore_trainable(sealed_states[record["name"]])
            record["purged_historical"]=measured(cache,record["renderer"],purged)
            store.json(record["name"]+".evaluation.private.json",record["purged_historical"])
        result["arms"]=arms;result["selected_by_train"]=selected
        ytest=np.array([r["target_class"] for r in purged],dtype=np.int64)
        result["non_neural_baselines"]={}
        for split_name,y in (("TRAIN",labels),("PURGED_HISTORICAL",ytest)):
            result["non_neural_baselines"][split_name]={
                "UNIFORM":metrics(np.full((len(y),7),1/7),y),
                "TRAIN_LAPLACE_PRIOR":metrics(np.tile(prior,(len(y),1)),y)}
        verification_rows=train_rows[:2]+purged
        for profile in PROFILES:
            cell.restore_trainable(sealed_states[selected[profile]])
            cache.full_verify(profile,verification_rows,selected[profile]+":PRICE")
            if profile!=RAW:
                cache.full_verify(RAW,verification_rows,selected[profile]+":RAW_ACT")
        if work["full_forward_completed"]!=152 or work["selected_full_verifications"]!=36:
            raise ValueError("exact shared and selected full-forward budget")
        cell.restore_trainable(current_state)
        cell.assert_frozen()
        result["status"]="COMPLETE_HISTORICAL_CPU_DIAGNOSTIC"
    except BaseException as exc:
        result["error"]={"type":type(exc).__name__,"message":str(exc),
            "traceback":traceback.format_exc(limit=32)}
    finally:
        result["in_memory_incumbent_restored"]=False
        if cell is not None and current_state is not None:
            try:
                cell.restore_trainable(current_state)
                for p in cell.parameters():p.grad=None
                result["in_memory_incumbent_restored"]=state_identical(current_state,cell.trainable_state())
                if not result["in_memory_incumbent_restored"]:
                    raise ArithmeticError("final incumbent word restoration failed")
                cell.assert_frozen();result["pretrained_base_unchanged"]=True
            except BaseException as exc:
                result["status"]="FAILED"
                result["rollback_error"]={"type":type(exc).__name__,"message":str(exc)}
        result["body_wall_seconds"]=time.monotonic()-began
        result["body_self_cpu_seconds"]=time.process_time()-cpu
        result["max_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result["original_files_opened_read_only"]=True
        result["forward_completed_counter_means_returned_not_qualified"]=True
        result["compute_matched_quality_claimed"]=False
        result["shared_encoder_cost_cannot_be_hidden_in_speed_comparison"]=True
        store.seal_streams()
        store.json("RESULT.private.json",result)
        manifest=store.manifest();store.json("MANIFEST.private.json",manifest)
        print(json.dumps({"schema":result["schema"],"status":result["status"],
            "work":work,"result":store.entries["RESULT.private.json"],
            "manifest":store.entries["MANIFEST.private.json"],
            "body_wall_seconds":result["body_wall_seconds"],
            "body_self_cpu_seconds":result["body_self_cpu_seconds"]}),flush=True)
    return result
