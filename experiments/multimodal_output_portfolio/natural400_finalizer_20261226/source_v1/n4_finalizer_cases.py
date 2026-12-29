"""Four real finalizer I/O groups; literal returns only, no model or old results."""
import hashlib
import os
from pathlib import Path
import re
import time
import n4_meter
import n4_meter_v2_original
from n4_retention import Store, encoded, write_complete
from n4_return_pack import FILE, RecordReader, parse_json, scan_log
from n4_return_reader import read_captures, read_events

CASE_NAMES=("original_integer_key_failure","fixed_empty_index",
            "fixed_nested_sparse_large_ids","fixed_index_sync_failure")
DECIMAL=re.compile(r"(0|[1-9][0-9]*)\Z")

def error_record(error):
    return {"type":type(error).__name__,"message":str(error)}

def canonical_ids(mapping):
    if type(mapping) is not dict:
        raise ValueError("Completed-call index must be a mapping")
    result={}
    for key,value in mapping.items():
        if type(key) is not str or DECIMAL.fullmatch(key) is None:
            raise ValueError("Canonical nonnegative decimal call ID required")
        integer=int(key)
        if str(integer)!=key or integer in result:
            raise ValueError("Completed-call ID is not injective")
        result[integer]=value
    return result

def qualify(output, *, deadline):
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    rows=[];active=[];cleanup_errors=[]
    actual={"fixture_call_attempted":0,"fixture_call_returned":0,
            "old_finish_attempted":0,"old_finish_returned":0,
            "fixed_finish_attempted":0,"fixed_finish_returned":0,
            "store_close_attempted":0,"store_close_returned":0,
            "injected_sync_attempted":0,"injected_sync_returned":0,
            "model_calls":0,"numerical_kernel_calls":0,"old_result_reads":0}
    def gate():
        if time.monotonic()>=deadline:
            raise TimeoutError("Finalizer-only work deadline reached")
    def new_store(name):
        gate()
        store=Store(root/name,seconds=max(.001,deadline-time.monotonic()),raw_cap=4<<20)
        active.append(store)
        return store
    def close(store):
        actual["store_close_attempted"]+=1
        try:
            store.close()
        except BaseException as error:
            return error_record(error)
        else:
            actual["store_close_returned"]+=1
            return None
    def literal():
        actual["fixture_call_attempted"]+=1
        result={"bytes":b"literal original\x00\xff","integer":17,"text":"finalizer fixture"}
        actual["fixture_call_returned"]+=1
        return result
    def before(name):
        gate();write_complete(root/(name+".before.json"),
            encoded({"case":name,"actual_so_far":dict(actual)}))
    def returned(name,detail,passed):
        row={"case":name,"detail":detail,"passed":bool(passed),"actual_so_far":dict(actual)}
        write_complete(root/(name+".returned.json"),encoded(row))
        rows.append(row)
        if not passed:raise AssertionError("Finalizer-only case failed: "+name)

    try:
        name=CASE_NAMES[0];before(name)
        store=new_store("original")
        meter=n4_meter_v2_original.Meter(store)
        meter.call("literal",literal)
        actual["old_finish_attempted"]+=1
        caught=None
        try:
            meter.finish();actual["old_finish_returned"]+=1
        except BaseException as error:
            caught=error_record(error)
        observed=list(read_events(store.root))
        capture_names=[row["capture"] for row in meter.completed.values()]
        captures=list(read_captures(store.root,capture_names))
        marker=(store.root/"STORAGE_FAILURE.json").exists()
        close_error=close(store)
        returned(name,{"error":caught,"events":observed,
            "captures":[{"name":n,"manifest":r["manifest"],"value":r["value"]}
                        for n,r in captures],
            "marker_exists":marker,"close_error":close_error,"counts":meter.record()},
            caught=={"type":"TypeError","message":"Unsupported frame metadata type"}
            and observed[-1]["tag"]=="final_actual_counts"
            and all(row["tag"]!="complete_return_index" for row in observed)
            and len(captures)==1 and not marker and close_error is None
            and meter.record()["logging_errors"]==[] and meter.record()["open_call_ids"]==[])

        name=CASE_NAMES[1];before(name)
        store=new_store("empty");meter=n4_meter.Meter(store)
        actual["fixed_finish_attempted"]+=1
        meter.finish();actual["fixed_finish_returned"]+=1
        observed=list(read_events(store.root));close_error=close(store)
        returned(name,{"events":observed,"close_error":close_error,"counts":meter.record()},
            [row["tag"] for row in observed]==["final_actual_counts","complete_return_index"]
            and observed[1]["data"]["calls"]=={} and close_error is None
            and meter.record()["last_call_id"]==0)

        name=CASE_NAMES[2];before(name)
        store=new_store("nested");meter=n4_meter.Meter(store)
        # Only the counter is initialized; no completed row is inserted by hand.
        initial=meter.serial
        meter.snapshot("gap",{"purpose":"actual snapshot creates a non-call serial gap"})
        def parent():
            actual["fixture_call_attempted"]+=1
            child=meter.call("child",literal)
            result={"child":child,"kind":"actual nested Python return"}
            actual["fixture_call_returned"]+=1
            return result
        meter.call("parent",parent)
        meter.serial=9
        meter.call("middle",literal)
        meter.serial=(1<<53)+8
        meter.call("tail",literal)
        before_counts=meter.record()
        actual["fixed_finish_attempted"]+=1
        meter.finish();actual["fixed_finish_returned"]+=1
        observed=list(read_events(store.root))
        terminal=observed[-1]["data"];decoded=canonical_ids(terminal["calls"])
        captures=list(read_captures(store.root,
            [row["capture"] for _,row in sorted(decoded.items())]))
        refusal_rows=[]
        for bad in ("00","-1","+1","01","1.0"," 1"):
            try:canonical_ids({bad:{}})
            except ValueError as error:refusal_rows.append({"key":bad,**error_record(error)})
            else:refusal_rows.append({"key":bad,"accepted":True})
        close_error=close(store)
        returned(name,{"events":observed,"index":terminal,"numeric_ids":sorted(decoded),
            "return_completion_order":list(meter.completed),
            "captures":[{"name":n,"manifest":r["manifest"],"value":r["value"]}
                        for n,r in captures],
            "canonical_key_refusals":refusal_rows,"close_error":close_error,
            "counts_before_finish":before_counts,"counts_after_finish":meter.record()},
            decoded==meter.completed and sorted(decoded)==[2,3,10,(1<<53)+9]
            and list(meter.completed)==[3,2,10,(1<<53)+9]
            and all(row.get("type")=="ValueError" for row in refusal_rows)
            and list(terminal["calls"])!=[str(k) for k in sorted(decoded)]
            and before_counts==meter.record() and close_error is None
            and all(r["manifest"]["computation_returned"]["id"]==call_id
                    for call_id,(_,r) in zip(sorted(decoded),captures))
            and before_counts["open_call_ids"]==[] and before_counts["logging_errors"]==[])

        name=CASE_NAMES[3];before(name)
        store=new_store("sync_failure");meter=n4_meter.Meter(store)
        meter.call("literal",literal)
        sync_ordinal=0
        def fixed_failure(fd):
            nonlocal sync_ordinal
            sync_ordinal+=1;actual["injected_sync_attempted"]+=1
            if sync_ordinal==2:
                raise OSError("Fixed complete-return-index fsync failure")
            os.fsync(fd);actual["injected_sync_returned"]+=1
        store.writer._sync=fixed_failure
        actual["fixed_finish_attempted"]+=1
        caught=None
        try:
            meter.finish();actual["fixed_finish_returned"]+=1
        except BaseException as error:
            caught=error_record(error)
        structural=scan_log(store.root/FILE)
        reader=RecordReader(structural["path"])
        try:
            observed=[parse_json(reader.raw(loc,loc["sha256"])) for loc in structural["events"]]
        finally:reader.close()
        marker=(store.root/"STORAGE_FAILURE.json").read_bytes()
        ordinary=None
        try:list(read_events(store.root))
        except BaseException as error:ordinary=error_record(error)
        close_error=close(store)
        raw=(store.root/FILE).read_bytes()
        returned(name,{"error":caught,"structural_events":observed,
            "failure_marker_hex":marker.hex(),"ordinary_reader_error":ordinary,
            "close_error":close_error,"counts":meter.record(),
            "frame_bytes":len(raw),"frame_sha256":hashlib.sha256(raw).hexdigest(),
            "sync_attempts":sync_ordinal,"sync_returns":actual["injected_sync_returned"],
            "structural_complete_is_not_acknowledged_or_successful":True},
            caught=={"type":"OSError","message":"Fixed complete-return-index fsync failure"}
            and [row["tag"] for row in observed][-2:]==["final_actual_counts","complete_return_index"]
            and canonical_ids(observed[-1]["data"]["calls"])==meter.completed
            and ordinary is not None and ordinary["type"]=="ValueError"
            and close_error is not None and close_error["type"]=="OSError"
            and sync_ordinal==2 and actual["injected_sync_returned"]==1
            and meter.record()["open_call_ids"]==[])
    finally:
        for store in active:
            if not store.writer.closed:
                error=close(store)
                if error is not None:cleanup_errors.append({"root":store.root.name,**error})
        write_complete(root/"FINALIZER_COUNTS.json",encoded({
            "actual":dict(actual),"unanticipated_cleanup_errors":cleanup_errors,
            "expected_failures_do_not_reclassify_the_original_fullchain_execution":True}))
    result={"schema":"hepta.natural400.finalizer-only-qualification.v1","passed":True,
        "case_groups":len(CASE_NAMES),"case_names":list(CASE_NAMES),"cases":rows,
        "actual":dict(actual),"unanticipated_cleanup_errors":cleanup_errors,
        "original_fullchain_status_remains":"FAILED",
        "old_numerical_or_storage_qualifications_replayed":0,
        "literal_returns_are_storage_fixtures_not_scientific_calls":True}
    write_complete(root/"RESULT.json",encoded(result))
    if cleanup_errors:raise AssertionError("Unexpected finalizer fixture close failure")
    return result
