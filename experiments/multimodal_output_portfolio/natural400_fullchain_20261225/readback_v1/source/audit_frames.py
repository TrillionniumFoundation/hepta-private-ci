"""Single structural scan and 45 typed expansions; no model/class reconstruction."""
from collections import Counter
import re
from n4_return_pack import FILE, RecordReader, parse_json, scan_log
from n4_return_reader import _expand_capture

def audit_frames(root,result,save,write,gate):
    gate()
    index=scan_log(root/FILE)
    reader=RecordReader(index["path"])
    intents={};requests={};returns={};failed={};stack=[];counts={}
    events=[];captures={};actual_frames=[];capture_order=[]
    def counter(meta):
        key=meta["phase"]+":"+meta["operation"]
        return counts.setdefault(key,{"requested":0,"attempted":0,"returned":0,"failed":0,"refused_before_call":0})
    def meta_valid(meta):
        if (type(meta) is not dict or type(meta.get("id")) is not int or meta["id"]<1
                or meta.get("parent") is not None and type(meta["parent"]) is not int
                or any(type(meta.get(k)) is not str for k in ("phase","operation","case"))):
            raise ValueError("Malformed actual call metadata")
    try:
        for locator in index["events"]:
            gate();event=parse_json(reader.raw(locator,locator["sha256"]))
            events.append(event);actual_frames.append((locator["frame"]["offset"],"event",event))
        for name,target in index["captures"].items():
            gate();loc=target["begin_locator"]
            begin=parse_json(reader.raw(loc,loc["sha256"]))
            captures[name]=begin
            actual_frames.append((target["frame"]["offset"],"capture",begin))
        for offset,kind,row in sorted(actual_frames):
            gate()
            if kind=="capture":
                meta=row["computation_returned"];name=row["name"]
                if type(meta) is not dict:continue
                role=meta.get("role")
                if role=="before_actual_call":
                    meta_valid(meta);key=meta["id"]
                    if key in requests:raise ValueError("Duplicate retained call request")
                    requests[key]=(name,offset,meta)
                elif role=="actual_return_before_any_assert":
                    meta_valid(meta);key=meta["id"]
                    if key not in intents or key in returns or key in failed or not stack or stack[-1]!=key:
                        raise ValueError("Unmatched or out-of-order returned call")
                    intent=intents[key]
                    if (any(meta[k]!=intent[k] for k in ("parent","phase","operation","case"))
                            or name!="call_%06d_return"%key
                            or meta["counts"]["open_call_ids"]!=stack):
                        raise ValueError("Returned call/stack identity differs")
                    returns[key]={"capture":name,"operation":meta["operation"],
                                  "phase":meta["phase"],"case":meta["case"]}
                    counter(meta)["returned"]+=1;capture_order.append(key);stack.pop()
            else:
                tag=row["tag"];meta=row["data"]
                if tag=="call_intent":
                    meta_valid(meta);key=meta["id"]
                    if key in intents or meta["parent"]!=(stack[-1] if stack else None):
                        raise ValueError("Call intent duplicates ID or changes parent")
                    if meta["operation"]=="q_step":
                        if (meta.get("request") is not None or type(meta.get("tick_request_words")) is not dict
                                or meta["tick_request_words"].get("parent_rollout_call")!=meta["parent"]
                                or meta["parent"] not in intents
                                or intents[meta["parent"]]["operation"]!="q_rollout"):
                            raise ValueError("Actual q_step input/rollout request binding differs")
                    else:
                        req=requests.get(key)
                        if req is None or req[0]!=meta["request"] or req[1]>=offset:
                            raise ValueError("Complete request must precede actual call intent")
                        if any(req[2][k]!=meta[k] for k in ("parent","phase","operation","case")):
                            raise ValueError("Request/intent identity differs")
                    if meta["counts"]["open_call_ids"]!=stack:
                        raise ValueError("Pre-call stack differs")
                    intents[key]=meta;counter(meta)["requested"]+=1;counter(meta)["attempted"]+=1;stack.append(key)
                elif tag=="call_failed":
                    meta_valid(meta);key=meta["id"]
                    if key not in intents or key in returns or key in failed or not stack or stack[-1]!=key:
                        raise ValueError("Unmatched failed call")
                    if (any(meta[k]!=intents[key][k] for k in ("parent","phase","operation","case"))
                            or meta["counts"]["open_call_ids"]!=stack):
                        raise ValueError("Failed call identity/stack differs")
                    failed[key]=meta;counter(meta)["failed"]+=1;stack.pop()
                elif tag=="work_refused_before_call":
                    meta_valid(meta);counter(meta)["requested"]+=1;counter(meta)["refused_before_call"]+=1
        save("complete_call_ledger",{"derived":counts,"reported":result["actual_counts"]["calls"],
             "returned_calls":len(returns),"failed_calls":len(failed),"unclosed_ids":stack},
             not stack and set(intents)==set(returns)|set(failed)
             and counts==result["actual_counts"]["calls"] and len(failed)==9)
        retained={k:v["returned"] for k,v in counts.items() if v["returned"]}
        save("retained_roles",{"derived":retained,"reported":result["actual_counts"]["retained_by_role"]},
             retained==result["actual_counts"]["retained_by_role"])
        finals=[r for r in events if r["tag"]=="final_actual_counts"]
        indices=[r for r in events if r["tag"]=="complete_return_index"]
        save("old_finalizer_boundary",{"final_counts_events":len(finals),
             "complete_return_index_events":len(indices),"last_event":events[-1],
             "storage_failure_marker":(root/"STORAGE_FAILURE.json").exists()},
             len(finals)==1 and finals[0]["data"]==result["actual_counts"]
             and not indices and events[-1]["tag"]=="final_actual_counts"
             and not (root/"STORAGE_FAILURE.json").exists())
        comparisons=[r["data"] for r in events if r["tag"]=="direction_return_before_assert"]
        rejects=[r["data"] for r in events if r["tag"]=="identity_refusal_return_before_assert"]
        static=[r["data"] for r in events if r["tag"] in result["static_case_names"]]
        save("retained_assertion_events",{"direction_rows":comparisons,"refusal_rows":rejects,"static_rows":static},
             comparisons==result["fd_cases"] and rejects==result["refusals"]
             and static==result["static_cases"])
        rb=[r["data"] for r in events if r["tag"]=="readback_returned_before_assert"]
        names=[r["capture"] for r in result["readback_rows"]]
        expected_names=[]
        for operation in ("fixture_build","critic_build","tree_pullback"):
            group=[returns[k]["capture"] for k in capture_order if returns[k]["operation"]==operation]
            if len(group)!=1:raise ValueError("Unique top-level typed readback source missing")
            expected_names.extend(group)
        expected_names.extend(returns[k]["capture"] for k in capture_order
                              if returns[k]["operation"]=="tree_forward")
        save("original_readback_event",{"saved_event_count":len(rb),"names":names,
             "expected_from_actual_return_frames":expected_names},
             len(rb)==1 and rb[0]=={"rows":result["readback_rows"],"count":45}
             and names==expected_names and len(names)==45)
        expanded=[]
        for ordinal,row in enumerate(result["readback_rows"]):
            gate();name=row["capture"];target=index["captures"][name]
            value=_expand_capture(target,index,reader)
            observed={"capture":name,"array_contents":len(value["array_bytes"]),
                 "complete_npy_bytes":sum(map(len,value["array_bytes"].values())),
                 "byte_contents":len(value["byte_values"]),
                 "complete_immutable_bytes":sum(map(len,value["byte_values"].values())),
                 "manifest":value["manifest"]}
            save("typed_%02d"%ordinal,{"observed":observed,"original":row},observed==row)
            expanded.append(observed)
            del value
        derived={str(k):returns[k] for k in sorted(returns)}
        write("DERIVED_RETURN_INDEX.json",{"schema":"hepta.natural400.derived-return-index.v1",
              "source":"Existing immutable return frame metadata, not a repaired original finalizer.",
              "original_complete_return_index_exists":False,
              "original_overall_status":"FAILED","calls":derived,
              "call_completion_order":capture_order,"failed_calls":{str(k):failed[k] for k in sorted(failed)},
              "numeric_key_sort_not_execution_order":True})
        structure={"frame_count":index["frame_count"],"bytes":index["bytes"],
            "last_frame_sha256":index["last_frame_sha256"],
            "event_frames":len(index["events"]),"capture_frames":len(index["captures"]),
            "content_records":{key:{k:v for k,v in row.items() if k!="path"}
                               for key,row in index["records"].items()},
            "captures":{name:{"capture_sequence":row["capture_sequence"],
                        "frame_sequence":row["frame_sequence"],"frame":row["frame"],
                        "begin_locator":row["begin_locator"],"graph":row.get("graph")}
                        for name,row in index["captures"].items()}}
        write("FRAME_STRUCTURE.json",structure)
        by_operation=Counter(r["operation"] for r in returns.values())
        return {"complete_structure_scan_count":1,"frames":index["frame_count"],
            "event_frames":len(events),"capture_frames":len(captures),
            "unique_content_records":len(index["records"]),"actual_call_intents":len(intents),
            "actual_complete_returns":len(returns),"actual_failed_calls":len(failed),
            "returned_by_operation":dict(sorted(by_operation.items())),
            "complete_typed_expansions":len(expanded),
            "typed_npy_bytes_including_repeated_references":sum(r["complete_npy_bytes"] for r in expanded),
            "typed_immutable_bytes_including_repeated_references":sum(r["complete_immutable_bytes"] for r in expanded),
            "frames_appended":0,"original_index_repaired":False,
            "physics_or_adjoint_replayed":False}
    finally:
        reader.close()
