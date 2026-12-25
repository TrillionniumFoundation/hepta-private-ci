"""One exact saved-row obstruction scan; no optimizer, model or candidate."""
import hashlib,json,os,resource,signal,stat,struct,sys,time,traceback,types,zipfile
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
KEY="wsp601614-q147-joint-exact-opposed-rows-20261221-v1"
MIB=1048576
ORDER=("obstruction_codec","opposed_rows","bind_saved_lp","verify_support")
LIMITS={"saved_rows":18251,"box_rows":294,"all_rows":18545,"normal_words":2726115,
 "strongest_and_group_comparisons":111270,"supports":3,"independent_rows":6,
 "independent_normal_words":882,"original_RHS_fraction_decodes":13165,
 "new_RHS_fraction_decodes":5086,"reserve_fraction_decodes":18251,
 "guarded_RHS_additions":18251,"input_rational_bits":8192,
 "guarded_rational_bits":16385,"explicit_comparison_product_bits":32770,
 "independent_sum_bits":32771,"child_CPU_soft":15,"child_CPU_hard":16,
 "child_wall_seconds":25,"worker_alarm_seconds":23,"cooperative_CPU_seconds":12,
 "AS_bytes":536870912,"raw_output_bytes":33554432,"single_output_bytes":1048576,
 "output_files":2048,"group_or_constant_row_bytes":1024,"raw_support_bytes":262144,
 "solver_Actor_DP_native_training_candidate_calls":0}
def need(v,m):
    if not v:raise ValueError(m)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def basic_read(item):
    p=Path(item["path"])
    need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"real fixed source origin")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_size<=4*MIB and a.st_uid==os.getuid(),"bounded owned source")
        raw=f.read(a.st_size+1);b=os.fstat(f.fileno())
    need(all(getattr(a,k)==getattr(b,k) for k in
             ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns"))
         and pin(raw)=={k:item[k] for k in ("bytes","sha256")},"whole stable source")
    return raw
def load_source(name,item):
    need(name not in sys.modules,"unique fixed module")
    raw=basic_read(item);module=types.ModuleType(name)
    module.__file__=item["path"];module.__package__=""
    sys.modules[name]=module
    exec(compile(raw,item["path"],"exec"),module.__dict__)
    return module
def resource_signal(signum,frame):
    raise TimeoutError("fixed diagnostic resource signal "+str(signum))
def loaded_origins(profile,inventory):
    allowed={x["path"]:x for x in inventory["files"]}
    task=set(profile["task_source_paths"]);modules=[]
    for name,module in sorted(sys.modules.items()):
        path=getattr(module,"__file__",None)
        if not path or not os.path.isabs(path):continue
        p=str(Path(path).resolve())
        if p in allowed:
            modules.append({"module":name,"path":p,"sha256":allowed[p]["sha256"]})
        else:need(p in task,"unbound module origin: "+name)
    mappings=set()
    with open("/proc/self/maps","r") as f:
        for line in f:
            fields=line.rstrip().split(None,5)
            if len(fields)==6 and fields[5].startswith("/") and "x" in fields[1]:
                path=fields[5];need(not path.endswith(" (deleted)"),"no deleted image")
                p=str(Path(path).resolve());need(p in allowed,"unbound executable mapping: "+p)
                mappings.add(p)
    need(not any(x in sys.modules for x in ("numpy","scipy","threadpoolctl")),"no numerical package imports")
    return {"modules":modules,"executable_mappings":[{"path":p,"sha256":allowed[p]["sha256"]} for p in sorted(mappings)],
            "numerical_packages_imported":False,"threadpool_adapter_called":False,
            "PYTHONHASHSEED_claimed":False,"runtime_inventory_scope":"whole prior frozen image; only stdlib and task helpers loaded"}
class Rows:
    def __init__(self,store,label):
        self.store,self.label=store,label;self.item=None;self.parts=[];self.rows=0;self.page_rows=0
    def append(self,row):
        need(self.rows<18545,"bounded output row count")
        raw=(json.dumps(row,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(raw)<=1024,"full group/constant record cap")
        if self.item is not None and (self.page_rows==256 or self.item["record"]["bytes"]+len(raw)>MIB//2):self.close()
        if self.item is None:
            self.item=self.store.open_file(self.label+"_"+str(len(self.parts)).zfill(3)+".jsonl")
            self.item["record"].update(first_row=self.rows,completed_row_writes=0)
            self.parts.append(self.item["record"]);self.page_rows=0
        self.store.write_piece(self.item,raw);self.rows+=1;self.page_rows+=1
        self.item["record"]["completed_row_writes"]+=1
    def close(self):
        if self.item is not None:self.store.close_file(self.item);self.item=None
    def finish(self):
        self.close()
        return {"rows":self.rows,"parts":self.parts,"row_bytes_max":1024,
                "page_bytes_max":MIB//2,"page_rows_max":256}
def main():
    need(len(sys.argv)==4,"protocol, SHA and output")
    pp=Path(sys.argv[1]);pr=pp.read_bytes()
    need(len(pr)<=MIB and pin(pr)["sha256"]==sys.argv[2],"complete frozen protocol")
    protocol=json.loads(pr)
    need(protocol["schema"]=="Q147-exact-opposed-protocol-v1" and protocol["key"]==KEY
         and protocol["limits"]==LIMITS,"fixed diagnostic contract")
    output=Path(sys.argv[3])
    need(output.is_absolute() and output.resolve()==output and output.is_dir()
         and protocol["scientific_output"]==str(output) and not any(output.iterdir()),"empty fixed scientific output")
    need(str(Path(__file__).resolve())==protocol["worker"]["path"] and
         pin(Path(__file__).read_bytes())=={k:protocol["worker"][k] for k in ("bytes","sha256")},"actual worker bytes")
    sources=protocol["sources"]
    need(set(sources)==set(ORDER)|{"lp_runtime","obstruction_pages"},"complete fixed helpers")
    started_cpu=time.process_time_ns();started_wall=time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(15,16))
    resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MIB,MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.sched_setaffinity(0,{0});os.setpriority(os.PRIO_PROCESS,0,15)
    signal.signal(signal.SIGALRM,resource_signal);signal.signal(signal.SIGXCPU,resource_signal);signal.alarm(23)
    pages=load_source("obstruction_pages",sources["obstruction_pages"]);store=pages.Store(output)
    counts=defaultdict(int);errors=[];denied=[];cost=[];streams=[];modules={}
    completed=False;runtime_qualified=False;report={};current_stage="initial"
    observe=recheck=before_fenv=runtime_inventory=profile=None;original_task={}
    task_items=[protocol["worker"],protocol["runtime_profile"],protocol["runtime_inventory"],protocol["inputs_manifest"]]
    task_items+=list(sources.values())+list(protocol["inputs"].values())
    def poll(stage="exact_diagnostic",ordinal=0):
        counts["cooperative_budget_checks"]+=1
        if time.process_time_ns()-started_cpu>=12_000_000_000:
            raise TimeoutError("fixed cooperative CPU budget in "+str(stage)+" at "+str(ordinal))
    def run_stage(name,fn):
        nonlocal current_stage
        current_stage=name;poll(name);store.event({"stage":name,"phase":"ENTER"})
        c=time.process_time_ns();w=time.monotonic_ns();ok=False
        try:
            value=fn();ok=True;return value
        finally:
            cost.append({"stage":name,"completed":ok,"CPU_ns":time.process_time_ns()-c,"wall_ns":time.monotonic_ns()-w})
            store.event({"stage":name,"phase":"RETURN" if ok else "RAISE"})
    try:
        store.event({"stage":"ENTRY","phase":"START","key":KEY})
        runtime=load_source("lp_runtime",sources["lp_runtime"])
        def qualify_runtime():
            nonlocal profile,runtime_inventory,observe,recheck,before_fenv
            profile=json.loads(runtime.read_bound(protocol["runtime_profile"]))
            runtime_inventory=json.loads(runtime.read_bound(protocol["runtime_inventory"]))
            need(profile["runtime_inventory"]==protocol["runtime_inventory"],"exact prior whole inventory")
            need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,"isolated source-only loader")
            observe,recheck,libc=runtime.environment(profile,runtime_inventory,counts)
            before_fenv=observe()
            for name in ORDER:modules[name]=load_source(name,sources[name])
            for item in task_items:original_task[item["path"]]=pin(runtime.read_bound(item))
            store.json("RUNTIME_BEFORE.json",{"loaded":loaded_origins(profile,runtime_inventory),"fenv":before_fenv,
                "resource_limits":{"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
                   "AS":list(resource.getrlimit(resource.RLIMIT_AS)),"FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                   "NOFILE":list(resource.getrlimit(resource.RLIMIT_NOFILE))},"scientific_calls_before_qualification":0})
        run_stage("runtime_before_saved_row_interpretation",qualify_runtime);runtime_qualified=True
        allowed=[x["path"] for x in task_items]+[str(pp)]
        current_maps=os.path.realpath("/proc/self/maps")
        need(current_maps=="/proc/%d/maps"%os.getpid(),"current PID maps alias only")
        allowed.append(current_maps)
        store.json("PROC_MAPS_CALLER_BINDING.json",{"literal_path":"/proc/self/maps",
            "canonical_current_process_path":current_maps,"current_PID_equality_checked":True,
            "arbitrary_proc_directory_allowed":False,"original_lp_runtime_source_unchanged":True})
        denied=runtime.install_audit(allowed,output,runtime_inventory["files"])
        def bind():
            manifest=json.loads(runtime.read_bound(protocol["inputs_manifest"]))
            need(manifest["inputs"]==protocol["inputs"],"all335 exact original input pins")
            raw={name:runtime.read_bound(item) for name,item in protocol["inputs"].items()}
            return modules["bind_saved_lp"].SavedRows(raw,manifest,poll,counts)
        bound=run_stage("bind_original_producer_rows_and_scalar_prefix",bind)
        store.json("BOUND_SAVED_ROWS_RESULT.json",bound.report)
        groups=Rows(store,"DIRECTION_GROUPS");constants=Rows(store,"CONSTANT_ROWS");streams.extend((groups,constants))
        diagnosis=run_stage("one_complete_18545_exact_scan",
            lambda:modules["opposed_rows"].scan(bound.rows(),groups.append,constants.append,poll,counts))
        store.json("DIRECTION_GROUPS_INDEX.json",groups.finish())
        store.json("CONSTANT_ROWS_INDEX.json",constants.finish())
        need(groups.rows+constants.rows<=18545,"joint group+constant row capacity")
        store.json("PRIMARY_SCAN_RESULT.json",diagnosis)
        def raw_support(layer,value):
            raw=pages.encoded(value);need(len(raw)<=262144,"complete original support output cap")
            store.raw("SUPPORT_"+layer+"_ORIGINALS.json",raw)
        def proof_support(layer,value):
            raw=pages.encoded(value);need(len(raw)<=262144,"complete proof output cap")
            store.raw("SUPPORT_"+layer+"_EXACT_PROOF.json",raw)
        proofs=run_stage("independent_raw_support_verification",
            lambda:modules["verify_support"].verify(diagnosis["first_supports"],bound.raw_row,
                                                      raw_support,proof_support,poll,counts))
        store.json("INDEPENDENT_SUPPORTS_RESULT.json",proofs)
        present=[x for x in ("O","E","D") if proofs[x].get("independently_verified") is True]
        status="EXACT_ORIGINAL_LINEAR_CONTRACT_OBSTRUCTION" if "O" in present else (
            "EXACT_TIGHTENED_LAYER_OBSTRUCTION_ONLY" if present else "NARROW_DIAGNOSTIC_UNRESOLVED")
        report={"status":status,"verified_layers":present,"primary_scan":diagnosis,
                "supports":proofs,"all_original_rows_and_groups_completed":True,
                "no_support_does_not_prove_feasibility":True,
                "E_or_D_only_does_not_prove_O_feasible":True,
                "stored_null_solver_marginals_replaced":False,
                "original_constant_trust_predicates_recomputed":False}
        need(counts["rows_scanned"]==18545 and counts["normal_word_gates"]==2726115
             and counts["original_active_RHS_Fraction_decodes"]==13165
             and counts["new_original_RHS_Fraction_decodes"]==5086
             and counts["saved_reserve_Fraction_decodes"]==18251
             and counts["original_plus_saved_reserve_additions"]==18251
             and counts["box_identical_RHS_checks"]==294,"complete fixed operation axes")
        completed=True
    except BaseException as exc:
        errors.append({"stage":current_stage,"type":type(exc).__name__,"message":str(exc)[:4000],
                       "traceback":traceback.format_exc()[-12000:]})
    finally:
        for stream in streams:
            try:stream.close()
            except BaseException as exc:errors.append({"stage":"page_close","type":type(exc).__name__,"message":str(exc)[:1000]})
        try:
            if runtime_qualified:
                after={}
                for item in task_items:after[item["path"]]=pin(runtime.read_bound(item))
                need(after==original_task and pp.read_bytes()==pr,"complete ending source/input byte identity")
                recheck();final_fenv=observe()
                need(final_fenv["control_bits"]==before_fenv["control_bits"],"unchanged floating controls; sticky flags retained")
                store.json("RUNTIME_AFTER.json",{"loaded":loaded_origins(profile,runtime_inventory),
                    "fenv":final_fenv,"task_source_input_pins_unchanged":True})
        except BaseException as exc:
            errors.append({"stage":"ending_runtime_and_source","type":type(exc).__name__,"message":str(exc)[:4000]})
        try:store.event({"stage":"ENTRY","phase":"TERMINAL","body_completed":completed,"errors":len(errors),"denials":len(denied)})
        except BaseException as exc:errors.append({"stage":"terminal_event","type":type(exc).__name__,"message":str(exc)[:1000]})
        errors.extend({"stage":"input_or_output_close",**x} for x in store.close_all())
    completed=completed and runtime_qualified and not errors and not denied and not store.poisoned
    counts.update(new_solver_calls=0,new_candidates=0,new_RN32_calls=0,new_Actor_calls=0,
       new_forward_calls=0,new_H_calls=0,new_B_dot_calls=0,new_DP_calls=0,new_native_calls=0,new_training_calls=0,
       new_reserve_products=0)
    try:
        store.json("COST_AND_COUNTS.json",{"counts":dict(counts),"completed_and_partial_stages":cost,
            "worker_CPU_ns":time.process_time_ns()-started_cpu,"worker_wall_ns":time.monotonic_ns()-started_wall,
            "partial_scope":"global counters and complete pages; independent raw support saved before its verification",
            "runtime_and_input_hashing_in_total_CPU":True,"no_cost_reset_or_retry":True},terminal=True)
        index=store.json("OUTPUT_INDEX.json",{"files":[dict(v) for v in store.records.values()],
            "poisoned":store.poisoned,"self_and_RESULT_and_ENTRY_excluded":True},terminal=True)
        result={"schema":"Q147-exact-opposed-result-v1","key":KEY,"scientific_completed":bool(completed),
            "errors":errors,"denied_events":denied,"output_poisoned":store.poisoned,"output_index":index,
            "counts":dict(counts),"report":report,"limits":LIMITS,"runtime_qualified":runtime_qualified,
            "negative_or_unresolved_complete_diagnostic_is_scientific_completion":True,
            "Actor_DP_NDU_or_deployment_qualified":False,"no_automatic_retry":True,
            "original_joint_LP_rerun":False,"original_numeric_infeasibility_alone_is_exact_proof":False}
        result_pin=store.json("RESULT.json",result,terminal=True)
        store.json("ENTRY_RESULT.json",{"key":KEY,"scientific_completed":bool(completed),
            "entry_exit_code":0 if completed else 2,"result":result_pin,"errors":errors,
            "runtime_denials":denied,"is_independent_watchdog":False},terminal=True)
    except BaseException:
        signal.alarm(0);raise
    signal.alarm(0)
    print(json.dumps({"key":KEY,"scientific_completed":bool(completed),"status":report.get("status"),
                      "result":result_pin},sort_keys=True),flush=True)
    return 0 if completed else 2
if __name__=="__main__":raise SystemExit(main())

