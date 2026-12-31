"""Independent read-only audit of retained Memory159 artifacts.
No model import, CPU transition generator, HIA service, VM, or native execution.
"""
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import struct
import sys
import tempfile
import traceback
import zipfile

ARCHIVE_SHA = "57c802c8314e4aa7b7f0dd26bfb8fa106f550db32ef7063a1a8a4a14e27e9219"
PROTOCOL_SHA = "e6fdbb46f7c682b6e00d39f5170b46446adace107866c4700b7e90fda5237d8a"
IMAGE_SHA = "4859105242df067530b76122f91644ab6f4c01ed70fcee51dbfbfe202d69b1e3"
HIA_SHA = "c23d938dd58d0a33615dd317c2042b2ed72d772a96d92dcec83016ede300172f"
MANIFEST_SHA = "60a0f135de5ad109f8b58f4c6c3d01fc63a7f696d1daf4d41efb0d131314baee"
PIN = "4959d90065628ef211531e7272e74d4f980d11b3"
CHECKS = 0

def require(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(label)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def ident(data):
    return dict(bytes=len(data), sha256=sha(data))

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError("duplicate JSON field: "+key)
        out[key] = value
    return out

def loads(data):
    return json.loads(data, object_pairs_hook=pairs)

def exact_int(value, expected, label):
    require(type(value) is int and value == expected, label)

def save(path, value):
    data = canonical(value)+b"\n"
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return ident(data)

def unwrap(value):
    if value.get("status") == "fulfilled":
        value = value["value"]
    if value.get("structuredContent") is not None:
        return value["structuredContent"]
    return loads(next(x["text"] for x in value["content"] if x["type"] == "text"))

def read_gene(raw):
    g = loads(raw)
    require(canonical(g) == raw, "canonical gene bytes")
    s, c = g["slots"], g["channels"]
    require(type(s) is int and 2 <= s <= 33 and type(c) is int and 1 <= c <= 8, "gene native domain")
    require(len(g["step"]) == 2 and all(type(x) is int and 1 <= x < 2**32 for x in g["step"]), "gene step domain")
    require(math.gcd(*g["step"]) == 1, "gene canonical step")
    n = s*c
    expected = dict(schema="hepta.authored-clock-memory-gene.v1",
        slots=s, channels=c, clock=g["clock"], step=g["step"], unit=g["unit"],
        codec="signed-i32-exact", state_shape=[n],
        state_weights=dict(shape=[n,n], implicit_value=0, entries=[[row,row-c,1] for row in range(c,n)]),
        input_weights=dict(shape=[n,c], implicit_value=0, entries=[[i,i,1] for i in range(c)]),
        availability="only actually ingested contiguous grid samples are readable",
        semantics="state[n+1]=F*state[n]+G*observation[n+1]; newest sample first",
        training_examples=0, gradient_steps=0, gpu_training=False)
    require(canonical(g) == canonical(expected), "full authored gene schema and weights")
    return g, sha(raw), sha(canonical(dict(clock=g["clock"],step=g["step"])))

def check_config(data, gene):
    g, gid, clock = gene
    s,c = g["slots"],g["channels"]
    n,r = s*c,4*c+32
    expected = bytearray(128+16*n)
    expected[:4] = b"MCV1"
    struct.pack_into("<7I", expected, 4, 1,s,c,n,r,len(expected),96+s*r)
    expected[32:64] = bytes.fromhex(gid)
    expected[64:96] = bytes.fromhex(clock)
    struct.pack_into("<4I", expected, 96, *g["step"],128+r,n)
    for j in range(n):
        struct.pack_into("<4I", expected, 128+16*j, j,j if j<c else j-c,int(j<c),1)
    require(data == expected, "config full bytes versus actual stored gene")

def decode_state(data, gene):
    g,gid,clock = gene
    s,c = g["slots"],g["channels"]
    r = 4*c+32
    require(len(data) == 96+s*r and data[:4] == b"MSV1", "state extent/magic")
    version,slots,channels,count = struct.unpack_from("<4I",data,4)
    require((version,slots,channels) == (1,s,c) and count <= s, "state dimensions/count")
    tick = struct.unpack_from("<Q",data,24)[0]
    require(tick < 2**63 and (count>0 or tick==0) and (count==0 or tick>=count-1), "state cursor")
    require(data[20:24] == bytes(4) and data[32:64].hex() == gid and data[64:96].hex() == clock, "state reserved/identity")
    require(data[96+count*r:] == bytes((s-count)*r), "canonical unavailable state")
    rows = []
    for i in range(count):
        offset=96+i*r
        rows.append(dict(tick=tick-i,values=list(struct.unpack_from("<"+"i"*c,data,offset)),event=data[offset+4*c:offset+r].hex()))
    identity=sha(canonical(dict(schema="hepta.authored-clock-memory-state.v1",gene=gid,rows=rows)))
    return dict(count=count,tick=tick,identity=identity,rows=rows)

def check_query(data, before, gene):
    g,gid,clock = gene
    c=g["channels"];r=4*c+32
    require(len(data)==128+r and data[:4]==b"MIV1", "query extent/magic")
    require(struct.unpack_from("<2I",data,4)==(1,c), "query version/channels")
    tick=struct.unpack_from("<Q",data,16)[0]
    require(tick<2**63 and (before["count"]==0 or tick==before["tick"]+1), "query exact contiguous clock")
    require(struct.unpack_from("<I",data,24)[0]==before["count"] and struct.unpack_from("<Q",data,32)[0]==before["tick"], "query prior frontier")
    require(data[48:80].hex()==gid and data[80:112].hex()==clock, "query gene/clock")
    require(all(data[a:b]==bytes(b-a) for a,b in ((12,16),(28,32),(40,48),(112,128))), "query reserved")
    return tick

def main(archive, output):
    output.mkdir(parents=True,exist_ok=False)
    original=archive.read_bytes()
    require(len(original)==3651617 and sha(original)==ARCHIVE_SHA, "external complete archive pin")
    z=zipfile.ZipFile(archive)
    names=z.namelist()
    require(len(names)==len(set(names))==2809, "archive member count/uniqueness")
    require(all(not n.startswith("/") and ".." not in Path(n).parts for n in names), "safe archive names")
    def read(n):return z.read(n)
    def js(n):return loads(read(n))
    manifest=js("ARCHIVE_MANIFEST.json")
    require(set(names)==set(manifest["files"])|{"ARCHIVE_MANIFEST.json"}, "manifest exact members")
    for n,v in manifest["files"].items():
        require(ident(read(n))==v, "manifest identity "+n)
    frozen=js("p/FROZEN.json")
    require({n[2:] for n in names if n.startswith("p/")}==set(frozen)|{"FROZEN.json"}, "frozen exact members")
    for n,v in frozen.items():
        require(ident(read("p/"+n))==v, "frozen identity "+n)
    protocol=js("p/PROTOCOL.json")
    require(sha(read("p/PROTOCOL.json"))==PROTOCOL_SHA, "external protocol pin")
    runtime=sha(canonical(protocol["runtime_binding"]))
    require(protocol["runtime_identity"]==runtime, "runtime closure hash")
    binding=protocol["runtime_binding"]
    require(binding["hepta_pin"]==PIN and binding["image"]==dict(bytes=42528,sha256=IMAGE_SHA) and binding["source_sha256"]==HIA_SHA, "frozen compiler/image/source pin")
    for n,v in binding["source_manifest"].items():
        require(ident(read("p/source/"+n))==v and read("p/source/"+n)==read("source_v2/"+n), "complete qualified source closure "+n)
    for prefix in ("p/source","source_v2"):
        require(sha(read(prefix+"/tools/hcsn/clock_memory_native_20261231/clock_memory.hepta"))==HIA_SHA, "HIA source")
    require(sha(read("r/native/clock_memory.so"))==IMAGE_SHA and read("r/native/clock_memory.so")==read("p/compile_preflight/clock_memory.so"), "executed versus frozen image")
    model=js("p/inputs/MANIFEST.json")
    require(sha(read("p/inputs/MANIFEST.json"))==MANIFEST_SHA, "original case manifest")
    input_files=js("p/inputs/FILES.json")
    require({n[len("p/inputs/"):] for n in names if n.startswith("p/inputs/")}==set(input_files)|{"FILES.json"}, "input manifest exact members")
    for n,v in input_files.items():require(ident(read("p/inputs/"+n))==v, "input identity "+n)
    cases=model["calls"]
    require(len(cases)==153 and [r["number"] for r in cases]==list(range(1,154)), "153 frozen cases/order")
    result=js("r/RESULT.json")
    require(result["status"]=="passed" and result["protocol_sha256"]==PROTOCOL_SHA and result["runtime_identity"]==runtime, "actual result binding")
    acquired=js("r/native/ACQUIRED.json")
    closed=js("r/native/OWNER_CLOSED.json")
    require(closed["closed"] is True and closed["state"]=="closed" and closed["active"]==[] and closed["blocked"]==[] and closed["released"]==["kernel"], "complete owner closure")
    require(acquired["artifact"]["sha256"]==IMAGE_SHA and acquired["generation"]=="1", "acquired image/generation")
    before_archive_sha=sha(original)
    with tempfile.TemporaryDirectory(prefix="sqlite-read-",dir=output) as tmp:
        dbpath=Path(tmp)/"state.sqlite3"
        dbpath.write_bytes(read("r/native/state/state.sqlite3"))
        db=sqlite3.connect(dbpath.as_uri()+"?mode=ro&immutable=1",uri=True);db.row_factory=sqlite3.Row
        require(db.execute("PRAGMA integrity_check").fetchall()[0][0]=="ok", "retained DB integrity")
        artifacts={r["id"]:dict(r) for r in db.execute("SELECT * FROM artifacts")}
        def artifact(ref, payload=None):
            require(type(ref) is dict and set(ref)=={"id","sha256","uri"}, "artifact reference envelope")
            row=artifacts[ref["id"]]
            require({k:row[k] for k in ref}==ref, "artifact full DB binding")
            data=read("r/native/state/artifacts/"+row["sha256"])
            require(sha(data)==row["sha256"], "artifact store payload hash")
            if payload is not None:require(data==payload,"artifact bytes versus returned payload")
            return data
        for row in artifacts.values():
            data=artifact({k:row[k] for k in ("id","sha256","uri")})
            require(row["content_key"]==sha(canonical(dict(sha256=sha(data),kind=row["kind"],metadata=loads(row["metadata"])))), "artifact content-key metadata")
        require({n.split("/")[-1] for n in names if n.startswith("r/native/state/artifacts/")}=={r["sha256"] for r in artifacts.values()}, "all stored artifact members accounted")
        artifact(acquired["artifact"],read("r/native/clock_memory.so"))
        owner_rows=[dict(r) for r in db.execute("SELECT * FROM hia_owned_lease_owners_v1")]
        require(len(owner_rows)==1 and owner_rows[0]["owner"]==closed["owner"] and owner_rows[0]["state"]=="closed", "DB owner closed")
        ob=loads(owner_rows[0]["binding"])
        require(ob["implementation"]==binding["installation"] and ob["session"]["image"]==binding["image"] and ob["session"]["source"]==dict(bytes=26610,sha256=HIA_SHA) and ob["session"]["protocol_sha256"]==PROTOCOL_SHA, "owned source/image/installation binding")
        leases=[dict(r) for r in db.execute("SELECT * FROM hia_owned_leases_v1")]
        require(len(leases)==1 and leases[0]["state"]=="released" and loads(leases[0]["lease"])==acquired and leases[0]["request_id"]=="kernel", "owned lease exact release")
        require(loads(leases[0]["release_result"])==dict(artifact_retained=True,generation="1",released=True), "release result")
        live=[dict(r) for r in db.execute("SELECT * FROM leases")]
        require(len(live)==1 and live[0]["active"]==0 and live[0]["id"]==acquired["id"] and loads(live[0]["artifact"])==acquired["artifact"], "inactive underlying lease")
        calls={r["request_id"]:dict(r) for r in db.execute("SELECT * FROM hia_owned_lease_calls_v1")}
        require(set(calls)=={"clock-memory-native01/"+str(i) for i in range(1,154)}, "owned service exactly 153 request keys")
        directories={n.split("/")[3] for n in names if n.startswith("r/native/calls/")}
        require(directories=={format(i,"04d") for i in range(1,154)}, "exact actual call directories")
        grouped={};statuses=collections.Counter();edges=0;records=[];buffer_refs=0
        genes={name:read_gene(read("p/inputs/"+name+".gene.json")) for name in ("s2-c1","s2-c2","s5-c2","s33-c2","s33-c8")}
        for row in cases:
            i=row["number"];prefix="r/native/calls/"+format(i,"04d")+"/"
            require({n[len(prefix):] for n in names if n.startswith(prefix)}=={"config.bin","query.bin","before.bin","INTENT.json","RECEIPT.json","DONE.json","returned_0.bin","returned_1.bin","returned_2.bin","COMPARISON.json"}, "complete call files "+str(i))
            config,query,before=[read(prefix+n+".bin") for n in ("config","query","before")]
            expected=read("p/inputs/"+row["files"]["expected"]["path"])
            for role,data in (("config",config),("input",query),("before",before),("expected",expected)):
                frozen_row=row["files"][role]
                require(ident(data)=={k:frozen_row[k] for k in ("bytes","sha256")} and data==read("p/inputs/"+frozen_row["path"]), "full frozen input/result "+str(i)+role)
            intent,receipt,done,comp=[js(prefix+n+".json") for n in ("INTENT","RECEIPT","DONE","COMPARISON")]
            key="clock-memory-native01/"+str(i)
            for record in (intent,done):
                exact_int(record["sequence"],i,"sequence")
                require(record["request_key"]==key and record["protocol_sha256"]==PROTOCOL_SHA,"request/protocol binding")
            require(intent["image"]==binding["image"],"intent image")
            for n,data in (("config",config),("query",query),("before",before)):
                require(intent[n]==ident(data),"intent input "+n)
            require(done["intent"]==ident(read(prefix+"INTENT.json")) and done["receipt"]==ident(read(prefix+"RECEIPT.json")),"completion hashes")
            require(receipt["artifact"]==acquired["artifact"] and type(receipt["generation"]) is str and receipt["generation"]==acquired["generation"],"full acquired receipt binding")
            require(receipt["status"]=="returned" and receipt["termination_confirmed"] is True and len(receipt["values"])==1,"owned actual termination")
            code=receipt["values"][0]
            exact_int(code,row["status"],"actual exact status")
            exact_int(done["status"],code,"completion status")
            require(code in (0,10,13),"ABI status")
            payloads=[read(prefix+"returned_"+str(j)+".bin") for j in range(3)]
            require(len(receipt["buffers"])==3,"three returned buffers")
            for j,(b,data,kind) in enumerate(zip(receipt["buffers"],payloads,("readbuf","readbuf","mutbuf"))):
                exact_int(b["argument"],j,"buffer argument");exact_int(b["byte_length"],len(data),"buffer length")
                require(b["kind"]==kind and b["sha256"]==sha(data),"buffer kind and SHA")
                artifact(b["artifact"],data);buffer_refs+=1
            require(payloads[:2]==[config,query] and len(payloads[2])==len(before),"readonly and mutable extent")
            after=payloads[2]
            require(after==expected and done["after"]==ident(after),"complete actual output")
            service=calls[key];request=loads(service["request"])
            require(service["state"]=="complete" and service["owner"]==closed["owner"] and service["acquire_request_id"]=="kernel","service call complete owner")
            require(request==dict(acquire_request_id="kernel",arguments=[dict(bytes_hex=b.hex()) for b in (config,query,before)],function="clock_memory_ingest",lease=acquired),"service original request full binding")
            require(canonical(loads(service["result"]))==canonical(receipt),"service actual result binding")
            require(int(service["started_ns"])<=int(service["completed_ns"]) and int(leases[0]["acquired_ns"])<=int(service["started_ns"]) and int(service["completed_ns"])<=int(leases[0]["released_ns"]),"within acquired lease lifetime")
            require(comp["status"]=="passed" and comp["sequence"]==i and comp["actual_status"]==code and comp["actual"]==ident(after) and comp["expected"]==ident(expected) and comp["protocol_sha256"]==PROTOCOL_SHA,"retained comparison")
            semantic=None
            if code==0:
                md=row["metadata"];group=md["group"];gene=genes[group];g=gene[0]
                check_config(config,gene)
                old=decode_state(before,gene);current=decode_state(after,gene);tick=check_query(query,old,gene)
                require(old["identity"]==md["before_identity"] and current["identity"]==md["after_identity"],"full canonical frontier hash")
                require(tick==md["clock_tick"]==current["tick"] and current["count"]==md["valid_count"]==min(old["count"]+1,g["slots"]),"actual metadata tick/count")
                r=4*g["channels"]+32
                require(after[96:96+r]==query[128:] and after[96+r:96+current["count"]*r]==before[96:96+(current["count"]-1)*r],"independent input and delay relation")
                if group in grouped:
                    require(grouped[group]["after"]==before and md["ordinal"]==grouped[group]["ordinal"]+1,"previous actual output consumed")
                    edges+=1
                else:
                    require(md["ordinal"]==0 and old["count"]==0,"group starts empty")
                grouped[group]=dict(after=after,ordinal=md["ordinal"],identity=current["identity"],count=current["count"],cursor=current["tick"])
                semantic=dict(group=group,canonical_identity=current["identity"],cursor=current["tick"],count=current["count"],consumes_previous_actual=md["ordinal"]>0)
                require(comp["semantic"]==semantic,"canonical semantic comparison")
            else:
                require(after==before and comp["semantic"] is None,"full rejected state unchanged")
            statuses[code]+=1
            records.append(dict(sequence=i,name=row["name"],status=code,intent=ident(read(prefix+"INTENT.json")),receipt=ident(read(prefix+"RECEIPT.json")),before=ident(before),after=ident(after),semantic=semantic))
        require(statuses[0]==91 and statuses[10]+statuses[13]==62 and edges==86,"frozen positive/reject/continuation counts")
        require({n:{k:v for k,v in g.items() if k not in ("after","ordinal")} for n,g in grouped.items()}==result["groups"],"final five complete frontiers")
        logs=[loads(x) for x in read("r/native/TOOL_CALLS.jsonl").splitlines()]
        require(len(logs)==34,"17 paired build service operations")
        methods=collections.Counter()
        costs=[dict(r) for r in db.execute("SELECT * FROM costs ORDER BY sequence")]
        require(len(costs)==17,"service cost operation count")
        for i in range(17):
            intent,response=logs[2*i:2*i+2]
            require(intent["phase"]=="intent" and response["phase"]=="response" and intent["sequence"]==response["sequence"]==i+1 and intent["tool"]==response["tool"] and canonical(intent["arguments"])==canonical(response["arguments"]),"paired build tool log")
            require(response["response"]["status"]=="completed","build tool completed")
            methods[intent["tool"]]+=1
            cost=costs[i]
            require(cost["tool"]==intent["tool"] and cost["request_id"]==response["response"]["request_id"] and cost["status"]=="completed" and loads(cost["details"])==dict(error=None,replayed=False),"service cost/response binding")
        require(methods["hia_evaluate"]==methods["hia_adopt"]==methods["hia_emit"]==1,"one build/evaluation/adoption")
        require(all(r["state"]=="completed" for r in db.execute("SELECT state FROM requests")),"no unfinished build requests")
        for n in ("EVALUATION.json","EMITTED.json","VERIFIED.json","ENCODING.json"):
            obj=js("r/native/"+n)
            for key in ("native_artifact","evaluation_receipt","measurements","full_cost_ledger","verification_receipt","build_receipt"):
                if key in obj:artifact(obj[key])
        evaluation=js("r/native/EVALUATION.json")
        require(evaluation["outcome"]=="unchanged" and evaluation["termination_confirmed"] is True and evaluation["planned_workload_complete"] is True,"build workload completed")
        for n in ("measurements","evaluation_receipt","full_cost_ledger"):
            artifact(evaluation[n],read("r/native/"+n+".json"))
        measurement=js("r/native/measurements.json")
        admission=js("p/ADMISSION.json")
        workload=js("r/native/ADMISSION_WORKLOAD.json")
        require(len(admission)==len(workload["cases"])==3 and workload["warmup_iterations"]==0 and workload["repetitions"]==1,"admission frozen budget")
        admission_records=[]
        for idx,row in enumerate(admission):
            vals=[read("p/inputs/"+row["files"][n]["path"]) for n in ("config","input","before")]
            require(workload["cases"][idx]==dict(function="clock_memory_ingest",arguments=[dict(bytes_hex=v.hex()) for v in vals],expected=dict(status="returned",values=[row["status"]])),"actual admission input binding")
        for kind in ("native_runs","reference_runs"):
            for role in ("baseline","candidate"):
                run=measurement[kind][role]
                if kind=="native_runs":run=run["normal"]
                require(run["started"] is True and run["termination_confirmed"] is True and type(run["returncode"]) is int and run["returncode"]==0 and run["status"]=="returned","actual admission subprocess return")
                report=run["report"]
                require(report["complete"] is True and len(report["observations"])==3,"actual admission complete report")
                for n,v in (("completed_cases",3),("planned_cases",3),("warmup",0),("repetitions",1)):
                    exact_int(report[n],v,"admission integer budget")
                if kind=="native_runs":
                    exact_int(report["measured_calls"],3,"native admission calls")
                    require(report["artifact_sha256"]==IMAGE_SHA,"native admission image")
                    require(run["buffer_snapshots"]==[dict(case=i,buffers=o["buffers"]) for i,o in enumerate(report["observations"])],"native admission snapshot/report binding")
                else:
                    require(report["native_code_executed"] is False,"separate Core VM execution")
                    require(report["artifact_sha256"]==js("r/native/PARSED.json")["sha256"],"Core VM program identity")
                for row,obs in zip(admission,report["observations"]):
                    require(obs["status"]=="returned" and len(obs["values"])==1,"admission returned status")
                    exact_int(obs["values"][0],row["status"],"admission expected code")
                    require(len(obs["buffers"])==3,"admission buffer count")
                    for j,(role_name,b) in enumerate(zip(("config","input","expected"),obs["buffers"])):
                        expected=read("p/inputs/"+row["files"][role_name]["path"])
                        exact_int(b["argument"],j,"admission argument");exact_int(b["byte_length"],len(expected),"admission extent")
                        require(b["kind"]==("mutbuf" if j==2 else "readbuf") and b["sha256"]==sha(expected),"admission complete buffer SHA")
                admission_records.append(dict(kind=kind,role=role,calls=3,statuses=[x["values"][0] for x in report["observations"]]))
        db.close()
    obs=js("TOOL_OBSERVATIONS.json")
    launch=unwrap(obs["run_launch"]);status=unwrap(obs["run_status"]);logs=unwrap(obs["run_logs"])
    require(launch["job"]["id"]==status["job_id"],"authoritative run identity")
    require(logs["job_id"]==launch["job"]["id"],"authoritative actual output job")
    require(logs["stderr"]["size"]==0 and logs["stdout"]["eof"] is True,"retained complete stdout and no stderr")
    require(status["state"]=="succeeded" and type(status["exit_code"]) is int and status["exit_code"]==0 and status["output_complete"] is True and status["output_durable"] is True and status["terminal_publication_confirmed"] is True and status["timed_out"] is False and status["cancelled"] is False,"authoritative success and durable complete output")
    require(sha(archive.read_bytes())==before_archive_sha,"original archive unchanged by review")
    doc=dict(schema="hepta.clock-memory-native-independent-record-review.v1",status="passed",
        input_archive=dict(bytes=len(original),sha256=ARCHIVE_SHA),protocol_sha256=PROTOCOL_SHA,
        runtime_identity=runtime,source_sha256=HIA_SHA,image_sha256=IMAGE_SHA,
        archive_members=len(names),verified_manifest_members=len(manifest["files"]),verified_artifact_rows=len(artifacts),
        owned_calls=153,owned_buffer_references=buffer_refs,positive=91,rejected=62,status_counts=dict(statuses),
        actual_state_edges=edges,groups=result["groups"],build_native=6,additional_core_vm=6,total_native=159,
        checks=CHECKS,admission_records=admission_records,
        new_native=0,new_core_vm=0,new_model_ingests=0,new_original_reference_transitions=0,new_task_samples=0,
        reviewer_computation="Byte identities, stored JSON/SQLite consistency, exact structural state relations and accounting only; no original transition generator or runtime import.",
        limits=["Finite retained execution validation, not a compiler refinement proof.",
            "Trusted retained service records and external artifact pins are assumed; hashes alone do not authenticate arbitrary user-written histories.",
            "Five declared groups and 62 frozen refusals are not exhaustive over all allowed states or dimensions.",
            "Opaque event IDs do not prove external device observations.",
            "No production adoption, generic sufficient-memory, foundation-model quality or wall-time improvement claim."],
        library_status="pending-local-executor-offline")
    save(output/"REVIEW_RESULT.json",doc)
    save(output/"VERIFIED_CALLS.json",records)
    save(output/"ACTUAL_PROCESS_TERMINAL.json",dict(launch=launch,status=status,logs=logs))
    return doc

if __name__=="__main__":
    out=Path(sys.argv[2])
    try:
        result=main(Path(sys.argv[1]),out)
    except BaseException as error:
        out.mkdir(parents=True,exist_ok=True)
        failure=dict(status="failed",type=type(error).__name__,error=str(error),checks_completed=CHECKS,traceback=traceback.format_exc(),new_native=0,new_core_vm=0,new_model_ingests=0)
        save(out/"REVIEW_FAILURE.json",failure)
        print(json.dumps(failure),flush=True)
        raise
    print(json.dumps(result),flush=True)
