"""One fixed three-cell numerical addendum; all test decode follows the training seal."""
from __future__ import annotations
import argparse, hashlib, json, math, os, pathlib, signal, sys, time, traceback, zipfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import once_common as C
import factorial_core as F
from contrast_counts import contrast

def old_readout(K,tests,base_pred,pred):
    r={split:K.part_summary(tests[split]["y"],base_pred[split],pred[split])
       for split in ("new","old")}
    r["new_by_construction"]={
        k:K.part_summary(tests["new"]["y"][m],base_pred["new"][m],pred["new"][m])
          if m.any() else {"n":0}
        for k,m in K.construction_masks(tests["new"]["x"]).items()}
    r["gain_points"]=100*r["new"]["delta"]
    r["clean_points"]=100*r["old"]["delta"]
    r["joint_points"]=r["gain_points"]+r["clean_points"]
    return r

def main():
    started=time.monotonic()
    ap=argparse.ArgumentParser()
    ap.add_argument("--config",required=True)
    ap.add_argument("--config-sha256",required=True)
    ap.add_argument("--deadline",type=float,required=True)
    args=ap.parse_args()
    C.need(math.isfinite(args.deadline) and 0<args.deadline-started<=C.SUCCESS_S,
           "absolute worker deadline")
    def stop(signum,frame): raise TimeoutError("WORKER_SIGNAL_"+str(signum))
    for sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGINT,signal.SIGXCPU):
        signal.signal(sig,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,args.deadline-time.monotonic()))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,
        {signal.SIGALRM,signal.SIGTERM,signal.SIGINT,signal.SIGXCPU})
    c,config_desc,review=C.config_load(args.config,args.config_sha256)
    C.runtime_verify(c)
    root=pathlib.Path(c["execution_root"])
    C.need(root.is_dir() and (root/"OWNER_INTENT.json").is_file(),"owned execution root")
    out=root/"outputs";out.mkdir(mode=0o700,exist_ok=False);C.fsync_dir(root)
    events=(out/"EVENTS.jsonl").open("x",encoding="utf8")
    counts=F.new_counts()
    io={"npz_archives_saved":0,"npz_explicit_open_attempts":0,"npz_explicit_open_returns":0,
        "npz_arrays_explicitly_decoded":0,"gold_loader_attempts":0,"gold_loader_returns":0,
        "old_primary_weight_reconstructions":0,"new_teacher_forwards":0,"new_test_builder_calls":0,
        "official_instance_load_attempts":0,"official_instance_load_returns":0,
        "integer_scored_arrays":0,"integer_scored_rows":0,"integer_scored_token_positions":0}
    phase="identity"
    failure=None;result_desc=None;written=[];private_cache={}
    def due(): C.need(time.monotonic()<args.deadline,"absolute scientific deadline")
    def event(item):
        C.json_event(events,{"phase":phase,"elapsed_s":time.monotonic()-started,**item})
    def save_json(name,obj):
        due();C.need("/" not in name and name not in (".",".."),"output JSON basename")
        d=C.create_json(out/(name+".json"),obj);written.append(d);return d
    def output_limit():
        rows=[C.file_desc(p) for p in out.iterdir() if p.is_file()]
        C.need(sum(x["bytes"] for x in rows)<=C.MAX_OUTPUT and len(rows)<=512,"output byte/count cap")
    def save_arrays(name,arrays):
        due();C.need("/" not in name and name not in (".",".."),"output NPZ basename")
        C.need(all(not v.dtype.hasobject for v in arrays.values()) and
               sum(v.nbytes for v in arrays.values())<=8*1024**2,"bounded numeric arrays")
        p=out/(name+".npz")
        with p.open("xb") as h:
            os.fchmod(h.fileno(),0o600);np.savez(h,**arrays);h.flush();os.fsync(h.fileno())
        C.fsync_dir(out);d=C.file_desc(p);C.need(d["bytes"]<=9*1024**2,"NPZ byte cap")
        io["npz_archives_saved"]+=1
        d={**d,"canonical_sha256":canonical(arrays),"arrays":{
            k:{"shape":list(v.shape),"dtype":v.dtype.str,"bytes":int(v.nbytes)}
            for k,v in arrays.items()}}
        written.append(d);output_limit()
        if name=="new_predictions":
            C.need("new_predictions" not in private_cache,"single prediction persistence")
            private_cache["new_predictions"]={k:v for k,v in arrays.items()}
        return d
    def load_subset(desc,names,all_members,max_inflated):
        due();C.check_desc(desc)
        with zipfile.ZipFile(desc["path"]) as z:
            zi=z.infolist()
            C.need(len(zi)==len(all_members) and {i.filename for i in zi}==
                   {k+".npy" for k in all_members},"fixed safe NPZ namespace")
            C.need(all(not i.flag_bits&1 and i.compress_type in
                       (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) for i in zi)
                   and sum(i.file_size for i in zi)<=max_inflated,"NPZ inflation cap")
        io["npz_explicit_open_attempts"]+=1
        with np.load(desc["path"],allow_pickle=False) as a:
            C.need(set(a.files)==set(all_members),"NPZ array names")
            result={}
            for k in names:
                result[k]=np.array(a[k],copy=True)
                io["npz_arrays_explicitly_decoded"]+=1
                C.need(not result[k].dtype.hasobject,"no object arrays")
        io["npz_explicit_open_returns"]+=1
        return result
    def integer_score(y,pred):
        C.need(y.shape==pred.shape and np.issubdtype(pred.dtype,np.integer)
               and np.all((0<=pred)&(pred<7)),"integer prediction score input")
        mask=y!=-1;eq=pred==y
        correct=int(np.count_nonzero(np.all(eq|~mask,axis=1)))
        token_correct=int(np.count_nonzero(eq&mask));token_n=int(np.count_nonzero(mask))
        io["integer_scored_arrays"]+=1;io["integer_scored_rows"]+=len(y)
        io["integer_scored_token_positions"]+=token_n
        return {"correct":correct,"rows":len(y),"tokens_correct":token_correct,"tokens":token_n}
    try:
        frozen,roles,before=C.verify_inputs(c["input_freeze"])
        plan,saved,before_saved=C.verify_saved_inputs(c["saved_inputs"])
        C.need(frozen["layout"]==c["layout"] and plan["original_input_count"]==355,
               "original layout/count")
        prior=C.read_bound(saved["prior_result"])
        old_owner=C.read_bound(saved["prior_owner_terminal"])
        old_worker=C.read_bound(saved["prior_worker_terminal"])
        old_config=C.read_bound(saved["prior_config"])
        C.need(prior["status"]=="completed" and prior["all_fixed_arms_completed"] is True
               and prior["primary_reference"]=={"tag":"adam_lr0.001_step300","predeclared":True},
               "original successful primary cell")
        C.need(old_owner["status"]=="completed" and old_owner["failure"] is None and
               old_owner["worker_first_observed_returncode"]==0 and
               old_owner["cleanup"]["worker_reaped"] is True and
               old_owner["cleanup"]["worker_returncode"]==0 and
               old_worker["status"]=="completed" and old_worker["failure"] is None,
               "preserve original actual terminal chain")
        for key in ("python_version","python_executable","python_binary","numpy_version",
                    "torch_version","layout","resources","parent_canonical_sha256","forward_sha256"):
            C.need(old_config[key]==c[key],"old-cell execution comparability: "+key)
        C.need(prior["environment"]["python"]==sys.version and
               prior["environment"]["numpy"]==c["numpy_version"] and
               prior["environment"]["torch"]==c["torch_version"] and
               prior["environment"]["torch_threads"]==4 and
               prior["environment"]["torch_interop_threads"]==1,"old actual environment")
        primary=[x for x in prior["adam"] if x["tag"]=="adam_lr0.001_step300"]
        C.need(len(primary)==1,"single inherited primary record");primary=primary[0]
        C.need(primary["lr"]==.001 and primary["steps"]==300 and primary["seed"]==0,
               "original predeclared primary configuration")
        phase="numeric_import"
        sys.path.insert(0,c["layout"]["repository_root"])
        import numpy as np
        import torch
        from weightcode.baselines.instance_io import load_instance
        from weightcode.common.identity import params_sha256 as canonical
        from weightcode.baselines.fit import seqgrad as SG
        from weightcode.models import transformer as T
        from weightcode.evalkit import scanskill as K
        from weightcode.evalkit.patch_check import predict
        C.need(np.__version__==c["numpy_version"] and torch.__version__==c["torch_version"],
               "same original numerical library versions")
        torch.set_num_threads(4);torch.set_num_interop_threads(1)
        C.need(torch.get_num_threads()==4 and torch.get_num_interop_threads()==1,"thread profile")
        inst=pathlib.Path(c["layout"]["hf_root"])/"weights/instances/ncc5c260f"
        C.need(roles["base_npz"]["path"]==str(inst/"model.npz") and
               roles["forward"]["path"]==str(inst/"forward.py") and
               roles["forward"]["sha256"]==C.FORWARD_SHA,"original model paths")
        io["official_instance_load_attempts"]+=1;instance=load_instance(inst)
        io["official_instance_load_returns"]+=1;base=instance.params
        C.need(canonical(base)==C.PARENT_SHA and canonical(instance.evidence)==C.EXPERIENCE_SHA,
               "original parent and65 evidence")
        for v in base.values():v.flags.writeable=False
        phase="saved_training_decode"
        teacher=load_subset(saved["teacher_dataset"],["x","y","source_kind"],
            ["x","y","supervised_mask","source_kind","old_parent_argmax","jump_reference_x",
             "jump_reference_parent_argmax","jump_reference_class"],16*1024**2)
        schedules=load_subset(saved["batch_schedule"],
            ["permutation_0","permutation_1","batch_row_indices"],
            ["permutation_0","permutation_1","batch_row_indices"],512*1024)
        evidence_x=np.concatenate([instance.evidence["x_prim"],instance.evidence["x_old"]])
        evidence_y=np.concatenate([instance.evidence["y_prim"],instance.evidence["y_old"]])
        C.need(np.array_equal(teacher["x"][14167:],evidence_x) and
               np.array_equal(teacher["y"][14167:],evidence_y),"same65 official gold tail")
        for d in (teacher,schedules):
            for v in d.values():v.flags.writeable=False
        coords=load_subset(saved["prior_primary_coordinates"],
            ["tok_emb_jump","head_jump","bias_jump"],["tok_emb_jump","head_jump","bias_jump"],4096)
        old_params={k:np.array(v,copy=True) for k,v in base.items()}
        C.need(coords["tok_emb_jump"].shape==coords["head_jump"].shape==(128,) and
               coords["bias_jump"].shape==(1,) and
               all(v.dtype==np.float32 and np.isfinite(v).all() for v in coords.values()),
               "old257 coordinate identity")
        old_params["tok_emb.weight"][7,:]=coords["tok_emb_jump"]
        old_params["head.weight"][3,:]=coords["head_jump"];old_params["head.bias"][3]=coords["bias_jump"][0]
        io["old_primary_weight_reconstructions"]+=1
        C.need(canonical(old_params)==primary["canonical_sha256"],"inherited actual primary weights")
        del old_params,coords
        phase="three_fixed_trajectories"
        registry,fits,seal=F.run_three_cells(np,torch,SG,T,base,teacher,schedules,instance.forward,
                                            canonical,save_arrays,save_json,event,due,counts)
        phase="saved_gold_after_all_choices_sealed"
        saved_base={};tests_cache={};inherited={}
        def load_gold(observed_seal):
            io["gold_loader_attempts"]+=1
            C.need(io["gold_loader_attempts"]==1 and observed_seal==seal and
                   counts["snapshots_persisted"]==12 and counts["trajectories_returned"]==3,
                   "one saved gold load after durable full seal")
            C.check_desc(seal)
            z=load_subset(saved["gold_mask_order"],
                ["x","y","idx","part","n_cmd","n_act","supervised_mask"],
                ["x","y","idx","part","n_cmd","n_act","supervised_mask"],4*1024**2)
            mask=z.pop("supervised_mask")
            C.need(canonical(z)==C.TEST_SHA,"same original sealed test arrays")
            C.need(z["x"].shape==z["y"].shape==(3568,59) and
                   all(v.dtype==np.int64 for v in z.values()) and
                   all(z[k].shape==(3568,) for k in ("idx","part","n_cmd","n_act")),"sealed layout")
            C.need(np.all(z["part"][:2568]==1) and np.all(z["part"][2568:]==2),
                   "original test_rows exact contiguous part order")
            tests={"new":{k:v[:2568] for k,v in z.items()},
                   "old":{k:v[2568:] for k,v in z.items()}}
            C.need(mask.dtype==np.bool_ and np.array_equal(mask,z["y"]!=-1),"saved supervised mask")
            for split,n in (("new",2568),("old",1000)):
                d=tests[split]
                C.need(len(d["x"])==n and np.all(np.diff(d["idx"])>0) and
                       np.array_equal(d["y"]!=-1,d["x"]==SG.S.OUT) and
                       np.all((d["y"]!=-1).sum(1)==48),"official order and48 OUT tokens")
                for v in d.values():v.flags.writeable=False
            tags=["base","published_child"]+[
                "adam_lr"+lr+"_step"+str(step) for lr in ("0.001","0.01") for step in (10,30,100,300)]
            all_keys=[tag+"_"+part for tag in tags for part in ("new","old")]
            wanted=[tag+"_"+part for tag in ("base","published_child","adam_lr0.001_step300")
                    for part in ("new","old")]
            p=load_subset(saved["prior_predictions"],wanted,all_keys,3*1024**2)
            for tag in ("base","published_child","adam_lr0.001_step300"):
                inherited[tag]={split:p[tag+"_"+split] for split in ("new","old")}
                for split,n in (("new",2568),("old",1000)):
                    v=inherited[tag][split]
                    C.need(v.dtype==np.int8 and v.shape==(n,59) and np.all((0<=v)&(v<7)),
                           "old saved prediction original integer layout")
                    v.flags.writeable=False
            saved_base.update(inherited["base"]);tests_cache.update(tests)
            io["gold_loader_returns"]+=1
            event({"event":"saved_gold_return","seal_sha256":seal["sha256"],
                   "gold_bytes_sha256":saved["gold_mask_order"]["sha256"],"test_builder_calls":0})
            return tests
        result=F.score_sealed(np,SG,K,predict,instance.forward,registry,fits,seal,load_gold,
                              saved_base,save_arrays,save_json,due,counts)
        phase="saved_inherited_cell_and_integer_contrasts"
        inherited_exact={};prior_expected={"base":prior["base"],
            "published_child":prior["published_child"],"adam_lr0.001_step300":primary["readout"]}
        for tag,p in inherited.items():
            r=old_readout(K,tests_cache,saved_base,p)
            C.need(r==prior_expected[tag],"old saved complete readout remains exact: "+tag)
            inherited_exact[tag]={split:integer_score(tests_cache[split]["y"],p[split])
                                  for split in ("new","old")}
        new_exact={}
        for fit in fits:
            tag=fit["tag"];new_exact[tag]={}
            for split in ("new","old"):
                p=private_cache["new_predictions"][tag+"_"+split]
                new_exact[tag][split]=integer_score(tests_cache[split]["y"],p)
                n=new_exact[tag][split]["rows"];k=new_exact[tag][split]["correct"]
                rr=next(x for x in result["new_arms"] if x["tag"]==tag)["readout"][split]
                C.need(k/n==rr["em_child"],"independent integer EM agrees with official readout")
        tables={}
        map_cells={"E0_O0":"E0_O0_gold_fold_forward_step300",
                   "E1_O1":"E1_O1_teacher_reverse_step300","E0_O1":"E0_O1_gold_fold_reverse_step300"}
        for split,n in (("new",2568),("old",1000)):
            table={cell:new_exact[tag][split]["correct"] for cell,tag in map_cells.items()}
            table["E1_O0"]=inherited_exact["adam_lr0.001_step300"][split]["correct"]
            tables[split]=contrast(table,n)
        arithmetic=save_json("INTEGER_COUNTS_AND_CONTRASTS",{
            "inherited":inherited_exact,"new_snapshots":new_exact,"step300_factorial":tables,
            "inherited_primary_model_recomputed":False,"training_example_multiset_matched_at_step300":True,
            "prefix_curves_not_same_multiset":True,"test_selected_winner":None})
        C.need(io["npz_archives_saved"]==20 and io["gold_loader_returns"]==1 and
               io["npz_explicit_open_attempts"]==io["npz_explicit_open_returns"]==5 and
               io["npz_arrays_explicitly_decoded"]==22 and io["old_primary_weight_reconstructions"]==1
               and io["integer_scored_arrays"]==30 and io["integer_scored_rows"]==53520 and
               io["integer_scored_token_positions"]==2568960,"complete additional saved-data accounting")
        C.need(canonical(base)==C.PARENT_SHA,"original parent after training/readout")
        _,_,after=C.verify_inputs(c["input_freeze"])
        _,_,after_saved=C.verify_saved_inputs(c["saved_inputs"])
        C.need(before==after and before_saved==after_saved,"all original and saved bytes preserved")
        C.source_verify(c["source_freeze"]);due();output_limit()
        result.update({"schema":"hepta.scan-exposure-order.result.v1","status":"completed",
          "execution_id":C.KEY,"science_key":C.KEY,"config":config_desc,
          "source_freeze":c["source_freeze"],"input_freeze":c["input_freeze"],
          "saved_inputs":c["saved_inputs"],"final_review":c["final_review"],
          "original_files_preserved":355,"additional_saved_files_preserved":len(after_saved),
          "parent_canonical_before_after":C.PARENT_SHA,"all_three_new_cells_completed":True,
          "old_primary_exact_saved_readout_matches":True,"old_primary_weights_identity_matches":True,
          "inherited_primary_result_sha256":C.PRIOR_RESULT_SHA,"additional_counts":io,
          "integer_contrast_artifact":arithmetic,
          "factorial_step300":tables,"learning_rate":.001,"selected_winner":None,
          "runtime":{"python":sys.version,"numpy":np.__version__,"torch":torch.__version__,
                     "torch_threads":torch.get_num_threads(),"torch_interop_threads":torch.get_num_interop_threads()},
          "work_accounting":{"torch_model_forwards":913,"torch_model_rows":59345,
             "parity_torch_forward_basis":"one successful unchanged SG.seq_parity call",
             "numpy_internal_chunk_basis":"source CHUNK512 and successful returned row counts",
             "model_constructor_rng_draws":None,"model_constructor_rng_cost_not_zero":True,
             "new_schedule_rng_calls":0,"new_test_builder_calls":0,"new_teacher_forwards":0,
             "official_instance_internal_NPZ_and_import_operations_not_all_instrumented":True},
          "interpretation":{"primary_step":300,"post_publication_session":True,
             "E_changes_input_support_label_source_and_gold_weighting":True,
             "O_preserves_all300_batches_and_within_batch_order":True,
             "O_prefix_exposure_multisets_equal":False,
             "all_information_or_full_compute_matched":False,
             "system_determinism_proven":False,"prospective_unseen_generalization":False,
             "gradient_global_optimality_or_financial_NDU_claim":False},
          "elapsed_before_result_fsync_s":time.monotonic()-started})
        result_desc=save_json("RESULT",result);due()
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),
                 "phase":phase,"no_automatic_retry":True}
    finally:
        events.flush();os.fsync(events.fileno());events.close()
    terminal={"schema":"hepta.scan-exposure-order.worker-terminal.v1",
              "status":"completed" if failure is None else "failed","execution_id":C.KEY,
              "result":result_desc,"failure":failure,"counts":counts,"additional_counts":io,
              "failed_prefix_counts_are_completed_lower_bounds":failure is not None,
              "elapsed_before_terminal_fsync_s":time.monotonic()-started}
    C.create_json(out/"WORKER_TERMINAL.json",terminal)
    output_limit()
    if failure is None:due()
    signal.setitimer(signal.ITIMER_REAL,0)
    return 0 if failure is None else 1

if __name__=="__main__":
    raise SystemExit(main())
