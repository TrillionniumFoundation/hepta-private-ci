"""Predeclared matched initial-state adapters trained through a frozen one-step Hepta kernel and its native text head."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def write(path, value):
    with path.open("x",encoding="utf8") as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())
    return sha(path)


def module(path, name, pin):
    require(sha(path)==pin,"Dependency identity: "+name)
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod;spec.loader.exec_module(mod)
    return mod


def run(reg, paths, directory, counts):
    import numpy as np
    import torch
    from torch import nn
    import torch.nn.functional as F
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    home=Path(paths["data"]); old=Path(paths["catalog_profile"]);base=Path(paths["base"]);anc=Path(paths["anc"])
    sys.path[:0]=[str(old/"source"),str(base)]
    import finite_catalog_qualification_contract_v1 as contract
    import paired_global_objective_v1 as q
    import dynamic_pair_actor_root_v1 as original
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    prior=module(Path(paths["source_v1"]),"original_order_probe_helpers",reg["prior_probe_source_sha256"])
    ordered=module(Path(__file__).parent/"ordered_public_initial_v1.py","pinned_ordered_initial_contract",reg["ordered_initial_contract_sha256"])
    require(sha(old/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json")==reg["catalog_source_sha256"],"catalog source")
    oldproto=contract.read_protocol(old/"FINITE_CATALOG_PROTOCOL_V1.json",reg["catalog_protocol_sha256"])
    contract.verify_source(old/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json",oldproto);contract.verify_inputs(old/"inputs",oldproto)
    q.verify_source(base/"TEMPORAL_SOURCE_MANIFEST_V2.json",reg["base_source_sha256"])
    env=q.runtime_identity();require(env==reg["actual_local_environment"] and q.digest(env)==reg["actual_local_environment_sha256"],"original ROG CPU profile")
    write(directory/"ENVIRONMENT.json",env);rng0=torch.get_rng_state().clone()
    entry=next(e for e in oldproto["ancestor_inputs"] if e["label"]=="hepta-17-32")
    require(entry["file_sha256"]==reg["ancestor_file_sha256"] and entry["model_sha256"]==reg["ancestor_model_sha256"],"native ancestor")
    full=home/"MODEL_BEFORE.pt";require(sha(full)==reg["full_model_file_sha256"] and full.stat().st_size==reg["full_model_bytes"],"complete original model")
    original_packet=torch.load(full,weights_only=True,map_location="cpu")
    require(q.tensor_digest(original_packet)==reg["full_model_payload_sha256"],"complete model tensors")
    require(sha(home/"QUALIFICATION.json")==reg["original_model_qualification_receipt_sha256"],"original admission")
    cats=home/"CATALOG";require(sha(cats/"CATALOG.json")==reg["original_catalog_sha256"],"catalog")
    catalog=json.loads((cats/"CATALOG.json").read_bytes());sfile=Path(paths["splits"])
    require(sha(sfile)==reg["split_sha256"],"exact earlier grouped split");splits=json.loads(sfile.read_bytes())["groups"]
    require(len(splits["train"])==60 and len(splits["holdout"])==12,"all original groups")
    seed_seen={};seen_background={"train":set(),"holdout":set()};data={}
    for split,groups in splits.items():
        data[split]=[]
        for sid,mask,index,expected in groups:
            row=catalog["cases"][index]; require((row["source_id"],row["subset"])==(sid,mask),"case identity")
            file=f"CASE-{index:04d}/PUBLIC.typed.bin";raw=(cats/file).read_bytes()
            require(hashlib.sha256(raw).hexdigest()==catalog["files"][file]["sha256"]==row["public_id"],"original public bytes")
            p=prior.decode_public(raw,np,torch);counts["original_public_decodes"]+=1
            nontext={k:v for k,v in p.items() if k!="tokens"}
            require(q.tensor_digest(nontext)==expected,"background identity")
            seen_background[split].add(expected);data[split].append((sid,mask,nontext))
    require(not(seen_background["train"]&seen_background["holdout"]),"cross split alias")
    tok=((1,2,6),(2,1,6));lab=((0,0),(0,1))
    def seed(role,sid,mask,step):
        key=(reg["profile"],role,sid,mask,step)
        v=int(q.digest(key)[:16],16)%2**63
        require(v not in seed_seen or seed_seen[v]==key,"owned RNG collision");seed_seen[v]=key
        return v
    def owned(role,sid,mask,step):
        return torch.Generator(device="cpu").manual_seed(seed(role,sid,mask,step))
    def save(path,payload):
        with path.open("xb") as stream:
            torch.save(payload,stream);stream.flush();os.fsync(stream.fileno())
        return {"file":str(path.relative_to(directory)),"bytes":path.stat().st_size,"sha256":sha(path)}
    def wcontents(model):
        return {k:v.detach() for k,v in model.state_dict().items() if not k.startswith("emissions.text.")}
    def norm(v):
        return v/torch.linalg.vector_norm(v).clamp_min(1e-12)
    def detached(v):
        if torch.is_tensor(v): return v.detach().clone()
        if isinstance(v,dict): return {k:detached(t) for k,t in v.items()}
        if isinstance(v,list): return [detached(t) for t in v]
        if isinstance(v,tuple):return tuple(detached(t) for t in v)
        return v
    def raw_ce(logits,k):
        return sum(-v[0].log_softmax(-1)[idx] for v,idx in zip(logits,lab[k],strict=True))

    class InitialAdapter(ordered.OrderedPublicInitialGenerator):
        # Reuse the pinned encode(): base.encode, new context/shared, initial_slots and core.initial_state, validated inner sampled state.
        # The published class's full-width weight is replaced before use. Its state envelope is implementation-internal, not a claim to inherit that profile's scientific result.
        def __init__(self,base_model,arm):
            super().__init__(base_model)
            del self.public_residual
            self.arm=arm
            self.A=nn.Parameter(torch.zeros(64,dtype=torch.float64));self.c=nn.Parameter(torch.zeros((),dtype=torch.float64))
            self.B=nn.Parameter(torch.tensor([1.0 if j%2==0 else -1.0 for j in range(32)],dtype=torch.float64))
        def initial_context(self,old_state):
            # Sole source of ordered input. No target, case, group ID, seed or score passes through this function.
            ids=old_state.public_input["tokens"][0,:2];e=self.base.token_encoder.weight.detach()
            h=norm(e[ids[0]]);j=norm(e[ids[1]])
            if self.arm=="pooled":h=j=(h+j)/2
            feature=torch.cat((h,j))
            return old_state.context+0.25*self.B*torch.tanh(torch.dot(self.A,feature)+self.c)
    def load_arm(arm):
        m,_=load_sampled_ancestor(anc,entry);counts["original_ancestor_loads"]+=1
        original.configure_last_layer_actor(m);require(m.config==original_packet["config"],"model config")
        require(all(torch.equal(t,original_packet["state_dict"][n]) for n,t in m.state_dict().items() if not n.startswith(("actor.","critic.","delivery_critic."))),"original generator import")
        m.load_state_dict(original_packet["state_dict"],strict=True)
        with torch.no_grad():
            live=dict(m.named_buffers());require(set(live)==set(original_packet["all_named_buffers"]),"native buffer set")
            for n,t in live.items():t.copy_(original_packet["all_named_buffers"][n])
        require(original.model_identity(m)==original_packet["identity"],"matched full original model")
        m.eval()
        for p in m.parameters():p.requires_grad_(False)
        head=m.emissions["text"]
        require(isinstance(head,nn.Linear) and tuple(head.weight.shape)==(80,64),"native joint 63/17 text output layer")
        for p in head.parameters():p.requires_grad_(True)
        adapter=InitialAdapter(m,arm);params=[adapter.A,adapter.c,adapter.B,head.weight,head.bias]
        require(sum(p.numel() for p in params)==5297 and all(p.dtype==torch.float64 for p in params),"equal trainable parameter count")
        return adapter,m,params
    def initial(adapter,public):
        state=adapter.encode(public).base_state
        counts["initial_adapter_encodes"]+=1
        return state
    def actual_step(m,state,public,rng):
        result,aux=m.advance(state,"shared",public,core_generator=rng)
        counts["native_shared_transitions"]+=1
        return result,aux
    def heads(m,state):
        result=m.outputs(state);counts["native_output_calls"]+=1
        require([v.shape[-1] for v in result["text"]]==[63,17],"two actual native text heads")
        return result
    def public_for(bg,k):
        return {**bg,"tokens":torch.tensor([tok[k]],dtype=torch.long,device="cpu")}
    def describe(params):
        return q.tensor_digest([p.detach() for p in params])
    def compare_content(a,b):
        return a.contiguous().numpy().tobytes()==b.contiguous().numpy().tobytes()
    def evaluate(arm,phase,ad,m,folder):
        dest=folder/phase;dest.mkdir();rows=[];pairs=[]
        for sid,mask,bg in data["holdout"]:
            rowpair=[];content=[]
            for k in (0,1):
                rr=dest/f"s{sid:02d}-m{mask:02d}-o{k}";rr.mkdir();public=public_for(bg,k)
                core=owned("holdout-core",sid,mask,-1);emit=owned("holdout-emission",sid,mask,-1)
                with torch.no_grad():
                    ini=initial(ad,public);end,aux=actual_step(m,ini,public,core)
                    require(aux["kernel_log_mass"] is None,"eval path should be no-grad")
                    out=heads(m,end);logits=out["text"]
                    unrestricted=[int(z[0].argmax()) for z in logits];restricted=[0,int(logits[1][0,1]>logits[1][0,0])]
                    probability=float(torch.exp(-raw_ce(logits,k)))
                    particle=q.registered_emission_particle(out,emit);counts["actual_emission_particles"]+=1
                    observed,metadata=q.write_observation(particle["observation"],rr/"MEDIA")
                    require(q.array_identity(observed)==q.array_identity(particle["observation"]),"registered codec readback differs")
                    text_label=np.asarray(observed["text"]).reshape(-1).tolist();require(len(text_label)==2,"legal observed label length")
                media={f.name:sha(f) for f in (rr/"MEDIA").iterdir() if f.is_file()}
                require(len(media)==4,"complete registered media bundle");counts["actual_media_files"]+=4
                packet=save(rr/"RECORDED_PATH.pt",{"tokens":public["tokens"],"initial_context":ini.context,"final_shared":end.shared,
                    "final_slots":end.slots,"native_trace":aux["trace"],"native_text_logits":logits,"native_raw_outputs":out,
                    "raw_latents":particle["raw_latents"],"text_probabilities":particle["text_probabilities"],
                    "core_rng_after":core.get_state(),"emission_rng_after":emit.get_state()})
                row={"source":sid,"mask":mask,"orientation":k,"target":list(lab[k]),"unrestricted":unrestricted,"restricted":restricted,
                    "actual_text":text_label,"target_joint_probability":probability,"original_codec_observation_sha256":q.array_identity(observed),
                    "all_four_media":media,"path":packet}
                rows.append(row);rowpair.append(row);content.append((ini.context,end.shared,end.slots[:,3],*logits))
            pairs.append({"source":sid,"mask":mask,"bit_equal_context":compare_content(content[0][0],content[1][0]),
                "bit_equal_final_shared_and_text_slot":all(compare_content(a,b) for a,b in zip(content[0][1:3],content[1][1:3],strict=True)),
                "bit_equal_native_text_logits":all(compare_content(a,b) for a,b in zip(content[0][3:],content[1][3:],strict=True)),
                "norm_native_logits_difference":float(torch.sqrt(sum((a-b).square().sum() for a,b in zip(content[0][3:],content[1][3:],strict=True))))})
        scores={metric:{"correct":sum(r[metric]==r["target"] for r in rows),"out_of":len(rows),
                 "both_directions_correct_pairs":sum(rows[i][metric]==[0,0] and rows[i+1][metric]==[0,1] for i in range(0,len(rows),2))} for metric in ("unrestricted","restricted","actual_text")}
        write(dest/"DELIVERY.json",{"rows":rows,"pairs":pairs})
        return {"scores":scores,"mean_target_probability":sum(r["target_joint_probability"] for r in rows)/len(rows),
                "pairs_equal_context":sum(r["bit_equal_context"] for r in pairs),
                "pairs_equal_full_native_text_logits":sum(r["bit_equal_native_text_logits"] for r in pairs),"pairs":len(pairs),
                "cross_arm_initial_check_identity":q.digest([[r["unrestricted"],r["restricted"],r["actual_text"],r["target_joint_probability"],
                    r["original_codec_observation_sha256"],r["all_four_media"]] for r in rows]),
                "delivery_file_sha256":sha(dest/"DELIVERY.json")}
    results={}
    for arm in ("pooled","ordered"):
        folder=directory/arm;folder.mkdir();logs=folder/"UPDATES";logs.mkdir()
        ad,m,params=load_arm(arm)
        frozen=q.tensor_digest(wcontents(m));buff=q.tensor_digest(dict(m.named_buffers()))
        init=describe(params);results[arm]={"initial_trainable_sha256":init}
        results[arm]["before"]=evaluate(arm,"BEFORE",ad,m,folder)
        # Torch optimizers import arbitrary extra subsystems; explicit SGD/Adam arithmetic below uses only these 5297 tensors.
        moments=[torch.zeros_like(p) for p in params];squares=[torch.zeros_like(p) for p in params];update_rows=[]
        for step in range(18):
            indices=[(17*((10*step+k)%60))%60 for k in range(10)];grads=[torch.zeros_like(p) for p in params]
            info=[];raw_records=[];prev=describe(params);sub=logs/f"STEP-{step:02d}";sub.mkdir()
            write(sub/"STARTED.json",{"step":step,"ten_training_group_indices":indices,"parameter_before_sha256":prev})
            for j in indices:
                sid,mask,bg=data["train"][j]
                for k in (0,1):
                    public=public_for(bg,k);core=owned("train-core",sid,mask,step)
                    ini=initial(ad,public)
                    with torch.no_grad():
                        pre_logits=heads(m,ini)["text"];baseline=raw_ce(pre_logits,k)
                    end,aux=actual_step(m,ini,public,core)
                    actual_logits=heads(m,end)["text"];loss=raw_ce(actual_logits,k)
                    mass=aux["kernel_log_mass"]
                    require(torch.is_tensor(mass) and mass.requires_grad and torch.isfinite(mass).all(),"registered physical event score must be present")
                    objective=loss+(loss.detach()-baseline.detach())*mass.sum()
                    g=torch.autograd.grad(objective,params,allow_unused=False)
                    require(all(torch.isfinite(v).all() for v in g),"nonfinite complete-per-path gradients")
                    with torch.no_grad():
                        for acc,v in zip(grads,g,strict=True):acc+=v/20
                    raw_records.append(detached({"source":sid,"mask":mask,"orientation":k,"initial_context":ini.context,"preaction_text_logits":pre_logits,"final_text_logits":actual_logits,
                        "full_native_event_mass":mass,"full_native_trace":aux["trace"],"core_rng_after":core.get_state(),"conditional_loss_and_event_gradient":g}))
                    counts["per_path_autograd_calls"]+=1
                    info.append([sid,mask,k,float(loss.detach()),float(baseline),float(mass.detach().sum()),aux["sampled_receipt"]["innovation_sha256"]])
            raw_norm=float(torch.sqrt(sum(t.square().sum() for t in grads)));scale=min(1.,4./max(1e-300,raw_norm))
            with torch.no_grad():
                for idx,(p,g,m1,m2) in enumerate(zip(params,grads,moments,squares,strict=True)):
                    v=g*scale;m1.mul_(.9).add_(v,alpha=.1);m2.mul_(.999).addcmul_(v,v,value=.001)
                    lr=.025 if idx<3 else .035
                    p.addcdiv_(m1/(1.-.9**(step+1)),(m2/(1.-.999**(step+1))).sqrt().add(1e-8),value=-lr)
                    require(torch.isfinite(p).all(),"nonfinite updated weights")
            checkpoint=save(sub/"PARAMETER_GRADIENT_MOMENTS.pt",{"after_parameters":[p.detach() for p in params],"mean_unclipped_gradient":grads,
                "first_moment":moments,"second_moment":squares,"all_twenty_training_paths":raw_records})
            record={"step":step,"before":prev,"after":describe(params),"batch_size":len(info),"mean_loss":sum(x[3] for x in info)/20,
                "unclipped_gradient_norm":raw_norm,"clip_scale":scale,"example_losses_baselines_logmasses_and_innovation_ids":info,"checkpoint":checkpoint}
            write(sub/"COMPLETE.json",record);update_rows.append(record["mean_loss"]);counts[arm+"_adam_updates"]+=1
        results[arm]["after"]=evaluate(arm,"AFTER",ad,m,folder);results[arm]["train_batch_losses"]=update_rows
        require(q.tensor_digest(wcontents(m))==frozen and q.tensor_digest(dict(m.named_buffers()))==buff,"frozen generator/actor/media heads or buffers changed")
        require(all(p.grad is None for p in m.parameters()),"autograd leaked into native parameter grad storage")
        results[arm]["final_trainable_sha256"]=describe(params);results[arm]["frozen_base_and_nontext_identity_unchanged"]=True
        results[arm]["adapter_A_L2"]=float(ad.A.detach().norm());results[arm]["native_text_head_shape"]=[80,64]
    require(results["ordered"]["initial_trainable_sha256"]==results["pooled"]["initial_trainable_sha256"]
            and results["ordered"]["before"]["cross_arm_initial_check_identity"]==results["pooled"]["before"]["cross_arm_initial_check_identity"],"zero-adapter full four-media initial-arm parity")
    require(counts==reg["expected_counts"] and torch.equal(rng0,torch.get_rng_state()) and q.runtime_identity()==env,"population or runtime RNG changed")
    return {"status":"completed_all_predeclared_arms_and_deliveries_even_if_negative","new_profile":reg["profile"],"arms":results,"measured_counts":counts,
        "same_heldout_as_prior_probe_results_were_known":True,"partial_retraining_only_initial_adapter_and_original_text_head":True,
        "training_target":"Supervised expected native two-head cross-entropy: pathwise plus conditional-survivor transport and full physical event score times detached loss minus pre-action baseline; no policy score, codec sample, or NDU loss.",
        "four_media_means_exact_codec_readback_not_cross_modal_semantic_consistency":True,"unrelated_natural_language_or_original_task_improvement_claimed":False,
        "optimization_certificate":False,"first_order_law_only_in_the_validated_finite_kernel_domain":True,
        "original_core_initial_and_slot_reconstructions_per_wrapper_encode_from_pinned_callgraph":2,"optimizer_steps_per_arm":18,"heldout_law_and_single_sample_per_case_are_distinct":True,"new_provider_calls":0}


if __name__=="__main__":
    sys.dont_write_bytecode=True
    protocol=Path(sys.argv[1]);pin=sys.argv[2];pfile=Path(sys.argv[3]);out=Path(sys.argv[4]);now=time.monotonic()
    require(sha(protocol)==pin,"original seal");reg=json.loads(protocol.read_bytes());require(sha(__file__)==reg["source_sha256"],"sealed source")
    paths=json.loads(pfile.read_bytes());out.mkdir(exist_ok=False);counts={k:0 for k in reg["expected_counts"]}
    write(out/"CLAIM.json",{"protocol_sha256":pin,"source_sha256":sha(__file__),"independent_native_scientific_attempt":1})
    try:
        result=run(reg,paths,out,counts);result["protocol_sha256"]=pin;result["elapsed_seconds_before_index"]=time.monotonic()-now
        resultpin=write(out/"RESULT.json",result)
        rows=[{"path":str(p.relative_to(out)),"bytes":p.stat().st_size,"sha256":sha(p)} for p in sorted(out.rglob("*")) if p.is_file()]
        ix=write(out/"ALL_FILES.json",{"files":rows,"index_excludes_only_itself":True,"result_sha256":resultpin})
        print(json.dumps({"result":result,"result_sha256":resultpin,"all_files_sha256":ix,"files_before_index":len(rows)},sort_keys=True))
    except BaseException as error:
        write(out/"FAILED.json",{"error":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),"completed_counts":counts,"uncompleted_work_not_zero_filled":True})
        raise
