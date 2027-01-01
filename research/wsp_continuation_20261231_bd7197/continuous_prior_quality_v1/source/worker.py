"""One new frozen quality run; full saved continuous joint, no new trained field."""
import sys
sys.dont_write_bytecode=True
import argparse,json,math,os,resource,signal,time,traceback
from pathlib import Path
from collections import defaultdict
from fractions import Fraction
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from quality_contract import *
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze",required=True);parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    started=time.monotonic();cpu_started=time.process_time()
    freeze_raw=Path(args.freeze).read_bytes()
    require(digest(freeze_raw)==args.freeze_sha256,"freeze identity")
    freeze=json.loads(freeze_raw);protocol=json.loads((ROOT/"PROTOCOL.json").read_bytes())
    require(inventory(ROOT)==freeze["sources"],"complete source closure")
    for item in freeze["runtime_files"]:
        require(file_digest(item["path"])==item["sha256"],"runtime file identity")
    require(sys.version==freeze["python_version"],"Python version")
    for name,value in protocol["thread_environment"].items():
        require(os.environ.get(name)==value,"thread environment")
    out=Path(args.output).resolve();require(not out.exists(),"exclusive new output")
    out.mkdir(parents=True)
    deadline=float(os.environ["CONTINUOUS_QUALITY_ABSOLUTE_DEADLINE"])
    require(started<deadline<=started+protocol["budgets"]["main_wall_seconds"],"inherited absolute deadline")
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError("scientific absolute deadline")))
    signal.setitimer(signal.ITIMER_REAL,deadline-time.monotonic())
    resource.setrlimit(resource.RLIMIT_CPU,(protocol["budgets"]["cpu_soft_seconds"],protocol["budgets"]["cpu_hard_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS,(protocol["budgets"]["address_space_bytes"],)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(protocol["budgets"]["single_output_bytes"],)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    counts={"entered":defaultdict(int),"completed":defaultdict(int)}
    active=None;branches=0;records=[];arrays={}
    def bounded():
        require(time.monotonic()<deadline,"absolute deadline")
        require(sum(p.stat().st_size for p in out.rglob("*") if p.is_file())<=protocol["budgets"]["working_output_bytes"],"working output quota")
    def invoke(name,fn,*v,**kw):
        expected=protocol["exact_call_counts"].get(name)
        if expected is not None:require(counts["entered"][name]<expected,"call ceiling "+name)
        return call(counts,name,fn,*v,**kw)
    try:
        import numpy as np
        require(np.__version__==freeze["numpy_version"],"frozen NumPy version")
        from tools.hcsn.regime_belief_20261231.model import RegimeBelief,RUNTIME_ID as observed_runtime
        from continuous_count import ContinuousCountBayes
        from frozen_oracles import oracle_step
        require(observed_runtime==RUNTIME_ID,"original baseline runtime")
        write_json(out/"STARTED.json",{"schema":"hepta.continuous-quality.started.v1","source_freeze_sha256":digest(freeze_raw),"protocol_sha256":digest((ROOT/"PROTOCOL.json").read_bytes()),"python":sys.version,"numpy":np.__version__,"pid":os.getpid(),"deadline_monotonic":deadline})
        models=[]
        for name,sha,identity in ARTIFACTS:
            raw=(ROOT/"weights"/name).read_bytes();require(digest(raw)==sha,"frozen NPZ")
            model=invoke("baseline_load",RegimeBelief.loads,raw)
            require(model.identity==identity and len(model.bank.prior)==12,"baseline identity")
            models.append(model)
        require([float(m.reset[0]) for m in models]==[1/128,0.],"reset pair")
        for name in models[0].arrays():
            if name!="reset":require(np.array_equal(models[0].arrays()[name],models[1].arrays()[name]),"only reset differs")
        from prior_edit import construct_prior_edit,initial_mass_certificate
        edited,edit_certificate=invoke("prior_edit_construct",construct_prior_edit,models[1],RegimeBelief)
        edited_raw=invoke("prior_edit_serialize",edited.dumps)
        require(len(edited_raw)<=16384,"bounded derived research NPZ")
        with (out/"PRIOR_EDIT.npz").open("xb") as f:
            f.write(edited_raw);f.flush();os.fsync(f.fileno())
        parent_raw=(ROOT/"weights"/ARTIFACTS[1][0]).read_bytes()
        def stage_and_restore():
            transaction=out/"PRIOR_EDIT_TRANSACTION_RESTORED.npz"
            receipt={"schema":"hepta.continuous-prior.prior-edit-local-rollback.v1","scope":"Isolated research file only; original input NPZ and immutable parent object untouched","parent_sha256":digest(parent_raw),"edited_sha256":digest(edited_raw),"staged":False,"stage_loaded":False,"restored":False,"restore_loaded":False}
            with transaction.open("xb") as f:
                f.write(parent_raw);f.flush();os.fsync(f.fileno())
            staged_model=None
            try:
                with transaction.open("wb") as f:
                    f.write(edited_raw);f.flush();os.fsync(f.fileno())
                require(transaction.read_bytes()==edited_raw,"staged research NPZ exact bytes")
                receipt["staged"]=True
                staged_model=invoke("prior_edit_stage_reload",RegimeBelief.loads,transaction.read_bytes())
                require(staged_model.identity==edited.identity and staged_model.parent==models[1].identity,"staged identity and parent")
                for name in edited.arrays():require(staged_model.arrays()[name].tobytes()==edited.arrays()[name].tobytes(),"stage all tensor bytes")
                receipt["stage_loaded"]=True
            finally:
                try:
                    with transaction.open("wb") as f:
                        f.write(parent_raw);f.flush();os.fsync(f.fileno())
                    require(transaction.read_bytes()==parent_raw,"restored original research NPZ")
                    receipt["restored"]=True
                    restored=invoke("prior_edit_restore_reload",RegimeBelief.loads,transaction.read_bytes())
                    require(restored.identity==models[1].identity and restored.parent==models[1].parent,"restored original identity/lineage")
                    for name in restored.arrays():require(restored.arrays()[name].tobytes()==models[1].arrays()[name].tobytes(),"reverse all original tensors")
                    receipt["restore_loaded"]=True
                finally:write_json(out/"PRIOR_EDIT_ROLLBACK.json",receipt)
            return staged_model
        edited=invoke("prior_edit_transaction",stage_and_restore)
        initial_probe=invoke("prior_edit_initial_probe",edited.initial)
        edit_certificate=invoke("prior_edit_initial_certificate",initial_mass_certificate,initial_probe,edit_certificate)
        edit_certificate["derived_npz_sha256"]=digest(edited_raw)
        edit_certificate["parent_npz_sha256"]=digest(parent_raw)
        write_json(out/"PRIOR_EDIT_CERTIFICATE.json",edit_certificate)
        models.append(edited)
        table_started=time.monotonic()
        continuous=invoke("continuous_construct",ContinuousCountBayes,64,1,1,1,1)
        table_seconds=time.monotonic()-table_started
        inputs=invoke("input_generation",fresh_inputs,counts)
        with (out/"INPUTS.jsonl").open("x") as f:
            for row in inputs:f.write(json.dumps(row,sort_keys=True,allow_nan=False)+"\n")
            f.flush();os.fsync(f.fileno())
        arrays={name:np.lib.format.open_memmap(out/(name+".npy"),mode="w+",dtype="<f8",shape=shape) for name,shape in SHAPES.items()}
        for array in arrays.values():array.fill(np.nan)
        joint_file=(out/"continuous_joint.f64le").open("xb")
        state_index=[];maximum_continuous_mass_error=0.
        with joint_file:
            for row_index,row in enumerate(inputs):
                active={"row":row_index,"phase":"oracle"}
                obs=row["observations"];truth=row["latent_truth"]
                q=Fraction(1,2);exact_values=[]
                arrays["oracle_posterior"][row_index,0]=.5
                for t,x in enumerate(obs):
                    forecast,q=invoke("main_oracle_step",oracle_step,q,x,t,Fraction(1,row["hazard_denominator"]))
                    arrays["oracle_forecast"][row_index,t]=float(forecast)
                    arrays["oracle_posterior"][row_index,t+1]=float(q)
                    exact_values.append(q)
                baseline_seconds=[]
                for mi,model in enumerate(models):
                    active={"row":row_index,"phase":"baseline","method":mi};clock=time.monotonic()
                    state=invoke("baseline_initial",model.initial)
                    arrays["baseline_log_joint"][mi,row_index,0]=state.log_joint
                    for t,x in enumerate(obs):
                        arrays["baseline_forecast"][mi,row_index,t]=invoke("baseline_forecast",model.forecast_plus,state)
                        state,_=invoke("baseline_step",model.step,x,state)
                        arrays["baseline_outputs"][mi,row_index,t]=invoke("baseline_outputs",model.outputs,state)
                        arrays["baseline_log_joint"][mi,row_index,t+1]=state.log_joint
                    baseline_seconds.append(time.monotonic()-clock)
                active={"row":row_index,"phase":"continuous"};clock=time.monotonic()
                state=invoke("continuous_initial",continuous.initial)
                def save_state(state):
                    raw=np.asarray(state.masses,dtype="<f8").tobytes()
                    offset=joint_file.tell();joint_file.write(raw)
                    state_index.append({"row":row_index,"cursor":state.cursor,"offset":offset,"bytes":len(raw),"sha256":digest(raw)})
                invoke("continuous_state_serializations",save_state,state)
                for t,x in enumerate(obs):
                    active={"row":row_index,"phase":"continuous","cursor":t}
                    step=invoke("continuous_step",continuous.step,x,state)
                    branches+=step.evaluated_branches;state=step.state
                    summary=invoke("continuous_summary",continuous.summary,state)
                    half=len(state.masses)//2
                    plus=math.fsum(state.masses[half:]);minus=math.fsum(state.masses[:half])
                    mass_sum=math.fsum(state.masses)
                    maximum_continuous_mass_error=max(maximum_continuous_mass_error,abs(mass_sum-1))
                    arrays["continuous_forecast"][row_index,t]=step.forecast_plus
                    arrays["continuous_outputs"][row_index,t]=(plus,minus)
                    arrays["continuous_summary"][row_index,t]=[summary[n] if n!="mass_sum" else mass_sum for n in SUMMARY_COLUMNS]
                    invoke("continuous_state_serializations",save_state,state)
                    bounded()
                continuous_seconds=time.monotonic()-clock
                previous=None
                for t,x in enumerate(obs):
                    def last_values(x,previous):
                        return (.5 if previous is None else float(previous==1)),float(x==1)
                    f,p=invoke("last_step",last_values,x,previous)
                    arrays["last_forecast"][row_index,t]=f;arrays["last_posterior"][row_index,t]=p
                    previous=x
                active={"row":row_index,"phase":"scoring"}
                metrics={}
                metrics[METHODS[0]]=invoke("metric_streams",stream_metrics,obs,truth,arrays["continuous_forecast"][row_index],arrays["continuous_outputs"][row_index,:,0],arrays["continuous_outputs"][row_index,:,1])
                for mi,name in enumerate(BANK_METHODS):
                    logprob=np.logaddexp.reduce(arrays["baseline_log_joint"][mi,row_index,1:],axis=1)
                    metrics[name]=invoke("metric_streams",stream_metrics,obs,truth,arrays["baseline_forecast"][mi,row_index],arrays["baseline_outputs"][mi,row_index,:,0],arrays["baseline_outputs"][mi,row_index,:,1],latent_logprob=logprob)
                last=arrays["last_posterior"][row_index]
                metrics["last_observation"]=invoke("metric_streams",stream_metrics,obs,truth,arrays["last_forecast"][row_index],last,1-last)
                op=arrays["oracle_posterior"][row_index,1:]
                metrics["oracle"]=invoke("metric_streams",stream_metrics,obs,truth,arrays["oracle_forecast"][row_index],op,1-op,exact_oracle=exact_values)
                record={k:row[k] for k in ("family","pair","seed","mirror")}
                record["completed_counts_snapshot"]=json.loads(json.dumps(counts))
                record.update(metrics=metrics,oracle_terminal_fraction=[str(q.numerator),str(q.denominator)],continuous_seconds=continuous_seconds,baseline_seconds=baseline_seconds)
                records.append(record)
                write_json(out/("record_%03d.json"%row_index),record)
                joint_file.flush();os.fsync(joint_file.fileno())
                for array in arrays.values():array.flush()
                bounded()
        active={"phase":"saved_record_verifier"}
        for array in arrays.values():
            array.flush();require(np.isfinite(array).all(),"complete finite arrays")
        require((out/"continuous_joint.f64le").stat().st_size==93717504,"full joint exact byte count")
        write_json(out/"CONTINUOUS_STATE_INDEX.json",{"layout":"negative plane then positive; within plane flips outer, matches inner; t0 two initial masses","states":state_index,"raw_bytes":93717504})
        from verify_saved import verify_saved
        verification=invoke("saved_verifier",verify_saved,ROOT,out,counts)
        write_json(out/"SAVED_CHECK.json",verification)
        for name,expected in protocol["exact_call_counts"].items():
            require(counts["entered"][name]==expected and counts["completed"][name]==expected,"complete exact call counts "+name)
        require(branches<=22364288,"dense branch upper bound")
        require(inventory(ROOT)==freeze["sources"],"source unchanged")
        for item in freeze["runtime_files"]:
            require(file_digest(item["path"])==item["sha256"],"runtime unchanged")
        families=summarize(records)
        for family in families:
            independent=verification["independent_family_means"][family]
            for method in METHODS:
                for metric in METRICS:
                    observed=families[family]["means"][method][metric];expected=independent[method][metric]
                    require((observed is None and expected is None) or (observed is not None and expected is not None and abs(observed-expected)<=1e-10),"independent family mean")
            primary=independent["continuous_uniform_prior"]["latent_nll"]-independent["rho_1_128"]["latent_nll"]
            require(abs(families[family]["primary_mean_continuous_minus_rho_1_128_latent_nll"]-primary)<=1e-10,"independent primary aggregate")
            for metric in METRICS:
                secondary=independent["prior_edit"][metric]-independent["rho_0"][metric]
                require(abs(families[family]["secondary_mean_prior_edit_minus_rho_0"][metric]-secondary)<=1e-10,"independent prior-only aggregate")
        result={"schema":"hepta.continuous-prior.new-seed-quality.v1","status":"COMPLETED_DIAGNOSTIC_ONLY","accepted_diagnostic":True,"quality_improvement_required_for_acceptance":False,"production_adoption":False,"NDU_or_market_gain_claimed":False,"original_task_gates_changed":False,"old_panel_reads":0,"new_weight_edits":1,"prior_only_research_artifact":True,"prior_edit_certificate_sha256":file_digest(out/"PRIOR_EDIT_CERTIFICATE.json"),"new_fits":0,"native_calls":0,"records":64,"independent_seed_pairs":32,"supplied_observations":4096,"families":families,"actual_call_counts":counts,"continuous_evaluated_branches_completed":branches,"dense_branch_upper_bound":22364288,"table_precomputation_seconds":table_seconds,"maximum_continuous_mass_sum_error":maximum_continuous_mass_error,"continuous_64_step_exact_reference_bound_claimed":False,"prior_short_flow_math_qualification_reexecuted":False,"input_sha256":file_digest(out/"INPUTS.jsonl"),"continuous_joint_sha256":file_digest(out/"continuous_joint.f64le"),"source_freeze_sha256":digest(freeze_raw),"worker_wall_to_result_seconds":time.monotonic()-started,"worker_cpu_to_result_seconds":time.process_time()-cpu_started,"scope":"Two previously known families, newly frozen seeds; descriptive paired quality. Hard-last NLL may be +infinity, represented by null and positive zero-probability counts. Continuous64 finite stream checks do not upgrade the old exact short-flow qualification."}
        write_json(out/"RESULT.json",result)
        write_json(out/"MANIFEST.json",inventory(out))
        for path in sorted(out.iterdir()):
            if path.is_file():
                with path.open("rb") as f:os.fsync(f.fileno())
        bounded()
        receipt={"schema":"hepta.continuous-prior.worker-terminal.v1","status":"completed","result_sha256":file_digest(out/"RESULT.json"),"manifest_sha256":file_digest(out/"MANIFEST.json"),"actual_call_counts":counts,"source_unchanged":True,"worker_wall_through_fsync_seconds":time.monotonic()-started,"worker_cpu_through_fsync_seconds":time.process_time()-cpu_started,"rusage":list(resource.getrusage(resource.RUSAGE_SELF)),"continuous_64_step_exact_reference_bound_claimed":False}
        write_json(out/"WORKER_TERMINAL.json",receipt);bounded()
        signal.setitimer(signal.ITIMER_REAL,0)
        print(json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL,0)
        failure={"schema":"hepta.continuous-prior.worker-failure.v1","status":"failed","error":repr(error),"trace":traceback.format_exc(),"active":active,"completed_records":len(records),"actual_call_counts":counts,"continuous_evaluated_branches_completed":branches,"incomplete_call_work_is_unknown":True,"worker_wall_seconds":time.monotonic()-started,"worker_cpu_seconds":time.process_time()-cpu_started}
        try:write_json(out/"FAILURE.json",failure)
        except BaseException:pass
        raise
if __name__=="__main__":main()
