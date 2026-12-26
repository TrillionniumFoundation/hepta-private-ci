"""Fixed pure codec/I/O cases. Save inputs and complete returns before assertions."""
import hashlib
import io
import json
import os
from pathlib import Path
import time
import zlib
from checked_io import write_bytes,write_json
from qp_store import encoded
from qp_arithmetic import Limited
from gt_frame_format import MAGIC,HEADER,RAW_RECORD_CAP,metadata_bytes,digest
from gt_frame_encode import encode_record
from gt_frame_decode import read_frame,scan_channel,scan_role,restore_role
from gt_frame_store import Budget,FrameStore,SystemIO,StorageLimited
from gt_v4_gate import CODEC_CASES


def _retained(value):
    if isinstance(value,bytes):
        return {"bytes_hex":value.hex(),"bytes":len(value),"sha256":hashlib.sha256(value).hexdigest()}
    if isinstance(value,dict):return {k:_retained(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [_retained(x) for x in value]
    return value


def _error(error):
    return {"type":type(error).__name__,"message":str(error)}


def _invoke(operation):
    try:return {"returned":operation(),"error":None}
    except BaseException as error:return {"returned":None,"error":_error(error)}


def _meta(channel="request",index=0,event=0,kind="artifact",name="A.json"):
    return {"channel":channel,"record_index":index,"event_sequence":event,"kind":kind,"name":name}


def _close(store):
    return _invoke(store.close)


def _one_channel(path,raws,*,limits=None,io_adapter=None,names=None):
    budget=Budget(**(limits or {}));s=FrameStore(path/"request",budget,io=io_adapter)
    returned=[]
    try:
        for i,raw in enumerate(raws):
            item=_invoke(lambda i=i,raw=raw:s.append_raw("artifact",
                names[i] if names else "A"+str(i)+".json",raw))
            returned.append(item)
            if item["error"] is not None:break
    finally:closed=_close(s)
    return {"operations":returned,"close":closed,"budget":budget.snapshot(),
            "scan":scan_channel(s.root/"records.hqf")}


class FaultIO(SystemIO):
    def __init__(self,mode):
        self.mode=mode;self.write_count=0;self.sync_count=0;self.close_count=0
    def write(self,fd,raw):
        self.write_count+=1
        if self.mode=="short":return os.write(fd,raw[:17])
        if self.mode in ("zero","raise"):
            if self.write_count==1:return os.write(fd,raw[:17])
            if self.mode=="zero":return 0
            raise OSError("fixed raised-write fixture after 17 physical bytes")
        return os.write(fd,raw)
    def fsync(self,fd):
        self.sync_count+=1
        if self.mode=="close_failure" and self.sync_count>=2:
            raise OSError("fixed close fsync fixture")
        return os.fsync(fd)
    def close(self,fd):
        self.close_count+=1
        os.close(fd)
        if self.mode=="close_failure":raise OSError("fixed close return fixture")
    def counters(self):
        return {"write_calls":self.write_count,"fsync_calls":self.sync_count,"close_calls":self.close_count}


def run(root,deadline):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    outcomes=[];passed=[]
    def case(name,inputs,operation,predicate):
        if time.monotonic()>deadline:raise TimeoutError("Fixed codec cooperative deadline before case")
        if name!=CODEC_CASES[len(outcomes)]:raise ValueError("Fixed case order")
        folder=root/name;folder.mkdir()
        for i,raw in enumerate(inputs):
            write_bytes(folder/("INPUT_"+str(i)+".raw"),raw)
        write_json(folder/"INTENT.json",{"case":name,"input_bytes":[len(x) for x in inputs],
            "new_QP_solves":0,"new_model_calls":0,"no_previous_qualification_replay":True})
        actual=_invoke(lambda:operation(folder))
        row={"case":name,"actual":_retained(actual),"returned_before_assert":True}
        write_json(folder/"RETURN_BEFORE_ASSERT.json",row)
        outcomes.append(row)
        if time.monotonic()>deadline:raise TimeoutError("Fixed deadline after return preservation")
        if actual["error"] is not None or not predicate(actual["returned"]):
            raise AssertionError("Fixed codec case failed; original prefix retained: "+name)
        write_json(folder/"ASSERTION.json",{"passed":True,"case":name})
        passed.append(name)

    event=encoded({"sequence":0,"event":"fixed_return","fields":{"word":"0x1.0000000000001p+0"}})
    artifact=encoded({"numerator_hex":"-123","denominator_hex":"1000","array":[1,2,3]})
    def roundtrip(folder):
        budget=Budget();s=FrameStore(folder/"qp/request",budget)
        try:
            s.append_raw("event","journal.jsonl",event)
            s.append_raw("artifact","A.json",artifact)
        finally:closed=_close(s)
        restored=restore_role(folder/"qp",folder/"restored")
        return {"budget":budget.snapshot(),"close":closed,"restored":restored,
            "event_equal":(folder/"restored/request/journal.jsonl").read_bytes()==event,
            "artifact_equal":(folder/"restored/request/A.json").read_bytes()==artifact}
    case("roundtrip_events_artifacts",[event,artifact],roundtrip,
         lambda r:r["event_equal"] and r["artifact_equal"] and r["restored"]["reconstruction_complete"])

    repeated=b"fixed independent original\n"*(40000)
    def repeated_frames(folder):
        budget=Budget();s=FrameStore(folder/"qp/request",budget)
        try:
            s.append_raw("artifact","A.json",repeated)
            s.append_raw("artifact","B.json",repeated)
        finally:closed=_close(s)
        all_bytes=(s.root/"records.hqf").read_bytes();stream=io.BytesIO(all_bytes)
        first=read_frame(stream);offset=stream.tell();second_raw=all_bytes[offset:]
        write_bytes(folder/"SECOND_FRAME.raw",second_raw)
        second=read_frame(io.BytesIO(second_raw))
        write_bytes(folder/"SECOND_DECODED.raw",second["raw"])
        return {"budget":budget.snapshot(),"close":closed,"first_codec":first["codec"],
            "second_codec":second["codec"],"second_equal":second["raw"]==repeated,
            "second_sequence":second["global_sequence"]}
    case("independent_repeated_records",[repeated],repeated_frames,
         lambda r:r["first_codec"]==1 and r["second_codec"]==1 and r["second_equal"]
                  and r["second_sequence"]==1)

    def raw_fallback(folder):
        frame,info=encode_record(b"x",_meta(),0)
        write_bytes(folder/"FRAME.raw",frame)
        decoded=read_frame(io.BytesIO(frame))
        write_bytes(folder/"DECODED.raw",decoded["raw"])
        return {"info":info,"equal":decoded["raw"]==b"x"}
    case("raw_fallback",[b"x"],raw_fallback,lambda r:r["info"]["codec"]==0 and r["equal"])

    def global_order(folder):
        budget=Budget();a=FrameStore(folder/"qp/request_a",budget);b=FrameStore(folder/"qp/request_b",budget)
        try:
            a.append_raw("artifact","A.json",artifact);b.append_raw("artifact","A.json",artifact)
            a.append_raw("artifact","B.json",artifact)
        finally:closures=[_close(a),_close(b)]
        observed=[]
        summary=scan_role(folder/"qp",visitor=lambda rec:observed.append(
            [rec["global_sequence"],rec["metadata"]["channel"]]))
        return {"budget":budget.snapshot(),"closures":closures,"summary":summary,
                "observed_in_channel_scan_order":observed}
    case("global_channel_order",[artifact],global_order,
         lambda r:r["summary"]["complete"] and r["summary"]["verified_frames"]==3
         and sorted(r["observed_in_channel_scan_order"])==[[0,"request_a"],[1,"request_b"],[2,"request_a"]])

    def malformed(folder,kind):
        frame,info=encode_record(artifact,_meta(),0)
        if kind=="header":bad=frame[:17]
        elif kind=="payload":bad=frame[:-1]
        else:bad=frame[:-1]+bytes([frame[-1]^1])
        write_bytes(folder/"COMPLETE_REFERENCE_FRAME.raw",frame)
        path=folder/"request";path.mkdir();write_bytes(path/"records.hqf",bad)
        result=scan_channel(path/"records.hqf")
        return {"scan":result,"complete_reference_info":info,"stored_bad_bytes":len(bad)}
    for name,kind in (("truncated_header","header"),("truncated_payload","payload"),
                      ("corrupted_payload","corruption")):
        case(name,[artifact],lambda folder,kind=kind:malformed(folder,kind),
             lambda r:not r["scan"]["complete"] and r["scan"]["verified_frames"]==0
             and r["scan"]["error"] is not None)

    def oversized(folder):
        meta=metadata_bytes(_meta())
        frame=HEADER.pack(MAGIC,0,len(meta),0,RAW_RECORD_CAP+1,RAW_RECORD_CAP+1,b"0"*32,digest(meta))
        write_bytes(folder/"DECLARATION_ONLY.raw",frame)
        class Counting(io.BytesIO):
            def __init__(self,raw):super().__init__(raw);self.requests=[]
            def read(self,n=-1):self.requests.append(n);return super().read(n)
        stream=Counting(frame);actual=_invoke(lambda:read_frame(stream))
        return {"actual":actual,"read_requests":stream.requests,"available_bytes":len(frame)}
    case("oversized_declaration",[],oversized,
         lambda r:r["actual"]["error"] is not None and r["read_requests"]==[HEADER.size])

    bomb=b"Z"*(1<<20)
    def decompression_bound(folder):
        meta=metadata_bytes(_meta());payload=zlib.compress(bomb,level=1)
        # A valid compressed stream with a falsely short uncompressed declaration.
        declared=len(payload)+1
        frame=HEADER.pack(MAGIC,1,len(meta),0,declared,len(payload),digest(bomb),digest(meta))+meta+payload
        write_bytes(folder/"BAD_FRAME.raw",frame)
        returned=_invoke(lambda:read_frame(io.BytesIO(frame)))
        return {"actual":returned,"declared_raw_limit":declared,"true_raw_bytes":len(bomb),
                "bounded_api_max_length":declared+1}
    case("bounded_decompression",[bomb],decompression_bound,
         lambda r:r["actual"]["error"] is not None and r["bounded_api_max_length"]<r["true_raw_bytes"])

    for name,limits in (("logical_role_refusal",{"logical_role":len(artifact)-1}),
                        ("logical_channel_refusal",{"logical_channel":len(artifact)-1}),
                        ("physical_role_refusal",{"physical_role":1}),
                        ("physical_channel_refusal",{"physical_channel":1})):
        case(name,[artifact],lambda folder,limits=limits:_one_channel(folder,[artifact],limits=limits),
             lambda r:r["operations"][0]["error"] is not None
             and r["budget"]["counts"]["records_completed"]==0
             and r["budget"]["counts"]["write_bytes_returned"]==0 and r["budget"]["poisoned"])

    def writing(folder,mode):
        fault=FaultIO(mode);out=_one_channel(folder,[artifact],io_adapter=fault)
        out["fault_calls"]=fault.counters();return out
    case("partial_write_completion",[artifact],lambda folder:writing(folder,"short"),
         lambda r:r["operations"][0]["error"] is None and r["fault_calls"]["write_calls"]>1
         and r["scan"]["complete"] and r["budget"]["counts"]["records_completed"]==1)
    for name,mode in (("zero_write_tail","zero"),("raised_write_tail","raise")):
        case(name,[artifact],lambda folder,mode=mode:writing(folder,mode),
             lambda r:r["operations"][0]["error"] is not None
             and r["budget"]["counts"]["records_completed"]==0
             and r["budget"]["counts"]["write_bytes_returned"]==17
             and r["scan"]["actual_file_bytes"]==17 and not r["scan"]["complete"])

    def closes(folder):
        import gt_qp_log as module
        original=module.FrameStore;faults={}
        def factory(path,budget):
            fault=FaultIO("close_failure");faults[Path(path).name]=fault
            return FrameStore(path,budget,io=fault)
        module.FrameStore=factory
        q=None
        try:
            q=module.QPLog(folder/"qp",deadline)
            q.emit("role_return")
            q.begin("request")
            first=_invoke(q.end)
            final=_invoke(q.close)
            return {"request_close":first,"role_close":final,"final":q.result(),
                    "faults":{k:v.counters() for k,v in faults.items()}}
        finally:
            module.FrameStore=original
            # Both close() implementations physically closed before raising.
    case("independent_close_failures",[],closes,
         lambda r:r["request_close"]["error"] is not None and r["role_close"]["error"] is not None
         and r["final"]["role_log"]["close_attempted"]
         and all(x["close_calls"]==1 for x in r["faults"].values())
         and len(r["final"]["close_errors"])>=2)

    def work_refusal(folder):
        from gt_qp_log import QPLog
        q=QPLog(folder/"qp",deadline);q.work.total_cap=0
        caught=None;is_limited=False
        try:q.work.tick("arithmetic_attempts")
        except BaseException as error:caught=_error(error);is_limited=type(error) is Limited
        finally:closed=_invoke(q.close)
        result=q.result()
        stored=[]
        scan=scan_role(folder/"qp",visitor=lambda rec:stored.append(json.loads(rec["raw"])))
        return {"error":caught,"is_original_Limited":is_limited,"close":closed,
                "result":result,"decoded":stored,"scan":scan}
    case("outside_work_refusal",[],work_refusal,
         lambda r:r["is_original_Limited"] and r["close"]["error"] is None and r["scan"]["complete"]
         and r["result"]["work_counts"]["arithmetic_attempts"]==1
         and r["decoded"]==[r["result"]["last_work_refusal_attempt"]])

    case("duplicate_artifact",[artifact],
         lambda folder:_one_channel(folder,[artifact,artifact],names=["A.json","A.json"]),
         lambda r:r["operations"][0]["error"] is None and r["operations"][1]["error"] is not None
         and r["budget"]["counts"]["records_completed"]==1 and r["scan"]["verified_frames"]==1)

    def immutable(folder):
        value={"sequence":0,"event":"return","fields":{"words":["0x1p+0"]}}
        raw=encoded(value);write_bytes(folder/"ORIGINAL_GENERATED.raw",raw)
        budget=Budget();s=FrameStore(folder/"qp/request",budget)
        try:s.append_raw("event","journal.jsonl",raw)
        finally:closed=_close(s)
        value["fields"]["words"][0]="changed_after_return"
        restored=restore_role(folder/"qp",folder/"restored")
        return {"same_original":(folder/"restored/request/journal.jsonl").read_bytes()==raw,
                "mutated_value":value,"budget":budget.snapshot(),"close":closed,"restored":restored}
    case("immutable_original",[],immutable,
         lambda r:r["same_original"] and r["restored"]["reconstruction_complete"])

    for name,limits in (("raw_record_refusal",{"raw_record":len(artifact)-1}),
                        ("frame_count_refusal",{"frames":0})):
        case(name,[artifact],lambda folder,limits=limits:_one_channel(folder,[artifact],limits=limits),
             lambda r:r["operations"][0]["error"] is not None
             and r["budget"]["counts"]["frames_encoded"]==0
             and r["budget"]["counts"]["write_bytes_returned"]==0)
    if tuple(passed)!=CODEC_CASES:raise AssertionError("All fixed codec outcomes are required")
    return {"passed":True,"role":"codec","fixed_cases":len(CODEC_CASES),"passed_names":passed,
        "cases":outcomes,"new_QP_solves":0,"new_model_calls":0,"old_input_reads":0,
        "new_parameter_updates":0,"old_qualification_replays":0,
        "synthetic_Work_refusal_attempts":1,"completed_QP_arithmetic_operations":0,
        "codec_and_IO_costs_are_not_zero_work":True}
