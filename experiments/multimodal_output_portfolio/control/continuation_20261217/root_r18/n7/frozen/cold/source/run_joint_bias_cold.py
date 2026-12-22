"""Independent fixed-endpoint cold replay; no pixel selection, LP, VJP or adoption."""
import argparse,gc,hashlib,json,os,resource,signal,struct,sys,time,traceback,types
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-bias-joint-cold-v1")
WARM=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-bias-joint-v1")
SCHEMA="video-bias-joint-event-cold.v1"
def need(ok,why):
    if not ok: raise ValueError(why)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def parse(raw):
    def unique(pairs):
        out={}
        for k,v in pairs:
            need(k not in out,"duplicate metadata key");out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def regular(path,cap):
    import stat
    path=Path(path);need(path.is_absolute() and path.resolve()==path,"canonical ordinary path")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"bounded file")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(a)==stamp(b) and len(raw)==a.st_size,"stable whole bytes")
    return raw
def pin_read(pin):
    raw=regular(pin["path"],8388608)
    need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"complete frozen file pin")
    return raw
def library(name,raw,path):
    need(name not in sys.modules,"fresh source module")
    m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,m.__file__,"exec"),m.__dict__);return m
def identity(pin): return pin["bytes"],pin["sha256"]
def verify_warm(spec,runtime,core):
    binding=spec["warm_run"]
    need(type(binding) is dict and binding["schema"]=="joint-bias-event-actual-warm-binding.v1",
         "ROOT must bind actual accepted warm, never an unfilled template")
    terminal=binding["terminal"]
    need(terminal["original_execution_verified_by_ROOT"] is True and terminal["exit_code"]==0
         and terminal["status"]=="succeeded" and terminal["output_complete"] is True
         and terminal["output_durable"] is True and terminal["log_truncated"] is False
         and terminal["cancelled"] is False and terminal["timed_out"] is False
         and (terminal["whole_cgroup_CPU_seconds"] is None or
              (type(terminal["whole_cgroup_CPU_seconds"]) in (int,float) and 0<=terminal["whole_cgroup_CPU_seconds"]<=930))
         and (terminal["wall_seconds"] is None or
              (type(terminal["wall_seconds"]) in (int,float) and 0<=terminal["wall_seconds"]<=1260))
         and terminal["source_input_sha256"]==spec["warm_original_input"]["sha256"],
         "ROOT-bound original warm terminal metadata; not an author-created native receipt")
    if terminal["whole_cgroup_CPU_seconds"] is None or terminal["wall_seconds"] is None:
        need(type(terminal.get("final_resource_unavailable_reason")) is str
             and terminal["final_resource_unavailable_reason"].strip(),
             "unexposed final resource values stay null with an explicit reason")
    need(binding["input"]==spec["warm_original_input"],"exact original warm INPUT pin")
    warm_input=parse(runtime.read_pin(binding["input"]))
    for field in ("sources","python","pilot_reference","qualified_seed","seed_evidence","seed_checkpoint",
                  "seed_layout","seed_assessment","seed_manifest","seed_archives","original_theta0",
                  "bank_root","bank_manifest","current_zero_reference"):
        need(warm_input[field]==spec[field],"unchanged warm source/data field "+field)
    need(warm_input["event_sources"]==spec["warm_libraries"],"exact accepted warm modules")
    need(warm_input["event_plan"]==spec["original_warm_event_plan"] and warm_input["selection"]==spec["selection"],
         "unchanged exact original joint selection/gate contract")
    result_raw=runtime.read_pin(binding["result"]);manifest_raw=runtime.read_pin(binding["manifest"])
    outcome=parse(result_raw);manifest=parse(manifest_raw)
    need(Path(binding["result"]["path"])==WARM/"actual_one"/"RESULT.json" and
         Path(binding["manifest"]["path"])==WARM/"actual_one"/"MANIFEST.json","original whole warm outputs")
    need(outcome["schema"]=="video-bias-joint-event-execution.v1.result"
         and outcome["status"]=="complete" and outcome["exit_code"]==0 and outcome["error"] is None
         and outcome["input_sha256"]==spec["warm_original_input"]["sha256"]
         and manifest["functional_complete"] is True and manifest["original_exit_code"]==0
         and identity(manifest["result"])==identity(binding["result"]),"accepted original complete warm publication")
    result=outcome["result"];actual=result["actual"];summary=actual["summary"]
    need(result["warm_scientific_accepted"] is True and result["status"]=="warm_accepted_pending_cold"
         and result["cold_pass_claimed"] is False and result["automatic_adoption"] is False
         and result["heldout_contexts"]==0 and result["new_VJP"]==0 and result["raw_encoder_forwards"]==0,
         "only actual accepted one-event warm qualifies")
    need(summary["scientific_eligible"] and summary["all_original_96_pass"] and
         summary["counts_membership_eligible"] and summary["domain_and_complete"] and
         summary["exact_text_and_actions"] and summary["all_laws_profiles_available"] and
         len(summary["actual_original_quality_rows"])==96 and
         all(r["available"] and r["passed"] for r in summary["actual_original_quality_rows"]),
         "all original warm eligibility positions")
    need(result["probe_guard"]["passed"] and result["full_tree_guard"]["passed"]
         and result["full_tree_guard"]["all584_leaf_Q32_checked"] and
         result["full_tree_guard"]["strict_positive_probability_Q32_leaves"] and
         result["comparison"]["mean"]["nondecreasing_proved"] and
         result["comparison"]["implicit_cubic_q8over9"]["strictly_positive"] and
         result["comparison"]["resource"]["exactly_unchanged"],"all actual warm scientific guards")
    files={r["name"]:r for r in manifest["files"]}
    need(len(files)==len(manifest["files"]),"whole warm manifest unique paths")
    artifacts=binding["artifacts"]
    expected=dict(checkpoint=summary["candidate"]["checkpoint"],layout=summary["candidate"]["layout"],
        edit=summary["candidate"]["edit_file"],event_selection=result["event_selection"],
        assessment=summary["assessment"],structure=summary["structure"],
        endpoint=actual["endpoint"],probe_guard=files["ACTUAL_VIDEO_PROBE_GUARD.json"],
        tree_guard=files["FULL_ACTUAL_TREE_GUARD.json"],operation_counts=files["ACTUAL_OPERATION_COUNTS.json"],
        runtime=outcome["runtime"])
    need(set(artifacts)==set(expected)|{"archives","event_menu"} and len(artifacts["archives"])==8,"closed actual warm payload set")
    received={}
    for name,pin in expected.items():
        given=artifacts[name]
        need(pin["name"] in files and identity(pin)==identity(files[pin["name"]])==identity(given)
             and given["name"]==pin["name"] and Path(given["path"])==WARM/"actual_one"/pin["name"],
             "actual warm manifest artifact binding "+name)
        received[name]=runtime.read_pin(given)
    for index,(given,pin) in enumerate(zip(artifacts["archives"],summary["archives"])):
        need(given["name"]==pin["name"] and identity(given)==identity(pin)==identity(files[pin["name"]])
             and Path(given["path"])==WARM/"actual_one"/pin["name"],"actual warm complete eight ZIP binding")
        received["archive_"+str(index)]=runtime.read_pin(given)
    selection=parse(received["event_selection"])
    need(selection["schema"]=="video-bias-joint-frozen-selection.v1" and selection["candidate_available"]
         and 16<=selection["selected_count"]<=1024 and len(selection["selected"])==selection["selected_count"]
         and len(selection["menu_chunks"])==len(artifacts["event_menu"])==6,
         "one actual frozen finite joint selection and six complete menu chunks")
    need(result["selected_rows"]==selection["selected_count"] and result["new_LP"]==0,
         "actual warm joint row count and no LP")
    menu=[]
    for block,(given,pin) in enumerate(zip(artifacts["event_menu"],selection["menu_chunks"])):
        name="event_menu/"+format(block,"02d")+".json"
        need(given["name"]==pin["name"]==name and identity(given)==identity(pin)==identity(files[name])
             and Path(given["path"])==WARM/"actual_one"/name,"whole frozen menu binding")
        body=runtime.read_pin(given);received["menu_"+str(block)]=body
        page=parse(body)
        need(page["schema"]=="video-bias-joint-frozen-row-menu.v1" and
             page["pixel_range"]==[block*2048,(block+1)*2048] and
             page["global_ranking_frozen_before_any_candidate_forward"] and
             page["no_skipped_item_revisited"] and len(page["rows"])<=2048 and
             all(block*2048<=r["pixel"]<(block+1)*2048 for r in page["rows"]),
             "complete original menu page, not a new selection")
        menu.extend(page["rows"])
    need(len(menu)==selection["scan"]["distinct_rows_with_one_rounded_event"] and
         len({r["pixel"] for r in menu})==len(menu) and
         sorted(r["rank"] for r in menu)==list(range(len(menu))),"complete original once-greedy menu")
    selected=sorted((r for r in menu if r["greedy_decision"]=="selected"),key=lambda r:r["pixel"])
    need(selected==selection["selected"] and all(r["skip_reason"] is None for r in selected) and
         all(r["greedy_decision"]=="selected" or
             (r["greedy_decision"]=="skipped" and r["skip_reason"] in
              ("maximum_rows","aggregate_step_L2","original_theta0_radius")) for r in menu),
         "original selected and skipped rows verified without reranking or retry")
    need(len(summary["archives"])==8 and summary["common_seed_sha256"]==core.SEED,"one same-seed8-context endpoint")
    need(parse(received["probe_guard"])==result["probe_guard"] and
         parse(received["tree_guard"])==result["full_tree_guard"],"original guard files equal warm RESULT")
    recorded_runtime=parse(received["runtime"])
    observation=binding["prepublication_runtime_observation"]
    need(recorded_runtime["schema"]=="joint-video-bias-runtime.v1"
         and recorded_runtime["observation_time"]=="before final RESULT/MANIFEST; ROOT must check original terminal H telemetry"
         and observation==dict(source_sha256=sha(received["runtime"]),not_final_resource_cost=True,
             whole_cgroup_CPU_seconds=recorded_runtime["whole_cgroup_CPU_seconds"],
             wall_seconds_since_entry=recorded_runtime["wall_seconds_since_entry"])
         and 0<=recorded_runtime["whole_cgroup_CPU_seconds"]<=930
         and 0<=recorded_runtime["wall_seconds_since_entry"]<=1260,
         "exact original prepublication observations, never substituted for missing final cost")
    ops=parse(received["operation_counts"])
    need(ops["total_actual_model_head_entered"]==912 and ops["total_actual_codec_decode_entered"]==976
         and ops["total_actual_codec_decode_returned"]==976 and ops["new_LP"]==ops["new_VJP"]==0,
         "whole accepted warm physical operation ledger")
    runtime.json("ACTUAL_WARM_BINDING.json",binding)
    return result,received

def baseline_observations(runtime,W,modules,core,seed,records,media_bytes):
    torch,media,codec=(modules[k] for k in ("torch","neural_media_model","neural_media_codecs"))
    model=media.from_checkpoint(seed["seed_raw"],seed["layout"]);observations=[]
    with torch.inference_mode():
        W.same_wrapper(model,media,torch)
        for context,record in enumerate(records):
            target=seed["packets"][context]["targets"][3]
            need(target[0] and len(target[1])==12288,"same complete fixed training target")
            for pid in core.VIDEO_IDS:
                saved=record["payloads"][pid];raw=media_bytes[context][pid]
                need(saved["mode"]=="video" and saved["decoded_valid"] and saved["structural_complete"],"complete old video")
                hraw=bytes.fromhex(saved["model_head_argument_state_f32_hex"])
                need(len(hraw)==64,"whole original argument")
                h=torch.tensor(struct.unpack("<16f",hraw),dtype=torch.float32)
                need(media.tensor_words(h)==hraw,"exact F32 saved argument")
                sigma=0 if pid==3 else (-1 if pid==58 or (pid not in core.EARLY and (pid-11)%9==0) else 1)
                head=W.observed(runtime,"baseline_head",model.head,h,3,sigma)
                need(sha(media.tensor_words(head))==saved["head_f32_sha256"],"cold original wrapper head identity")
                emitted=W.observed(runtime,"baseline_emit",codec.emit,3,head.tolist())
                need(emitted==raw,"cold original full canonical bytes")
                decoded=W.observed(runtime,"archive_video_decode",codec.decode,3,raw)
                need(decoded[0] and len(decoded[1])==12288,"cold original true integer pixels")
                count=0 if pid in core.EARLY else record["leaves"][pid-3]["count"]
                if pid not in core.EARLY:
                    need(count>0 and record["leaves"][pid-3]["payload_ids"][3]==pid,"same positive terminal mapping")
                observations.append(dict(context=context,payload_id=pid,early=pid in core.EARLY,
                    h=h,sigma=sigma,decoded=list(decoded[1]),target=list(target[1]),raw=raw,leaf_count=count))
    need(len(observations)==152,"all fixed cold baseline video observations")
    runtime.json("COLD_BASELINE_PROBE.json",dict(actual_baseline_heads=152,
        actual_all_head_and_raw_hashes_equal=True,proposal_private_tanh=0,proposal_GEMM=0,
        event_selection_calls=0,LP_calls=0,gradients=0))
    del model;gc.collect();return observations

def replay(spec,runtime,W,modules,core,seed,bank_pin,warm,received):
    selection=parse(received["event_selection"])
    need(selection["candidate_available"] and 16<=selection["selected_count"]<=1024
         and len(selection["selected"])==selection["selected_count"],
         "same actual frozen joint endpoint; no new event or step")
    runtime.write("WARM_EVENT_SELECTION.original.json",received["event_selection"])
    with runtime.phase("cold_checkpoint","same frozen represented biases and exact joint original radius"):
        raw,edit=core.write_bias_set(seed["seed_raw"],seed["origin_raw"],seed["layout"],selection,runtime.check)
    layout=dict(seed["layout"],sha256=sha(raw))
    edit.update(policy_frozen_to_common_seed=True,protected_original_bytes=True,
                common_seed_sha256=core.SEED,original_theta0_sha256=core.ORIGIN)
    need(raw==received["checkpoint"] and runtime.canonical(layout)==received["layout"]
         and runtime.canonical(edit)==received["edit"],"whole independent exact joint F32/radius reconstruction")
    checkpoint=runtime.write("checkpoints/head_bias_joint.f32le",raw)
    layout_pin=runtime.json("checkpoints/head_bias_joint.layout.json",layout)
    edit_pin=runtime.json("checkpoints/head_bias_joint.edit.json",edit)
    row=dict(label="mean_lambda_1",arm="mean",step="lambda_1",checkpoint=checkpoint,
             layout=layout_pin,edit_file=edit_pin,edit=edit)
    need(row==warm["actual"]["summary"]["candidate"],"same sole original joint endpoint metadata")
    baseline,records,media_bytes=W.reference_archives(spec,runtime,seed,core)
    with runtime.phase("cold_baseline152","same actual current wrapper without a new chart"):
        observations=baseline_observations(runtime,W,modules,core,seed,records,media_bytes)
    for event in selection["selected"]:
        selected=observations[event["observation_index"]];pixel=event["pixel"]
        need(not selected["early"] and (selected["context"],selected["payload_id"],selected["leaf_count"])==
             (event["context"],event["payload_id"],event["original_leaf_count"])
             and selected["decoded"][pixel]==event["old_integer"] and selected["target"][pixel]==event["target_integer"]
             and abs(event["old_integer"]-event["target_integer"])>=2
             and event["guaranteed_integer_SSE_drop"]==2*abs(event["old_integer"]-event["target_integer"])-1,
             "every actual frozen row event uses original target/count; no reranking")
    with runtime.phase("cold_probe152","independent actual codec event guard"):
        probe,guard=W.probe_candidate(runtime,modules,core,raw,layout,observations,selection)
    need(guard["passed"] is True and guard==warm["probe_guard"],"actual cold event guard equals accepted warm")
    with runtime.phase("cold_original96","full original eight-tree generation and gate"):
        actual=W.single_actual_candidate(runtime,modules,core,seed,row,records,observations,probe,selection,baseline)
    need(actual["warm_scientific_accepted"] is True and actual["actual"]==warm["actual"]
         and actual["comparison"]==warm["comparison"] and actual["full_tree_guard"]==warm["full_tree_guard"],
         "independent cold same complete actual endpoint/objectives/state/law/96/Q32")
    prior=parse(runtime.read_pin(spec["pilot_reference"]["warm_result"]))["result"]["comparison"]
    interval=prior["implicit_cubic_q8over9"]["difference_interval"]
    target=16*W.fraction(interval[1])
    lower=W.fraction(actual["comparison"]["implicit_cubic_q8over9"]["difference_interval"][0])
    goal=dict(available=True,multiplier=16,reference_N6_difference_interval=interval,
        required_actual_NDU_difference_lower=W.pair(target),observed_actual_NDU_difference_lower=W.pair(lower),
        interval_condition=lower>=target,original_scientific_feasible=True,met=lower>=target,
        separate_from_original96_scientific_feasibility=True,proposal_score_used_as_actual_gain=False)
    need(goal==warm["larger_gain_goal"],"independent same actual larger-gain result, separate from96 feasibility")
    new=actual["actual"];summary=new["summary"];comparisons=[]
    for key,pin in (("checkpoint",checkpoint),("layout",layout_pin),("edit",edit_pin),
                    ("assessment",summary["assessment"]),("structure",summary["structure"]),
                    ("endpoint",new["endpoint"])):
        rebuilt=runtime.read_created(pin)
        need(rebuilt==received[key],"whole recreated scientific bytes equal original warm:"+key)
        comparisons.append(dict(kind=key,artifact=pin,whole_bytes_equal=True))
    for context,pin in enumerate(summary["archives"]):
        rebuilt=runtime.read_created(pin)
        need(rebuilt==received["archive_"+str(context)],"all original complete cold ZIP bytes equal warm")
        comparisons.append(dict(kind="archive",context=context,artifact=pin,whole_bytes_equal=True))
    for key,name in (("probe_guard","ACTUAL_VIDEO_PROBE_GUARD.json"),("tree_guard","FULL_ACTUAL_TREE_GUARD.json")):
        pin=next(r for r in runtime.files if r["name"]==name)
        need(runtime.read_created(pin)==received[key],"complete actual guard bytes equal warm")
        comparisons.append(dict(kind=key,artifact=pin,whole_bytes_equal=True))
    need(len(comparisons)==16 and all(W.COUNTS[k]=={"entered":0,"returned":0}
         for k in ("proposal_private_tanh","proposal_GEMM","LP_child")),"sixteen byte comparisons and zero new search/LP")
    receipt=runtime.json("COMPLETE_COLD_RECEIPT.json",dict(schema="joint-bias-complete-cold-receipt.v1",
        all16_whole_scientific_payloads_equal=True,comparisons=comparisons,
        original_96_pass=True,all584_Q32_checked=True,whole_early_payload_and_law_invariance=True,
        independently_reconstructed_checkpoint=True,actual_new_LP=0,actual_new_VJP=0,
        actual_new_event_selection=0,original_warm_binding=spec["warm_run"],
        original_theta0_radius_unchanged=True))
    selection=runtime.json("TRAIN_SELECTION_FROZEN.json",dict(schema="joint-bias-single-frozen-selection.v1",
        original_warm_checkpoint_sha256=checkpoint["sha256"],selected_checkpoint_sha256=checkpoint["sha256"],
        original_frozen_joint_selection=selection,one_candidate_only=True,selection_was_frozen_before_cold=True,
        same_original_objectives=actual["comparison"],larger_gain_goal=goal,automatic_adoption=False,heldout_used=False,
        no_global_optimality_or_three_arm_advantage_claim=True))
    return dict(schema=SCHEMA+".scientific-result",complete_cold_byte_equal=True,
        complete_receipt=receipt,frozen_selection=selection,checkpoint=checkpoint,
        original96_pass=True,actual_NDU_comparison=actual["comparison"],
        cold_model_heads=912,actual_new_LP=0,new_VJP=0,new_event_selection=0,
        original_warm_accepted=True,train_contexts=8,heldout_contexts=0,
        automatic_adoption=False,global_optimum_claimed=False,larger_gain_goal=goal,
        reused_evaluator_internal_mean_label_is_not_arm_claim=True,bank_admission=bank_pin)

def publish(runtime,W,modules,result,status,error,input_sha,code):
    runtime.publishing=True
    signal.setitimer(signal.ITIMER_REAL,max(0.01,runtime.budget["publish_wall"]-(time.monotonic()-START)))
    counters=W.COUNTS if W is not None else {}
    family=modules["common_actual_family"].COUNTS if modules else {}
    bank=runtime.progress.get("bank_admission_decode_counts",{})
    need(all(counters.get(k,{"entered":0,"returned":0})=={"entered":0,"returned":0}
         for k in ("proposal_private_tanh","proposal_GEMM","LP_child")),"cold never performs proposal or LP work")
    def count(k,suffix): return counters.get(k,{}).get(suffix,0)
    decode=bank.get("entered",0)+count("archive_video_decode","entered")+count("candidate_probe_decode","entered")+family.get("codec_decode_entered",0)
    heads=count("baseline_head","entered")+count("candidate_probe_head","entered")+family.get("model_head_entered",0)
    need(decode<=976 and heads<=912,"bounded sole frozen cold replay")
    if status=="complete":
        need(decode==976 and heads==912,"complete cold physical menu")
    runtime.json("ACTUAL_OPERATION_COUNTS.json",dict(schema=SCHEMA+".operations",
        counts=counters,original_full_tree=family,bank_decode=bank,
        total_actual_codec_decode_entered=decode,total_actual_model_head_entered=heads,
        new_event_selection=0,new_LP=0,new_VJP=0,rawencoder_forwards=0,
        fixed_original_endpoint_reconstruction_not_new_proposal=True))
    timing=runtime.json("RUNTIME.json",dict(schema=SCHEMA+".runtime",
        whole_cgroup_CPU_seconds=runtime.cpu(),wall_seconds_since_entry=time.monotonic()-START,
        process_CPU_seconds=time.process_time(),peak_parent_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        full_input_bytes_read=runtime.input_bytes,full_input_read_calls=runtime.read_calls,
        budget=runtime.budget,phases=runtime.phases,progress=runtime.progress,
        prepublication_snapshot_requires_ROOT_final_H_telemetry=True))
    report=runtime.json("RESULT.json",dict(schema=SCHEMA+".result",status=status,exit_code=code,
        input_sha256=input_sha,error=error,result=result,runtime=timing))
    manifest=runtime.json("MANIFEST.json",dict(schema=SCHEMA+".manifest",functional_complete=status=="complete",
        original_exit_code=code,files=list(runtime.files),payload_bytes=runtime.output_bytes,result=report,
        no_new_scientific_candidate=True,automatic_adoption=False,
        failed_prefix_retention_attempted=True,hard_termination_can_prevent_final_publication=True))
    print(runtime.canonical(dict(status=status,result=report,manifest=manifest)).decode().strip(),flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True);parser.add_argument("--input-sha256",required=True)
    args=parser.parse_args();runtime=None;W=None;modules={};result=None;error=None;status="failed";code=1
    def alarm(_s,_f): raise RuntimeError("fixed original cold CPU/wall boundary")
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm)
    try:
        need(Path(args.input)==ROOT/"INPUT.json" and Path(__file__).resolve()==ROOT/"source"/"run_joint_bias_cold.py",
             "unique cold entrypoint and INPUT")
        input_raw=regular(args.input,262144)
        need(sha(input_raw)==args.input_sha256,"bound actual cold INPUT hash")
        spec=parse(input_raw)
        need(spec["schema"]==SCHEMA and spec["phase"]=="cold" and spec["task_root"]==str(ROOT)
             and spec["output_root"]==str(ROOT/"actual_one") and type(spec["warm_run"]) is dict,
             "actual ROOT-bound cold only; template cannot execute")
        need(spec["cold_plan"]==dict(new_LP=0,new_VJP=0,new_event_selection=0,new_candidates=0,
             fixed_endpoint_reconstructions=1,baseline_video_heads=152,candidate_probe_heads=152,
             actual_tree_heads=608,original_quality_positions=96,actual_leaf_Q32_positions=584,
             all16_scientific_artifacts_byte_equal_required=True,heldout_contexts=0,automatic_adoption=False),
             "frozen finite independent replay menu")
        wp=spec["warm_libraries"]["run_joint_bias.py"]
        need(Path(wp["path"])==WARM/"source"/"run_joint_bias.py","same original warm wrapper library")
        wr=pin_read(wp);W=library("joint_bias_accepted_warm_library",wr,wp["path"]);W.START=START
        rp=spec["sources"]["run_common_theta.py"];rr=pin_read(rp)
        R=library("joint_bias_original_runtime_library",rr,rp["path"]);R.START=START
        need(spec["budget"]==R.BUDGETS["cold"],"same original300/420 cold work and320/460 publication budgets")
        signal.setitimer(signal.ITIMER_REAL,420)
        resource.setrlimit(resource.RLIMIT_CPU,(320,321));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        runtime=R.Runtime(spec,input_raw);runtime.remember(wp["path"],wr);runtime.remember(rp["path"],rr)
        R.admit_private_tmp(runtime)
        need(set(spec["event_sources"])=={"run_joint_bias_cold.py"},"only one new cold module")
        own=spec["event_sources"]["run_joint_bias_cold.py"]
        need(Path(own["path"])==ROOT/"source"/"run_joint_bias_cold.py","frozen cold source path")
        runtime.read_pin(own)
        cp=spec["warm_libraries"]["joint_bias_core.py"]
        need(Path(cp["path"])==WARM/"source"/"joint_bias_core.py","unchanged actual warm core")
        core=library("joint_bias_core",runtime.read_pin(cp),cp["path"])
        warm,received=verify_warm(spec,runtime,core)
        modules=W.load_originals(spec,runtime,R)
        seed,bank_pin=R.admit_with_decode_cost(spec,runtime,modules)
        result=replay(spec,runtime,W,modules,core,seed,bank_pin,warm,received)
        with runtime.phase("postimages","all complete warm/source/data originals and consumed created files"):
            runtime.postimages()
        status,code="complete",0
    except Exception as failure:
        error=dict(type=type(failure).__name__,message=str(failure),traceback=traceback.format_exc()[-16000:])
    finally:
        if runtime is not None:
            try: publish(runtime,W,modules,result,status,error,args.input_sha256,code)
            except Exception as failure:
                print(json.dumps(dict(publication_failed=repr(failure),original_exit=code,
                    actual_failure_prefix_must_be_retained=True)),flush=True);code=code or 1
        else:
            print(json.dumps(dict(status="cold_admission_failed_before_output",error=error)),flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
    return code
if __name__=="__main__":
    raise SystemExit(main())
