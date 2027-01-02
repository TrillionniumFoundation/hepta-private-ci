"""Exactly one fixed-field consumer worker; no fitting or feature generation."""
import time
LOCAL_START=time.monotonic()
import sys
STARTUP_SYS_PATH=tuple(sys.path)
import argparse,importlib,os,resource,signal,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from once_common import KEY,RESOURCE,MIB,need,wire,create,describe,read_config,read_bound,check_inventory,SourceOnly,RowWriter,read_rows

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config",required=True);p.add_argument("--config-sha256",required=True)
    p.add_argument("--spawn-monotonic",required=True,type=float);p.add_argument("--owner-pid",required=True,type=int)
    args=p.parse_args();begin=args.spawn_monotonic
    work_end,hard_end=begin+28,begin+30
    need(0<=LOCAL_START-begin<10 and os.getppid()==args.owner_pid,"FRESH_DIRECTLY_OWNED_WORKER")
    def stop(*unused):raise TimeoutError("worker wall or CPU limit")
    def guard():
        need(time.monotonic()<work_end and os.getppid()==args.owner_pid,"WORK_DEADLINE_AND_LIVE_OWNER")
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    resource.setrlimit(resource.RLIMIT_CPU,(20,22));resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.setitimer(signal.ITIMER_REAL,max(.001,hard_end-time.monotonic()))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    need(sys.flags.optimize==0 and sys.flags.isolated==1 and sys.dont_write_bytecode,"ISOLATED_NO_PYC")
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        need(os.environ.get(k)=="1","THREAD_LIMIT_BEFORE_NUMPY")
    out=Path(args.config).resolve().parent/"actual_once/science"
    need(not out.exists(),"NEW_SCIENCE_NAMESPACE");out.mkdir(mode=0o700)
    ledger={};writers=[];code=1;phase="binding";identities={}
    try:
        root,cfg,sf,inf,env,identities=read_config(args.config,args.config_sha256)
        need(out==root/"actual_once/science","CANONICAL_OUTPUT")
        sys.meta_path.insert(0,SourceOnly(root,sf["files"]))
        RP=importlib.import_module("runtime_probe")
        observed=RP.verify_runtime(env,STARTUP_SYS_PATH)
        create(out/"RUNTIME_BEFORE.json",wire(observed))
        guard()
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
            parity_evidence_follows_all_1920_saved_old_scores=True)))
        core=importlib.import_module("field_consumer")
        C=importlib.import_module("original_score")
        phase="saved_input_decode";by_path={d["path"]:d for d in inf["files"]}
        raw={k:read_bound(root,by_path[inf["roles"][k]]) for k in core.INPUT_PINS}
        ctx=core.bound_inputs(raw,np,guard,ledger)
        for n in core.FIELDS:create(out/(n+".f32le"),ctx["field_bytes"][n])
        create(out/"INPUT_ROLE_OBSERVATION.json",wire(dict(
            mixed_train_rows_lexically_parsed=384,mixed_label_and_latent_fields_lexically_present=True,
            prediction_uses_only_stored_features=True,exposed64_evaluation_json_semantically_decoded=False,
            candidate_and_tau_already_fixed=True,fresh_holdout_rows=0)))
        tp=RowWriter(out/"TRAIN_PREDICTIONS.jsonl","hepta.fixed-field-consumer.train-prediction.v1",384)
        xp=RowWriter(out/"EXPOSED_PREDICTIONS.jsonl","hepta.fixed-field-consumer.exposed-prediction.v1",64)
        writers.extend((tp,xp));phase="fixed_original_C_score"
        core.predict(ctx,np,C.score,guard,tp,xp,ledger)
        td,xd=tp.complete(),xp.complete()
        seal=dict(schema="hepta.fixed-field-consumer.prediction-seal.v1",execution_id=KEY,
            bindings=identities,train_predictions=td,exposed_predictions=xd,
            original_C_score_calls=5632,evaluation_started=False,candidates_selected=False,
            train_mixed_label_fields_lexically_present=True,exposed_evaluation_label_access=False,
            fields={n:dict(bytes=384,sha256=core.FIELD_MAP[n]["sha256"]) for n in core.FIELDS})
        sd=create(out/"PREDICTION_SEAL.json",wire(seal))
        need(describe(out/"PREDICTION_SEAL.json")==sd,"DURABLE_COMPLETE_SEAL")
        train=read_rows(out/"TRAIN_PREDICTIONS.jsonl",td);exposed=read_rows(out/"EXPOSED_PREDICTIONS.jsonl",xd)
        te=RowWriter(out/"TRAIN_EVALUATION.jsonl","hepta.fixed-field-consumer.train-evaluation.v1",384)
        xe=RowWriter(out/"EXPOSED_EVALUATION.jsonl","hepta.fixed-field-consumer.exposed-evaluation.v1",64)
        pw=RowWriter(out/"PARITY_ALL_1920.jsonl","hepta.fixed-field-consumer.parity-row.v1",64)
        writers.extend((te,xe,pw));phase="evaluation_after_seal"
        evaluation=core.evaluate(ctx,train,exposed,guard,te,xe,pw,ledger)
        ted,xed,pd=te.complete(),xe.complete(),pw.complete()
        phase="postcheck"
        guard();check_inventory(root,sf);check_inventory(root,inf)
        post=RP.verify_runtime(env,STARTUP_SYS_PATH);create(out/"RUNTIME_AFTER.json",wire(post))
        for name in core.FIELDS:
            need(ctx["fields"][name].tobytes()==ctx["field_bytes"][name],"UNCHANGED_ALL_FIELDS")
        need(describe(out/"PREDICTION_SEAL.json")==sd,"SEAL_UNCHANGED")
        for d in (td,xd,ted,xed,pd):
            need(describe(out/d["path"])=={k:d[k] for k in ("bytes","sha256")},"ALL_DURABLE_TABLE_IDENTITIES")
        guard()
        result=dict(schema="hepta.fixed-field-consumer.result.v1",execution_id=KEY,completed=True,
           status="completed_fixed_consumer_diagnostic",bindings=identities,counters=ledger,
           train_predictions=td,exposed_predictions=xd,prediction_seal=sd,
           train_evaluation=ted,exposed_evaluation=xed,parity_rows=pd,evaluation=evaluation,
           explicit_labels=448,explicit_payoffs=5632,field_count=8,
           library_versions=dict(numpy=np.__version__,scipy_metadata=env["runtime"]["distribution_versions"]["scipy"]),
           imported_numeric_library="numpy",algorithmic_RNG_calls=0,library_import_RNG_not_exhaustively_instrumented=True,
           model_encoder_filter_calls=0,original_C_summarize_calls=0,solver_calls=0,
           new_fields_or_candidates_generated=0,tau_selection_calls=0,bootstrap_calls=0,
           logical_F64_readout_row_dots=11264,scalar_operations_exhaustively_counted=False,
           quality_adoption=False,production_adoption=False,elapsed_before_result_write=time.monotonic()-begin)
        create(out/"RESULT.json",wire(result));code=0
    except BaseException as exc:
        try:create(out/"FAILURE.json",wire(dict(schema="hepta.fixed-field-consumer.worker-failure.v1",
            execution_id=KEY,phase=phase,exception_type=type(exc).__name__,message=str(exc)[:4096],
            traceback=traceback.format_exc()[-16000:],counters=ledger,bindings=identities,
            partial_counts_are_completed_lower_bounds_unless_named_entered=True,automatic_retry=False)))
        except BaseException:pass
    finally:
        for writer in writers:
            try:writer.close()
            except BaseException:code=1
        try:
            need(time.monotonic()<hard_end,"FINALIZATION_INSIDE_30S")
            create(out/"WORKER_TERMINAL.json",wire(dict(schema="hepta.fixed-field-consumer.worker-terminal.v1",
                execution_id=KEY,intended_exit_code=code,phase=phase,elapsed=time.monotonic()-begin,
                counts=ledger,complete_scientific_result=code==0,external_process_exit_still_required=True)))
        except BaseException:code=1
    return code

if __name__=="__main__":raise SystemExit(main())
