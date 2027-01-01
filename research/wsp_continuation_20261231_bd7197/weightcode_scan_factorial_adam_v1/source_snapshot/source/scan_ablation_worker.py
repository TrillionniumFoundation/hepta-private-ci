"""Fixed 2^3 coordinate ablation and two parameter-matched Adam trajectories.

All scientific input and source bytes are frozen before this single execution.
The official checkpoint, forward, evidence and Adam implementation are unchanged.
"""
from __future__ import annotations
import argparse, dataclasses, hashlib, json, math, os, pathlib, sys, time, traceback
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import once_common as C

ARMS=tuple(f"{e}{h}{b}" for e in (0,1) for h in (0,1) for b in (0,1))
LR_VALUES=(1e-3,1e-2)
STEPS=(10,30,100,300)
EDIT_NAMES=("tok_emb.weight","head.weight","head.bias")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--config",required=True)
    ap.add_argument("--config-sha256",required=True)
    ap.add_argument("--deadline",type=float,required=True)
    args=ap.parse_args()
    started=time.monotonic()
    C.need(math.isfinite(args.deadline) and 0<args.deadline-started<=C.SUCCESS_S,
           "absolute worker deadline")
    c,config_desc,review=C.config_load(args.config,args.config_sha256)
    C.runtime_verify(c)
    root=pathlib.Path(c["execution_root"])
    C.need(root.is_dir() and (root/"OWNER_INTENT.json").is_file(),"owner intent")
    out=root/"outputs";out.mkdir(mode=0o700);C.fsync_dir(root)
    events=(out/"EVENTS.jsonl").open("x",encoding="utf-8")
    counts={"numpy_forward_attempts":0,"numpy_forward_returns":0,"numpy_forward_rows":0,
            "fit_calls_attempted":0,"fit_calls_returned":0,
            "coordinate_arms_created":0,"coordinate_arms_evaluated":0,
            "adam_snapshots_returned":0,"adam_snapshots_evaluated":0,
            "parity_attempts":0,"parity_returns":0,
            "coordinate_archives_saved":0,"prediction_archives_saved":0}
    result_desc=None;failure=None;base_identity={};completed_arms=[]
    current_tag="base";phase="load"
    def due():C.need(time.monotonic()<args.deadline,"absolute scientific deadline")
    try:
        frozen,roles,before=C.verify_inputs(c["input_freeze"])
        C.need(frozen["layout"]==c["layout"],"input layout")
        repo=pathlib.Path(c["layout"]["repository_root"])
        hf=pathlib.Path(c["layout"]["hf_root"])
        raw=pathlib.Path(c["layout"]["scan_raw_root"])
        inst=hf/"weights"/"instances"/"ncc5c260f"
        C.need(roles["base_npz"]["path"]==str(inst/"model.npz") and
               roles["forward"]["path"]==str(inst/"forward.py"),"base/forward roles")
        sys.path.insert(0,str(repo))
        import numpy as np
        import torch
        C.need(np.__version__==c["numpy_version"] and torch.__version__==c["torch_version"],
               "numerical package versions")
        torch.set_num_threads(4);torch.set_num_interop_threads(1)
        C.need(torch.get_num_threads()==4 and torch.get_num_interop_threads()==1,
               "actual Torch thread profile")
        from weightcode.baselines.instance_io import load_instance
        from weightcode.common.identity import load_params,params_sha256
        from weightcode.examples.scan import test_rows
        from weightcode.evalkit import scanskill as K
        from weightcode.evalkit.patch_check import predict
        from weightcode.baselines.fit.runner import load_scan_evidence
        from weightcode.baselines.fit import seqgrad as SG
        from weightcode.models import transformer as T
        C.need(SG.N_HEADS==4 and SG.S.PAD==0 and SG.S.IGNORE==-1,
               "official SCAN/seqgrad architecture convention")
        C.need(SG.ADAM_BETAS==(0.9,0.999) and SG.ADAM_EPS==1e-8,
               "official Adam constants")
        due()
        instance=load_instance(inst);base=instance.params
        C.need(params_sha256(base)==C.PARENT_SHA==instance.params_sha256,"parent identity")
        C.need(sum(a.size for a in base.values())==803975,"parameter count")
        base_identity["before"]=params_sha256(base)
        child=load_params(roles["published_child_npz"]["path"])
        C.need(params_sha256(child)==C.CHILD_SHA,"published exact child")
        previous=C.read_bound(roles["published_result_json"])
        C.need(previous["status"]=="completed" and previous["replay"]["exact"] is True and
               previous["replay"]["child_sha256"]==C.CHILD_SHA and
               previous["replay"]["n_changed"]==257,"qualified prior replay result")
        C.need(set(base)==set(child) and len(base)==70,"tensor-key closure")
        masks={name:np.zeros(base[name].shape,dtype=bool) for name in EDIT_NAMES}
        C.need(base["tok_emb.weight"].shape==(17,128) and
               base["head.weight"].shape==(7,128) and base["head.bias"].shape==(7,),
               "coordinate shape")
        masks["tok_emb.weight"][7,:]=True
        masks["head.weight"][3,:]=True
        masks["head.bias"][3]=True
        def inspect(candidate,expected_total=None):
            C.need(set(candidate)==set(base),"candidate key set")
            changed=0
            for name,p in base.items():
                q=candidate[name]
                C.need(q.dtype==p.dtype==np.float32 and q.shape==p.shape and
                       np.isfinite(q).all(),"finite native F32 shape")
                pb=np.ascontiguousarray(p).view(np.uint32)
                qb=np.ascontiguousarray(q).view(np.uint32)
                if name not in masks:C.need(np.array_equal(qb,pb),"fixed tensor changed: "+name)
                else:C.need(np.array_equal(qb[~masks[name]],pb[~masks[name]]),
                            "fixed coordinates changed: "+name)
                changed+=int(np.count_nonzero(qb!=pb))
            if expected_total is not None:C.need(changed==expected_total,"changed coordinate count")
            return changed
        def save_coordinates(tag,params):
            packed={"tok_emb_jump":np.array(params["tok_emb.weight"][7,:],copy=True),
                    "head_jump":np.array(params["head.weight"][3,:],copy=True),
                    "bias_jump":np.array(params["head.bias"][3:4],copy=True)}
            path=out/(tag+".coordinates.npz")
            with path.open("xb") as f:
                np.savez(f,**packed);f.flush();os.fsync(f.fileno())
            counts["coordinate_archives_saved"]+=1
            return {"file":C.file_desc(path),"coordinate_content_sha256":params_sha256(packed),
                    "replacement_not_rounded_additive_delta":True,"words":257}
        inspect(child,257)
        for p in base.values():p.flags.writeable=False
        for p in child.values():p.flags.writeable=False
        original_forward=instance.forward
        registry={"base":base}
        forwarded=[]
        def counted_forward(params,x):
            due()
            ref=registry[current_tag]
            C.need(set(params)==set(ref) and all(params[k] is ref[k] for k in ref),
                   "unregistered forward parameter object")
            ev={"index":counts["numpy_forward_attempts"],"phase":phase,
                "arm":current_tag,"rows":len(x),"input_shape":list(x.shape)}
            C.json_event(events,{"event":"numpy_forward_intent",**ev})
            counts["numpy_forward_attempts"]+=1
            value=original_forward(params,x)
            counts["numpy_forward_returns"]+=1;counts["numpy_forward_rows"]+=len(x)
            forwarded.append(ev)
            C.json_event(events,{"event":"numpy_forward_return",**ev,
                                 "output_shape":list(value.shape)})
            return value
        instance=dataclasses.replace(instance,forward=counted_forward)
        phase="fit_evidence"
        evidence=load_scan_evidence(instance)
        C.need(evidence.x.shape==(65,59) and evidence.y.shape==(65,59) and
               evidence.n_rand==1 and evidence.n_replay==64 and
               evidence.sha256==C.EXPERIENCE_SHA,"original 1+64 supervised rows")
        C.need(params_sha256(instance.evidence)==C.EXPERIENCE_SHA,"evidence canonical hash")
        x_t=torch.from_numpy(np.ascontiguousarray(evidence.x,dtype=np.int64))
        y_t=torch.from_numpy(np.ascontiguousarray(evidence.y,dtype=np.int64))
        phase="parity"
        torch.manual_seed(0)
        parity_model=SG.rebuild(base)
        counts["parity_attempts"]+=1
        parity_diff,parity_bound=SG.seq_parity(parity_model,base,counted_forward,evidence.x)
        counts["parity_returns"]+=1
        del parity_model
        fitted=[]
        phase="fit"
        for lr in LR_VALUES:
            due()
            entry={"index":counts["fit_calls_attempted"],"lr":lr,"checkpoints":list(STEPS),
                   "seed":0,"train_rows":65,"mutable_coordinates":257}
            C.json_event(events,{"event":"adam_fit_intent",**entry})
            counts["fit_calls_attempted"]+=1;t0=time.monotonic()
            snapshots=SG.adam_checkpoints(base,x_t,y_t,trainable=sorted(EDIT_NAMES),lr=lr,
                    checkpoints=STEPS,seed=0,masks=masks,device="cpu")
            elapsed=time.monotonic()-t0;counts["fit_calls_returned"]+=1
            C.json_event(events,{"event":"adam_trajectory_return",**entry,
                "elapsed_s":elapsed,"gradient_steps_from_unchanged_control_flow":300,
                "optimizer_steps_from_unchanged_control_flow":300,
                "train_loss_forwards_from_unchanged_control_flow":304,
                "per_step_runtime_hook":False})
            C.need([int(v[0]) for v in snapshots]==list(STEPS),"fixed returned checkpoint sequence")
            for step,params,loss in snapshots:
                due();changed=inspect(params)
                C.need(math.isfinite(loss),"finite training loss")
                tag=f"adam_lr{lr:g}_step{step}"
                C.need(tag not in registry,"unique Adam arm")
                registry[tag]=params;counts["adam_snapshots_returned"]+=1
                fitted_item={"tag":tag,"lr":lr,"steps":int(step),"train_loss":float(loss),
                    "changed_coordinates":changed,"canonical_sha256":params_sha256(params),
                    "trajectory_elapsed_seconds":elapsed,
                    "coordinate_archive":save_coordinates(tag,params)}
                fitted.append(fitted_item)
                C.create_json(out/(tag+".fit.json"),fitted_item)
            C.json_event(events,{"event":"adam_snapshots_persisted",**entry,
                "snapshots":4,"elapsed_s_since_fit_return":time.monotonic()-t0-elapsed})
        C.need(counts["fit_calls_returned"]==2 and counts["adam_snapshots_returned"]==8,
               "fixed fit budget")
        base_identity["after_fit"]=params_sha256(base)
        C.need(base_identity["after_fit"]==C.PARENT_SHA,"parent mutated by fit")
        # Test labels are first reconstructed after both fixed trajectories return.
        # Their public input grammar and prior full/base readout were already known.
        due();new,old=test_rows(raw,instance.private)
        C.need(len(new["x"])==2568 and len(old["x"])==1000,"fixed test sizes")
        phase="test_base";current_tag="base"
        base_pred={name:predict(counted_forward,base,arrays["x"],1024)
                   for name,arrays in (("new",new),("old",old))}
        predictions={"base_new":base_pred["new"].astype(np.int8),
                     "base_old":base_pred["old"].astype(np.int8)}
        def readout_cached(params,tag):
            nonlocal current_tag,phase
            due();current_tag=tag;phase="test_"+tag
            pred={}
            for name,arrays in (("new",new),("old",old)):
                pred[name]=predict(counted_forward,params,arrays["x"],1024)
                C.need(np.all((0<=pred[name])&(pred[name]<7)),"prediction range")
                predictions[tag+"_"+name]=pred[name].astype(np.int8)
            result={name:K.part_summary(np.asarray(arrays["y"]),base_pred[name],pred[name])
                    for name,arrays in (("new",new),("old",old))}
            ynew=np.asarray(new["y"])
            result["new_by_construction"]={name:K.part_summary(ynew[mask],
                 base_pred["new"][mask],pred["new"][mask]) if mask.any() else {"n":0}
                 for name,mask in K.construction_masks(np.asarray(new["x"])).items()}
            result["gain_points"]=100*result["new"]["delta"]
            result["clean_points"]=100*result["old"]["delta"]
            result["joint_points"]=result["gain_points"]+result["clean_points"]
            return result
        factorial=[]
        for bits in ARMS:
            due()
            params={name:(child[name] if name in EDIT_NAMES and
                         bits[EDIT_NAMES.index(name)]=="1" else a) for name,a in base.items()}
            tag="factorial_"+bits;registry[tag]=params
            changed=inspect(params)
            counts["coordinate_arms_created"]+=1
            identity=params_sha256(params)
            if bits=="000":
                C.need(identity==C.PARENT_SHA,"identity arm")
                reading={name:K.part_summary(np.asarray(arrays["y"]),base_pred[name],base_pred[name])
                         for name,arrays in (("new",new),("old",old))}
                reading.update(gain_points=0.0,clean_points=0.0,joint_points=0.0)
            else:reading=readout_cached(params,tag)
            if bits=="111":
                C.need(identity==C.CHILD_SHA and reading==previous["readout"],
                       "full edit and complete original readout must reproduce")
            record={"bits_EHB":bits,"tag":tag,"changed_coordinates":changed,
                    "canonical_sha256":identity,"readout":reading,
                    "coordinate_archive":save_coordinates(tag,params)}
            factorial.append(record);counts["coordinate_arms_evaluated"]+=1
            completed_arms.append(tag)
            C.create_json(out/(tag+".json"),record)
        adam_results=[]
        for item in fitted:
            due();tag=item["tag"];params=registry[tag]
            reading=readout_cached(params,tag)
            record={**item,"readout":reading}
            adam_results.append(record);counts["adam_snapshots_evaluated"]+=1
            completed_arms.append(tag)
            C.create_json(out/(tag+".json"),record)
        C.need(counts["numpy_forward_attempts"]==counts["numpy_forward_returns"]==66 and
               counts["numpy_forward_rows"]==57218,"exact NumPy forward ledger")
        C.need(counts["coordinate_arms_evaluated"]==8 and
               counts["adam_snapshots_evaluated"]==8 and len(completed_arms)==16 and
               counts["coordinate_archives_saved"]==16,"complete predeclared arms")
        from fractions import Fraction
        contrasts={}
        table={x["bits_EHB"]:x["readout"] for x in factorial}
        for part,denom in (("new",2568),("old",1000)):
            correct={bits:Fraction(round(table[bits][part]["em_child"]*denom),denom) for bits in ARMS}
            contrasts[part]={}
            for selected in ((0,),(1,),(2,),(0,1),(0,2),(1,2),(0,1,2)):
                total=Fraction(0,1)
                for bits in ARMS:
                    sign=(-1)**sum(bits[j]=="0" for j in selected)
                    total+=sign*correct[bits]
                value=total/Fraction(2**(3-len(selected)),1)
                contrasts[part]["".join("EHB"[j] for j in selected)]={
                    "numerator":value.numerator,"denominator":value.denominator,
                    "probability_difference":float(value),"percentage_points":100*float(value)}
        due()
        path=out/"predictions.npz"
        with path.open("xb") as f:
            np.savez(f,**predictions);f.flush();os.fsync(f.fileno())
        counts["prediction_archives_saved"]+=1
        base_identity["after_readout"]=params_sha256(base)
        C.need(base_identity["after_readout"]==C.PARENT_SHA,"parent mutated by readout")
        _,_,after=C.verify_inputs(c["input_freeze"])
        C.need(before==after,"all input bytes retained")
        C.source_verify(c["source_freeze"]);C.fsync_dir(out);due()
        summary={"schema":"hepta.weightcode.scan.factorial-adam-result.v1","status":"completed",
          "execution_id":c["execution_id"],"science_key":c["science_key"],
          "config":config_desc,"source_freeze":c["source_freeze"],"input_freeze":c["input_freeze"],
          "final_review":c["final_review"],"all_fixed_arms_completed":True,
          "reference_child_sha256":C.CHILD_SHA,"parent_integrity":base_identity,
          "input_files_preserved":len(after),"counts":counts,"forward_events":forwarded,
          "parity":{"max_abs_logit_diff":parity_diff,"bound":parity_bound,
                    "official_float32_parity_rule":True},
          "environment":{"python":sys.version,"numpy":np.__version__,"torch":torch.__version__,
                    "torch_threads":torch.get_num_threads(),"torch_interop_threads":torch.get_num_interop_threads()},
          "factorial":factorial,"adam":adam_results,"factorial_contrasts":contrasts,
          "fit_control_flow_counts":{"completed_trajectories":2,"gradient_backward_steps":600,
              "optimizer_updates":600,"train_loss_forwards":608,"parity_torch_forwards":1,
              "basis":"fixed unchanged SG.adam_checkpoints source and two successful returns",
              "per_step_runtime_hook":False,"new_LLM_calls":0,"new_program_searches":0},
          "primary_reference":{"tag":"adam_lr0.001_step300","predeclared":True},
          "selection":{"test_based_selection":False,"selected_winner":None,
              "secondary_arms":"all eight fixed checkpoints disclosed; two dependent trajectories, not eight seeds"},
          "comparability":{"same_parent":True,"same_257_mutable_coordinates":True,
              "same_supervised_experience_rows":65,"input_exposure_matched":False,
              "compute_matched":False,"editor_grammar_output_calibration_retained":True,
              "scope":"post-publication mechanistic ablation and parameter-matched Adam reference on this fixed session",
              "prospective_unseen_generalization_claimed":False,"Hepta_profit_or_NDU_claimed":False},
          "prediction_archive":{"file":C.file_desc(path),"canonical_sha256":params_sha256(predictions),
                                "dtype":"int8","contains_test_predictions":True},
          "elapsed_before_result_fsync_s":time.monotonic()-started}
        result_desc=C.create_json(out/"RESULT.json",summary);due()
    except BaseException as e:
        failure={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
    finally:
        events.flush();os.fsync(events.fileno());events.close()
    terminal={"schema":"hepta.weightcode.scan.factorial-worker-terminal.v1",
        "status":"completed" if failure is None else "failed","failure":failure,
        "counts":counts,"completed_arms":completed_arms,
        "count_semantics":{
            "attempt_counters":"intent recorded before invocation; not successful completion",
            "return_counters":"successful function returns; interrupted in-flight work is unknown",
            "numpy_forward_rows":"rows from successful NumPy returns only",
            "adam_snapshots_returned":"returned snapshots individually inspected and registered",
            "saved_and_evaluated_counters":"completed operations only",
            "failure_scope":"mixed attempts and completed counts, not a complete failed-run cost",
            "completed_trajectory_steps":"source-inferred from durable adam_trajectory_return events; no per-step hook"},
        "result":result_desc,"parent_integrity":base_identity,
        "elapsed_before_terminal_fsync_s":time.monotonic()-started}
    C.create_json(out/"WORKER_TERMINAL.json",terminal)
    C.need(time.monotonic()<=args.deadline,"terminal fsync within absolute deadline")
    return 0 if failure is None else 1

if __name__=="__main__":
    raise SystemExit(main())
