"""Exactly one fixed-field consumer worker; no fitting or feature generation."""
import time
LOCAL_START=time.monotonic()
import sys
STARTUP_SYS_PATH=tuple(sys.path)
import argparse,importlib,os,resource,signal,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from once_common import KEY,RESOURCE,MIB,need,wire,create,describe,read_config,read_bound,check_inventory,SourceOnly,RowWriter,read_rows,read_json

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config",required=True);p.add_argument("--config-sha256",required=True)
    p.add_argument("--spawn-monotonic",required=True,type=float);p.add_argument("--owner-pid",required=True,type=int)
    args=p.parse_args();begin=args.spawn_monotonic
    work_end,hard_end=begin+RESOURCE["worker_work_seconds"],begin+RESOURCE["worker_total_seconds"]
    need(0<=LOCAL_START-begin<10 and os.getppid()==args.owner_pid,"FRESH_DIRECTLY_OWNED_WORKER")
    def stop(*unused):raise TimeoutError("worker wall or CPU limit")
    def guard():
        need(time.monotonic()<work_end and os.getppid()==args.owner_pid,"WORK_DEADLINE_AND_LIVE_OWNER")
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop);signal.signal(signal.SIGTERM,stop)
    resource.setrlimit(resource.RLIMIT_CPU,(RESOURCE["worker_cpu_soft_seconds"],RESOURCE["worker_cpu_hard_seconds"]));resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.setitimer(signal.ITIMER_REAL,max(.001,hard_end-time.monotonic()))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    need(sys.flags.optimize==0 and sys.flags.isolated==1 and sys.dont_write_bytecode,"ISOLATED_NO_PYC")
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        need(os.environ.get(k)=="1","THREAD_LIMIT_BEFORE_NUMPY")
    out=Path(args.config).resolve().parent/"actual_once/science"
    need(not out.exists(),"NEW_SCIENCE_NAMESPACE");out.mkdir(mode=0o700)
    ledger={};writers=[];code=1;phase="binding";identities={}
    phase_times=[];phase_wall=time.monotonic();phase_cpu=time.process_time()
    def set_phase(name):
        nonlocal phase,phase_wall,phase_cpu
        now=time.monotonic();cpu=time.process_time()
        phase_times.append(dict(phase=phase,wall_seconds=now-phase_wall,CPU_seconds=cpu-phase_cpu))
        phase=name;phase_wall=now;phase_cpu=cpu
    try:
        root,cfg,sf,inf,env,identities=read_config(args.config,args.config_sha256)
        need(out==root/"actual_once/science","CANONICAL_OUTPUT")
        sys.meta_path.insert(0,SourceOnly(root,sf["files"]))
        RP=importlib.import_module("runtime_probe")
        set_phase("runtime_before");observed=RP.observe_runtime(env,STARTUP_SYS_PATH)
        create(out/"RUNTIME_BEFORE.json",wire(observed))
        need(observed["all_equal"],"INITIAL_RUNTIME_EXACT_IDENTITY")
        guard()
        set_phase("numpy_import_and_backend")
        import numpy as np
        need(np.__version__=="2.3.5","EXACT_NUMPY_VERSION")
        need(str(Path(np.__file__).resolve())==env["runtime"]["distribution_origins"]["numpy"],
             "ACTUALLY_IMPORTED_NUMPY_ORIGIN")
        backend_config=getattr(np.__config__,"CONFIG",None)
        need(type(backend_config) is dict,"NUMPY_2_3_5_BUILD_CONFIGURATION")
        loaded_numpy={}
        runtime_paths={d["path"]:d for d in env["runtime"]["runtime_files"]}
        for name,module in list(sys.modules.items()):
            path=getattr(module,"__file__",None)
            if name=="numpy" or name.startswith("numpy."):
                if path:
                    path=str(Path(path).resolve(strict=True))
                    need(path in runtime_paths,"LOADED_NUMPY_FILE_WAS_RUNTIME_BOUND")
                    loaded_numpy[name]=runtime_paths[path]
        create(out/"NUMPY_BACKEND_OBSERVATION.json",wire(dict(
            numpy_version=np.__version__,build_configuration=backend_config,
            loaded_numpy_module_files=loaded_numpy,
            thread_environment={k:os.environ[k] for k in
                ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")},
            complete_OS_or_FENV_claimed=False,backend_identity_scope="bound NumPy build configuration and actual imported module paths; runtime files checked before and after",
            old1920_is_prior_run_provenance=True,new_baseline_score_parity_comparisons=0)))
        core=importlib.import_module("selected_consumer")
        C=importlib.import_module("original_score")
        set_phase("saved_input_decode");by_path={d["path"]:d for d in inf["files"]}
        raw={k:read_bound(root,by_path[inf["roles"][k]]) for k in (tuple(core.PINS)+("baseline_cache",))}
        cache_requirement,_=read_json(root/"BASELINE_REQUIREMENTS.json")
        ctx=core.bound_inputs(raw,np,guard,ledger,cache_requirement)
        for n in core.NEW:create(out/(n+".f32le"),ctx["field_bytes"][n])
        create(out/"INPUT_ROLE_OBSERVATION.json",wire(dict(
            train_feature_only_projected_rows=384,train_label_and_latent_value_tokens_skipped_without_decoding=True,
            prediction_uses_only_stored_features=True,exposed64_evaluation_json_decoded=False,
            old_baseline_raw_scores_decoded=False,baseline_prediction_feature_identity_projection_only=True,
            both_payloads_fixed_before_quality=True,fresh_holdout_rows=0)))
        tp=RowWriter(out/"TRAIN_PREDICTIONS.jsonl","hepta.schur-two-field-consumer.train-prediction.v1",384,ledger)
        xp=RowWriter(out/"EXPOSED_PREDICTIONS.jsonl","hepta.schur-two-field-consumer.exposed-prediction.v1",64,ledger)
        writers.extend((tp,xp));set_phase("fixed_original_C_score")
        core.predict(ctx,np,C.score,guard,tp,xp,ledger)
        set_phase("prediction_seal");td,xd=tp.complete(),xp.complete()
        seal=dict(schema="hepta.schur-two-field-consumer.prediction-seal.v1",execution_id=KEY,
            bindings=identities,train_predictions=td,exposed_predictions=xd,
            original_C_score_calls=1408,baseline_C_score_calls=0,evaluation_started=False,candidates_selected=False,
            train_label_values_decoded=False,exposed_evaluation_label_access=False,
            baseline_raw_scores_decoded=False,
            fields={n:core.PINS[r] for n,r in zip(core.NEW,core.FIELD_ROLES)})
        sd=create(out/"PREDICTION_SEAL.json",wire(seal))
        need(describe(out/"PREDICTION_SEAL.json")==sd,"DURABLE_COMPLETE_SEAL")
        ledger["prediction_sealed"]=True
        train=read_rows(out/"TRAIN_PREDICTIONS.jsonl",td);exposed=read_rows(out/"EXPOSED_PREDICTIONS.jsonl",xd)
        te=RowWriter(out/"TRAIN_EVALUATION.jsonl","hepta.schur-two-field-consumer.train-evaluation.v1",384,ledger)
        xe=RowWriter(out/"EXPOSED_EVALUATION.jsonl","hepta.schur-two-field-consumer.exposed-evaluation.v1",64,ledger)
        writers.extend((te,xe));set_phase("evaluation_after_seal")
        evaluation=core.evaluate(ctx,train,exposed,guard,te,xe,ledger)
        ted,xed=te.complete(),xe.complete()
        set_phase("postcheck")
        guard()
        post=RP.observe_runtime(env,STARTUP_SYS_PATH)
        create(out/"RUNTIME_AFTER.json",wire(post))
        create(out/"RUNTIME_DIFF.json",wire(dict(before_equals_after=observed==post,
            after_matches_admission=post["all_equal"],differences=post["differences"],errors=post["errors"])))
        after_rows=[];after_errors=[]
        for document in (sf,inf):
            for desc in document["files"]:
                try:after_rows.append(dict(path=desc["path"],**describe(root/desc["path"])))
                except BaseException as exc:after_errors.append(dict(path=desc["path"],error=repr(exc)))
        wanted=[{k:d[k] for k in ("path","bytes","sha256")} for d in sf["files"]+inf["files"]]
        create(out/"SOURCE_INPUT_AFTER.json",wire(dict(files=after_rows,errors=after_errors,
            all_equal=after_rows==wanted and not after_errors,entrypoint_in_source_inventory=True)))
        need(post["all_equal"] and post==observed,"PERSISTED_POST_RUNTIME_GATE")
        need(after_rows==wanted and not after_errors,"PERSISTED_POST_SOURCE_INPUT_GATE")
        check_inventory(root,sf);check_inventory(root,inf)
        for name in core.NEW:
            need(ctx["fields"][name].tobytes()==ctx["field_bytes"][name],"UNCHANGED_ALL_FIELDS")
        need(describe(out/"PREDICTION_SEAL.json")==sd,"SEAL_UNCHANGED")
        for d in (td,xd,ted,xed):
            need(describe(out/d["path"])=={k:d[k] for k in ("bytes","sha256")},"ALL_DURABLE_TABLE_IDENTITIES")
        guard()
        result=dict(schema="hepta.schur-two-field-consumer.result.v1",execution_id=KEY,completed=True,
           status="completed_fixed_consumer_diagnostic",bindings=identities,counters=ledger,
           train_predictions=td,exposed_predictions=xd,prediction_seal=sd,
           train_evaluation=ted,exposed_evaluation=xed,evaluation=evaluation,
           explicit_labels=448,explicit_new_payoffs=1408,explicit_reused_baseline_payoffs=2112,
           explicit_payoffs=3520,new_field_count=2,comparison_method_count=5,
           library_versions=dict(numpy=np.__version__,scipy_metadata=env["runtime"]["distribution_versions"]["scipy"]),
           imported_numeric_library="numpy",algorithmic_RNG_calls=0,library_import_RNG_not_exhaustively_instrumented=True,
           model_encoder_filter_calls=0,original_C_summarize_calls=0,solver_calls=0,
           new_fields_or_candidates_generated=0,tau_selection_calls=0,bootstrap_calls=0,
           logical_F64_readout_row_dots=2816,scalar_operations_exhaustively_counted=False,
           phase_timings=phase_times,table_persistence=[w.observation() for w in writers],
           quality_adoption=False,production_adoption=False,elapsed_before_result_write=time.monotonic()-begin)
        create(out/"RESULT.json",wire(result));code=0
    except BaseException as exc:
        failed_phase=phase;set_phase("failure_prefix")
        try:create(out/"FAILURE.json",wire(dict(schema="hepta.schur-two-field-consumer.worker-failure.v1",
            execution_id=KEY,phase=failed_phase,phase_timings=phase_times,table_persistence=[w.observation() for w in writers],exception_type=type(exc).__name__,message=str(exc)[:4096],
            traceback=traceback.format_exc()[-16000:],counters=ledger,bindings=identities,
            partial_counts_are_completed_lower_bounds_unless_named_entered=True,automatic_retry=False)))
        except BaseException:pass
    finally:
        for writer in writers:
            try:writer.close()
            except BaseException:code=1
        try:
            need(time.monotonic()<hard_end,"FINALIZATION_INSIDE_FROZEN_WORKER_TOTAL")
            create(out/"WORKER_TERMINAL.json",wire(dict(schema="hepta.schur-two-field-consumer.worker-terminal.v1",
                execution_id=KEY,intended_exit_code=code,phase=phase,elapsed=time.monotonic()-begin,
                counts=ledger,phase_timings=phase_times,table_persistence=[w.observation() for w in writers],
                complete_scientific_result=code==0,external_process_exit_still_required=True)))
        except BaseException:code=1
    return code

if __name__=="__main__":raise SystemExit(main())
