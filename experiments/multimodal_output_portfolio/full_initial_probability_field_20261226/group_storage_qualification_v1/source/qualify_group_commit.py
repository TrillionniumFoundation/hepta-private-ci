"""Ten fixed pure storage cases; no Dense, encoder, codec or model imports."""
import hashlib
import io
import os
from pathlib import Path
import struct
import stat
import time
import traceback
import numpy as np
from n4_return_pack import FILE, MAX_PACK, GROUP_BYTES, GROUP_FRAMES, PURE_PROFILE, scan_log
from n4_retention import Store, write_complete, encoded
from n4_return_reader import read_capture, read_captures, read_events
from n4_meter import Meter

CASES=("G01_pending_reuse_and_tick","F01_partial_tail","F02_sync_failure",
       "F03_readback_failure","B01_frame_count","B02_byte_boundary",
       "B03_oversized_singleton","B04_deadline_finalize",
       "F04_close_metadata_write","F05_close_directory_sync")

class LiteralState:
    def __init__(self,a):self.a=a
    def arrays(self):return (self.a,)

class Originals:
    """Independent evidence channel, outside the deliberately faulty log."""
    def __init__(self,root):
        self.root=Path(root);self.root.mkdir(exist_ok=False)
        self.sequence=0;self.files={};self.bytes=0
    def blob(self,raw):
        if type(raw) is not bytes:raise TypeError("Immutable literal evidence")
        digest=hashlib.sha256(raw).hexdigest();name="bytes_"+digest+".raw"
        if name not in self.files:
            if self.bytes+len(raw)>32<<20:raise RuntimeError("Independent evidence byte bound")
            write_complete(self.root/name,raw)
            self.files[name]={"name":name,"bytes":len(raw),"sha256":digest};self.bytes+=len(raw)
        elif self.files[name]["bytes"]!=len(raw):raise OSError("Literal content identity differs")
        return dict(self.files[name])
    def plain(self,x,depth=0):
        if depth>256:raise ValueError("Literal evidence depth")
        if x is None or type(x) in (bool,int,str):return x
        if type(x) is float:return {"float_hex":x.hex(),"F64_le":struct.pack("<d",x).hex()}
        if type(x) is bytes:return {"original_bytes":self.blob(x)}
        if type(x) is np.ndarray:
            return {"dtype":x.dtype.str,"shape":list(x.shape),"original":self.blob(x.tobytes(order="C"))}
        if isinstance(x,Path):return {"original_path":str(x)}
        if type(x) in (tuple,list):return {"kind":type(x).__name__,"items":[self.plain(v,depth+1) for v in x]}
        if type(x) is dict:return {"kind":"dict","items":[[self.plain(k,depth+1),self.plain(v,depth+1)] for k,v in x.items()]}
        raise TypeError("Unsupported literal evidence type: "+str(type(x)))
    def save(self,label,value):
        # Complete returns are saved before inspection, without a deadline gate.
        self.sequence+=1;raw=encoded({"sequence":self.sequence,"label":label,"value":self.plain(value)})
        if len(raw)>1<<20 or self.bytes+len(raw)>32<<20:raise RuntimeError("Literal metadata bound")
        name="return_%06d.json"%self.sequence;write_complete(self.root/name,raw);self.bytes+=len(raw)
        self.files[name]={"name":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    def observe(self,label,function,*args,**kwargs):
        value=error=None
        try:value=function(*args,**kwargs)
        except BaseException as caught:error=caught
        self.save(label,{"returned":error is None,"value":value,"error":None if error is None else
            {"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exception(error)}})
        return value,error

def _arrays(row):
    return [np.load(io.BytesIO(raw),allow_pickle=False) for raw in row["array_bytes"].values()]

def _state(store,meter=None):
    actual=None if meter is None else meter.record()
    return {"frontier":store.writer.frontier(),"captures_attempted":store.capture_sequence,
        "captures_recorded":store.captures_recorded,"captures_durable":store.captures_retained,
        "events_recorded":store.events_recorded,"events_durable":store.events_durable,
        "durable_content":len(store.records),"pending_content":len(store.pending_records),
        "durable_arrays":len(store.array_cache),"pending_arrays":len(store.pending_array_cache),
        "meter":actual,"sync_attempted":store.writer.sync_attempts,"sync_returned":store.writer.sync_returned,
        "groups":[dict(x) for x in store.writer.groups],"timing":store.timing_report()}

def _get(keep,label,function,*args,**kwargs):
    value,error=keep.observe(label,function,*args,**kwargs)
    if error is not None:raise error
    return value

def _literal(keep,value):
    actual=value.copy() if type(value) is np.ndarray else value
    keep.save("literal_value_produced_before_return",actual)
    return actual

def group_success(store,keep,a,context):
    meter=Meter(store,pure_operations=("literal","q_step"))
    context["meter"]=meter
    literal=lambda x:_literal(keep,x)
    _get(keep,"literal_1",meter.call,"literal",literal,a)
    _get(keep,"literal_2",meter.call,"literal",literal,a.copy())
    before=_state(store,meter);keep.save("pending_frontier",before)
    _,no_checkpoint=keep.observe("reader_without_checkpoint",read_capture,store.root,"call_000001_return")
    _get(keep,"checkpoint",store.readback_checkpoint)
    after=_state(store,meter);keep.save("checkpoint_frontier",after)
    a[0]=2.0
    _get(keep,"literal_3_mutated",meter.call,"literal",literal,a)
    inside={}
    def tick(parameters,state,inputs):
        inside.update(_state(store,meter));keep.save("inside_pure_tick",inside)
        return literal(inputs)
    _get(keep,"pure_tick",meter.call,"q_step",tick,a,LiteralState(a.copy()),a.copy())
    _,stale=keep.observe("reader_stale_checkpoint",read_capture,store.root,"call_000004_return")
    _get(keep,"meter_finish",meter.finish)
    _get(keep,"store_close",store.close)
    names=["call_%06d_return"%i for i in range(1,5)]
    values=_get(keep,"complete_readbacks",lambda:list(read_captures(store.root,names)))
    events=_get(keep,"complete_events",lambda:list(read_events(store.root)))
    actual=[_arrays(value)[0].tobytes() for _,value in values]
    original=np.array([0.25,-0.5,0.75,1.0],dtype="<f8").tobytes()
    final=_state(store,meter);keep.save("final_frontier",final)
    checks={"pending_not_durable":before["meter"]["actual_returned_calls"]==2
        and before["meter"]["recorded_return_calls"]==2 and before["meter"]["durable_return_calls"]==0
        and before["durable_arrays"]==before["durable_content"]==0
        and before["pending_arrays"]==1 and before["sync_attempted"]==0,
        "no_checkpoint_reader_rejects":isinstance(no_checkpoint,FileNotFoundError),
        "checkpoint_promotes":after["frontier"]["durable_frames"]==4
            and after["meter"]["durable_return_calls"]==2 and after["pending_arrays"]==0,
        "tick_is_grouped_pure_intent":inside["frontier"]["durable_frames"]==4
            and inside["frontier"]["completed_frames"]==7 and events[0]["tag"]=="call_intent"
            and events[0]["data"]["durable_before_call_required"] is False,
        "stale_checkpoint_rejects_tail":isinstance(stale,ValueError),
        "current_words_not_object_id":actual==[original,original,a.tobytes(),a.tobytes()],
        "all_returns_converge":final["meter"]["actual_returned_calls"]==4
            and final["meter"]["recorded_return_calls"]==4 and final["meter"]["durable_return_calls"]==4
            and final["meter"]["pending_return_ids"]==[],
        "expected_groups":[g["frame_count"] for g in final["groups"]]==[4,4,2]}
    return checks,meter,None

def failed_group(label,store,keep,a,context):
    meter=Meter(store,pure_operations=("literal",))
    context["meter"]=meter
    literal=lambda x:_literal(keep,x)
    if label=="F01_partial_tail":
        _get(keep,"literal_seed",meter.call,"literal",literal,{"v":1})
        _get(keep,"seed_flush",store.flush,"fixed_seed")
        _get(keep,"literal_pending",meter.call,"literal",literal,{"v":2})
        real_write=store.writer._write;writes=[]
        def broken_write(fd,data):
            if not writes:
                n=real_write(fd,data[:13]);writes.append(n);return n
            raise OSError("fixed partial tail write")
        def arm_partial(value):
            actual=literal(value);store.writer._write=broken_write;return actual
        _,error=keep.observe("literal_return_partial_write",meter.call,"literal",arm_partial,{"v":3})
        pre=_state(store,meter);keep.save("paid_partial_prefix",pre)
        checks={"expected_partial":type(error) is OSError and str(error)=="fixed partial tail write",
            "three_actual_two_recorded_one_durable":pre["meter"]["actual_returned_calls"]==3
                and pre["meter"]["recorded_return_calls"]==2 and pre["meter"]["durable_return_calls"]==1,
            "prior_ack_preserved":pre["frontier"]["durable_frames"]==2
                and len(pre["frontier"]["pending_complete_frames"])==3
                and pre["frontier"]["open_frame"] is not None and writes==[13]}
    else:
        _get(keep,"literal_pending",meter.call,"literal",literal,a)
        if label=="F02_sync_failure":
            def failed_sync(fd):raise OSError("fixed group fsync failure")
            store.writer._sync=failed_sync
        else:
            real_read=store.writer._read
            def changed_read(fd,size,offset):
                raw=real_read(fd,size,offset)
                return bytes([raw[0]^1])+raw[1:]
            store.writer._read=changed_read
        _,error=keep.observe("failed_group_flush",store.flush,"fixed_injected_fault")
        pre=_state(store,meter);keep.save("paid_unacknowledged_prefix",pre)
        structural=_get(keep,"structural_scan_only",scan_log,store.root/FILE)
        checks={"expected_group_fault":isinstance(error,OSError),
            "returned_recorded_not_durable":pre["meter"]["actual_returned_calls"]==1
                and pre["meter"]["recorded_return_calls"]==1 and pre["meter"]["durable_return_calls"]==0,
            "pending_cache_not_published":pre["durable_arrays"]==pre["durable_content"]==0
                and pre["pending_arrays"]==1 and pre["frontier"]["durable_frames"]==0,
            "structural_complete_is_not_ack":structural["frame_count"]==2
                and structural["content_integrity_only"] is True,
            "sync_accounting":pre["sync_attempted"]==1
                and pre["sync_returned"]==(0 if label=="F02_sync_failure" else 1)}
    _,close_error=keep.observe("failed_close_no_retry",store.close)
    post=_state(store,meter);keep.save("final_failed_frontier",post)
    _,reader_error=keep.observe("normal_reader_rejects_failed",read_capture,store.root,"call_000001_return")
    checks.update(close_failure_preserved=isinstance(close_error,OSError),
        no_commit_retry=post["sync_attempted"]==pre["sync_attempted"],
        normal_reader_rejects=isinstance(reader_error,ValueError))
    if label=="F01_partial_tail":
        _,partial_error=keep.observe("structural_partial_tail_rejects",scan_log,store.root/FILE)
        checks["partial_tail_never_complete"]=isinstance(partial_error,ValueError)
    return checks,meter,{"type":type(error).__name__,"message":str(error)}

def boundary_case(label,store,keep,a,context):
    meter=None;error=None
    if label=="B01_frame_count":
        for i in range(GROUP_FRAMES+1):
            _get(keep,"event_%02d"%i,store.event,"literal_event",{"i":i})
        before=_state(store);keep.save("count_boundary_before_close",before)
        _get(keep,"close",store.close)
        events=_get(keep,"all_events",lambda:list(read_events(store.root)))
        checks={"count_flush":before["frontier"]["durable_frames"]==32
            and len(before["frontier"]["pending_complete_frames"])==1,
            "all_events_original":[x["data"] for x in events]==[{"i":i} for i in range(33)],
            "groups_exact":[g["frame_count"] for g in store.writer.groups]==[32,1]}
    elif label=="B02_byte_boundary":
        first=b"a"*(4<<20);second=b"b"*(4<<20)
        keep.save("large_original_inputs",[first,second])
        _get(keep,"first_capture",store.capture,"first",first)
        _get(keep,"second_capture",store.capture,"second",second)
        before=_state(store);keep.save("byte_boundary_before_close",before)
        _get(keep,"close",store.close)
        values=_get(keep,"read_both",lambda:list(read_captures(store.root,("first","second"))))
        checks={"earlier_complete_only":before["frontier"]["durable_frames"]==1
            and before["frontier"]["completed_frames"]==2,
            "two_exact_payloads":[next(iter(v["byte_values"].values())) for _,v in values]==[first,second],
            "two_bounded_groups":len(store.writer.groups)==2
                and all(g["frame_count"]==1 and g["bytes"]<=GROUP_BYTES for g in store.writer.groups)}
    elif label=="B03_oversized_singleton":
        value=b"z"*(9<<20);keep.save("oversized_original",value)
        _get(keep,"large_capture",store.capture,"large",value)
        before=_state(store);keep.save("singleton_before_close",before)
        _get(keep,"close",store.close)
        actual=_get(keep,"read_large",read_capture,store.root,"large")
        groups=store.writer.groups
        checks={"singleton_auto_flush":before["frontier"]["durable_frames"]==1,
            "oversize_rule":len(groups)==1 and groups[0]["frame_count"]==1
                and groups[0]["oversized_singleton"] is True
                and GROUP_BYTES<groups[0]["bytes"]<=MAX_PACK==(64<<20)-1,
            "exact_large_original":list(actual["byte_values"].values())==[value]}
    else:
        meter=Meter(store,pure_operations=("literal",));entered=[]
        context["meter"]=meter
        def literal(value):entered.append(value);return _literal(keep,value)
        _get(keep,"first_literal",meter.call,"literal",literal,{"v":1})
        store.deadline=0.0
        _,error=keep.observe("refused_next_literal",meter.call,"literal",literal,{"v":2})
        pre=_state(store,meter);keep.save("refused_before_finalize",pre)
        _get(keep,"meter_finish_after_deadline",meter.finish)
        _get(keep,"close_after_deadline",store.close)
        actual=_get(keep,"read_paid_return",read_capture,store.root,"call_000001_return")
        final=_state(store,meter);keep.save("deadline_final_frontier",final)
        checks={"deadline_refused":type(error) is RuntimeError and len(entered)==1,
            "actual_call_counts":final["meter"]["calls"]=={"setup:literal":{
                "requested":2,"attempted":1,"returned":1,"failed":0,"refused_before_call":1}},
            "before_flush_unacknowledged":pre["meter"]["recorded_return_calls"]==1
                and pre["meter"]["durable_return_calls"]==0,
            "paid_return_finalized":final["meter"]["actual_returned_calls"]==1
                and final["meter"]["recorded_return_calls"]==1 and final["meter"]["durable_return_calls"]==1
                and actual["manifest"]["name"]=="call_000001_return",
            "expected_groups":[g["frame_count"] for g in store.writer.groups]==[3,2]}
    return checks,meter,None if error is None else {"type":type(error).__name__,"message":str(error)}

def close_metadata_failure(label,store,keep,a,context):
    meter=Meter(store,pure_operations=("literal",));context["meter"]=meter
    _get(keep,"literal_paid",meter.call,"literal",lambda x:_literal(keep,x),a)
    writes=[];directory_attempts=[]
    if label=="F04_close_metadata_write":
        real_write=store._checkpoint_write
        def partial_write(fd,data):
            if not writes:
                n=real_write(fd,data[:13]);writes.append(n);return n
            raise OSError("fixed checkpoint partial write")
        store._checkpoint_write=partial_write
    else:
        real_sync=store._checkpoint_sync
        def directory_failure(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                directory_attempts.append("attempted")
                raise OSError("fixed checkpoint directory fsync failure")
            return real_sync(fd)
        store._checkpoint_sync=directory_failure
    _,error=keep.observe("actual_failed_close",store.close)
    actual=_state(store,meter);keep.save("durable_data_failed_metadata",actual)
    temporary=store.root/".GROUP_CLOSE.json.pending";final=store.root/"GROUP_CLOSE.json"
    files={}
    for path in (temporary,final,store.root/"STORAGE_FAILURE.json"):
        if path.exists():
            raw=path.read_bytes();keep.save("publication_original_"+path.name,raw)
            files[path.name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"nlink":path.stat().st_nlink}
    keep.save("publication_file_states",files)
    _,reader_error=keep.observe("reader_rejects_metadata_failure",read_capture,store.root,"call_000001_return")
    counts_before=(store.writer.sync_attempts,len(directory_attempts),len(writes))
    _,repeat=keep.observe("second_close_refuses_without_IO_retry",store.close)
    counts_after=(store.writer.sync_attempts,len(directory_attempts),len(writes))
    checks={"actual_close_failed":type(error) is OSError,
        "data_ACK_not_rolled_back":actual["frontier"]["durable_frames"]==2
            and actual["meter"]["actual_returned_calls"]==1
            and actual["meter"]["recorded_return_calls"]==1 and actual["meter"]["durable_return_calls"]==1,
        "failed_finalization_remains_failed":store.close_report["status"]=="FAILED_OR_UNACKNOWLEDGED"
            and store.close_report["storage_failed"] is True,
        "normal_reader_rejects":isinstance(reader_error,ValueError),
        "no_silent_repeat":type(repeat) is OSError and counts_before==counts_after}
    if label=="F04_close_metadata_write":
        checks["partial_staging_original_preserved"]=writes==[13] and temporary.exists() and not final.exists()
        checks["no_false_atomic_name"]=files.get(".GROUP_CLOSE.json.pending",{}).get("bytes")==13
    else:
        checks["one_directory_failure"]=directory_attempts==["attempted"]
        checks["atomic_name_not_success"]=final.exists() and not temporary.exists() and files["GROUP_CLOSE.json"]["nlink"]==1
    return checks,meter,{"type":type(error).__name__,"message":str(error)}

EXPECTED_ROWS={
 "G01_pending_reuse_and_tick":[7,7,7,3,10,10,10,3,3,4,4,4],
 "F01_partial_tail":[6,5,2,0,6,5,2,1,1,3,2,1],
 "F02_sync_failure":[2,2,0,0,2,2,0,1,0,1,1,0],
 "F03_readback_failure":[2,2,0,0,2,2,0,1,1,1,1,0],
 "B01_frame_count":[0,0,0,33,33,33,33,2,2,0,0,0],
 "B02_byte_boundary":[2,2,2,0,2,2,2,2,2,0,0,0],
 "B03_oversized_singleton":[1,1,1,0,1,1,1,1,1,0,0,0],
 "B04_deadline_finalize":[2,2,2,3,5,5,5,2,2,1,1,1],
 "F04_close_metadata_write":[2,2,2,0,2,2,2,1,1,1,1,1],
 "F05_close_directory_sync":[2,2,2,0,2,2,2,1,1,1,1,1]}
FIELDS=("captures_attempted","captures_recorded","captures_durable","events_recorded",
        "frame_sequences_attempted","frames_completed","frames_durable","group_fsync_attempted",
        "group_fsync_returned","actual_returned_calls","recorded_return_calls","durable_return_calls")
FAULT_CASES=("F01_partial_tail","F02_sync_failure","F03_readback_failure",
             "F04_close_metadata_write","F05_close_directory_sync")

def observed_counts(store,meter):
    counts=None if meter is None else meter.record()
    return dict(zip(FIELDS,[store.capture_sequence,store.captures_recorded,store.captures_retained,
        store.events_recorded,store.writer.sequence,store.writer.frames_completed,
        store.writer.frames_acknowledged,store.writer.sync_attempts,store.writer.sync_returned,
        *([0,0,0] if counts is None else [counts[k] for k in FIELDS[-3:]])]))

def run(root,retain_case,*,deadline):
    root=Path(root);root.mkdir(exist_ok=False);reports=[]
    for label in CASES:
        if time.monotonic()>=deadline:raise TimeoutError("Before-next-fixed-storage-case deadline")
        case=root/label;case.mkdir();keep=Originals(case/"original_returns")
        store=Store(case/"records",pure_profile=PURE_PROFILE,
                    seconds=max(0.001,deadline-time.monotonic()),raw_cap=32<<20)
        context={"meter":None};checks={};unexpected=None;expected_error=None;close_error=None
        try:
            a=np.array([0.25,-0.5,0.75,1.0],dtype="<f8")
            keep.save("literal_inputs",{"array":a,"case":label})
            if label==CASES[0]:checks,_,expected_error=group_success(store,keep,a,context)
            elif label in CASES[1:4]:checks,_,expected_error=failed_group(label,store,keep,a,context)
            elif label in CASES[8:]:checks,_,expected_error=close_metadata_failure(label,store,keep,a,context)
            else:checks,_,expected_error=boundary_case(label,store,keep,a,context)
        except BaseException as error:
            unexpected={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exception(error)}
            keep.save("unexpected_case_error",unexpected)
        finally:
            if not store.close_attempted:
                _,closed=keep.observe("finally_close",store.close)
            else:closed=store.close_error
            close_error=None if closed is None else {"type":type(closed).__name__,"message":str(closed)}
            meter=context["meter"];counts=observed_counts(store,meter)
            expected=dict(zip(FIELDS,EXPECTED_ROWS[label]));final=_state(store,meter)
            keep.save("final_actual_counts_before_assert",{"actual":counts,"expected":expected,"state":final})
            checks["exact_preregistered_counts"]=counts==expected
            checks["expected_close_status"]=(close_error is not None and close_error["type"]=="OSError"
                if label in FAULT_CASES else close_error is None)
            good=unexpected is None and bool(checks) and all(type(x) is bool and x for x in checks.values())
            report={"case":label,"checks":checks,"candidate_pass":good,
                "actual_counts":counts,"expected_counts":expected,"actual_final_state":final,
                "expected_error":expected_error,"unexpected_error":unexpected,"close_error":close_error,
                "independent_originals":{"files":list(keep.files.values()),"sequence":keep.sequence,"bytes":keep.bytes},
                "no_model_import_or_call":True,"old_pure8_replayed":False}
            write_complete(case/"RETURN_BEFORE_ASSERT.json",encoded(report));retain_case(label,report)
        reports.append(report)
        if not good:raise AssertionError("Fixed group storage case failed: "+label)
    totals={key:sum(r["actual_counts"][key] for r in reports) for key in FIELDS}
    calls={k:0 for k in ("requested","attempted","returned","failed","refused_before_call")}
    for row in reports:
        meter=row["actual_final_state"]["meter"]
        if meter is not None:
            for actual in meter["calls"].values():
                for key,count in actual.items():calls[key]+=count
    return {"schema":"hepta.initial-law.group-commit-pure-qualification.v4","passed":len(reports)==10,
        "cases":reports,"actual_count_totals":totals,"actual_literal_call_totals":calls,
        "new_model_calls":0,"old_qualification_replays":0,"group_frame_limit":GROUP_FRAMES,
        "group_byte_limit":GROUP_BYTES,"original_maximum_frame_bytes":MAX_PACK,
        "actual_group_sync_is_not_total_process_fsync":True,"old_per_tick_durable_semantics_inherited":False}
