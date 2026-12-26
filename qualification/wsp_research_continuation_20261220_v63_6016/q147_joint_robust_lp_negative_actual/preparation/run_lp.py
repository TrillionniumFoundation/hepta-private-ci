"""One fixed Q147 LP and complete stored-candidate posterior; root dispatch only."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import types
from collections import defaultdict
from fractions import Fraction as F

KEY="wsp601614-six-root-Q147-joint-robust-lp-20261221-v1"
MIB=1048576
ORDER=("shared_rows","shared_q147_codec","load_shared_problem","rational_f32",
       "exact_f32_round","directed_outer_box","compile_action_rows","single_lp",
       "freeze_lp_candidate","exact_shared_final","bind_lp_inputs",
       "joint_robust_rows","joint_single_lp")
LIMITS={"states":1569,"comparison_rows":7845,"coefficient_copies":768810,
 "solver_calls":1,"solver_iterations":1000,"solver_seconds":20,
 "candidate_checkpoints":1,"candidate_RN32_coordinates":147,
 "domain_directed_endpoints":294,"old_original_checks":46686,
 "old_exact_Q_terms":1290170,"new_exact_Q_terms":768810,
 "joint_comparison_rows":18251,"joint_dense_words":1935255,
 "joint_reserve_terms":1510082,"joint_reserve_row_bytes":2048,
 "child_CPU_soft":45,"child_CPU_hard":46,"child_wall_seconds":60,
 "worker_alarm_seconds":58,"cooperative_CPU_seconds":42,"AS_bytes":1073741824,
 "raw_output_bytes":67108864,"single_output_bytes":1048576,"output_files":2048,
 "new_Actor_DP_native_training_calls":0}

def need(ok,why):
    if not ok:raise ValueError(why)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def basic_read(item):
    p=Path(item["path"])
    need(p.is_absolute() and p.resolve()==p and not p.is_symlink(),"real fixed source origin")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_size<=4*MIB and a.st_uid==os.getuid(),
             "bounded owned source")
        raw=f.read(a.st_size+1);b=os.fstat(f.fileno())
    need(all(getattr(a,k)==getattr(b,k) for k in
         ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns"))
         and pin(raw)=={k:item[k] for k in ("bytes","sha256")},"complete stable source")
    return raw
def load_source(name,item):
    need(name not in sys.modules,"unique fixed source module")
    raw=basic_read(item);module=types.ModuleType(name)
    module.__file__=item["path"];module.__package__=""
    sys.modules[name]=module
    exec(compile(raw,item["path"],"exec"),module.__dict__)
    return module
def dyadic(value):
    need(type(value) is F and value.denominator&(value.denominator-1)==0,"exact dyadic output")
    return [format(value.numerator,"x"),value.denominator.bit_length()-1]
def resource_signal(signum,frame):
    raise TimeoutError("fixed scientific resource signal "+str(signum))

class Rows:
    """Bounded full row retention, independent of mathematical selection."""
    def __init__(self,store,label,row_cap=8192):
        self.store,self.label,self.row_cap=store,label,row_cap
        self.item=None;self.parts=[];self.rows=0;self.page_rows=0
    def append(self,value):
        raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(raw)<=self.row_cap,"bounded complete row")
        if self.item is not None and (self.page_rows==256
              or self.item["record"]["bytes"]+len(raw)>MIB//2):self.close()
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
        return {"rows":self.rows,"parts":self.parts,"page_bytes_max":MIB//2,
                "page_rows_max":256,"row_bytes_max":self.row_cap}

def main():
    need(len(sys.argv)==4,"protocol, SHA, scientific output")
    protocol_path=Path(sys.argv[1]);protocol_raw=protocol_path.read_bytes()
    need(len(protocol_raw)<=MIB and pin(protocol_raw)["sha256"]==sys.argv[2],"protocol whole bytes")
    protocol=json.loads(protocol_raw)
    need(protocol["schema"]=="six-root-Q147-joint-robust-lp-protocol-v1" and protocol["key"]==KEY
         and protocol["limits"]==LIMITS,"fixed problem and literal limits")
    output=Path(sys.argv[3])
    need(output.is_absolute() and output.resolve()==output and output.is_dir()
         and protocol["scientific_output"]==str(output) and not any(output.iterdir()),
         "empty precreated private scientific directory")
    need(str(Path(__file__).resolve())==protocol["worker"]["path"]
         and pin(Path(__file__).read_bytes())==
             {k:protocol["worker"][k] for k in ("bytes","sha256")},"actual worker source")
    sources=protocol["sources"]
    need(set(sources)==set(ORDER)|{"lp_runtime","lp_pages"},"complete fixed helper set")
    started_cpu=time.process_time_ns();started_wall=time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1024*MIB,1024*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MIB,MIB))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.sched_setaffinity(0,{0});os.setpriority(os.PRIO_PROCESS,0,15)
    signal.signal(signal.SIGALRM,resource_signal)
    signal.signal(signal.SIGXCPU,resource_signal);signal.alarm(58)
    pages=load_source("lp_pages",sources["lp_pages"]);store=pages.Store(output)
    count=defaultdict(int);errors=[];denied=[];cost=[];modules={}
    streams=[];report={};completed=False;runtime_qualified=False
    observe=recheck=loaded=None;before_fenv=None;current_stage="initial";runtime_inventory=None
    task_items=[protocol["worker"],protocol["runtime_profile"],protocol["runtime_inventory"]]
    task_items+=list(sources.values())+list(protocol["inputs"].values())
    original_task={}
    def poll(stage="bounded_science",ordinal=0):
        count["cooperative_budget_checks"]+=1
        if time.process_time_ns()-started_cpu>=42_000_000_000:
            raise TimeoutError("fixed cooperative CPU budget in "+str(stage)+" at "+str(ordinal))
    def run_stage(name,fn):
        nonlocal current_stage
        current_stage=name;poll(name,0);store.event({"stage":name,"phase":"ENTER"})
        c=time.process_time_ns();w=time.monotonic_ns();ok=False
        try:
            value=fn();ok=True;return value
        finally:
            cost.append({"stage":name,"completed":ok,"CPU_ns":time.process_time_ns()-c,
                         "wall_ns":time.monotonic_ns()-w})
            store.event({"stage":name,"phase":"RETURN" if ok else "RAISE"})
    def new_rows(label,cap=8192):
        value=Rows(store,label,cap);streams.append(value);return value
    try:
        store.event({"stage":"ENTRY","phase":"START","key":KEY})
        runtime=load_source("lp_runtime",sources["lp_runtime"])
        def qualify_runtime():
            nonlocal observe,recheck,loaded,before_fenv,runtime_inventory
            profile=json.loads(runtime.read_bound(protocol["runtime_profile"]))
            runtime_inventory=json.loads(runtime.read_bound(protocol["runtime_inventory"]))
            need(profile["runtime_inventory"]==protocol["runtime_inventory"],"profile inventory pin")
            observe,recheck,libc=runtime.environment(profile,runtime_inventory,count)
            before_fenv=observe()
            np,linprog,loaded=runtime.import_numeric(profile,runtime_inventory,libc)
            for name in ORDER:modules[name]=load_source(name,sources[name])
            for item in task_items:original_task[item["path"]]=pin(runtime.read_bound(item))
            store.json("RUNTIME_BEFORE.json",{"numeric":loaded(),"fenv":observe(),
                 "original_fenv":before_fenv,
                 "resource_limits":{"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
                  "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
                  "FSIZE":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                  "NOFILE":list(resource.getrlimit(resource.RLIMIT_NOFILE))},
                 "scientific_calls_before_qualification":0})
            return np,linprog
        np,linprog=run_stage("runtime_before_model_inputs",qualify_runtime)
        runtime_qualified=True
        allowed=[x["path"] for x in task_items]+[str(protocol_path)]
        current_maps=os.path.realpath("/proc/self/maps")
        need(current_maps=="/proc/%d/maps"%os.getpid(),"current PID maps alias only")
        allowed.append(current_maps)
        store.json("PROC_MAPS_CALLER_BINDING.json",{
            "literal_path":"/proc/self/maps","canonical_current_process_path":current_maps,
            "current_PID_equality_checked":True,"arbitrary_proc_directory_allowed":False,
            "original_lp_runtime_source_unchanged":True})
        denied=runtime.install_audit(allowed,output,runtime_inventory["files"])
        packets={name:runtime.read_bound(item) for name,item in protocol["inputs"].items()}
        bound=run_stage("source_and_saved_support_binding",
                        lambda:modules["bind_lp_inputs"].bind(packets,poll,count))
        store.json("BOUND_INPUTS_RESULT.json",bound["report"])
        common=modules["load_shared_problem"];freeze=modules["freeze_lp_candidate"]
        def before_solver_identity():
            model=json.loads(gzip.decompress(bound["shared"]["SHARED_R3_MODEL.json.gz"]))
            old=common.head(np,model);actual=common.head(np,bound["e6_model"])
            fixed=bound["shared"]["SHARED_PARAMETERS.f64le"][3528:3920]
            need(len(fixed)==392 and old[147:].tobytes()==actual[147:].tobytes()==fixed,
                 "pre-solver all49 original B F64 words; never quantize B")
            a=freeze.canonical_without_Q(bound["e6_model"])
            b=freeze.canonical_without_Q(model)
            need(a==b,"pre-solver all non-Q fields equal COMMON R3")
            count["pre_solver_head_word_reads"]+=392
            count["pre_solver_B49_word_equalities"]+=49
            report["pre_solver_non_Q_and_B49_passed"]=True
            store.json("PRE_SOLVER_NON_Q_IDENTITY.json",{
                "all_non_Q_fields_equal":True,"canonical_non_Q":pin(a),
                "fixed_B49_original_F64":pin(fixed),"B49_F32_rounding_calls":0,
                "E6_and_COMMON_head_words_read":392,"before_any_solver":True})
        run_stage("mandatory_non_Q_identity_before_solver",before_solver_identity)
        compiled=run_stage("original_common_codec_and_scalar_predicates",
               lambda:common.load_problem(np,bound["shared"],bound["common_context"],count,poll))
        need(freeze.canonical_without_Q(compiled["model"])==
             freeze.canonical_without_Q(bound["e6_model"]),"same decoded non-Q source")
        store.json("ORIGINAL_FIXED_SCALAR_PREDICATES.json",compiled["fixed_gate_report"])
        domain_rows=new_rows("ORIGINAL_DOMAIN")
        domain=run_stage("original_box_to_inward_F32",
           lambda:modules["directed_outer_box"].build(compiled,compiled["theta0"][147:].tobytes(),
                                                      domain_rows.append,lambda:poll("domain")))
        store.json("ORIGINAL_DOMAIN_RESULT.json",{"counts":domain["counts"],
            "rows":domain_rows.finish(),"fixed_B_norm_squared_exact":str(domain["fixed_B_norm_squared_exact"]),
            "Q_radius_squared_exact":str(domain["original_Q_radius_squared_exact"]),
            "COMMON_reserve_bounds_used":False})
        for k,v in domain["counts"].items():count[k]+=v
        def saved_states():
            need(len(bound["H48"])==1569*384 and len(bound["Q6"])==1569*48,
                 "complete fixed saved support words")
            values=[];core=modules["compile_action_rows"]
            for i,(ordinal,case_id,state,mask,action) in enumerate(bound["descriptors"]):
                if i%32==0:poll("saved_F64_words_to_exact",i)
                hraw=bound["H48"][i*384:(i+1)*384];qraw=bound["Q6"][i*48:(i+1)*48]
                hw=struct.unpack("<48Q",hraw);qw=struct.unpack("<6Q",qraw)
                need(all((w&0x7fffffffffffffff)<=0x3ff0000000000000 for w in hw),
                     "all original hidden words finite and |H|<=1")
                need(all(((w>>52)&2047)!=2047 for w in qw),"all six original scores finite")
                need(qw[0]&0x7fffffffffffffff==0
                     and all((qw[j]&0x7fffffffffffffff)<=0x3ff0000000000000 for j in (4,5)),
                     "original STOP and two bounded terminal channels")
                h=tuple(F.from_float(x) for x in struct.unpack("<48d",hraw))+(F(1),)
                q=struct.unpack("<6d",qraw)
                fixed=(F.from_float(q[0]),F.from_float(q[4]),F.from_float(q[5]))
                values.append(core.State(ordinal,case_id,state,h,fixed,mask,action))
                count["new_selected_H_F64_words_decoded"]+=48
                count["new_selected_Q6_finiteness_word_checks"]+=6
                count["new_fixed_terminal_Fraction_decodes"]+=3
                count["derived_bias_one_constants"]+=1
            return tuple(values)
        states=run_stage("saved_selected_words_only",saved_states)
        row_pages=new_rows("NEW_COMPARISON_ROWS")
        def save_row(row):
            row_pages.append({"state":row.state_identity,"target":row.target,
                "opponent":row.opponent,"rhs_dyadic":dyadic(row.rhs),
                "strict":row.strict,"terms":len(row.terms),
                "coefficients_source":"exact saved H48 plus bias1; signed row placement"})
        rows,constant_failures,assembly=run_stage("all_new_target_rows",
            lambda:modules["compile_action_rows"].compile_rows(states,save_row,lambda:poll("row_assembly")))
        report["assembly_counts"]=assembly
        store.json("NEW_COMPARISON_ROWS_INDEX.json",row_pages.finish())
        store.json("NEW_COMPARISON_ASSEMBLY.json",{"counts":assembly,
            "constant_failures":[{"state":x.state_identity,"target":x.target,
             "opponent":x.opponent,"rhs_dyadic":dyadic(x.rhs),"strict":x.strict}
              for x in constant_failures],"joint_LP_includes_all_original_active_constraints":True})
        if constant_failures:
            report["status"]="FIXED_TERMINAL_CONSTANT_REJECTION_BEFORE_SOLVER"
            report["stored_exact_gates_passed"]=False
        else:
            radius_pages=new_rows("RN32_COORDINATE_CUSHIONS",1024)
            reserve_pages=new_rows("JOINT_ROBUST_ROWS",LIMITS["joint_reserve_row_bytes"])
            joint_rows,radii=run_stage("joint_old_and_new_exact_RN32_cushions",
                lambda:modules["joint_robust_rows"].compile_joint_rows(
                    compiled,rows,domain,radius_pages.append,reserve_pages.append,poll,count))
            store.json("RN32_COORDINATE_CUSHIONS_INDEX.json",radius_pages.finish())
            store.json("JOINT_ROBUST_ROWS_INDEX.json",reserve_pages.finish())
            need(len(joint_rows)==LIMITS["joint_comparison_rows"]
                 and count["old_dense_coefficient_words_scanned"]==LIMITS["joint_dense_words"]
                 and count["old_original_reserve_products"]+
                     count["new_root_reserve_products"]<=LIMITS["joint_reserve_terms"],
                 "complete fixed joint row accounting")
            report["joint_assembly_counts"]={k:count[k] for k in (
                "coordinate_RN32_cushions","joint_rows_constructed",
                "old_dense_coefficient_words_scanned","old_nonzero_coefficients_lifted",
                "old_original_reserve_products","new_root_reserve_products",
                "exact_rhs_plus_reserve_additions","RHS_nearest_F64_seeds",
                "RHS_upward_corrections","RHS_nextafter_calls","RHS_F64_exact_lifts",
                "RHS_directed_enclosure_checks")}
            store.json("JOINT_ASSEMBLY_RESULT.json",{
                "counts":report["joint_assembly_counts"],
                "old_original_margins_unchanged":True,"new_strict_tau_rows":2506,
                "RN32_reserve_on_all_old_new_rows":True,
                "HiGHS_status_is_exact_reserve_premise":False})
            endpoint=run_stage("single_joint_highs_ds_and_original_return_retention",
                lambda:modules["joint_single_lp"].solve_once(np,linprog,joint_rows,domain,
                                                            store.raw,store.json,poll,count))
            if endpoint is None:
                report["status"]="NO_FINITE_COMPLETE_SOLE_LP_ENDPOINT"
                report["stored_exact_gates_passed"]=False
            else:
                quant_rows=new_rows("CANDIDATE_RN32")
                theta,q147,storage_report=run_stage("sole_endpoint_storage_RN32",
                    lambda:freeze.freeze_once(np,bound["e6_model"],compiled,endpoint,
                        quant_rows.append,store.raw,lambda n:(output/n).read_bytes(),
                        store.json,poll,count))
                store.json("CANDIDATE_RN32_INDEX.json",quant_rows.finish())
                report["candidate_storage"]=storage_report
                geometry_pages=new_rows("CANDIDATE_GEOMETRY")
                geometry=run_stage("stored_original196_geometry",
                    lambda:modules["compile_action_rows"].exact_original_geometry(q147,
                      domain["fixed_B49_exact"],tuple(compiled["parent_exact"]),
                      domain["outer_lower_exact"],domain["outer_upper_exact"],
                      lambda j,t,p:geometry_pages.append([j,dyadic(t),p]),
                      lambda:poll("stored_geometry")))
                store.json("CANDIDATE_GEOMETRY_INDEX.json",geometry_pages.finish())
                store.json("CANDIDATE_GEOMETRY_RESULT.json",{
                    **geometry,"original_parent196_radius_squared":str(geometry["original_parent196_radius_squared"]),
                    "full196_norm_squared":str(geometry["full196_norm_squared"])})
                check_pages=new_rows("NEW_STORED_COMPARISONS")
                failed,new_counts=run_stage("all_new_stored_exact_comparisons",
                    lambda:modules["compile_action_rows"].exact_candidate_comparisons(rows,q147,
                      lambda i,v,r,s,p:check_pages.append([i,dyadic(v),dyadic(r),s,p]),
                      lambda:poll("new_exact_comparisons")))
                store.json("NEW_STORED_COMPARISONS_INDEX.json",check_pages.finish())
                store.json("NEW_STORED_COMPARISONS_RESULT.json",{
                    "passed":not failed,"failed_indices":failed,"counts":new_counts})
                report["new_posterior_counts"]=new_counts
                need(new_counts["products"]<=768810,"new exact term bound")
                # Always run the independent old gate at this same stored endpoint,
                # even if its new geometry or target comparisons rejected it.
                old=run_stage("complete_original46686_posterior",
                    lambda:modules["exact_shared_final"].check(compiled,theta,count,poll))
                store.json("EXACT_ORIGINAL46686_RESULT.json",old)
                passed=geometry["geometry_passed"] and not failed and old["passed"]
                report.update(status="STORED_EXACT_GATES_PASSED_PENDING_ACTOR_BRIDGE" if passed
                              else "SOLE_STORED_CANDIDATE_REJECTED",
                    stored_exact_gates_passed=bool(passed),
                    new_failed_indices=list(failed),old_46686=old,
                    geometry_passed=geometry["geometry_passed"])
        need(count["solver_calls_started"]<=1 and count["candidate_freeze_started"]<=1
             and count["candidate_RN32_coordinates_started"]<=147,
             "sole bounded scientific attempt")
        completed=True
    except BaseException as exc:
        errors.append({"stage":current_stage,"type":type(exc).__name__,
                       "message":str(exc)[:4000],"traceback":traceback.format_exc()[-12000:]})
    finally:
        for stream in streams:
            try:stream.close()
            except BaseException as exc:
                errors.append({"stage":"page_close","type":type(exc).__name__,"message":str(exc)[:1000]})
        try:
            if runtime_qualified:
                after={}
                for item in task_items:after[item["path"]]=pin(runtime.read_bound(item))
                need(after==original_task and protocol_path.read_bytes()==protocol_raw,
                     "complete ending task byte identity")
                recheck();final_fenv=observe()
                need(final_fenv["control_bits"]==before_fenv["control_bits"],
                     "floating control fields unchanged; sticky flags reported")
                store.json("RUNTIME_AFTER.json",{"numeric":loaded(),"fenv":final_fenv,
                    "task_source_input_pins_unchanged":True})
        except BaseException as exc:
            errors.append({"stage":"ending_runtime_and_source","type":type(exc).__name__,
                           "message":str(exc)[:4000]})
        try:
            store.event({"stage":"ENTRY","phase":"TERMINAL","body_completed":completed,
                         "errors":len(errors),"denials":len(denied)})
        except BaseException as exc:
            errors.append({"stage":"terminal_event","type":type(exc).__name__,"message":str(exc)[:1000]})
        errors.extend({"stage":"input_or_output_close",**x} for x in store.close_all())
    completed=completed and runtime_qualified and not errors and not denied and not store.poisoned
    count.update(new_Actor_calls=0,new_forward_calls=0,new_H_calls=0,new_B_dot_calls=0,
                 new_DP_calls=0,new_native_head_calls=0,new_training_calls=0,
                 optimized_candidates_max=1,B49_RN32_calls=0)
    try:
        store.json("COST_AND_COUNTS.json",{"counts":dict(count),"completed_and_partial_stages":cost,
            "worker_CPU_ns":time.process_time_ns()-started_cpu,
            "worker_wall_ns":time.monotonic_ns()-started_wall,
            "partial_scope":"global counters and saved complete rows retained; helper-local totals exist only on return",
            "runtime_byte_hashing_in_total_CPU":True,"no_cost_reset_or_retry":True},terminal=True)
        index=store.json("OUTPUT_INDEX.json",{"files":[dict(v) for v in store.records.values()],
                "poisoned":store.poisoned,"self_and_RESULT_and_ENTRY_excluded":True},terminal=True)
        result={"schema":"six-root-Q147-joint-robust-lp-result-v1","key":KEY,
            "scientific_completed":bool(completed),"errors":errors,"denied_events":denied,
            "output_poisoned":store.poisoned,"output_index":index,
            "counts":dict(count),"report":report,"limits":LIMITS,
            "runtime_qualified":runtime_qualified,"no_automatic_retry":True,
            "negative_complete_result_is_scientific_completion":True,
            "numeric_failure_or_RN32_rejection_is_full_F32_infeasibility_proof":False,
            "actual_original_Actor_BLAS_bridge_qualified":False,
            "Actor_DP_NDU_OOS_or_deployment_qualified":False,
            "fixed_B49_original_F64_never_quantized":True,
            "maximum_one_LP_and_one_stored_candidate":True}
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

