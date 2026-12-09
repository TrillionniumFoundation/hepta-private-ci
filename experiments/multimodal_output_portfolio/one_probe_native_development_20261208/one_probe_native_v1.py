"""One native H2 one-probe deployment episode on a fixed finite public catalog.
This is a distinct one-ancestor local CPU interface diagnostic, not a quality study.
Inputs are read-only; all raw source, query, policy, failure and output evidence is retained.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import sys
import tarfile
import time
import traceback

def require(ok,reason):
    if not ok: raise ValueError(reason)

def sha(path):
    with Path(path).open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def write(path,obj):
    with Path(path).open("x") as f:
        json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False); f.write("\n");f.flush();os.fsync(f.fileno())

def extract(archive,dst,pin):
    require(sha(archive)==pin and archive.stat().st_size==61413,"Original catalog archive changed")
    dst.mkdir(exist_ok=False);seen=set()
    with tarfile.open(archive,"r:gz") as z:
        members=z.getmembers()
        require(len(members)==19,"Incomplete source archive")
        for m in members:
            p=PurePosixPath(m.name);require(m.isfile() and not p.is_absolute() and len(p.parts)>1 and ".." not in p.parts
                and m.name not in seen and m.size<=2000000,"Unsafe/repeated original member")
            seen.add(m.name);target=dst.joinpath(*p.parts[1:]);target.parent.mkdir(exist_ok=True,parents=True)
            with z.extractfile(m) as src, target.open("xb") as f: f.write(src.read())
    return dst

def native(args,root,reg):
    base=args.base.resolve();manifest=base/"TEMPORAL_SOURCE_MANIFEST_V2.json"
    require(sha(manifest)==reg["base_source_sha256"],"Original base identity changed")
    old=extract(args.catalog_archive,root/"frozen_catalog_source",reg["catalog_archive_sha256"])
    require(sha(old/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json")==reg["catalog_source_sha256"],"Original catalog source changed")
    sys.path[:0]=[str(old/"source"),str(base)]
    import torch
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    import finite_catalog_qualification_contract_v1 as old_contract
    import paired_global_objective_v1 as q
    import dynamic_pair_actor_root_v1 as actor
    import finite_public_catalog_v1 as data
    import native_catalog_callbacks_v1 as native_cb
    import bernoulli_tilted_engine_v1 as engine
    from qualify_native_catalog_v1 import inspect_catalog
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import load_sampled_ancestor
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.model_v3 import ControlContext
    oldproto=old_contract.read_protocol(old/"FINITE_CATALOG_PROTOCOL_V1.json",reg["catalog_protocol_sha256"])
    old_contract.verify_source(old/"source/FINITE_CATALOG_SOURCE_MANIFEST_V1.json",oldproto)
    old_contract.verify_inputs(old/"inputs",oldproto); q.verify_source(manifest,reg["base_source_sha256"])
    env=q.runtime_identity(); require(q.digest(env)==reg["actual_local_environment_sha256"],"Registered local runtime differs")
    write(root/"ENVIRONMENT.json",{"environment":env,"environment_sha256":q.digest(env),"separate_from_original_kaggle":True})
    initial_rng=torch.get_rng_state().clone()
    catalog=data.freeze_catalog(q.data_law("QUALIFICATION",old_contract.CASES),source_manifest=manifest,output=root/"CATALOG")
    audit=inspect_catalog(catalog);write(root/"CATALOG_AUDIT.json",audit)
    content_identity=old_contract.verify_catalog(root/"CATALOG",catalog.result_sha256,audit)
    require(content_identity==reg["catalog_content_identity"],"Public/target catalog differs from original source law")
    entry=next(r for r in oldproto["ancestor_inputs"] if r["label"]==reg["ancestor"])
    require(entry["file_sha256"]==reg["ancestor_file_sha256"] and entry["model_sha256"]==reg["ancestor_model_sha256"],"Ancestor row changed")
    model,imported=load_sampled_ancestor(args.ancestors,entry);actor.configure_last_layer_actor(model)
    require(sha(args.full_model)==reg["full_model_file_sha256"] and args.full_model.stat().st_size==reg["full_model_bytes"],
            "Original complete catalog model packet changed")
    saved=torch.load(args.full_model,map_location="cpu",weights_only=True)
    require(q.tensor_digest(saved)==reg["full_model_payload_sha256"] and saved["config"]==model.config,"Original frozen payload changed")
    require(all(torch.equal(t,saved["state_dict"][k]) for k,t in model.state_dict().items()
                if not k.startswith(("actor.","critic.","delivery_critic."))),"Generator transfer differs from complete frozen checkpoint")
    model.load_state_dict(saved["state_dict"],strict=True)
    with torch.no_grad():
        live_buffers=dict(model.named_buffers())
        require(set(live_buffers)==set(saved["all_named_buffers"]),"Frozen buffer set changed")
        for k,t in live_buffers.items():t.copy_(saved["all_named_buffers"][k])
    before=actor.model_identity(model)
    require(before==saved["identity"] and before["parameters_sha256"]==reg["initial_parameter_payload_sha256"]
            and before["all_buffers_sha256"]==reg["initial_buffer_payload_sha256"],"Exact original generator/head/buffers not restored")
    model_packet=q.save_packet(root/"MODEL_BEFORE.pt",{"state_dict":model.state_dict(),"buffers":dict(model.named_buffers()),"identity":before})
    write(root/"ANCESTOR.json",{"entry":entry,"original_import":imported,"model_packet":model_packet})
    cb=native_cb.NativeCatalogCallbacks(model,catalog,source_manifest=manifest,expected_environment_sha256=q.digest(env),
            study_seed=reg["study_seed"],estimate_index=0,horizon=2,output=root/"NATIVE")
    prefix=cb.sample_public_root(1).state  # prior class, not the tilted global-root rejection law
    own_seeds={};totals={"policy_eval_real_state":0,"candidate_draws":0,"fallback_draws":0,"forced_probe_core":0,"real_core":0}
    def stream(role,decision):
        binding=[reg["profile"],reg["study_seed"],decision,role]
        seed=int(q.digest(binding)[:16],16)%2**63
        require(seed not in own_seeds and seed not in cb.used_seeds,"Owned seed collision; never resample")
        own_seeds[seed]=binding;return torch.Generator(device="cpu").manual_seed(seed),seed
    def ident(pre):
        cb._check_prefix(pre)
        return q.digest({"prefix":pre.identity,"state_tensor_sha256":q.tensor_digest(pre.state.tensors()),
            "fixed_model":before["parameters_sha256"],"remaining_credits":2-pre.depth,"initial_credits":2,"horizon":2,
            "external_feedback":False,"legal_content_mask":[True]*5+[False]*2,"physical_time_visible":False})
    def tree(v,mode):
        if isinstance(v,torch.Tensor): return v.detach().clone() if mode=="clone" else ({v.untyped_storage().data_ptr()} if v.numel() else set())
        if isinstance(v,(dict,list,tuple)):
            if isinstance(v,dict):
                if mode=="clone":return {k:tree(t,mode) for k,t in v.items()}
                vals=v.values()
            else:
                if mode=="clone":return type(v)(tree(t,mode) for t in v)
                vals=v
            return set().union(*(tree(t,mode) for t in vals))
        return v if mode=="clone" else set()
    def fork(pre):
        payload=pre.state.tensors();copied=tree(payload,"clone")
        require(not tree(payload,"storage")&tree(copied,"storage"),"Simulation and live state share tensor storage")
        state=model.state_from_tensors(copied)
        branch=native_cb.Prefix(pre.public_id,pre.depth,state,q.tensor_digest(state.tensors()))
        require(ident(branch)==ident(pre),"Cloning changed the predecision state")
        return branch
    def advance(pre,action,role,decision,directory):
        require(action in q.ACTIONS[:5],"Illegal forced action")
        s0=ident(pre);rng,seed=stream(role,decision);r0=rng.get_state().clone()
        totals["forced_probe_core" if role=="forced_probe_core" else "real_core"]+=1
        q.save_packet(directory/"START.pt",{"input_state":pre.state.tensors(),"rng_before":r0})
        with torch.no_grad(): child,aux=model.advance(pre.state,action,pre.state.public_input,core_generator=rng)
        require(aux["kernel_log_mass"] is None and all(rr["observed_global_hit_log_mass"] is None for rr in aux["trace"]),
                "No-gradient core path invented a score")
        nxt=native_cb.Prefix(pre.public_id,pre.depth+1,child,q.tensor_digest(child.tensors()))
        require(ident(pre)==s0,"Original prefix mutated in transition");cb._check_prefix(nxt)
        packet=q.save_packet(directory/"TRANSITION.pt",{"output_state":child.tensors(),"trace":aux["trace"],
            "whole_H_log_mass":None,"rng_after":rng.get_state()})
        rec={"role":role,"seed":seed,"action":action,"from":s0,"to":ident(nxt),"packet":packet,
             "native":aux["sampled_receipt"],"actual_core_calls":1}
        write(directory/"TRANSITION.json",rec);return nxt,rec
    def draw(probs,role,decision,directory):
        rng,seed=stream(role,decision);r0=rng.get_state().clone()
        ix=int(torch.multinomial(probs[0],1,generator=rng).item());require(ix<5,"Illegal categorical result")
        totals["candidate_draws" if role=="candidate" else "fallback_draws"]+=1
        q.save_packet(directory/(role+".pt"),{"probabilities":probs,"rng_before":r0,"rng_after":rng.get_state(),"index":ix,"seed":seed})
        return q.ACTIONS[ix]
    class Probe(engine.TiltedActorSampler):
        def __init__(self,budget,offset,directory):
            self.events=[];self.events_dir=directory/"EVENTS";self.events_dir.mkdir()
            def emit(row):
                self.events.append(row);write(self.events_dir/("%03d.json"%(len(self.events)-1)),row)
            super().__init__(primitive_cap=budget,proposal=lambda s,j,o:cb.proposal(s,offset+j,o),
                leaf_probability=lambda s,j:cb.leaf_probability(s,offset+j),coin=lambda p,j,r:cb.coin(p,offset+j,r),
                terminal=cb.terminal,emit=emit)
        def fixed(self,pre,action,decision,directory):
            require(not self.started,"A probe cannot be reused"); self.started=True; child=None
            try:
                j=self._charge("forced_candidate_transition",2-pre.depth,None)
                self._event("forced_action",call_id=j,action=action)
                child,transition=advance(pre,action,"forced_probe_core",decision,directory)
                bit=self._query(child,2-child.depth,j)
                require(type(bit) is bool,"Missing completed conditional bit")
                status="complete"
            except engine.PrimitiveCapReached as e:
                if e is not self._cap_signal:raise
                require(self.primitives==self.cap,"Premature primitive cap");status="primitive_cap";bit=None
            require(self.primitives==self.proposals+self.leaves,"Incomplete candidate charge")
            return {"status":status,"bit":bit,"used":self.primitives,"charged_transitions":self.proposals,"charged_leaves":self.leaves,
                "child_identity_discarded":None if child is None else ident(child),"all_events":len(self.events)}
    decisions=[]
    for decision,budget in enumerate(reg["per_decision_probe_cap"]):
        directory=root/("DECISION-%02d"%decision);directory.mkdir()
        live=prefix; sid=ident(live); ctrl=ControlContext(remaining=float(2-live.depth),initial=2.,horizon=2)
        with torch.no_grad():
            features=model.features(live.state,ctrl);legal=model.action_mask(live.state,ctrl,legal_mask=[True]*5+[False,False])
            logits=model.actor(features);probs=logits.masked_fill(~legal,-torch.inf).log_softmax(-1).exp()
        require(bool(legal[0,:5].all()) and not bool(legal[0,5:].any()) and bool((probs[legal]>0).all())
                and bool((probs[~legal]==0).all()),"Original actor support changed")
        totals["policy_eval_real_state"]+=1
        pol=q.save_packet(directory/"OLD_POLICY.pt",{"features":features,"legal":legal,"logits":logits,"probabilities":probs,"state":live.state.tensors()})
        candidate=draw(probs,"candidate",decision,directory);clone=fork(live)
        oracle=Probe(budget,1000*(1+decision),directory)
        sim=directory/"SIMULATED";sim.mkdir()
        res=oracle.fixed(clone,candidate,decision,sim)
        require(ident(live)==sid and ident(clone)==sid,"Probing changed the live or cloned decision state")
        fallback=None
        if res["status"]=="primitive_cap" or res["bit"] is True:
            fallback=draw(probs,"independent_fallback",decision,directory)
        chosen=candidate if fallback is None else fallback
        require(ident(live)==sid,"Selection changed the real prefix")
        real=directory/"REAL";real.mkdir()
        prefix,delivered=advance(live,chosen,"real_core",decision,real)
        fresh=delivered["seed"]!=json.loads((sim/"TRANSITION.json").read_bytes())["seed"]
        require(fresh,"Simulated and real core streams were reused")
        rec={"decision":decision,"predecision_state_id":sid,"old_policy":pol,"candidate":candidate,"probe":res,
            "fallback":fallback,"real_action":chosen,"separate_tensor_storage_verified":True,"real_parent_unchanged_verified":True,
            "sim_real_core_seed_disjoint":fresh,"real_child_identity":delivered["to"],"planner_quota":budget}
        write(directory/"DECISION.json",rec);decisions.append(rec)
    require(cb.terminal(prefix),"Two real actions failed to reach the terminal boundary")
    # This is an independent actual delivery. Its posterior target only scores it after media creation.
    x=cb.leaf_probability(prefix,9000)
    trace=cb.seal_trace();require(not set(own_seeds)&set(cb.used_seeds),"Across-role stream collision")
    require(actor.model_identity(model)==before and all(p.grad is None for p in model.parameters())
        and torch.equal(initial_rng,torch.get_rng_state()),"Parameters/buffers/gradients/global RNG changed")
    qty=trace["counts"];P=sum(r["probe"]["used"] for r in decisions);L=sum(r["probe"]["charged_leaves"] for r in decisions)
    C=sum(r["probe"]["charged_transitions"] for r in decisions)
    require(P==L+C and qty["content_proposals"]+totals["forced_probe_core"]==C and qty["leaf_queries"]==L+1
        and qty["completed_media_files"]==4*(L+1) and qty["outer_score_autograd_calls"]==0
        and totals["real_core"]==2 and totals["candidate_draws"]==2 and P<=10 and C<=6 and L<=4
        and C+2<=8 and qty["completed_media_files"]<=20,"Simulation/deployment/oracle counts differ")
    final=cb.root/"QUERIES/009000-leaf"
    decoded=json.loads((final/"RESULT.json").read_bytes())
    require(decoded["X"]==x and decoded["media_files"]==4,"Actual terminal delivery incomplete")
    write(root/"OWNED_STREAMS.json",{"decision_streams":[{"seed":s,"binding":v} for s,v in own_seeds.items()],
          "callback_streams":trace["owned_streams"],"all_seed_values_distinct":True})
    return {"schema":reg["profile"]+".result","status":"completed_single_original_native_episode","ancestor":entry["label"],
        "environment_sha256":q.digest(env),"preflight_matches":True,"full_240_case_catalog":audit["complete_cases"]==240,
        "catalog_public_classes":audit["public_classes"],"catalog_mixed_target_classes":audit["mixed_target_classes"],
        "encoder_calls":qty["encoded_initial_states"],"first_prior_draws":qty["public_class_draws"],
        "simulated_probes":2,"actual_decisions":decisions,"planner_primitives":P,"simulated_core_transitions":C,
        "simulated_codec_calls":L,"real_core_transitions":2,"real_codec_calls":1,"all_media_files":qty["completed_media_files"],
        "all_core_calls":C+2,"inner_old_actor_calls":qty["content_proposals"],**totals,"all_native_callback_counts":qty,
        "terminal_observation_sha256":decoded["observation_sha256"],"one_delivered_reciprocal_sample":x,
        "one_delivered_kernel_sample":decoded["canonical_kernel"],"frozen_model":before,
        "full_frozen_checkpoint_restored":True,"full_model_file_sha256":reg["full_model_file_sha256"],
        "catalog_content_identity":content_identity,"actual_target_only_used_for_offline_scoring":True,"all_parameters_buffers_unchanged":True,
        "old_policy_critic_used_as_value":False,"global_rng_unchanged":True,"autograd_calls":0,"optimizer_updates":0,
        "provider_calls":0,"original_kaggle_qualification_inherited":False,"trained_actor_or_quality_gain_or_net_cost_advantage_claimed":False}

def main():
    p=argparse.ArgumentParser();p.add_argument("--base",type=Path,required=True);p.add_argument("--ancestors",type=Path,required=True)
    p.add_argument("--catalog-archive",type=Path,required=True);p.add_argument("--protocol",type=Path,required=True)
    p.add_argument("--full-model",type=Path,required=True);p.add_argument("--seal",type=Path,required=True);p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    root=args.output.resolve();root.mkdir(exist_ok=False);began=time.monotonic();cpu=time.process_time()
    try:
        seal=json.loads(args.seal.read_bytes());reg=json.loads(args.protocol.read_bytes())
        require(sha(__file__)==seal["source_sha256"] and sha(args.protocol)==seal["protocol_sha256"],"Source or protocol changed since seal")
        write(root/"CLAIM.json",{"profile":reg["profile"],"source_sha256":sha(__file__),"protocol_sha256":sha(args.protocol),
              "one_original_attempt":True,"no_retry":True,"provider_work":False})
        result=native(args,root,reg)
        result.update(wall_seconds_before_index=time.monotonic()-began,process_cpu_seconds_before_index=time.process_time()-cpu,
                      maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write(root/"RESULT.json",result)
    except BaseException as e:
        write(root/"FAILED.json",{"exception":type(e).__name__,"message":str(e),"traceback":traceback.format_exc(),
              "prior_prefix_preserved":True,"ordinary_failure_reclassified_as_cap":False,"automatic_retry":False})
        raise
    finally:
        rows=[{"path":p.relative_to(root).as_posix(),"bytes":p.stat().st_size,"sha256":sha(p)}
            for p in sorted(root.rglob("*")) if p.is_file()]
        write(root/"COMPLETE_TREE.json",{"index_excludes_only_itself":True,"files":rows})
if __name__=="__main__":main()
