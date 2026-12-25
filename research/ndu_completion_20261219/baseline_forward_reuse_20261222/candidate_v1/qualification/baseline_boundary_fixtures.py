"""Synthetic cache identity/accounting cases; no model, saved input, NPZ or exp/log."""
import copy
import hashlib
import io
import math
from fractions import Fraction as F
from types import SimpleNamespace
from pathlib import Path
from backtrack_saved import close_checks
from staged_history import Historical
from backtrack_math import need
from baseline_saved import Checker, PHYSICAL, encoded, pin, physical, semantic, names
from baseline_io import Reads, close_preserving, trace_line, trace_eof
from staged_work import Work, FIXED, CE, UNIT, DYNAMIC
from staged_boundary_fixtures import summary

CASES=("cache_physical_26_layout","cache_one_row_origin_hit_join",
 "cache_wrong_origin_seed_rejected","cache_wrong_origin_k_rejected","cache_wrong_input_ID_rejected",
 "cache_changed_teacher_key_rejected","cache_changed_state_rejected","cache_changed_origin_record_rejected",
 "cache_changed_nodes_rejected","cache_changed_array_pin_rejected","cache_hit_forward_flag_rejected",
 "cache_hit_dense_rejected","cache_incomplete_hit_rejected","cache_unrestored_hit_rejected",
 "cache_origin_before_512_rejected","cache_work_without_origin_rejected",
 "cache_partial_hit_work_retained","cache_origin_and_hit_work_exact",
 "cache_byte_EOF_reservation_released","cache_byte_refusal_before_read",
 "cache_actual_overrun_retained","cache_partial_bytes_not_erased","cache_primary_survives_close",
 "cache_trace_valid_line_and_EOF","cache_trace_line_sentinel_retained",
 "cache_trace_volume_remaining_enforced","cache_trace_EOF_sentinel_retained")
ERRORS={
 "cache_wrong_origin_seed_rejected":"same_saved_row_key_and_full_state",
 "cache_wrong_origin_k_rejected":"same_saved_row_key_and_full_state",
 "cache_wrong_input_ID_rejected":"parent_cache_row_order",
 "cache_changed_teacher_key_rejected":"hit_reuses_complete_origin_without_fabricated_forward",
 "cache_changed_state_rejected":"same_saved_row_key_and_full_state",
 "cache_changed_origin_record_rejected":"unique_actual_baseline_origin_record",
 "cache_changed_nodes_rejected":"hit_reuses_complete_origin_without_fabricated_forward",
 "cache_changed_array_pin_rejected":"hit_reuses_complete_origin_without_fabricated_forward",
 "cache_hit_forward_flag_rejected":"hit_reuses_complete_origin_without_fabricated_forward",
 "cache_hit_dense_rejected":"hit_reuses_complete_origin_without_fabricated_forward",
 "cache_incomplete_hit_rejected":"same_saved_row_key_and_full_state",
 "cache_unrestored_hit_rejected":"same_saved_row_key_and_full_state",
 "cache_origin_before_512_rejected":"entire_cached_baseline_trial",
 "cache_work_without_origin_rejected":"cache_work_admits_first_origin_then_hits",
 "cache_byte_refusal_before_read":"reserved_baseline_byte_capacity",
 "cache_actual_overrun_retained":"actual_byte_overrun_retained",
 "cache_trace_line_sentinel_retained":"bounded_complete_original_baseline_trace_row",
 "cache_trace_volume_remaining_enforced":"bounded_complete_original_baseline_trace_row",
 "cache_trace_EOF_sentinel_retained":"whole_original_trace_EOF"}
RAISE=set(ERRORS)


def layout():
    return len(PHYSICAL)==26 and sum(8*math.prod(s) for _,s in PHYSICAL.values())==171952


def fixture(hit=False):
    c=Checker.__new__(Checker)
    c.boot=SimpleNamespace(need=need);c.ids=[7+1000*i for i in range(512)]
    c.rows={};c.ready=set();c.active=None;c.origin_count=c.hit_count=c.complete_trials=0
    c.key=pin(b"synthetic frozen source and complete inputs")
    c.models={"7103":{"synthetic_role":"same"}}
    c.states={"7103":{"model":c.models["7103"],"synthetic_state":"same"}}
    c.files={n:pin(b"synthetic existing evidence") for n in names(7103,0)}
    c.cache={"origins":{"7103":dict(seed=7103,k=0,ready=True,cache_key=c.key,files=c.files,
        trial_result=c.files["7103/k0/TRIAL_RESULT.json"])}}
    roles={"original_identity":c.models["7103"]}
    c.begin_trial(dict(seed=7103,k=0,baseline_reuse_kind="origin",baseline_origin_k=0),roles)
    row=dict(seed=7103,input_index=0,identifier=c.ids[0])
    record=dict(spec=dict(seed=7103,weight_role="baseline",input_index=0,identifier=c.ids[0]),
        complete=True,role="posthoc_weight_endpoint",model_identity=c.models["7103"],
        nodes=[dict(position=i,returned=True,wall_ns=0,cpu_ns=0) for i in range(141)],
        dense=dict(calls=[dict(input_sha256="a"*64,wall_ns=0,cpu_ns=0)]),
        wall_ns=0,cpu_ns=0,baseline_restored=True,metrics={"synthetic_exact_mean":"same"})
    physical_arrays={n:dict(dtype=t,shape=list(s),bytes=8*math.prod(s),sha256="b"*64)
                     for n,(t,s) in PHYSICAL.items()}
    state=pin(encoded(c.states["7103"]))
    evidence=dict(kind="origin",cache_key=c.key,
        row_key=dict(seed=7103,input_index=0,identifier=c.ids[0],label=0,
            public=dict(bytes=1024,sha256="a"*64),target=dict(bytes=512,sha256="c"*64)),
        origin_seed=7103,origin_k=0,origin_index=0,physical_record=pin(encoded(physical(record))),
        semantic_forward=semantic(record),physical_arrays=physical_arrays,
        state_before=state,state_after=state)
    record["baseline_evaluation"]=evidence
    if hit:
        need(c.endpoint(row,record) is False,"synthetic_origin_method")
        c.active=None;c.ready.add(7103)
        c.begin_trial(dict(seed=7103,k=1,baseline_reuse_kind="hit",baseline_origin_k=0),roles)
        record=copy.deepcopy(record);record.pop("dense")
        record["cached_reference_nodes"]=dict(attempted=141,returned=141)
        record["baseline_evaluation"].update(kind="hit",
            trace_name="7103/k0/TRACE_000.jsonl.gz",trace=c.files["7103/k0/TRACE_000.jsonl.gz"],
            array_name="7103/k0/ARRAYS_000.npz",array=c.files["7103/k0/ARRAYS_000.npz"],
            source_trial=c.files["7103/k0/TRIAL_RESULT.json"],physical_forward_executed=False,
            node_compilation_executed=False,role_copy_executed=False,
            baseline_status="already_original_no_restore_required")
    return c,row,record


def identity_case(name):
    c,row,record=fixture(name not in {"cache_changed_origin_record_rejected","cache_origin_before_512_rejected"})
    e=record["baseline_evaluation"]
    if name=="cache_one_row_origin_hit_join":
        return c.endpoint(row,record) is True and c.origin_count==c.hit_count==1
    if name=="cache_wrong_origin_seed_rejected":e["origin_seed"]=8207
    if name=="cache_wrong_origin_k_rejected":e["origin_k"]=1
    if name=="cache_wrong_input_ID_rejected":row["identifier"]+=1
    if name=="cache_changed_teacher_key_rejected":e["row_key"]["target"]["sha256"]="d"*64
    if name=="cache_changed_state_rejected":e["state_after"]=pin(b"changed")
    if name=="cache_changed_origin_record_rejected":e["physical_record"]=pin(b"changed")
    if name=="cache_changed_nodes_rejected":record["nodes"][0]["position"]=999
    if name=="cache_changed_array_pin_rejected":e["physical_arrays"]["h"]["sha256"]="d"*64
    if name=="cache_hit_forward_flag_rejected":e["physical_forward_executed"]=True
    if name=="cache_hit_dense_rejected":record["dense"]={}
    if name=="cache_incomplete_hit_rejected":record["complete"]=False
    if name=="cache_unrestored_hit_rejected":record["baseline_restored"]=False
    if name=="cache_origin_before_512_rejected":
        return c.close_trial()
    return c.endpoint(row,record)


def hit_record(complete=True):
    return dict(spec=dict(seed=7103,weight_role="baseline"),complete=complete,
        baseline_evaluation=dict(kind="hit",physical_forward_executed=False,
            node_compilation_executed=False,role_copy_executed=False),
        cached_reference_nodes=dict(attempted=141 if complete else 3,returned=141 if complete else 2))


def fill_trial(work,k,reuse):
    work.reserve(7103,k,reuse)
    for phase in UNIT:
        unit=work.cap(phase)
        for name in ("attempts","completed"):work.phases[phase][name]+=unit["attempts"]
        for name in ("dense_attempted","dense_returned","dense_validated"):work.phases[phase][name]+=unit["dense"]
        for name in ("macs_attempted","macs_returned","generator_macs"):work.phases[phase][name]+=unit["macs"]
        for name in ("nodes_attempted","nodes_returned"):work.phases[phase][name]+=unit["nodes"]
    for key,value in FIXED.items():work.proof[key]+=value
    work.rows+=512;work.volumes+=16
    if reuse:
        for _ in range(512):work.observe("endpoint",hit_record())
    work.finish(summary(macs=F(1)))


def work_case(name):
    work=Work()
    if name=="cache_work_without_origin_rejected":
        return work.reserve(7103,1,True)
    fill_trial(work,0,False)
    if name=="cache_partial_hit_work_retained":
        before=work.report()["phases"]
        work.reserve(7103,1,True);work.observe("endpoint",hit_record(False))
        r=work.report()
        return r["phases"]==before and r["baseline_reuse"]==dict(origin_seeds=[7103],
            cache_hit_attempts=1,cached_baseline_rows=0,cached_reference_nodes_attempted=3,
            cached_reference_nodes_returned=2,reused_rows_are_not_new_forward_or_compiler_calls=True)
    fill_trial(work,1,True);work.check(2)
    r=work.report()
    return r["phases"]["endpoint"]["attempts"]==1536 and r["baseline_reuse"]["cached_baseline_rows"]==512


def budget_case(name):
    work=Reads(lambda:None,{"input_bytes_read":3})
    if name=="cache_byte_refusal_before_read":
        ticket=work.admit("input_bytes_read",2,"first");work.consume(ticket,2);work.release(ticket,True)
        try:
            work.admit("input_bytes_read",2,"refused")
        except ValueError:
            need(work.actual["input_bytes_read"]==2 and work.byte_reservations["input_bytes_read"]["refused"]==1
                 and work.byte_reservations["input_bytes_read"]["outstanding_bytes"]==0,
                 "synthetic_refusal_preserves_actual")
            raise
        return False
    ticket=work.admit("input_bytes_read",3,"synthetic")
    if name=="cache_actual_overrun_retained":
        try:
            work.consume(ticket,4)
        except ValueError:
            work.release(ticket,False)
            need(work.actual["input_bytes_read"]==4 and ticket["returned"]==4
                 and work.byte_reservations["input_bytes_read"]["returned_bytes"]==4
                 and work.first_rejection["kind"]=="returned_bytes_exceed_admission",
                 "synthetic_overrun_preserves_actual")
            raise
        return False
    work.consume(ticket,2);work.release(ticket,name!="cache_partial_bytes_not_erased")
    row=work.byte_reservations["input_bytes_read"]
    if name=="cache_partial_bytes_not_erased":
        return work.actual["input_bytes_read"]==2 and row["failed"]==1 and row["released_unused_bytes"]==1
    work.require_closed()
    return work.actual["input_bytes_read"]==2 and row["completed"]==1 and row["released_unused_bytes"]==1


def trace_case(name):
    e=dict(line_read_calls=0,eof_read_calls=0,lines=0,bytes_read=0,
           data_bytes=0,sentinel_bytes=0,eof_checked=False)
    if name=="cache_trace_valid_line_and_EOF":
        stream=io.BytesIO(b"a\n")
        value=trace_line(stream,e,4,4);trace_eof(stream,e,4)
        return value==b"a\n" and e["bytes_read"]==2 and e["sentinel_bytes"]==0 and e["eof_checked"] is True
    if name=="cache_trace_EOF_sentinel_retained":
        try:
            trace_eof(io.BytesIO(b"z"),e,4)
        except ValueError:
            need(e["bytes_read"]==e["sentinel_bytes"]==1 and e["eof_read_calls"]==1,
                 "synthetic_EOF_byte_preserved")
            raise
        return False
    if name=="cache_trace_volume_remaining_enforced":
        e.update(bytes_read=3,data_bytes=3)
        stream=io.BytesIO(b"a\n")
        expected=(5,4,1)
    else:
        stream=io.BytesIO(b"abcde")
        expected=(5,4,1)
    try:
        trace_line(stream,e,4,4)
    except ValueError:
        need((e["bytes_read"],e["data_bytes"],e["sentinel_bytes"])==expected,
             "synthetic_trace_bytes_preserved")
        raise


def cleanup_case():
    class BadClose:
        def __init__(self,label,events):self.label,self.events=label,events
        def close(self):
            self.events.append(self.label)
            raise OSError(self.label)
    failures=[];events=[]
    cleanup=close_preserving(BadClose("core_close",events),failures,"synthetic")
    need(isinstance(cleanup,OSError) and failures==[
        dict(stage="synthetic",type="OSError",message="core_close")],"synthetic_core_cleanup")
    def parent(primary):
        events=[]
        def save(path,value):
            events.append("save")
            raise RuntimeError("save_close")
        boot=SimpleNamespace(save=save)
        base=SimpleNamespace(report=lambda:{"progress":"retained"})
        try:
            close_checks(boot,Path("/synthetic"),base,None,primary,
                         BadClose("array_close",events),BadClose("history_close",events))
        except OSError as error:
            need(primary is None and str(error)=="array_close","synthetic_first_cleanup_promoted")
            chosen=error
        else:
            need(primary is not None,"synthetic_cleanup_not_silenced")
            chosen=primary
        return events==["array_close","history_close","save"] and all(
            key in chosen.__notes__[-1] for key in ("parent_array_close","parent_history_close","parent_baseline_result_save"))
    primary=ValueError("synthetic_primary")
    need(parent(primary) and str(primary)=="synthetic_primary" and parent(None),"synthetic_parent_primary_preserved")
    events=[];saved=[]
    history=Historical.__new__(Historical)
    history.active={"stream":BadClose("trace_close",events),"CE_stream":BadClose("CE_close",events)}
    history.finished=False;history.failure={"kind":"original_difference"}
    history.checks={};history.rows=1;history.CE_rows=0;history.volumes=[];history.trials=[]
    history.pins={};history.actual={};history.reads=SimpleNamespace(report=lambda:{"progress":"retained"})
    history.started=(0,0);history.output=Path("/synthetic")
    history.boot=SimpleNamespace(save=lambda path,record:saved.append(record))
    try:history.close()
    except OSError as error:
        return str(error)=="trace_close" and events==["trace_close","CE_close"] and len(saved)==1 and (
            saved[0]["pair_rows"]==1 and saved[0]["failure"]=={"kind":"original_difference"} and
            saved[0]["complete"] is False and len(saved[0]["cleanup_failures"])==2)
    return False

def action(name):
    need(name in CASES,"fixed_baseline_boundary_name")
    if name=="cache_physical_26_layout":return layout()
    if name=="cache_primary_survives_close":return cleanup_case()
    if name.startswith("cache_trace_"):return trace_case(name)
    if name in {"cache_byte_EOF_reservation_released","cache_byte_refusal_before_read",
                "cache_actual_overrun_retained","cache_partial_bytes_not_erased"}:return budget_case(name)
    if name in {"cache_work_without_origin_rejected","cache_partial_hit_work_retained",
                "cache_origin_and_hit_work_exact"}:return work_case(name)
    return identity_case(name)
