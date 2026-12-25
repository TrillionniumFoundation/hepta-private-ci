"""One saved-row normalized dual and bounded exact support proof; no model or candidate."""
import hashlib,json,os,resource,signal,stat,sys,time,traceback,types
from collections import defaultdict
from pathlib import Path
KEY="wsp601614-q147-multirow-ipm-farkas-20261221-v1"
MIB=1048576
ORDER=("obstruction_codec","opposed_rows","bind_saved_lp","single_lp","bind_multirow",
       "baseline_ds_identity","dual_proposer","exact_support","verify_farkas")
PHASE_CPU={"runtime_before_inputs":6,"bind_original_rows_and_identity":6,
 "dual_input_assembly":6,"sole_dual_solver":21,"sole_return_retention":3,
 "one_exact_support_refinement":10,"independent_original_byte_verification":7}
LIMITS={"rows":18545,"coefficients":147,"dual_equalities":148,"dual_calls":1,
 "solver_time_limit":20,"solver_maxiter":1000,"support":148,
 "augmented_integer_cells":22052,"Bareiss_updates":1080548,
 "Bareiss_products":2161096,"Bareiss_divisions":1080548,
 "backsub_products":10878,"independent_adjoint_products":21756,
 "independent_RHS_products":444,"primary_integer_bits":32768,
 "primary_update_bits":65537,"rational_normalized_bits":65536,
 "rational_raw_bits":131073,"child_CPU_soft":45,"child_CPU_hard":46,
 "child_wall_seconds":60,"worker_alarm_seconds":58,"cooperative_CPU_seconds":42,
 "phase_CPU_seconds":PHASE_CPU,"AS_bytes":1073741824,
 "raw_output_bytes":67108864,"single_output_bytes":1048576,"output_files":1536,
 "raw_row_record_bytes":16384,"pivot_record_bytes":24576,
 "weight_record_bytes":33792,"contribution_record_bytes":102400,
 "context_total_bytes":1048576,"solver_return_array_bytes":2097152,
 "model_Actor_DP_training_RN32_candidate_calls":0}
CHANNELS={"dual_problem":22106824,"sole_lambda":148360,"sole_index":74180,
 "solver_arrays":2097152,"raw_rows":2*148*16384,"pivots":148*24576,
 "weights":148*33792,"adjoints":147*33792,"contributions":148*102400,
 "contexts":1048576,"ordinary_metadata":2*MIB}
def need(v,m):
    if not v:raise ValueError(m)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def basic_read(item):
    p=Path(item["path"])
    need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"fixed real source origin")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_size<=4*MIB and a.st_uid==os.getuid(),"bounded owned source")
        b=f.read(a.st_size+1);z=os.fstat(f.fileno())
    need(all(getattr(a,k)==getattr(z,k) for k in
         ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns"))
         and pin(b)=={k:item[k] for k in ("bytes","sha256")},"stable full source bytes")
    return b
def load_source(name,item):
    need(name not in sys.modules,"unique fixed source module")
    raw=basic_read(item);m=types.ModuleType(name);m.__file__=item["path"];m.__package__=""
    sys.modules[name]=m;exec(compile(raw,item["path"],"exec"),m.__dict__)
    return m
def resource_signal(signum,frame):raise TimeoutError("fixed resource signal "+str(signum))
def main():
    need(len(sys.argv)==4,"protocol, SHA, output")
    pp=Path(sys.argv[1]);pr=pp.read_bytes()
    need(len(pr)<=MIB and pin(pr)["sha256"]==sys.argv[2],"frozen complete protocol")
    protocol=json.loads(pr)
    need(protocol["schema"]=="Q147-multirow-Farkas-protocol-v1"
         and protocol["key"]==KEY and protocol["limits"]==LIMITS,"fixed multirow contract")
    output=Path(sys.argv[3])
    need(output.is_absolute() and output.resolve()==output and output.is_dir()
         and protocol["scientific_output"]==str(output) and not any(output.iterdir()),"empty fixed output")
    need(str(Path(__file__).resolve())==protocol["worker"]["path"]
         and pin(Path(__file__).read_bytes())=={k:protocol["worker"][k] for k in ("bytes","sha256")},
         "actual worker identity")
    sources=protocol["sources"]
    need(set(sources)==set(ORDER)|{"lp_runtime","lp_pages"},"complete frozen helpers")
    started_cpu=time.process_time_ns();started_wall=time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1024*MIB,1024*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MIB,MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.sched_setaffinity(0,{0});os.setpriority(os.PRIO_PROCESS,0,15)
    signal.signal(signal.SIGALRM,resource_signal);signal.signal(signal.SIGXCPU,resource_signal);signal.alarm(58)
    pages=load_source("lp_pages",sources["lp_pages"]);store=pages.Store(output)
    counts=defaultdict(int);errors=[];denied=[];cost=[];modules={};used=defaultdict(int);phase_overruns=[]
    completed=False;runtime_qualified=False;report={};current_stage="initial"
    phase_cpu=phase_wall=None;observe=recheck=loaded=before_fenv=profile=inventory=None
    original_task={};np=linprog=None
    task_items=[protocol["worker"],protocol["runtime_profile"],protocol["runtime_inventory"],protocol["inputs_manifest"]]
    task_items+=list(sources.values())+list(protocol["inputs"].values())
    def poll(stage="multirow",ordinal=0):
        counts["cooperative_budget_checks"]+=1;now=time.process_time_ns()
        if phase_overruns:raise TimeoutError("completed phase exceeded frozen deadline: "+phase_overruns[0])
        if now-started_cpu>=42_000_000_000:
            raise TimeoutError("fixed global CPU deadline "+str(stage)+" "+str(ordinal))
        if phase_cpu is not None and now-phase_cpu>=PHASE_CPU[current_stage]*1_000_000_000:
            raise TimeoutError("fixed phase CPU deadline "+current_stage+" "+str(ordinal))
    def finish_phase(ok):
        nonlocal phase_cpu,phase_wall
        if phase_cpu is None:return
        elapsed=time.process_time_ns()-phase_cpu
        exceeded=elapsed>=PHASE_CPU[current_stage]*1_000_000_000
        if exceeded:phase_overruns.append(current_stage)
        cost.append({"stage":current_stage,"completed":ok,"phase_CPU_cap_exceeded":exceeded,
                     "CPU_ns":elapsed,"wall_ns":time.monotonic_ns()-phase_wall})
        phase_cpu=phase_wall=None
        store.event({"stage":current_stage,"phase":"RETURN" if ok else "RAISE"})
    def phase(name):
        nonlocal current_stage,phase_cpu,phase_wall
        need(name in PHASE_CPU,"frozen scientific phase")
        finish_phase(True);current_stage=name
        phase_cpu=time.process_time_ns();phase_wall=time.monotonic_ns()
        store.event({"stage":name,"phase":"ENTER"})
        # A returned solver object is first preserved in full; it cannot authorize refinement.
        if name!="sole_return_retention":poll("phase_start",0)
    def put(channel,name,raw,cap=MIB):
        need(channel in CHANNELS and type(raw) is bytes and len(raw)<=cap
             and used[channel]+len(raw)<=CHANNELS[channel],"fixed complete output channel "+channel)
        used[channel]+=len(raw)
        return store.raw(name,raw)
    def metadata(name,value):
        return put("ordinary_metadata",name,pages.encoded(value))
    def array_bytes(name,raw):
        if name.startswith("DUAL_EQ_") or name.startswith("DUAL_OBJECTIVE_"):channel="dual_problem"
        elif name.startswith("SOLVER_"):channel="solver_arrays"
        elif name=="SOLE_RETURNED_LAMBDA_18545.f64le":channel="sole_lambda"
        elif name.endswith("_LAMBDA_INDICES.u32le"):channel="sole_index"
        else:raise ValueError("unexpected numerical output role "+name)
        return put(channel,name,raw)
    def limited(channel,prefix,k,value,cap):
        return put(channel,prefix+str(k).zfill(3)+".json",pages.encoded(value),cap)
    try:
        store.event({"stage":"ENTRY","phase":"START","key":KEY})
        phase("runtime_before_inputs")
        runtime=load_source("lp_runtime",sources["lp_runtime"])
        profile=json.loads(runtime.read_bound(protocol["runtime_profile"]))
        inventory=json.loads(runtime.read_bound(protocol["runtime_inventory"]))
        need(profile["runtime_inventory"]==protocol["runtime_inventory"],"same complete runtime inventory")
        observe,recheck,libc=runtime.environment(profile,inventory,counts)
        np,linprog,loaded=runtime.import_numeric(profile,inventory,libc)
        before_fenv=observe()
        for name in ORDER:modules[name]=load_source(name,sources[name])
        for item in task_items:original_task[item["path"]]=pin(runtime.read_bound(item))
        metadata("RUNTIME_BEFORE.json",{"loaded":loaded(),"fenv":before_fenv,
          "resource_limits":{"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
             "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
             "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
             "NOFILE":list(resource.getrlimit(resource.RLIMIT_NOFILE))},
          "solver_calls_before_qualification":0,"candidate_or_model_calls":0})
        runtime_qualified=True
        allowed=[x["path"] for x in task_items]+[str(pp)]
        current_maps=os.path.realpath("/proc/self/maps")
        need(current_maps=="/proc/%d/maps"%os.getpid(),"exact current PID maps alias only")
        allowed.append(current_maps)
        metadata("PROC_MAPS_CALLER_BINDING.json",{"literal_path":"/proc/self/maps",
          "canonical_current_process_path":current_maps,"current_PID_equality_checked":True,
          "arbitrary_proc_directory_allowed":False,"original_lp_runtime_source_unchanged":True})
        denied=runtime.install_audit(allowed,output,inventory["files"])
        phase("bind_original_rows_and_identity")
        manifest=json.loads(runtime.read_bound(protocol["inputs_manifest"]))
        need(manifest["inputs"]==protocol["inputs"],"all frozen input roles")
        data={name:runtime.read_bound(item) for name,item in protocol["inputs"].items()}
        def context(origin,gid,value):
            return put("contexts","GROUP_"+str(origin)+"_"+str(gid).zfill(5)+".json",
                       pages.encoded(value),MIB//2)
        expected_DS=modules["baseline_ds_identity"].bind_completed_ds(data,metadata,counts)
        saved,origins=modules["bind_multirow"].bind(data,manifest,poll,counts,context,metadata)
        selected,selection=modules["dual_proposer"].solve_once(
            np,linprog,saved,expected_DS,array_bytes,metadata,poll,phase,counts)
        finish_phase(True)
        report={"status":"UNRESOLVED_NO_ELIGIBLE_SOLE_FLOAT_SUPPORT",
                "selection":selection,"new_numerical_dual_is_not_saved_old_marginals":True,
                "original_primal_or_opposed_scan_repeated":False,
                "missing_proof_does_not_imply_feasibility":True}
        if selected is not None:
            phase("one_exact_support_refinement")
            def primary_raw(k,value):
                return limited("raw_rows","PRIMARY_ORIGINAL_",k,value,16384)
            def pivot(k,value):
                return limited("pivots","BAREISS_PIVOT_",k,value,24576)
            def weight(k,value):
                b=pages.encoded(value)
                put("weights","PRIMARY_WEIGHT_"+str(k).zfill(3)+".json",b,33792)
                # Store.close_file has completed whole-byte readback before return.
                return b
            primary,weights=modules["exact_support"].refine(
                selected,saved.raw_row,primary_raw,pivot,weight,poll,counts)
            metadata("PRIMARY_EXACT_REFINEMENT_RESULT.json",primary)
            finish_phase(True)
            report["primary_exact_refinement"]=primary
            report["status"]=primary["status"]
            if weights is not None:
                phase("independent_original_byte_verification")
                def independent_raw(k,value):
                    return limited("raw_rows","INDEPENDENT_ORIGINAL_",k,value,16384)
                def contribution(k,value):
                    return limited("contributions","EXACT_CONTRIBUTION_",k,value,102400)
                def adjoint(k,value):
                    return limited("adjoints","EXACT_ADJOINT_",k,value,33792)
                proof=modules["verify_farkas"].verify(weights,primary,saved.raw_row,origins,
                            independent_raw,contribution,adjoint,poll,counts)
                metadata("INDEPENDENT_FARKAS_RESULT.json",proof)
                finish_phase(True)
                report["independent"]=proof
                if proof["layers"]["O"]["conclusion"]=="EXACT_ORIGINAL_MIXED_STRICT_OBSTRUCTION":
                    status="EXACT_ORIGINAL_LINEAR_CONTRACT_OBSTRUCTION"
                elif any(proof["layers"][x]["closed_tau_zero_projection_excluded"] for x in ("E","D")):
                    status="EXACT_TIGHTENED_LAYER_OBSTRUCTION_ONLY"
                elif any(proof["layers"][x]["positive_tau_excluded"] for x in ("E","D")):
                    status="POSITIVE_TAU_EXCLUDED_WITHOUT_CLOSED_LAYER_PROOF"
                else:status="EXACT_MULTIPLIER_CHECKED_NO_OBSTRUCTION"
                report["status"]=status
        need(counts["dual_solver_calls_started"]==counts["dual_solver_calls_returned"]==1,
             "one complete sole numerical proposal")
        need(counts.get("Bareiss_updates",0)<=1080548
             and counts.get("Bareiss_update_products",0)<=2161096
             and counts.get("Bareiss_exact_divisions",0)<=1080548
             and counts.get("backsub_integer_rational_products",0)<=10878
             and counts.get("independent_adjoint_products",0)<=21756
             and counts.get("independent_layer_RHS_products",0)<=444,
             "all primary and independent fixed operation caps")
        need(not phase_overruns,"no completed phase exceeded its frozen CPU cap")
        completed=True
    except BaseException as exc:
        errors.append({"stage":current_stage,"type":type(exc).__name__,
                       "message":str(exc)[:4000],"traceback":traceback.format_exc()[-12000:]})
    finally:
        try:finish_phase(completed)
        except BaseException as exc:
            errors.append({"stage":"phase_close","type":type(exc).__name__,"message":str(exc)[:1000]})
        try:
            if runtime_qualified:
                after={}
                for item in task_items:after[item["path"]]=pin(runtime.read_bound(item))
                need(after==original_task and pp.read_bytes()==pr,"ending full source/input identity")
                recheck();final_fenv=observe()
                need(final_fenv["control_bits"]==before_fenv["control_bits"],"unchanged floating controls")
                metadata("RUNTIME_AFTER.json",{"loaded":loaded(),"fenv":final_fenv,
                         "task_source_input_pins_unchanged":True})
        except BaseException as exc:
            errors.append({"stage":"ending_runtime_and_source","type":type(exc).__name__,"message":str(exc)[:4000]})
        try:store.event({"stage":"ENTRY","phase":"TERMINAL","body_completed":completed,
                        "errors":len(errors),"denials":len(denied)})
        except BaseException as exc:
            errors.append({"stage":"terminal_event","type":type(exc).__name__,"message":str(exc)[:1000]})
        errors.extend({"stage":"output_close",**x} for x in store.close_all())
    completed=completed and runtime_qualified and not errors and not denied and not store.poisoned
    counts.update(new_candidates=0,new_RN32_calls=0,new_Actor_calls=0,new_forward_calls=0,
       new_H_calls=0,new_B_dot_calls=0,new_DP_calls=0,new_native_calls=0,new_training_calls=0,
       new_reserve_products=0,old_primal_solver_reruns=0,old_opposed_row_scans=0)
    try:
        store.json("COST_AND_COUNTS.json",{"counts":dict(counts),"completed_and_partial_stages":cost,
          "worker_CPU_ns":time.process_time_ns()-started_cpu,
          "worker_wall_ns":time.monotonic_ns()-started_wall,
          "requested_channel_bytes":dict(used),"actual_physical_prefix_bytes_before_terminal":store.total,
          "phase_caps_not_additional_to_global_42CPU":True,"phase_overruns":phase_overruns,
          "runtime_imports_hashing_and_original_byte_decodes_in_total_CPU":True,
          "no_cost_reset_or_retry":True},terminal=True)
        index=store.json("OUTPUT_INDEX.json",{"files":[dict(v) for v in store.records.values()],
          "poisoned":store.poisoned,"self_and_RESULT_and_ENTRY_excluded":True},terminal=True)
        result={"schema":"Q147-multirow-Farkas-result-v1","key":KEY,
          "scientific_completed":bool(completed),"errors":errors,"denied_events":denied,
          "output_poisoned":store.poisoned,"output_index":index,"counts":dict(counts),
          "report":report,"limits":LIMITS,"runtime_qualified":runtime_qualified,
          "complete_unresolved_diagnostic_is_not_target_feasibility":True,
          "Actor_F64_policy_NDU_or_deployment_qualified":False,
          "automatic_retry":False,"new_primal_or_model_parameter_proposals":0}
        result_pin=store.json("RESULT.json",result,terminal=True)
        store.json("ENTRY_RESULT.json",{"key":KEY,"scientific_completed":bool(completed),
          "entry_exit_code":0 if completed else 2,"result":result_pin,"errors":errors,
          "runtime_denials":denied,"is_independent_watchdog":False},terminal=True)
    except BaseException:
        signal.alarm(0);raise
    signal.alarm(0)
    print(json.dumps({"key":KEY,"scientific_completed":bool(completed),
                     "status":report.get("status"),"result":result_pin},sort_keys=True),flush=True)
    return 0 if completed else 2
if __name__=="__main__":raise SystemExit(main())


