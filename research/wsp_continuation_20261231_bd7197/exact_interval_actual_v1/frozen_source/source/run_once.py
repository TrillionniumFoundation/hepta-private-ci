"""Fresh single-process entry; only Root may authorize the fixed exact experiment."""
import os, sys, signal, resource, time, json, hashlib, stat, types
from pathlib import Path
BOOT=time.monotonic()
def hard_stop(signum,frame):
    os._exit(124 if signum==signal.SIGALRM else 143 if signum==signal.SIGTERM else 152)
for _sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU):
    signal.signal(_sig,hard_stop)
signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU})
signal.alarm(35)
resource.setrlimit(resource.RLIMIT_CPU,(20,21))
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(12<<20,12<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
if os.getpriority(os.PRIO_PROCESS,0)<15:os.setpriority(os.PRIO_PROCESS,0,15)
_aff=sorted(os.sched_getaffinity(0))
if not _aff:raise RuntimeError("NO_ALLOWED_CPU")
os.sched_setaffinity(0,{_aff[0]})
sys.dont_write_bytecode=True

def bootstrap(config_path,config_sha):
    root=Path(__file__).resolve(strict=True).parent.parent
    p=Path(config_path)
    if p.parent!=root or not p.is_absolute() or p.resolve(strict=True)!=p:
        raise ValueError("BOOT_CONFIG_PATH")
    b=p.read_bytes()
    if len(b)>1<<20 or hashlib.sha256(b).hexdigest()!=config_sha:
        raise ValueError("BOOT_CONFIG_IDENTITY")
    cfg=json.loads(b);fb=(root/"SOURCE_FREEZE.json").read_bytes()
    if len(fb)>1<<20 or hashlib.sha256(fb).hexdigest()!=cfg["source_freeze_sha256"]:
        raise ValueError("BOOT_FREEZE_IDENTITY")
    sf=json.loads(fb);ds={x["path"]:x for x in sf["files"]}
    for rel in ("source/control.py","source/run_once.py"):
        q=root/rel
        if q.resolve(strict=True)!=q or q.is_symlink():raise ValueError("BOOT_SOURCE_PATH")
        raw=q.read_bytes();d=ds[rel]
        if len(raw)!=d["bytes"] or hashlib.sha256(raw).hexdigest()!=d["sha256"]:
            raise ValueError("BOOT_SOURCE_IDENTITY")
    cp=root/"source/control.py";cb=cp.read_bytes()
    mod=types.ModuleType("control");mod.__file__=str(cp);sys.modules["control"]=mod
    exec(compile(cb,str(cp),"exec",dont_inherit=True),mod.__dict__)
    return mod

def main():
    if len(sys.argv)!=5:raise ValueError("ARGV_CONFIG_SHA_ADMISSION_SHA")
    config_path,config_sha,admission_path,admission_sha=sys.argv[1:]
    C=bootstrap(config_path,config_sha)
    root,cfg,sf,bindings=C.read_config(config_path,config_sha)
    ap=Path(admission_path)
    C.need(ap.parent==root,"ADMISSION_LOCAL_ROOT")
    ab=C.read_bytes(ap,1<<20);C.need(C.sha(ab)==admission_sha,"ADMISSION_SHA")
    admission=C.document(ab)
    C.need(admission["schema"]=="hepta.exact-interval-consumer.root-admission.v1"
        and admission["execution_id"]==C.KEY and admission["scientific_execution_admitted"] is True
        and admission["automatic_retry"] is False
        and admission["source_freeze_sha256"]==cfg["source_freeze_sha256"]
        and admission["config_sha256"]==config_sha
        and admission["metadata_external_exit_code"]==0
        and admission["metadata_external_complete"] is True
        and admission["metadata_external_durable"] is True
        and admission["resources"]==C.RESOURCE,"ROOT_ACTUAL_ADMISSION")
    rd=admission["independent_source_review"];rb=C.read_bytes(Path(rd["path"]),1<<20)
    C.need(C.identity(rb)=={k:rd[k] for k in ("bytes","sha256")},"SOURCE_REVIEW_IDENTITY")
    rv=C.document(rb)
    C.need(rv["schema"]=="hepta.exact-interval-consumer.source-review.v1"
        and rv["review_pass"] is True and rv["source_eligible"] is True
        and rv["source_freeze_sha256"]==cfg["source_freeze_sha256"]
        and rv["scientific_execution_admitted"] is False,"INDEPENDENT_SOURCE_GATE")
    md=admission["metadata_result"];mb=C.read_bytes(Path(md["path"]),2<<20)
    C.need(C.identity(mb)=={k:md[k] for k in ("bytes","sha256")},"METADATA_RESULT_IDENTITY")
    meta=C.document(mb)
    C.need(meta["schema"]=="hepta.exact-interval-consumer.metadata-result.v1"
        and meta["status"]=="metadata_completed"
        and meta["bindings"]==bindings and meta["target_calls"]==0,"METADATA_BINDING")
    before=C.runtime(root)
    C.need(before==meta["runtime"] and sys.flags.isolated==1 and sys.flags.dont_write_bytecode==1,
        "ACTUAL_RUNTIME_EQUALS_METADATA")
    C.need(len(os.sched_getaffinity(0))==1,"ACTUAL_SINGLE_CPU")
    outroot=root/"actual_once";outroot.mkdir(mode=0o700);C.fsync_dir(root)
    out=C.Output(outroot);predw=evalw=events=None
    counts={"original_C_score_calls":0,"baseline_dot_products_recomputed":0,"old_1920_recomputed":0,
        "RNG_calls":0,"model_imports":0,"model_forward_calls":0,"field_RNE_calls":0,
        "optimizer_calls":0,"candidate_selection_calls":0,"new_data_generation_calls":0,
        "prediction_sealed":False,"evaluation_started":False}
    phase="PRE_DATA";exit_code=1
    def guard():
        C.need(time.monotonic()-BOOT<C.RESOURCE["work_seconds"],"WORK_DEADLINE")
    def event(kind,**kw):
        events.append(dict(schema="hepta.exact-interval-consumer.event.v1",event=kind,
                           elapsed=time.monotonic()-BOOT,**kw))
    post_state=None
    def postcheck():
        nonlocal post_state
        if post_state is not None:return post_state
        observations=[]
        for d in sf["files"]:
            try:observations.append(dict(path=d["path"],**C.identity(C.read_bytes(root/d["path"],2<<20))))
            except Exception as exc:observations.append(dict(path=d["path"],error=type(exc).__name__,message=str(exc)[:1024]))
        input_after={}
        for role,d in cfg["inputs"].items():
            try:input_after[role]=dict(path=d["path"],**C.identity(C.read_bytes(Path(d["path"]),4<<20)))
            except Exception as exc:input_after[role]=dict(path=d["path"],error=type(exc).__name__,message=str(exc)[:1024])
        try:after=C.runtime(root)
        except Exception as exc:after=dict(error=type(exc).__name__,message=str(exc)[:1024])
        changes=dict(source_equal=observations==bindings["source_files"],
            input_equal=input_after==bindings["input_files"],runtime_equal=after==before)
        # Durable evidence always precedes the equality decision.
        out.create("SOURCE_AFTER.json",C.wire(observations))
        out.create("INPUTS_AFTER.json",C.wire(input_after))
        out.create("RUNTIME_AFTER.json",C.wire(after))
        out.create("CLOSURE_DIFF.json",C.wire(changes))
        post_state=changes
        return changes
    try:
        out.create("SCIENCE_INTENT.json",C.wire(dict(schema="hepta.exact-interval-consumer.intent.v1",
            execution_id=C.KEY,bindings=bindings,admission=C.identity(ab),
            independent_source_review=C.identity(rb),metadata_result=C.identity(mb),
            new_exact_score_points=1408,new_row_dots=2816,new_point_products=135168,
            original_C_score_calls=0,baseline_observations_after_seal=2112,
            no_remote_run_state_reclassification=True,resources=C.RESOURCE)))
        out.create("RUNTIME_BEFORE.json",C.wire(before))
        out.create("RESOURCE_OBSERVATION.json",C.wire(dict(affinity=sorted(os.sched_getaffinity(0)),
            nice=os.getpriority(os.PRIO_PROCESS,0),
            cpu_limits=list(resource.getrlimit(resource.RLIMIT_CPU)),
            address_space_limits=list(resource.getrlimit(resource.RLIMIT_AS)),
            file_size_limits=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            observed_process="This fresh local CPython process; no H/cloud cgroup assertion.")))
        predw=C.Rows(out,"PREDICTION_ROWS.jsonl",704)
        evalw=C.Rows(out,"EVALUATION_ROWS.jsonl",704)
        events=C.Rows(out,"EVENTS.jsonl",32)
        event("BEFORE_TARGET_MODULE_IMPORT")
        sys.meta_path.insert(0,C.FrozenFinder(root,sf))
        import fixed_inputs as I
        import interval_math as M
        counts["arithmetic_module_initializations"]=1
        guard();phase="INPUT_RECOVERY"
        raw_inputs={role:C.read_bytes(Path(d["path"]),4<<20) for role,d in cfg["inputs"].items()}
        br=C.document(C.read_bytes(root/"BASELINE_REQUIREMENTS.json",65536))
        ctx=I.bind(raw_inputs,br,guard,counts)
        predictions=[];phase="EXACT_PREDICTION";event("PREDICTION_START")
        for sequence,(design,raw) in enumerate(I.designs(ctx,guard,counts)):
            h=I.exact_design(raw,counts)
            certificates={name:M.certificate(h,ctx["fields"][name],guard,counts) for name in I.NEW}
            row=dict(schema="hepta.exact-interval-consumer.prediction-row.v1",sequence=sequence,
                design=design,certificates=certificates,label_access=False,old_score_access=False,
                no_new_field_rounding=True)
            predw.append(row);predictions.append(row)
        expected=dict(new_exact_score_entered=1408,new_exact_score_returned=1408,
            exact_row_dot_returned=2816,exact_point_product_returned=135168,
            absolute_scale_accumulations=135168,exact_row_sum_additions=132352,
            exact_final_subtractions=1408,completed_train_designs=384,completed_exposed_designs=320,
            design_F64_words_exactly_decoded=33792,new_F32_words_exactly_decoded=192,
            design_sha_equalities=704)
        C.need(len(predictions)==704 and all(counts.get(k)==v for k,v in expected.items()),
               "COMPLETE_EXACT_PREDICTION_ACCOUNTING")
        pd=predw.close();predw=None;guard()
        seal=out.create("PREDICTION_SEAL.json",C.wire(dict(
            schema="hepta.exact-interval-consumer.prediction-seal.v1",
            execution_id=C.KEY,source_freeze_sha256=cfg["source_freeze_sha256"],
            input_identities=bindings["input_files"],prediction_table=pd,counts=dict(counts),
            labels_decoded=False,old_scores_decoded=False,evaluation_started=False,
            fixed_original_f64_design_bytes=True,actual_numpy_observation=False)))
        counts["prediction_sealed"]=True
        event("PREDICTION_SEALED",seal=seal)
        phase="POST_SEAL_EVALUATION";counts["evaluation_started"]=True
        import evaluate_saved as E
        summary=E.evaluate(ctx,predictions,seal,guard,evalw,counts)
        ed=evalw.close();evalw=None;event("EVALUATION_COMPLETED",rows=ed["rows"])
        guard();phase="CLOSURE_POSTCHECK"
        changes=postcheck()
        C.need(all(changes.values()),"SAVED_RUNTIME_INPUT_SOURCE_UNCHANGED")
        C.need(not any(n=="numpy" or n.startswith(("numpy.","torch","scipy"))
                       for n in sys.modules),"NO_NUMERICAL_MODEL_MODULE_IMPORTED")
        event("CLOSURE_VERIFIED");jd=events.close();events=None
        result=dict(schema="hepta.exact-interval-consumer.result.v1",status="completed",
            execution_id=C.KEY,counts=counts,summary=summary,prediction_table=pd,evaluation_table=ed,
            event_table=jd,prediction_seal=seal,closure=changes,
            elapsed_before_result_fsync=time.monotonic()-BOOT,
            cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime+
                        resource.getrusage(resource.RUSAGE_SELF).ru_stime,
            actual_original_consumer_completed_by_this_run=False,
            remote_unknown_runs_unchanged=True,actual_run_requires_external_exit_zero=True,
            counter_scope="Named exact operations, decode points and summaries, not a full bigint instruction trace.")
        rd_out=out.create("RESULT.json",C.wire(result))
        inventory=[]
        for p in sorted(outroot.iterdir()):
            C.need(p.is_file() and not p.is_symlink(),"OUTPUT_REGULAR_FILES_ONLY")
            inventory.append(dict(path=p.name,**C.identity(C.read_bytes(p,C.RESOURCE["per_file_bytes"]))))
        out.create("EVIDENCE_MANIFEST.json",C.wire(dict(files=inventory,
            excludes=["EVIDENCE_MANIFEST.json","OWNER_TERMINAL.json"],
            original_source_freeze_sha256=cfg["source_freeze_sha256"])))
        out.create("OWNER_TERMINAL.json",C.wire(dict(schema="hepta.exact-interval-consumer.terminal.v1",
            status="completed",exit_code_intent=0,result=rd_out,
            elapsed_before_terminal_fsync=time.monotonic()-BOOT,
            external_exit_required=True,independent_original_numpy_execution=False)))
        # Final read-only limit/deadline check includes both manifest and terminal.
        files=list(outroot.iterdir());sizes=[p.stat().st_size for p in files]
        C.need(len(files)<=C.RESOURCE["output_file_count"]
            and max(sizes,default=0)<=C.RESOURCE["per_file_bytes"]
            and sum(sizes)<=C.RESOURCE["output_total_bytes"],"FINAL_OUTPUT_LIMITS")
        C.need(time.monotonic()-BOOT<C.RESOURCE["success_seconds"],"FINAL_DURABLE_SUCCESS_DEADLINE")
        exit_code=0
    except Exception as exc:
        try:
            if post_state is None:postcheck()
        except Exception:pass
        try:out.create("FAILURE.json",C.wire(dict(schema="hepta.exact-interval-consumer.failure.v1",
            phase=phase,error_type=type(exc).__name__,message=str(exc)[:4096],counts=counts,
            traceback=C.traceback.format_exc()[-12000:],elapsed=time.monotonic()-BOOT,
            complete_success=False,partial_files_must_be_preserved=True,automatic_retry=False)))
        except Exception:pass
        exit_code=1
    finally:
        for w in (predw,evalw,events):
            if w is not None:
                try:w.close()
                except Exception:exit_code=1
    if exit_code==0 and time.monotonic()-BOOT>=C.RESOURCE["success_seconds"]:return 1
    return exit_code

if __name__=="__main__":
    sys.exit(main())
