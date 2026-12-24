"""Ten synthetic state/IO joins using the frozen classes; no model, NPZ or exp/log."""
import ast
import copy
import json
from pathlib import Path
import time
from types import SimpleNamespace
from e96_search import Search, SEEDS
from e96_work import Work
from staged_work import FIXED, CE, DYNAMIC, UNIT
from staged_decision import CHECKS, EXPENSIVE
from backtrack_math import need
from baseline_saved import Checker, CAPS, encoded, pin, names
from e96_saved_registry import compare as compare_registry

CASES=("all_word_rejected","all_word_unresolved","only_one_seed_starts",
       "delayed_first_qualified_slot","same_seed_origin_then_hit","first_five_gate_accept",
       "reserved_then_failure","unresolved_and_actual_rejected",
       "forged_origin_for_unstarted_seed","forged_three_origin_fee")
ROOT=Path("/synthetic-state-frozen")
INNER=Path("/synthetic-state-evidence")


def rejected(action,label):
    try:action()
    except ValueError as error:
        need(str(error)==label,"exact_expected_state_rejection")
        return dict(type="ValueError",message=str(error))
    raise ValueError("state_expected_rejection_missing")


def slots(schedule=None,unknown=()):
    schedule={} if schedule is None else schedule
    result={}
    for seed in SEEDS:
        result[seed]=[]
        for k in range(8):
            q=k in schedule.get(seed,())
            status="word_reference_qualified" if q else (
                "word_reference_bounds_unresolved" if (seed,k) in unknown else "word_reference_rejected")
            result[seed].append(dict(schema="hepta.e96.robust-vertex.word-slot.v1",
                seed=seed,k=k,qualified=q,status=status,reference_rows_checked=2048,
                all_original_rows_rechecked_on_actual_stored_step=True,
                fixture_only=True,no_actual_word_claim=True))
    return result


def decision(accepted):
    checks={k:True for k in CHECKS}
    if not accepted:
        checks["mean_path_MAC_nonincrease"]=False
        checks.update({k:None for k in EXPENSIVE})
    return dict(checks=checks,accepted=accepted,
        disposition="accepted" if accepted else "cheap_rejected",
        check_evaluation={k:"not_evaluated" if not accepted and k in EXPENSIVE else "evaluated"
                          for k in CHECKS},
        actual_root_gain=dict(lo="1",hi="1",denominator_power=160) if accepted else None,
        rejected_by=[] if accepted else ["mean_path_MAC_nonincrease"],
        real_holdout_qualified=False,production_adopted=False)


def summary(accepted):
    return dict(CE_evaluation_status="evaluated" if accepted else "not_evaluated",
        CE_rows_completed=512*int(accepted),cheap_actual_checks=dict(mean_quality_nondecrease=True,
            mean_pixel_error_nonincrease=True,mean_path_MAC_nonincrease=accepted))


def fill_work(work,seed,k,hit,accepted):
    work.reserve(seed,k,hit)
    for phase in UNIT:
        cap=work.cap(phase)
        for field in ("attempts","completed"):work.phases[phase][field]+=cap["attempts"]
        for field in ("dense_attempted","dense_returned","dense_validated"):work.phases[phase][field]+=cap["dense"]
        for field in ("macs_attempted","macs_returned","generator_macs"):work.phases[phase][field]+=cap["macs"]
        for field in ("nodes_attempted","nodes_returned"):work.phases[phase][field]+=cap["nodes"]
    for key,value in FIXED.items():work.proof[key]+=value
    for key,value in CE.items():work.proof[key]+=int(accepted)*value
    work.proof[DYNAMIC]+=512*int(accepted);work.rows+=512;work.volumes+=16
    if hit:
        for unused in range(512):
            work.observe("endpoint",dict(spec=dict(seed=seed,weight_role="baseline"),complete=True,
                baseline_evaluation=dict(kind="hit",physical_forward_executed=False,
                    node_compilation_executed=False,role_copy_executed=False),
                cached_reference_nodes=dict(attempted=141,returned=141)))
    work.finish(summary(accepted))


class MemoryReads:
    """Synthetic file/NPY metadata only; no filesystem, ZIP or model call."""
    def __init__(self):
        self.data={str(ROOT/"SOURCE_FREEZE.json"):b"synthetic-source"}
        self.events=[];self.member_count=self.decoded=self.maximum_member=0
    def read(self,path,expected=None,limit=1<<20):
        raw=self.data[str(path)];observed=pin(raw)
        need(len(raw)<=limit and (expected is None or expected==observed),"synthetic_exact_file")
        self.events.append(dict(path=str(path),expected=expected,complete=True,bytes_read=len(raw),
            observed=observed,wall_ns=0,cpu_ns=0,reserved_bytes=len(raw)+1))
        return raw,observed
    def require_closed(self):return None
    def report(self):
        count=len(self.events);total=sum(v["bytes_read"] for v in self.events)
        def reserve(n,size,maximum):
            return dict(attempted=n,admitted=n,completed=n,failed=0,refused=0,
                reserved_bytes=size+n,returned_bytes=size,released_unused_bytes=n,
                outstanding_bytes=0,maximum_outstanding_bytes=maximum)
        return dict(events=list(self.events),registered_caps=CAPS,
            registered_work=dict(input_file_read_attempts=count,input_file_read_returned=count,
                input_bytes_read=total,NPZ_open_attempts=self.member_count//28,
                NPZ_open_returned=self.member_count//28,NPY_member_read_attempts=self.member_count,
                NPY_member_read_returned=self.member_count,NPY_uncompressed_bytes_read=self.decoded),
            read_wall_ns=0,read_cpu_ns=0,physical_model_calls=0,exp_log_calls=0,
            first_rejection=None,cleanup_failures=[],
            byte_reservations=dict(input_bytes_read=reserve(count,total,max(v["bytes_read"] for v in self.events)+1),
                NPY_uncompressed_bytes_read=reserve(self.member_count,self.decoded,
                    self.maximum_member+1 if self.member_count else 0)))


def cache_class(root):
    path=root/"source/baseline_reuse.py"
    tree=ast.parse(path.read_bytes(),filename=str(path))
    classes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="BaselineReuse"]
    need(len(classes)==1,"one_exact_baseline_class")
    namespace=dict(__name__='finite_baseline_class',Path=Path,time=time,json=json,SEEDS=SEEDS,need=need)
    exec(compile(ast.Module(body=classes,type_ignores=[]),str(path),"exec"),namespace)
    return namespace["BaselineReuse"]


def cache_fixture(cls):
    cache=cls.__new__(cls);cache.frozen=ROOT;cache.reads=MemoryReads()
    _,cache.source_pin=cache.reads.read(ROOT/"SOURCE_FREEZE.json")
    cache.checkpoint=lambda:None;cache.models={};cache.ids=list(range(512))
    cache.originals={s:{"fixture_role":str(s)} for s in SEEDS}
    states={str(s):dict(model=cache.originals[s],cpu_autocast=False,linear_instance_override=False,
        threads=1,interop_threads=1,torch_grad_enabled=False,inference_mode=True,
        deterministic_algorithms=False,deterministic_warn_only=False) for s in SEEDS}
    cache.before={};cache.loaded_arrays={}
    cache.key_fields=dict(schema="hepta.baseline-forward-reuse.key.v1",
        source_freeze=cache.source_pin,original_inputs={},loaded_arrays={},
        original_model_roles={str(s):cache.originals[s] for s in SEEDS},semantic_state=states,
        fee_f64_hex=float(5e-6).hex(),semantic_graph="fixed_batch_one_320_leaf",
        reused_scope="26 physical arrays and returned node evidence; no CE cache")
    cache.key=pin(encoded(cache.key_fields));cache.origins={};cache.started=set();cache.closed=[]
    cache.active=cache.volume=cache.failure=None;cache.cleanup_failures=[];cache.trace_reads=[]
    cache.finished=False;cache.wall_ns=cache.cpu_ns=0
    cache.output=SimpleNamespace(root=INNER,errors=[],closed=set(),records={},raw_sizes={})
    return cache


def close_synthetic_trial(cache,seed,k):
    active=cache.active;active.update(rows=512,volumes=16)
    prefix=str(seed)+"/k"+str(k)+"/"
    trial=dict(seed=seed,k=k,prefix=prefix,complete=True,restored=True,observer_restored=True,
        gradients_clean=True,evidence_closed=True,failure=None,cleanup_errors=[])
    if active["kind"]=="origin":
        for name in names(seed,k):
            raw=(encoded(trial) if name.endswith("TRIAL_RESULT.json") else
                 encoded(dict(current_identity=cache.originals[seed])) if name.endswith("MODEL_ROLES.json")
                 else b"synthetic-only")
            cache.reads.data[str(INNER/name)]=raw
            if name.endswith(".jsonl.gz"):
                cache.output.closed.add(name);cache.output.records[name]=32;cache.output.raw_sizes[name]=len(raw)
    else:
        origin=cache.origins[seed];old=str(seed)+"/k"+str(origin["k"])+"/"
        for start in range(0,512,32):
            for family,suffix in (("ARRAYS_",".npz"),("TRACE_",".jsonl.gz")):
                name=old+family+str(start).zfill(3)+suffix
                cache.reads.read(INNER/name,origin["files"][name])
            trace=old+"TRACE_"+str(start).zfill(3)+".jsonl.gz";extent=origin["raw_trace_bytes"][trace]
            cache.trace_reads.append(dict(seed=seed,k=k,start=start,trace_name=trace,opened=True,
                line_read_calls=32,eof_read_calls=1,lines=32,bytes_read=extent,data_bytes=extent,
                sentinel_bytes=0,eof_checked=True,close_attempted=True,closed=True,complete=True))
            cache.reads.member_count+=28;cache.reads.decoded+=28;cache.reads.maximum_member=1
    cache.close_trial(trial)
    return dict(trial,baseline_reuse_kind=active["kind"],baseline_origin_k=active["origin_k"])


def parent_join(cache,trials):
    report=cache.report();files={n:p for origin in cache.origins.values() for n,p in origin["files"].items()}
    result=dict(baseline_reuse=report,trials=trials,input_before={},array_before={},
        io_before_final_result=dict(raw_reserved_bytes=cache.output.raw_sizes))
    boot=SimpleNamespace(need=need,identity=lambda path:cache.source_pin)
    parent=Checker(boot,ROOT,INNER,result,files,list(range(512)))
    for trial in trials:
        seed,k=trial["seed"],trial["k"]
        hit=parent.begin_trial(trial,dict(original_identity=cache.originals[seed]))
        parent.active["rows"]=512
        if hit:parent.hit_count+=512
        else:parent.origin_count+=512
        for start in range(0,512,32):
            parent.member_sizes[(seed,k,start)]=28;parent.member_maximum[(seed,k,start)]=1
        parent.close_trial()
    return parent.finish(),result,boot,files


def run_schedule(root,table,accept):
    search=Search(table);work=Work();cache=cache_fixture(cache_class(root));trials=[]
    while True:
        proposed=search.next()
        if proposed is None:break
        seed,k=proposed["seed"],proposed["k"];hit=cache.begin(seed,k)["kind"]=="hit"
        search.launched();accepted=(seed,k) in accept
        fill_work(work,seed,k,hit,accepted)
        trial=close_synthetic_trial(cache,seed,k)
        trial["summary"]=summary(accepted);trials.append(trial)
        search.complete(decision(accepted),True,True)
    cache.finish();work.check(len(trials));parent,result,boot,files=parent_join(cache,trials)
    return dict(search=search.report(),work=work.report(),parent=parent,cache=cache,
        result=result,boot=boot,files=files,trials=trials)


def forged_fee(value):
    stored=value["work"];n=len(value["trials"]);need(n==1,"one_origin_fee_fixture")
    result=dict(actual_work=stored,trials=value["trials"],interval_work={},all_witnesses_compared=10)
    actual={k:copy.deepcopy(stored[k]) for k in ("phases","totals")}
    volumes=[dict(relative="7103/k0/ARRAYS_"+str(i).zfill(3)+".npz",keys=32) for i in range(0,512,32)]
    cache=dict(complete=True,pair_rows=512,volumes=volumes,total_keys=512,scope="synthetic registry",
        registered_work=dict(baseline_physical_arrays_hashed=512*26,
            baseline_physical_bytes_hashed=512*171952,saved_law_integer_products=512*2*470,
            saved_CE_payloads_checked=512*2))
    need(compare_registry(actual,result,n,cache,value["parent"])["all_checks_pass"],
         "synthetic_one_origin_fee_independent_baseline")
    result=copy.deepcopy(result)
    result["actual_work"]["baseline_reuse"]["origin_seeds"]=list(SEEDS)
    checked=compare_registry(actual,result,n,cache,value["parent"])
    need(not checked["all_checks_pass"] and any(v["field"]=="baseline_reuse" for v in checked["differences"]),
         "independent_parent_rejects_fixed_three_origin_fee")
    return dict(expected_parent_rejection=True,differences=checked["differences"])


def state_action(name,root):
    if name=="reserved_then_failure":
        search=Search(slots({7103:[0]}));search.next()
        first=dict(type="SyntheticFailure",message="fixed primary",traceback="finite fixture")
        search.fail(first)
        a=rejected(search.next,"one_active_trial_no_failed_resume")
        b=rejected(lambda:search.fail(first),"first_structured_search_failure_retained")
        need(not search.report()["complete"] and search.report()["failed"]==first
             and search.report()["physical_attempts"]==0,"failure_latches_without_physical_trial")
        return dict(rejections=[a,b],original_failure_preserved=True)
    table=slots();accept=set()
    if name=="all_word_unresolved":table=slots(unknown=[(s,k) for s in SEEDS for k in range(8)])
    if name in ("only_one_seed_starts","forged_origin_for_unstarted_seed","forged_three_origin_fee"):
        table=slots({7103:[0]})
    if name=="delayed_first_qualified_slot":table=slots({7103:[3]})
    if name=="same_seed_origin_then_hit":table=slots({7103:[0,1]})
    if name=="first_five_gate_accept":table=slots({7103:[0,1,2]},unknown=[(7103,3)]);accept={(7103,1)}
    if name=="unresolved_and_actual_rejected":table=slots({7103:[1]},unknown=[(7103,0)])
    value=run_schedule(root,table,accept);s=value["search"];parent=value["parent"]
    if name=="forged_origin_for_unstarted_seed":
        result=copy.deepcopy(value["result"]);result["baseline_reuse"]["origins"]["8207"]={}
        return rejected(lambda:Checker(value["boot"],ROOT,INNER,result,value["files"],list(range(512))),
                        "complete_saved_baseline_reuse")
    if name=="forged_three_origin_fee":return forged_fee(value)
    if name in ("all_word_rejected","all_word_unresolved"):
        wanted="all_word_slots_rejected" if name=="all_word_rejected" else "not_accepted_with_word_reference_unresolved"
        need(s["started_seeds"]==[] and s["completed_trials"]==parent["origin_rows"]==parent["hit_rows"]==0
             and all(v["status"]==wanted for v in s["seeds"].values()),"zero_started_child_parent_and_work")
    elif name=="same_seed_origin_then_hit":
        need(s["completed_trials"]==2 and parent["origin_rows"]==parent["hit_rows"]==512
             and value["work"]["phases"]["endpoint"]["attempts"]==1536,"one_origin_one_hit_dynamic_fee")
    elif name=="first_five_gate_accept":
        rows=s["seeds"]["7103"]["slots"]
        need(s["completed_trials"]==2 and s["seeds"]["7103"]["selected_k"]==1
             and [v["state"] for v in rows]==["cheap_rejected","accepted"]+["not_run_after_first_accept"]*6
             and rows[3]["word_reference_status"]=="word_reference_bounds_unresolved","first_accept_preserves_word_labels")
    elif name=="unresolved_and_actual_rejected":
        need(s["seeds"]["7103"]["status"]=="not_accepted_with_word_reference_unresolved"
             and s["completed_trials"]==1,"unknown_not_infeasibility")
    else:
        k=3 if name=="delayed_first_qualified_slot" else 0
        need(s["completed_trials"]==1 and s["started_seeds"]==[7103]
             and parent["origin_rows"]==512 and parent["hit_rows"]==0
             and value["cache"].origins[7103]["k"]==k,"one_realized_synthetic_origin")
    return dict(complete=s["complete"],started=s["started_seeds"],trials=s["completed_trials"],
        status={k:v["status"] for k,v in s["seeds"].items()},parent=parent,
        source_methods_executed=True,fixture_counts_are_not_model_calls=True)


def execute(root,checkpoint,outcomes):
    need(type(outcomes) is list and not outcomes,'fresh_fixed_state_outcomes')
    for name in CASES:
        checkpoint()
        try:
            evidence=state_action(name,root);checkpoint()
        except BaseException as error:
            outcomes.append(dict(name=name,passed=False,failure=dict(type=type(error).__name__,message=str(error))))
            raise
        outcomes.append(dict(name=name,passed=True,evidence=evidence))
    need(len(outcomes)==10,"ten_frozen_state_cases")
    return outcomes
