"""One bounded joint video-bias event; original runtime/model/codec/96 gates unchanged."""
import argparse, gc, hashlib, io, json, math, os, resource, signal, stat, struct
import subprocess, sys, time, traceback, types, zipfile
from pathlib import Path
from fractions import Fraction as F
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-bias-joint-v1")
OLD_ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-common-theta-family-v1")
SCHEMA="video-bias-joint-event-execution.v1"
SEED_REFERENCE="e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1"
CAPS={"baseline_head":152,"baseline_emit":152,"archive_video_decode":152,
      "candidate_probe_head":152,"candidate_probe_emit":152,"candidate_probe_decode":152,
      "proposal_private_tanh":144,"proposal_GEMM":1,"LP_child":0}
COUNTS={k:{"entered":0,"returned":0} for k in CAPS}
def need(ok,why):
    if not ok: raise ValueError(why)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
def parse(raw):
    def unique(items):
        out={}
        for k,v in items:
            need(k not in out,"duplicate JSON key");out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def pair(x): return [str(x.numerator),str(x.denominator)]
def fraction(x): return F(int(x[0]),int(x[1]))
def regular(path,cap):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path and ".." not in path.parts,"canonical ordinary file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"bounded complete regular file")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(a)==stamp(b) and len(raw)==a.st_size,"stable full bytes")
    return raw
def pin_read(pin,cap=8388608):
    raw=regular(pin["path"],cap)
    need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"full frozen input pin")
    return raw
def library(name,raw,path):
    need(name not in sys.modules,"fresh imported library "+name)
    m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,m.__file__,"exec"),m.__dict__)
    return m
def observed(runtime,key,fn,*args):
    runtime.check();row=COUNTS[key];row["entered"]+=1
    need(row["entered"]<=CAPS[key],"fixed operation cap "+key)
    runtime.progress["head_event_calls"]=COUNTS
    value=fn(*args);row["returned"]+=1
    return value
def same_wrapper(model,media,torch):
    need(model.training is True and not model.static and
         all(p.requires_grad==(name not in media.POLICY_NAMES) for name,p in model.weights.items()),
         "same actual I/E/F100 wrapper; parameter byte freeze does not alter requires_grad")
    need(torch.is_inference_mode_enabled(),"same actual inference-mode evaluation")
def load_originals(spec,runtime,R):
    need(sys.version_info[:3]==(3,12,3) and sys.implementation.name=="cpython" and sys.byteorder=="little","fixed Python")
    executable=Path(spec["python"]["path"]).resolve(strict=True)
    need(Path(sys.executable).resolve(strict=True)==executable,"actual fixed interpreter")
    runtime.read_pin(dict(spec["python"],path=str(executable)))
    expected=set(n+".py" for n in R.LOAD_ORDER)|{"run_common_theta.py","solve_common_targets.py"}
    need(set(spec["sources"])==expected,"all21 original sources closed")
    bodies={}
    for name,pin in spec["sources"].items():
        need(Path(pin["path"])==OLD_ROOT/"source"/name,"unaltered original source location")
        bodies[name]=runtime.read_pin(pin)
    import torch
    need(torch.__version__=="2.14.1+cpu","same Torch CPU build")
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
    modules={"torch":torch}
    for name in R.LOAD_ORDER:
        modules[name]=library(name,bodies[name+".py"],spec["sources"][name+".py"]["path"])
    return modules

def unpack_archive(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        need(len(names)==len(set(names))==78 and sum(x.file_size for x in infos)<=2<<20
             and all(x.compress_type==zipfile.ZIP_STORED and 0<=x.file_size<=2<<20 for x in infos),
             "complete bounded original78-member canonical ZIP")
        record=parse(z.read("TREE.json"))
        need(record["schema"]=="neural-media-actual-tree-text-initial-memory-v1" and
             record["payloads_fully_saved"] is True and len(record["payloads"])==76
             and len(record["payload_storage"])==76,"original complete actual tree")
        members={}
        for i,(payload,pin) in enumerate(zip(record["payloads"],record["payload_storage"])):
            mode=("text","image","audio","video").index(payload["mode"])
            name="media/"+format(i,"03d")+"."+("txt","png","wav","avi")[mode]
            body=z.read(name)
            need(pin["name"]==name and pin["bytes"]==payload["bytes"]==len(body)
                 and pin["sha256"]==payload["sha256"]==sha(body),"every original media member pin and CRC")
            members[i]=body
        parse(z.read("CALLS.json"))
        need(set(names)=={"TREE.json","CALLS.json"}|
             {r["name"] for r in record["payload_storage"]},"whole archive exact member set")
    return record,members

def reference_archives(spec,runtime,seed,core):
    current=parse(runtime.read_pin(spec["current_zero_reference"]["result"]))
    manifest=parse(runtime.read_pin(spec["current_zero_reference"]["manifest"]))
    need(current["status"]=="complete" and current["exit_code"]==0 and current["error"] is None
         and manifest["functional_complete"] and manifest["original_exit_code"]==0,
         "actual completed current nine-role reference")
    rp=manifest["result"]
    need((rp["bytes"],rp["sha256"])==(spec["current_zero_reference"]["result"]["bytes"],
         spec["current_zero_reference"]["result"]["sha256"]),"whole current result manifest binding")
    rows=current["result"]["candidates"]
    need(len(rows)==9,"whole current reference menu retained")
    zeros=[x["summary"] for x in rows[6:]]
    need([x["label"] for x in zeros]==["resource_lambda_1","resource_lambda_1_2","resource_lambda_1_4"],
         "three current analytic-zero roles")
    baseline=zeros[0];identity=lambda r:(r["bytes"],r["sha256"])
    for row in zeros:
        need(row["scientific_eligible"] and row["all_original_96_pass"] and row["counts_membership_eligible"]
             and row["cell_status"]==row["partition_status"]=="UNCHANGED"
             and len(row["actual_original_quality_rows"])==96
             and all(q["available"] and q["passed"] for q in row["actual_original_quality_rows"])
             and row["candidate"]["checkpoint"]["sha256"]==core.SEED
             and row["objectives"]==baseline["objectives"] and row["expected_fees"]==baseline["expected_fees"],
             "current eligible zero controls coincide")
        need(identity(row["assessment"])==identity(spec["seed_assessment"]) and
             len(row["archives"])==len(spec["seed_archives"])==8 and
             all(identity(a)==identity(b) for a,b in zip(row["archives"],spec["seed_archives"])),
             "all current zero assessment and complete ZIP bytes reproduce original frozen seed")
    records=[];media=[]
    for context,pin in enumerate(spec["seed_archives"]):
        record,members=unpack_archive(runtime.read_pin(pin))
        need(record["checkpoint_sha256"]==core.SEED and record["video_id"]==seed["packets"][context]["video_id"],
             "whole current reference context and checkpoint")
        records.append(record);media.append(members)
    runtime.json("CURRENT_REFERENCE.json",dict(schema="one-head-current-zero-reference.v1",
        original_actual_job=spec["current_zero_reference"]["job"],baseline=baseline,
        all3_current_zero_controls_valid=True,all8_archives_exact_identity=True,
        historical_reference_substituted_without_current_reproduction=False))
    return baseline,records,media

def baseline_video(spec,runtime,seed,modules,core,records,media_bytes):
    torch,media,codec=(modules[k] for k in ("torch","neural_media_model","neural_media_codecs"))
    model=media.from_checkpoint(seed["seed_raw"],seed["layout"])
    observations=[];features=[]
    with torch.inference_mode():
        same_wrapper(model,media,torch)
        for context,record in enumerate(records):
            target=seed["packets"][context]["targets"][3]
            need(target[0] and len(target[1])==12288,"actual fixed video target")
            for pid in core.VIDEO_IDS:
                saved=record["payloads"][pid];raw=media_bytes[context][pid]
                need(saved["mode"]=="video" and saved["decoded_valid"] and saved["structural_complete"],"complete original video")
                hraw=bytes.fromhex(saved["model_head_argument_state_f32_hex"])
                need(len(hraw)==64,"whole saved public head argument")
                h=torch.tensor(struct.unpack("<16f",hraw),dtype=torch.float32)
                need(media.tensor_words(h)==hraw,"exact F32 saved head argument")
                sigma=0 if pid==3 else (-1 if pid==58 or (pid not in core.EARLY and (pid-11)%9==0) else 1)
                head=observed(runtime,"baseline_head",model.head,h,3,sigma)
                need(sha(media.tensor_words(head))==saved["head_f32_sha256"],"actual current wrapper head hash equals zero reference")
                emitted=observed(runtime,"baseline_emit",codec.emit,3,head.tolist())
                need(emitted==raw,"actual canonical baseline payload byte equality")
                decoded=observed(runtime,"archive_video_decode",codec.decode,3,raw)
                need(decoded[0] and len(decoded[1])==12288,"actual original integer decoder")
                delta=h.new_tensor([(2*i-15)/240 for i in range(16)])
                private=h if sigma==0 else observed(runtime,"proposal_private_tanh",torch.tanh,h+sigma*delta)
                feature=[float(x) for x in private.tolist()]+[1.0]
                leaf_count=0 if pid in core.EARLY else record["leaves"][pid-3]["count"]
                if pid not in core.EARLY:
                    need(record["leaves"][pid-3]["payload_ids"][3]==pid,"terminal video to actual positive leaf mapping")
                observations.append(dict(context=context,payload_id=pid,early=pid in core.EARLY,
                    h=h,sigma=sigma,features=feature,decoded=list(decoded[1]),target=list(target[1]),
                    raw=raw,leaf_count=leaf_count))
                features.append(feature)
        core.observation_identity(observations)
        X=torch.tensor(features,dtype=torch.float64)
        W=torch.cat((model.weights["head3_w"].detach().double(),
                     model.weights["head3_b"].detach().double().reshape(-1,1)),dim=1)
        chart=observed(runtime,"proposal_GEMM",torch.mm,X,W.T).tolist()
        bias=model.weights["head3_b"].detach().double().tolist()
    digest=hashlib.sha256()
    for row in chart: digest.update(struct.pack("<12288d",*row))
    runtime.json("BASELINE_VIDEO_PROBE.json",dict(schema="head-event-original152-probe.v1",
        calls=COUNTS,actual_all152_head_and_payload_hashes_equal=True,
        original_wrapper=dict(inference_mode=True,model_eval=False,freeze_all_requires_grad=False),
        proposal_chart=dict(shape=[152,12288],dtype="f64le",sha256=digest.hexdigest()),
        features=[dict(context=r["context"],payload_id=r["payload_id"],sigma=r["sigma"],
                       early=r["early"],features_f64=[float(x).hex() for x in r["features"]],
                       raw_sha256=sha(r["raw"]),leaf_count=r["leaf_count"]) for r in observations],
        targets_used_for_training_proposal=True,test_time_policy_claimed=False))
    del X,W,model;gc.collect()
    return observations,chart,bias

def probe_candidate(runtime,modules,core,raw,layout,observations,event):
    torch,media,codec=(modules[k] for k in ("torch","neural_media_model","neural_media_codecs"))
    model=media.from_checkpoint(raw,layout);candidate=[];context_members=[]
    current_context=-1
    def retain(context,complete):
        nonlocal context_members
        if context<0: return
        note=dict(context=context,complete=complete,head_event_calls=COUNTS,
            raw_media_prefix_retained=True,model_calls_are_actual=True)
        members=[("PROBE.json",canonical(note))]+context_members
        runtime.write("probe/"+format(context,"02d")+".zip",modules["common_actual_family"].zip_bytes(members),
                      reserve=not complete)
        context_members=[]
    try:
        with torch.inference_mode():
            same_wrapper(model,media,torch)
            for old in observations:
                context,pid=old["context"],old["payload_id"]
                if context!=current_context:
                    retain(current_context,True);current_context=context
                value=observed(runtime,"candidate_probe_head",model.head,old["h"],3,old["sigma"])
                emitted=observed(runtime,"candidate_probe_emit",codec.emit,3,value.tolist())
                context_members.append(("media/"+format(pid,"03d")+".avi",emitted))
                decoded=observed(runtime,"candidate_probe_decode",codec.decode,3,emitted)
                candidate.append(dict(context=context,payload_id=pid,decoded_valid=decoded[0],
                                      decoded=list(decoded[1]),raw=emitted))
        retain(current_context,True);current_context=-1
    except BaseException:
        try: retain(current_context,False)
        except Exception as failure: runtime.progress["probe_prefix_publication_error"]=repr(failure)
        raise
    finally:
        del model;gc.collect()
    guard=core.verify_video_probe(observations,candidate,event)
    runtime.json("ACTUAL_VIDEO_PROBE_GUARD.json",guard)
    return candidate,guard

def compare_objectives(candidate,baseline):
    results={}
    for name in ("mean","implicit_cubic_q8over9"):
        old,new=baseline["objectives"][name],candidate["objectives"][name]
        need(old is not None and new is not None,"both actual original objectives available")
        lower=fraction(new[0])-fraction(old[1]);upper=fraction(new[1])-fraction(old[0])
        results[name]=dict(difference_interval=[pair(lower),pair(upper)],
                          strictly_positive=lower>0,nondecreasing_proved=lower>=0)
    results["resource"]=dict(expected_fees_before=baseline["expected_fees"],
        expected_fees_after=candidate["expected_fees"],
        exactly_unchanged=candidate["expected_fees"]==baseline["expected_fees"],
        parameter_gradient_structurally_zero=True)
    return results

def single_actual_candidate(runtime,modules,core,seed,row,records,observations,probe,event,baseline):
    family=modules["common_actual_family"];family.configure(runtime)
    # Reuse the first library slot without changing a byte of its evaluator.
    # This label is an internal compatibility alias, never a claim of a mean-arm experiment.
    actual=family.evaluate_candidate(row,seed,modules)
    summary=actual["summary"];after=[]
    for archive in summary["archives"]:
        record,_=unpack_archive(runtime.read_created(archive));after.append(record)
    runtime.progress["actual_family_counts"]=family.COUNTS
    expected={"model_initial":8,"model_advance":64,"model_policy":72,"model_head":608,
              "codec_emit":608,"codec_decode":608,"codec_feedback":608,"codec_quality":608}
    need(family.COUNTS=={k+s:n for k,n in expected.items() for s in ("_entered","_returned")} and
         len(family.SCOPES)==1,"exact one full eight-context original evaluation")
    try:
        guard=core.verify_full_tree_records(records,after,observations,probe,None)
    except ValueError as failure:
        guard=dict(schema="video-head-one-row-full-generation-guard.v1",passed=False,
                   rejection=str(failure),all_original_artifacts_retained=True)
    runtime.json("FULL_ACTUAL_TREE_GUARD.json",guard)
    comparison=compare_objectives(summary,baseline)
    accepted=bool(summary["scientific_eligible"] and summary["all_original_96_pass"] and
        summary["counts_membership_eligible"] and guard["passed"] and
        comparison["mean"]["nondecreasing_proved"] and
        comparison["implicit_cubic_q8over9"]["strictly_positive"] and
        comparison["resource"]["exactly_unchanged"])
    return dict(actual=actual,full_tree_guard=guard,comparison=comparison,
                warm_scientific_accepted=accepted,actual_cold_replay_required=True,
                compatibility_label="mean_lambda_1",compatibility_label_is_objective_arm_claim=False)

def admit_pilot_reference(spec,runtime):
    """Read the completed N6 evidence for comparison only; never adopt its endpoint."""
    pins=spec["pilot_reference"]
    need(set(pins)=={"warm_result","warm_manifest","cold_result","cold_manifest","cold_receipt",
                     "baseline_probe","event_selection"},"exact seven prior pilot objects")
    warm_root=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-event-one-row-v1/actual_one")
    cold_root=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-event-one-row-cold-v1/actual_one")
    paths={"warm_result":warm_root/"RESULT.json","warm_manifest":warm_root/"MANIFEST.json",
        "cold_result":cold_root/"RESULT.json","cold_manifest":cold_root/"MANIFEST.json",
        "cold_receipt":cold_root/"COMPLETE_COLD_RECEIPT.json",
        "baseline_probe":warm_root/"BASELINE_VIDEO_PROBE.json",
        "event_selection":warm_root/"EVENT_SELECTION.json"}
    raw={}
    for name,pin in pins.items():
        need(Path(pin["path"])==paths[name],"fixed actual pilot reference path")
        raw[name]=runtime.read_pin(pin)
    parsed={name:parse(body) for name,body in raw.items()}
    warm,cold=parsed["warm_result"],parsed["cold_result"]
    wm,cm=parsed["warm_manifest"],parsed["cold_manifest"]
    for result,manifest,key in ((warm,wm,"warm_result"),(cold,cm,"cold_result")):
        need(result["status"]=="complete" and result["exit_code"]==0 and result["error"] is None and
             manifest["functional_complete"] and manifest["original_exit_code"]==0,
             "completed real pilot warm and independent cold")
        need(manifest["result"]["bytes"]==pins[key]["bytes"] and
             manifest["result"]["sha256"]==pins[key]["sha256"],"pilot result manifest identity")
    w,c=warm["result"],cold["result"]
    need(w["warm_scientific_accepted"] and w["common_seed_sha256"]==SEED_REFERENCE and
         w["actual"]["summary"]["all_original_96_pass"] and
         c["original96_pass"] and c["complete_cold_byte_equal"] and
         c["actual_new_LP"]==c["new_VJP"]==c["new_event_selection"]==0 and
         c["actual_NDU_comparison"]==w["comparison"],
         "actual completed single-row method reference; no inferred success")
    receipt=parsed["cold_receipt"]
    need(receipt["all16_whole_scientific_payloads_equal"] and
         receipt["original_96_pass"] and receipt["all584_Q32_checked"] and
         len(receipt["comparisons"])==16 and all(r["whole_bytes_equal"] for r in receipt["comparisons"]),
         "real original cold receipt, not an anticipated comparison")
    mf={r["name"]:r for r in cm["files"]}
    need(mf["COMPLETE_COLD_RECEIPT.json"]["sha256"]==pins["cold_receipt"]["sha256"] and
         mf["COMPLETE_COLD_RECEIPT.json"]["bytes"]==pins["cold_receipt"]["bytes"],
         "cold receipt whole-manifest binding")
    wf={r["name"]:r for r in wm["files"]}
    for key,name in (("baseline_probe","BASELINE_VIDEO_PROBE.json"),("event_selection","EVENT_SELECTION.json")):
        need(wf[name]["sha256"]==pins[key]["sha256"] and wf[name]["bytes"]==pins[key]["bytes"],
             "complete prior analytical evidence binding")
    old_interval=w["comparison"]["implicit_cubic_q8over9"]["difference_interval"]
    need(w["comparison"]["implicit_cubic_q8over9"]["strictly_positive"] and
         0<fraction(old_interval[0])<=fraction(old_interval[1]) and
         w["comparison"]["resource"]["exactly_unchanged"],"actual positive reference interval")
    runtime.json("PILOT_REFERENCE.json",dict(schema="joint-bias-completed-N6-reference.v1",
        sources=pins,prior_checkpoint=c["checkpoint"],used_as_new_seed=False,
        prior_NDU_difference_interval=old_interval,large_gain_multiplier=16,
        scientific_feasibility_and_larger_gain_target_reported_separately=True,
        source_and_native_execution_of_N7_not_inferred_from_N6=True))
    return dict(baseline_probe_raw=raw["baseline_probe"],
        scan=parsed["event_selection"]["scan"],old_NDU_interval=old_interval)

def warm(spec,runtime,modules,core,seed,bank_pin):
    baseline,records,media_bytes=reference_archives(spec,runtime,seed,core)
    with runtime.phase("pilot_reference","completed N6 evidence without adopting its checkpoint"):
        pilot=admit_pilot_reference(spec,runtime)
    out=dict(schema="video-bias-joint-event-pilot.v1",status="complete_no_accepted_update",
        common_seed_sha256=core.SEED,original_theta0_sha256=core.ORIGIN,
        bank_admission=bank_pin,actual_current_reference=spec["current_zero_reference"],
        train_contexts=8,heldout_contexts=0,raw_encoder_forwards=0,new_VJP=0,new_LP=0,
        targets_used_only_for_supervised_training_proposal_and_evaluation=True,
        test_time_policy_claimed=False,three_arm_comparison_claimed=False,
        global_optimum_claimed=False,automatic_adoption=False,cold_pass_claimed=False,
        candidate_limit=1,actual_changed_word_limit=1024,minimum_selected_rows=16,
        original96_constraints_unchanged=True,warm_scientific_accepted=False,
        larger_gain_goal=dict(available=False,multiplier=16,
            reference_N6_difference_interval=pilot["old_NDU_interval"],
            separate_from_original96_scientific_feasibility=True))
    with runtime.phase("baseline152","same actual wrapper, all canonical bytes and full F64 chart"):
        observations,chart,bias=baseline_video(spec,runtime,seed,modules,core,records,media_bytes)
    notes=[p for p in runtime.files if p["name"]=="BASELINE_VIDEO_PROBE.json"]
    need(len(notes)==1 and runtime.read_created(notes[0])==pilot["baseline_probe_raw"],
         "actual current baseline152/chart/features exactly match completed N6 thetaF reference")
    with runtime.phase("joint_selection","one finite scan and exact-disjoint greedy from thetaF"):
        selection=core.choose_joint_events(observations,chart,bias,
            seed["seed_raw"],seed["origin_raw"],seed["layout"],runtime.check)
    for name in ("rows_scanned","scalar_observations","nonempty_bias_windows","strict_event_windows"):
        need(selection["scan"][name]==pilot["scan"][name],
             "same original chart and guarded-window opportunities")
    menu=selection.pop("menu");menu_pins=[]
    for block in range(6):
        rows=[event for event in menu if block*2048<=event["pixel"]<(block+1)*2048]
        menu_pins.append(runtime.json("event_menu/"+format(block,"02d")+".json",
            dict(schema="video-bias-joint-frozen-row-menu.v1",pixel_range=[block*2048,(block+1)*2048],
                 rows=rows,global_ranking_frozen_before_any_candidate_forward=True,
                 no_skipped_item_revisited=True)))
    need(sum(1 for event in menu if event["greedy_decision"]=="selected")==selection["selected_count"],
         "whole once-greedy decision menu")
    selection["menu_chunks"]=menu_pins
    out["event_selection"]=runtime.json("EVENT_SELECTION.json",selection)
    del chart,bias,media_bytes,menu;gc.collect()
    if not selection["candidate_available"]:
        out["reason"]="fewer than16 distinct bias rows survived the single frozen scan; no model endpoint tried"
        return out
    try:
        with runtime.phase("joint_checkpoint","one F32 endpoint and complete exact original theta0 radius"):
            candidate_raw,edit=core.write_bias_set(seed["seed_raw"],seed["origin_raw"],
                seed["layout"],selection,runtime.check)
    except ValueError as failure:
        out["reason"]="one actual joint F32 endpoint rejected before candidate model evaluation"
        out["endpoint_rejection"]=str(failure)
        return out
    candidate_layout=dict(seed["layout"],sha256=sha(candidate_raw))
    edit.update(policy_frozen_to_common_seed=True,protected_original_bytes=True,
                common_seed_sha256=core.SEED,original_theta0_sha256=core.ORIGIN)
    checkpoint=runtime.write("checkpoints/head_bias_joint.f32le",candidate_raw)
    layout_pin=runtime.json("checkpoints/head_bias_joint.layout.json",candidate_layout)
    edit_pin=runtime.json("checkpoints/head_bias_joint.edit.json",edit)
    row=dict(label="mean_lambda_1",arm="mean",step="lambda_1",checkpoint=checkpoint,
        layout=layout_pin,edit_file=edit_pin,edit=edit)
    out.update(frozen_single_endpoint=dict(checkpoint=checkpoint,layout=layout_pin,edit=edit_pin),
        selected_rows=selection["selected_count"],compatibility_label_is_objective_arm_claim=False)
    with runtime.phase("probe152","actual joint whole-head bytes, selected-coordinate errors and128 SSE"):
        probe,guard=probe_candidate(runtime,modules,core,candidate_raw,candidate_layout,
                                     observations,selection)
    out["probe_guard"]=guard
    if not guard["passed"]:
        out["reason"]="one actual joint F32/codec probe failed; no row deletion, rescan or retry"
        return out
    with runtime.phase("original96","one complete original eight-context evaluation"):
        actual=single_actual_candidate(runtime,modules,core,seed,row,records,observations,
                                        probe,selection,baseline)
    out.update(actual)
    target=16*fraction(pilot["old_NDU_interval"][1])
    actual_lower=fraction(actual["comparison"]["implicit_cubic_q8over9"]["difference_interval"][0])
    feasible=actual["warm_scientific_accepted"]
    out["larger_gain_goal"]=dict(available=True,multiplier=16,
        reference_N6_difference_interval=pilot["old_NDU_interval"],
        required_actual_NDU_difference_lower=pair(target),
        observed_actual_NDU_difference_lower=pair(actual_lower),
        interval_condition=actual_lower>=target,original_scientific_feasible=feasible,
        met=bool(feasible and actual_lower>=target),
        separate_from_original96_scientific_feasibility=True,
        proposal_score_used_as_actual_gain=False)
    out["status"]="warm_accepted_pending_cold" if feasible else "complete_no_accepted_update"
    out["reason"]=("original96 and actual joint guards passed; larger-gain target reported separately; cold required"
                   if feasible else "actual original96/structure/Q32/objective gate did not accept")
    return out

def publish(runtime,modules,result,status,error,input_sha,code):
    runtime.publishing=True
    signal.setitimer(signal.ITIMER_REAL,max(0.01,runtime.budget["publish_wall"]-(time.monotonic()-START)))
    actual_counts=modules["common_actual_family"].COUNTS if modules else {}
    bank=runtime.progress.get("bank_admission_decode_counts",{})
    calls=dict(probe_and_proposal=COUNTS,full_tree_original=actual_counts,
               bank_decode=bank,all_entered_returned_counts_include_failed_prefix=True)
    decode_entered=bank.get("entered",0)+sum(COUNTS[k]["entered"] for k in
        ("archive_video_decode","candidate_probe_decode"))+actual_counts.get("codec_decode_entered",0)
    decode_returned=bank.get("returned",0)+sum(COUNTS[k]["returned"] for k in
        ("archive_video_decode","candidate_probe_decode"))+actual_counts.get("codec_decode_returned",0)
    model_head_entered=COUNTS["baseline_head"]["entered"]+COUNTS["candidate_probe_head"]["entered"]+actual_counts.get("model_head_entered",0)
    need(decode_entered<=976 and model_head_entered<=912,"whole pilot original operation caps")
    calls.update(total_actual_codec_decode_entered=decode_entered,
        total_actual_codec_decode_returned=decode_returned,total_actual_model_head_entered=model_head_entered,
        new_VJP=0,new_LP=0,raw_encoder_forwards=0,heldout_contexts=0,
        all_parameter_reconstruction_and_integer_scan_CPU_in_shared_cgroup=True)
    runtime.json("ACTUAL_OPERATION_COUNTS.json",calls)
    timing=dict(schema="joint-video-bias-runtime.v1",whole_cgroup_CPU_seconds=runtime.cpu(),
        wall_seconds_since_entry=time.monotonic()-START,process_CPU_seconds=time.process_time(),
        child_rusage_CPU_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+
                                resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
        peak_parent_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        budget=runtime.budget,full_file_read_calls=runtime.read_calls,
        full_file_bytes_read=runtime.input_bytes,phases=runtime.phases,progress=runtime.progress,
        observation_time="before final RESULT/MANIFEST; ROOT must check original terminal H telemetry")
    timing_pin=runtime.json("RUNTIME.json",timing)
    result_pin=runtime.json("RESULT.json",dict(schema=SCHEMA+".result",status=status,exit_code=code,
        input_sha256=input_sha,error=error,result=result,runtime=timing_pin))
    manifest=runtime.json("MANIFEST.json",dict(schema=SCHEMA+".manifest",functional_complete=status=="complete",
        original_exit_code=code,files=list(runtime.files),payload_bytes=runtime.output_bytes,result=result_pin,
        scientific_success_requires_actual_warm_guards_and_separate_cold=True,global_optimum_claimed=False,
        automatic_adoption=False,failed_original_prefix_retention_attempted=True,
        forced_process_termination_may_prevent_final_publication=True))
    print(canonical(dict(status=status,result=result_pin,manifest=manifest)).decode().strip(),flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True);parser.add_argument("--input-sha256",required=True)
    args=parser.parse_args();runtime=None;modules={};result=None;error=None;status="failed";code=1
    def alarm(_signal,_frame): raise RuntimeError("fixed original warm CPU/wall boundary")
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm)
    try:
        need(Path(args.input)==ROOT/"INPUT.json" and Path(__file__).resolve()==ROOT/"source"/"run_joint_bias.py",
             "one new frozen task and entrypoint")
        raw=regular(args.input,262144)
        need(sha(raw)==args.input_sha256,"complete frozen INPUT hash")
        spec=parse(raw)
        need(spec["schema"]==SCHEMA and spec["phase"]=="warm" and Path(spec["task_root"])==ROOT
             and Path(spec["output_root"])==ROOT/"actual_one" and spec["cpu_affinity"]==[5],
             "fixed single warm pilot")
        need(spec["event_plan"]==dict(bias_only=True,minimum_rows=16,maximum_rows=1024,
             finite_pixels=12288,early_video_calls=24,terminal_video_calls=128,
             baseline_video_heads=152,candidate_probe_heads=152,full_candidate_heads=608,
             full_candidate_trees=8,original_quality_gates=96,LP_calls_maximum=0,
             actual_candidates_maximum=1,gradients=0,heldout_contexts=0,raw_encoder_forwards=0,
             early_payload_bytes_must_be_exact=True,all_terminal_SSE_nonincrease=True,
             all_selected_coordinate_errors_nonincrease=True,all_unselected_coordinates_exact=True,
             all_actual_Q32_nondecrease=True,one_positive_probability_Q32_strict=True,
             original_radius=["1","8"],joint_step_L2_cap=["21","256"],
             original_thetaF_is_only_seed=True,no_post_probe_reselection=True,
             larger_NDU_gain_multiplier=16,automatic_adoption=False),"frozen finite joint plan")
        old_runner=spec["sources"]["run_common_theta.py"]
        need(Path(old_runner["path"])==OLD_ROOT/"source"/"run_common_theta.py","fixed original runtime library")
        original=pin_read(old_runner)
        R=library("joint_bias_original_runtime_library",original,old_runner["path"])
        R.START=START  # Count entry and wrapper work as well as original Runtime phases.
        need(spec["budget"]==R.BUDGETS["warm"],"unchanged original warm budgets")
        signal.setitimer(signal.ITIMER_REAL,R.BUDGETS["warm"]["work_wall"])
        resource.setrlimit(resource.RLIMIT_CPU,(930,931));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        runtime=R.Runtime(spec,raw);runtime.remember(old_runner["path"],original)
        R.admit_private_tmp(runtime)
        need(set(spec["event_sources"])=={"joint_bias_core.py","run_joint_bias.py"},"only two new numerical sources")
        event_bodies={}
        for name,pin in spec["event_sources"].items():
            need(Path(pin["path"])==ROOT/"source"/name,"new frozen source location")
            event_bodies[name]=runtime.read_pin(pin)
        core=library("joint_bias_core",event_bodies["joint_bias_core.py"],ROOT/"source"/"joint_bias_core.py")
        modules=load_originals(spec,runtime,R)
        seed,bank_pin=R.admit_with_decode_cost(spec,runtime,modules)
        need(seed["rho_numerator"]==84,"same accepted exact original radius allowance")
        result=warm(spec,runtime,modules,core,seed,bank_pin)
        with runtime.phase("postimages","all consumed complete inputs and created evidence"):
            runtime.postimages()
        status,code="complete",0
    except Exception as failure:
        error=dict(type=type(failure).__name__,message=str(failure),
                   traceback=traceback.format_exc()[-16000:])
    finally:
        if runtime is not None:
            try: publish(runtime,modules,result,status,error,args.input_sha256,code)
            except Exception as failure:
                print(json.dumps(dict(publication_failed=repr(failure),original_exit=code,
                      actual_prefix_must_be_retained=True)),flush=True);code=code or 1
        else:
            print(json.dumps(dict(status="admission_failed_before_output",error=error)),flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
    return code
if __name__=="__main__":
    raise SystemExit(main())
