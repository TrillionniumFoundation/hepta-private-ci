"""Eight planned literal storage/counter cases. No model import or old scientific replay."""
import io
from pathlib import Path
import numpy as np
from n4_retention import Store, write_complete, encoded
from n4_return_pack import scan_log, FILE
from n4_return_reader import read_capture, read_events
from n4_meter import Meter

CASES=("same_words_new_object","mutated_same_object","shape_and_dtype_separation",
       "unacknowledged_cache_not_published","request_and_intent_one_commit",
       "tick_intent_stays_durable","request_sync_failure_no_attempt",
       "return_sync_failure_returned_not_acknowledged")
class LiteralState:
    def __init__(self,a):self.a=a
    def arrays(self):return (self.a,)

def _only_array(root,name):
    row=read_capture(root,name)
    if len(row["array_bytes"])!=1:raise ValueError("One literal array")
    return np.load(io.BytesIO(next(iter(row["array_bytes"].values()))),allow_pickle=False)

def run(root,retain_case):
    root=Path(root);root.mkdir(exist_ok=False)
    rows=[]
    for label in CASES:
        case=root/label;case.mkdir()
        store=Store(case/"records",seconds=30,raw_cap=1<<20)
        meter=None;observed={};expected_error=None;unexpected=None
        def sync_failure(fd):raise OSError("fixed injected fsync failure")
        def expected(function):
            try:function()
            except OSError as exc:
                if str(exc)!="fixed injected fsync failure":raise
                return {"type":type(exc).__name__,"message":str(exc)}
            raise AssertionError("Fixed failure did not occur")
        try:
            a=np.array([0.25,-0.5,0.75,1.0],dtype="<f8")
            if label=="same_words_new_object":
                store.capture("first",a);store.capture("second",a.copy())
                x=_only_array(store.root,"first");y=_only_array(store.root,"second")
                observed={"original_bytes_equal":x.tobytes()==y.tobytes()==a.tobytes(),
                    "fresh_word_reads":store.storage_timing["fresh_F64_words_and_hash"]["returned"],
                    "numpy_saves":store.storage_timing["numpy_save"]["returned"],
                    "cache_hits":store.storage_timing["npy_cache_hit"]["returned"]}
                good=observed=={"original_bytes_equal":True,"fresh_word_reads":2,"numpy_saves":1,"cache_hits":1}
            elif label=="mutated_same_object":
                old=a.tobytes();a.flags.writeable=False;store.capture("first",a)
                a.flags.writeable=True;a[0]=2.0;store.capture("second",a)
                observed={"first_original":_only_array(store.root,"first").tobytes()==old,
                    "second_actual":_only_array(store.root,"second").tobytes()==a.tobytes(),
                    "numpy_saves":store.storage_timing["numpy_save"]["returned"],
                    "cache_entries":len(store.array_cache)}
                good=observed=={"first_original":True,"second_actual":True,"numpy_saves":2,"cache_entries":2}
            elif label=="shape_and_dtype_separation":
                store.capture("flat",a);store.capture("matrix",a.reshape(2,2));store.capture("F32",a.astype("<f4"))
                x,y,z=(_only_array(store.root,n) for n in ("flat","matrix","F32"))
                observed={"shapes":[list(x.shape),list(y.shape),list(z.shape)],
                    "dtype":[x.dtype.str,y.dtype.str,z.dtype.str],
                    "numpy_saves":store.storage_timing["numpy_save"]["returned"],
                    "cache_entries":len(store.array_cache)}
                good=observed=={"shapes":[[4],[2,2],[4]],"dtype":["<f8","<f8","<f4"],
                    "numpy_saves":3,"cache_entries":2}
            elif label=="unacknowledged_cache_not_published":
                store.writer._sync=sync_failure
                expected_error=expected(lambda:store.capture("unacknowledged",a))
                observed={"acknowledged":store.captures_retained,"cache_entries":len(store.array_cache),
                    "content_entries":len(store.records),"failed":store.failed,
                    "fsync_attempted":store.writer.sync_attempts,"fsync_returned":store.writer.sync_returned}
                good=observed=={"acknowledged":0,"cache_entries":0,"content_entries":0,
                    "failed":True,"fsync_attempted":1,"fsync_returned":0}
            elif label=="request_and_intent_one_commit":
                meter=Meter(store);inside={}
                def literal(x):
                    idx=scan_log(store.root/FILE);request=read_capture(store.root,"call_000001_request")
                    meta=request["manifest"]["computation_returned"]
                    inside.update(frames=idx["frame_count"],events=len(idx["events"]),
                        request_acknowledged=store.captures_retained,
                        call_intent=meta.get("call_intent"),pre_attempt=meta["counts"]["calls"]["setup:literal"]["attempted"])
                    return x.copy()
                returned=meter.call("literal",literal,a)
                observed={"inside":inside,"actual":meter.record(),"return_equal":returned.tobytes()==a.tobytes()}
                good=(inside=={"frames":1,"events":0,"request_acknowledged":1,"call_intent":True,"pre_attempt":0}
                    and observed["return_equal"] and meter.calls["setup:literal"]==
                    {"requested":1,"attempted":1,"returned":1,"failed":0,"refused_before_call":0})
            elif label=="tick_intent_stays_durable":
                meter=Meter(store);inside={}
                def tick(parameters,state,inputs):
                    events=list(read_events(store.root));idx=scan_log(store.root/FILE)
                    inside.update(frames=idx["frame_count"],events=len(events),
                        tag=events[0]["tag"],bound_present="tick_request_words" in events[0]["data"],
                        captures=store.captures_retained)
                    return inputs.copy()
                returned=meter.call("q_step",tick,a,LiteralState(a.copy()),a.copy())
                observed={"inside":inside,"actual":meter.record(),"return_equal":returned.tobytes()==a.tobytes()}
                good=(inside=={"frames":1,"events":1,"tag":"call_intent","bound_present":True,"captures":0}
                    and observed["return_equal"] and meter.calls["setup:q_step"]==
                    {"requested":1,"attempted":1,"returned":1,"failed":0,"refused_before_call":0})
            elif label=="request_sync_failure_no_attempt":
                meter=Meter(store);literal_calls=[]
                store.writer._sync=sync_failure
                def literal(x):literal_calls.append("entered");return x
                expected_error=expected(lambda:meter.call("literal",literal,a))
                observed={"literal_calls":len(literal_calls),"actual":meter.record(),
                    "acknowledged":store.captures_retained}
                good=(len(literal_calls)==0 and store.captures_retained==0 and meter.calls["setup:literal"]==
                    {"requested":1,"attempted":0,"returned":0,"failed":0,"refused_before_call":0})
            else:
                meter=Meter(store);literal_calls=[]
                def literal(x):
                    literal_calls.append("entered");store.writer._sync=sync_failure;return x.copy()
                expected_error=expected(lambda:meter.call("literal",literal,a))
                observed={"literal_calls":len(literal_calls),"actual":meter.record(),
                    "completed_ids":list(meter.completed),"acknowledged":store.captures_retained}
                good=(len(literal_calls)==1 and store.captures_retained==1 and meter.completed=={}
                    and meter.calls["setup:literal"]=={"requested":1,"attempted":1,"returned":1,
                        "failed":0,"refused_before_call":0}
                    and len(meter.logging_errors)==1 and meter.logging_errors[0]["stage"]=="returned_value")
        except BaseException as exc:
            good=False;unexpected={"type":type(exc).__name__,"message":str(exc)}
        finally:
            close_error=None
            try:store.close()
            except BaseException as exc:close_error={"type":type(exc).__name__,"message":str(exc)}
            if expected_error is None and close_error is not None:good=False
            if expected_error is not None and (close_error is None or close_error["type"]!="OSError"):good=False
            report={"case":label,"observed":observed,"expected_error":expected_error,
                "unexpected_error":unexpected,"close_error":close_error,
                "storage_timing":store.timing_report(),"candidate_pass":good,
                "no_model_import_or_call":True}
            # Independent fallback channel retains the actual case result before assertion.
            write_complete(case/"RETURN_BEFORE_ASSERT.json",encoded(report))
            retain_case(label,report)
        rows.append(report)
        if not good:raise AssertionError("Literal storage case failed: "+label)
    return {"schema":"hepta.initial-law.storage-optimization-pure-qualification.v1","cases":rows,
            "passed":len(rows)==8,"new_model_calls":0,"old_qualification_replays":0}
