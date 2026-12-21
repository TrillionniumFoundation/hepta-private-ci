"""One admitted fixed278 gain/exposure/steps computation; source-only preparation."""
import gzip,hashlib,io,json,os,resource,signal,stat,sys,time,traceback,types
from pathlib import Path

KEY="wsp601614-saved278-edit-exposure-gain-20261221-v1"
MIB=1048576
LAWS=("learned","independent")
N=278
B=(11,14,17,20)

def need(ok,message):
    if not ok:raise ValueError(message)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def read_bound(item):
    p=Path(item["path"])
    need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"canonical bound task input")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        a=os.fstat(stream.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_uid==os.getuid() and a.st_nlink==1
             and a.st_size<=MIB and not(a.st_mode&0o022),"owned bounded regular source/input")
        raw=stream.read(a.st_size+1);b=os.fstat(stream.fileno())
    need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k) for k in
         ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode")),
         "stable original whole bytes")
    need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"frozen complete pin")
    return raw
def module(name,raw,path):
    need(name not in sys.modules,"fresh explicit source module")
    value=types.ModuleType(name);value.__file__=path;value.__package__=""
    sys.modules[name]=value
    exec(compile(raw,path,"exec",dont_inherit=True),value.__dict__)
    return value
def emergency(out,name,value):
    raw=encoded(value);need(len(raw)<=MIB,"bounded failure evidence")
    fd=os.open(out/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(raw):
            wrote=os.write(fd,raw[at:]);need(wrote>0,"failure write progress");at+=wrote
        os.fsync(fd)
    finally:os.close(fd)
def interrupted(signum,frame):raise TimeoutError("bounded worker signal "+str(signum))
def main():
    need(len(sys.argv)==4,"protocol path, SHA and output")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(7,8))
    resource.setrlimit(resource.RLIMIT_AS,(256*MIB,256*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MIB,MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    signal.signal(signal.SIGALRM,interrupted);signal.signal(signal.SIGXCPU,interrupted)
    signal.alarm(10)
    begin_cpu,begin_wall=time.process_time_ns(),time.monotonic_ns()
    pp=Path(sys.argv[1]);proto_raw=pp.read_bytes()
    need(len(proto_raw)<=MIB and pin(proto_raw)["sha256"]==sys.argv[2],"frozen protocol bytes")
    p=json.loads(proto_raw)
    need(p["key"]==KEY and p["schema"]=="saved278-exposure-protocol-v1","one new objective")
    need(p["scope"]=={"states":278,"root":0,"laws":["learned","independent"],
        "B":[11,14,17,20],"fields":["G","p","Hplus","Hold"],
        "old_selected_edges":306,"saved_restoration_edges":8,"scalar_evaluations":8,
        "scalar_state_updates":2224,"DP_edge_products_max":1240,
        "DP_edge_accumulations_max":1240,"new_original_Actor_calls":0,
        "old_value_DP_calls":0,"new_LP_training_weight_or_policy_selection":0},
        "literal fixed arithmetic scope")
    out=Path(sys.argv[3])
    need(str(out)==p["scientific_output"] and out.is_absolute() and out.resolve()==out
         and out.is_dir() and not out.is_symlink() and not list(out.iterdir()),"new exact output")
    counts={"new_original_Actor_calls":0,"old_value_DP_calls":0,
            "old_a_b_recomputations":0,"new_LP_training_calls":0,
            "new_neural_weight_candidates":0,"new_policy_selections":0,
            "original_prepare_law_or_evaluate_calls":0}
    result={"key":KEY,"passed":False,"science_completed":False}
    sources={};before={};store=None;pages=[];current={};ending=False
    all_items=[p["worker"],*p["sources"].values(),*p["inputs"].values()]
    def budget():
        need(time.process_time_ns()-begin_cpu<=6000000000 and
             time.monotonic_ns()-begin_wall<=10000000000,"cooperative new-work budget")
    try:
        need(sys.version_info[:3]==(3,12,16) and sys.byteorder=="little" and
             os.sched_getaffinity(0)=={0} and os.getpriority(os.PRIO_PROCESS,0)==15,
             "declared literal local profile")
        need(not any(name.split(".")[0] in ("numpy","scipy","torch","jax","tensorflow")
                     for name in sys.modules),"no model or numerical package")
        need(set(p["sources"])=={"binder","selected","fields","pages"},"four fixed new modules")
        for item in all_items:before[item["path"]]=pin(read_bound(item))
        emergency(out,"STARTED.json",{"key":KEY,"protocol_sha256":sys.argv[2],
            "pid":os.getpid(),"stage":"all source/input pins, before new target modules",
            "new_target_function_calls_before_marker":0})
        for name in ("binder","selected","fields","pages"):
            item=p["sources"][name];sources[name]=module("exposure278_"+name,read_bound(item),item["path"])
        store=sources["pages"].Store(out)
        started=(out/"STARTED.json").read_bytes()
        store.records["STARTED.json"]={"name":"STARTED.json",**pin(started),
                                      "complete":True,"fsync_completed":True}
        store.total=len(started)
        store.json("BEFORE_SOURCE_READBACK.json",before)
        body=sources["binder"].bind(p,read_bound)
        store.json("INPUT_BINDING.json",body["binding"]);budget()
        core_item=p["inputs"]["core"]
        core=module("exposure278_original_core",body["core_raw"],core_item["path"])
        need(core.TERMINAL==(0,4,5),"original selected-action termination")
        laws={}
        for law in LAWS:
            current={"law":law,"stage":"selected_probability_normalization"}
            normalization=store.pages("SELECTED_POLD_"+law.upper(),"ascending",393216)
            pages.append(normalization)
            store.event({"law":law,"stage":"NORMALIZATION_START","counts":counts.copy()})
            old,plus,ticks,b=sources["selected"].selected_law(
                body["world"],law,body["old_actions"],body["plus_actions"],
                body["restoration"][law],[r["delta"] for r in body["causal_rows"][law]],
                core,counts,normalization.append)
            normalization_index=normalization.finish()
            for i in range(N):
                need(len(old[i])==body["causal_rows"][law][i]["edges"],
                     "selected e6 row extent matches original complete residual")
                counts["saved_selected_edge_extent_checks"]=counts.get("saved_selected_edge_extent_checks",0)+1
            store.event({"law":law,"stage":"NORMALIZATION_COMPLETE","counts":counts.copy()})
            delta=tuple(sources["selected"].saved(r["delta"],counts,"saved_delta")
                        for r in body["causal_rows"][law])
            output=store.pages("FIELDS_"+law.upper(),"descending",24576);pages.append(output)
            def phase(field,state,cs):
                budget();store.event({"law":law,"field":field,"stage":state,"counts":cs})
            def progress(field,i,text):
                budget()
                if current.get("state")!=i:current.clear();current.update(law=law,state=i,partial_values={})
                current["stage"]="new_exact_fields";current["partial_values"][field]=text
            def emit(row):
                output.append(row);current["last_complete_state"]=row["state"]
            values,failures=sources["fields"].compute(
                old,plus,ticks,body["old_actions"],body["plus_actions"],b,delta,
                counts,phase,progress,emit)
            field_index=output.finish()
            laws[law]={"root":0,"root_fields":{k:str(values[k][0]) for k in ("G","p","Hplus","Hold")},
                "all_states_saved":True,"failed_rows":failures,"all_checks_passed":not failures,
                "normalized_old_policy_rows":normalization_index,"field_rows":field_index,
                "root_is_not_reselected":True,"no_absolute_old_or_new_value_vector_recomputed":True}
        need(counts.get("selected_e6_state_rows_completed")==556 and
             counts.get("selected_e6_edges_normalized")==306 and
             counts.get("saved_restoration_edges_reused")==8 and
             counts.get("selected_probability_word_decodes_completed")==306 and
             counts.get("selected_probability_divisions_completed")==306 and
             counts.get("raw_mass_additions_completed")==306 and
             counts.get("normalization_check_additions_completed")==306 and
             counts.get("saved_delta_decodes_completed")==556 and
             counts.get("saved_b_decodes_completed")==8 and
             counts.get("saved_restoration_probability_decodes_completed")==8,
             "complete fixed selected-edge and saved-scalar scope")
        need(counts.get("scalar_passes_started")==counts.get("scalar_passes_completed")==8 and
             counts.get("state_updates_started")==counts.get("state_updates_completed")==2224 and
             counts.get("complete_four_field_rows_written")==556 and
             counts.get("saved_bound_or_range_checks")==8340 and
             counts.get("DP_edge_products_completed",0)<=1240 and
             counts.get("DP_edge_accumulations_completed",0)<=1240 and
             counts.get("DP_edge_products_started",0)==counts.get("DP_edge_products_completed",0) and
             counts.get("DP_edge_accumulations_started",0)==counts.get("DP_edge_accumulations_completed",0),
             "eight bounded scalar fields, complete operation accounting")
        result.update(science_completed=True,passed=all(x["all_checks_passed"] for x in laws.values()),
            status="FIXED278_EXACT_GAIN_EXPOSURE_AND_STEPS_COMPLETE",laws=laws,
            fixed_state_policy=body["binding"]["plus_policy"],
            fixed_actual_residual_parameters=body["binding"]["actual_residual_parameters"],
            fixed_world=body["binding"]["world"],first_hit_boundary=list(B),
            step_semantics="nonterminal selected actions; terminal selected action costs zero steps",
            step_counts_not_automatically_module_call_counts=True,
            arbitrary_initial_distribution_or_CVaR_or_NDU_not_evaluated=True,
            new_values_are_gain_and_exposure_fields_not_recomputed_old_V=True)
    except BaseException as exc:
        signal.alarm(0)
        result["error"]={"type":type(exc).__name__,"message":str(exc)[:4000],
                         "traceback":traceback.format_exc()[-12000:]}
    finally:
        signal.alarm(0)
        close_errors=[] if store is None else store.close_all()
        try:
            after={item["path"]:pin(read_bound(item)) for item in all_items}
            need(after==before and pp.read_bytes()==proto_raw,"unchanged full ending inputs and sources")
            need(resource.getrlimit(resource.RLIMIT_CPU)==(7,8) and
                 resource.getrlimit(resource.RLIMIT_AS)==(256*MIB,256*MIB) and
                 resource.getrlimit(resource.RLIMIT_FSIZE)==(MIB,MIB) and
                 os.sched_getaffinity(0)=={0},"ending literal resource profile")
            ending=True
            if store is not None and not store.poisoned:store.json("AFTER_SOURCE_READBACK.json",after)
        except BaseException as exc:
            result["ending_error"]={"type":type(exc).__name__,"message":str(exc)[:4000]}
        result.update(counts=counts,current_scalar_cursor=current,
            page_prefixes=[page.status() for page in pages],close_errors=close_errors,
            ending_full_source_inputs_passed=ending,
            counts_are_not_full_interpreter_or_bigint_instruction_counts=True,
            CPU_entry_increment_ns=time.process_time_ns()-begin_cpu,
            CPU_self_snapshot_ns=time.process_time_ns(),wall_entry_ns=time.monotonic_ns()-begin_wall,
            wait4_parent_measurement_is_separate_and_overlapping=True,automatic_retry=False)
        result["passed"]=bool(result["passed"] and ending and not close_errors and
                              store is not None and not store.poisoned and "error" not in result)
        if store is not None and not store.poisoned:
            store.json("OUTPUT_MANIFEST.json",{"files":list(store.records.values()),
                "manifest_and_result_self_excluded":True,"scientific_raw_cap":15*MIB})
            store.json("RESULT.json",result)
        else:
            result["writer_poisoned"]=bool(store is not None and store.poisoned)
            emergency(out,"FAILURE.json",result)
    print(json.dumps({"key":KEY,"passed":result["passed"],
        "science_completed":result["science_completed"],"scalar_passes_completed":
        counts.get("scalar_passes_completed",0)},sort_keys=True),flush=True)
    return 0 if result["passed"] else 2
if __name__=="__main__":raise SystemExit(main())

