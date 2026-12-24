"""Bounded complete saved streams and dynamic preparation IO/work verification."""
import gzip
import json
from exact_cost import need
from preparation_io import COUNTERS,encoded

RAW_CAP,LINE_CAP=1<<27,1<<23


def unique(items):
    answer={}
    for key,value in items:
        need(type(key) is str and key not in answer,"unique_saved_JSON_key")
        answer[key]=value
    return answer


def invalid(value):
    raise ValueError("nonfinite_saved_JSON:"+value)


def records(path,count,checkpoint):
    need(type(count) is int and 0<=count<=120006 and path.stat().st_size<=RAW_CAP,
         "bounded_saved_stream")
    raw_total=0
    with gzip.open(path,"rb") as stream:
        for _ in range(count):
            checkpoint()
            raw=stream.readline(LINE_CAP+1)
            raw_total+=len(raw)
            need(0<len(raw)<=LINE_CAP and raw.endswith(b"\n") and raw_total<=RAW_CAP,
                 "complete_bounded_saved_record")
            result=json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)
            need(raw==encoded(result),"canonical_saved_record_bytes")
            yield result
        need(stream.read(1)==b"","saved_stream_complete_EOF")


def finish(iterator):
    try:
        next(iterator)
    except StopIteration:
        return
    raise ValueError("extra_saved_records")


def strict_work(result,expected):
    work=result["work"]
    need(work["registered_caps"]==COUNTERS and work["actual"]==expected
         and work["unknown_fields_allowed"] is False
         and work["model_calls"]==work["reverse_API_calls"]==0,"all_registered_work_exact")
    need(all(type(v) is int and 0<=v<=COUNTERS[k] for k,v in work["actual"].items()),
         "all_registered_integer_work")
    reservations=work["reservations"]
    need(all(row["index"]==i and row["complete"] is True
         for i,row in enumerate(reservations)),"all_work_reservations_complete")
    return reservations


def io_report(gate,worker,result,driver,checkpoint):
    first=result["io_before_result"]
    last=driver["output"]
    identities=gate.inventory(worker)
    excluded={"RESULT.json","DRIVER_RESULT.json","MANIFEST.json"}
    expected={name:pin for name,pin in identities.items() if name not in excluded}
    need(first["files"]==last["files"]==expected,"all_worker_output_identities")
    need(not first["errors"] and not last["errors"] and not first["open_streams"]
         and not last["open_streams"],"all_worker_streams_closed")
    need(first["actual_file_bytes"]=={name:pin["bytes"] for name,pin in expected.items()},
         "worker_pre_result_byte_inventory")
    added=dict(first["actual_file_bytes"])
    added["RESULT.json"]=identities["RESULT.json"]["bytes"]
    need(last["actual_file_bytes"]==added,"worker_final_byte_inventory")
    for report in (first,last):
        need(report["actual_total_bytes"]==sum(report["actual_file_bytes"].values()),
             "worker_total_bytes")
    for field in ("reserved_upper_bytes","records_written","raw_reserved_bytes","caps","attempts"):
        need(first[field]==last[field],"IO_snapshot_preserved:"+field)
    caps=first["caps"]
    need(caps["json"]==1<<24 and caps["line"]==LINE_CAP and caps["stream_raw"]==RAW_CAP,
         "registered_IO_subcaps")
    attempts=first["attempts"]
    reserved=0
    names={}
    for index,row in enumerate(attempts):
        need(row["index"]==index and row["returned"] is True
             and set(row)=={"index","name","kind","reserved","returned","actual_file_bytes"},
             "complete_IO_attempt")
        name=row["name"]
        need(name in expected and type(row["reserved"]) is int and row["reserved"]>=0
             and type(row["actual_file_bytes"]) is int and row["actual_file_bytes"]>0,
             "registered_IO_attempt_identity")
        names.setdefault(name,[]).append(row)
        reserved+=row["reserved"]
    need(set(names)==set(expected) and reserved==first["reserved_upper_bytes"]<=caps["total"],
         "all_IO_reservations_counted")
    streams={}
    for name,rows in names.items():
        checkpoint()
        if name.endswith(".jsonl.gz"):
            count=first["records_written"][name]
            need(len(rows)==count and all(row["kind"]=="gzip_line" for row in rows),
                 "all_stream_attempts")
            seen=records(worker/name,count,checkpoint)
            raw_total=0
            for row,value in zip(rows,seen):
                length=len(encoded(value))
                raw_total+=length
                need(row["reserved"]==2*length+1024,"exact_per_line_reserved_bound")
            finish(seen)
            need(raw_total==first["raw_reserved_bytes"][name],"all_stream_raw_bytes")
            streams[name]=count
        else:
            need(len(rows)==1 and rows[0]["kind"]=="JSON"
                 and rows[0]["reserved"]==rows[0]["actual_file_bytes"]==expected[name]["bytes"],
                 "exact_JSON_byte_reservation")
    need(set(streams)==set(first["records_written"])==set(first["raw_reserved_bytes"]),
         "exact_dynamic_stream_registry")
    return dict(output_files=len(expected),IO_attempts=len(attempts),streams=streams,
                reserved_upper_bytes=reserved,complete_saved_IO=True)
