"""Normal private CPU600 entry for complete two-parent data-only composition."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile

PARENTS = ("configured_parent", "latest_retained")
OUTPUT_NAMES = ("configured_parent.data_cache.bin","latest_retained.data_cache.bin",
                "configured_parent.stats.jsonl","latest_retained.stats.jsonl",
                "RESULT.json","ARTIFACTS.json")
FILE_CAP = 4 * 1024 * 1024
LEDGER_CAP = 3 * 1024 * 1024


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def strict_json(raw):
    def unique(pairs):
        out={}
        for key,value in pairs:
            if key in out:
                raise ValueError("Duplicate JSON field")
            out[key]=value
        return out
    return json.loads(raw,object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def need(ok,message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def write_atomic(path,raw):
    need(len(raw)<=FILE_CAP,"Artifact per-file cap")
    temporary=path.with_name(path.name+".partial")
    with temporary.open("wb") as stream:
        stream.write(raw)
    os.replace(temporary,path)
    return identity(raw)


class Ledger:
    def __init__(self,path):
        self.path=path
        self.size=0
        self.count=0
        self.hasher=hashlib.sha256()
        self.stream=path.open("wb")

    def emit(self,value):
        raw=canonical(value)+b"\n"
        need(len(raw)<=8192 and self.size+len(raw)<=LEDGER_CAP,"Streaming ledger byte cap")
        self.stream.write(raw)
        self.stream.flush()
        self.hasher.update(raw)
        self.size+=len(raw); self.count+=1

    def close(self):
        self.stream.close()
        return {"bytes":self.size,"sha256":self.hasher.hexdigest(),"events":self.count}


def read_projected(root,name,spec,expected):
    import numpy as np
    from protected_reduction import array_identity,digest_object
    raw=(root/name).read_bytes()
    need(identity(raw)==spec and len(raw)<=FILE_CAP,"Projected file byte identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries=archive.infolist()
        need(len(entries)==4 and len({x.filename for x in entries})==4
             and sum(x.file_size for x in entries)<=FILE_CAP,
             "Projected NPZ resource or duplicate entry")
    with np.load(io.BytesIO(raw),allow_pickle=False) as saved:
        need(set(saved.files)=={"observation","target","global_weights","metadata_json"},
             "Projected NPZ exact array roster")
        a,r,w=(saved[x] for x in ("observation","target","global_weights"))
        mr=saved["metadata_json"]
    need(a.dtype==r.dtype==w.dtype==np.dtype("float64")
         and a.shape==(224,224) and r.shape==w.shape==(224,)
         and all(np.isfinite(x).all() for x in (a,r,w)),"Projected F64 profile")
    need(np.array_equal(w,np.full(224,float(1/224),dtype=np.float64)),
         "Original individually stored global weight required")
    need(mr.dtype==np.uint8 and mr.ndim==1 and mr.size<=32768,"Projected metadata representation")
    metadata=strict_json(mr.tobytes())
    need(canonical(metadata)==mr.tobytes() and digest_object(metadata)==expected["source_metadata_sha256"],
         "Projected metadata identity")
    need(metadata["generation_status"]=="EXISTING_BASIS_IDENTITY_MATCHED"
         and metadata["source_identity"]==expected["source_identity"]
         and metadata["source_array_identities"]==expected["source_array_identities"],
         "Full source/basis generation binding")
    actual={k:array_identity(v) for k,v in (("observation",a),("target",r),("global_weights",w))}
    need(actual==expected["projection_array_ids"]==metadata["projection_array_ids"],
         "Projected array content identities")
    return a,r,w,metadata


def run(input_root,output_root,expected_protocol_sha256,request_id,modules,started_wall,bootstrap_identity):
    result={"schema":"pft.q224-data-only-two-parent-run.v3","status":"STARTED",
            "request_id":request_id,"bootstrap_identity":bootstrap_identity,
            "new_model_loads":0,"new_model_forwards":0,"training_steps":0,
            "physical_workers_executed":0,"physical_prior_applied":False,
            "physical_prior_status":"PENDING_INDEPENDENT_SOURCE_VERIFICATION",
            "full_physical_L2_solved":False,"strict_margin_accepted":False,
            "parents":{},"completed_parents":0,"completed_source_records":0}
    budget=None
    for name in OUTPUT_NAMES:
        if name.endswith(".bin"):
            write_atomic(output_root/name,canonical({"status":"NOT_CREATED","valid_data_cache":False}))
        elif name.endswith(".jsonl"):
            write_atomic(output_root/name,b"")
    try:
        import numpy as np
        from threadpoolctl import threadpool_info
        from protected_reduction import digest_object
        from stream_composition import compose_data,BatchBudget,PROFILE,EXPECTED_LIMITS,DEFAULT_BATCH
        from cache_codec import encode_cache,decode_cache
        from qualify_small import run as qualification
        protocol_raw=(input_root/"batch_protocol.private.json").read_bytes()
        need(len(protocol_raw)<=131072 and hashlib.sha256(protocol_raw).hexdigest()==expected_protocol_sha256,
             "Frozen protocol byte identity")
        protocol=strict_json(protocol_raw)
        need(canonical(protocol)==protocol_raw and protocol["schema"]=="pft.q224-data-only-batch.v3"
             and protocol["request_id"]==request_id,"Protocol schema/request identity")
        need(protocol["runtime_source_files"]==modules
             and protocol["typed_limits"]==EXPECTED_LIMITS
             and protocol["batch_limits"]==DEFAULT_BATCH,"Source and unchanged cost contract")
        need(protocol["composition_profile"]==PROFILE and protocol["parents_order"]==list(PARENTS)
             and protocol["expected_records_per_parent"]==840
             and protocol["physical_prior_applied"] is False
             and protocol["full_physical_L2_solved"] is False,"Scientific scope differs")
        need(set(protocol["projected_inputs"])=={p+".full_projected.private.npz" for p in PARENTS},
             "Exact projected input roster")
        for name,spec in modules.items():
            need(identity(Path(__file__).with_name(name).read_bytes())==spec,"Executed module identity: "+name)
        pools=threadpool_info()
        need(pools and all(x.get("num_threads")==1 for x in pools),"Single-thread numeric runtime required")
        need("torch" not in sys.modules,"Torch import forbidden")
        result["software"]={"python":sys.version.split()[0],"numpy":np.__version__}
        result["thread_pools"]=[{k:x.get(k) for k in
            ("internal_api","version","num_threads","prefix")} for x in pools]
        result["protocol_identity"]=identity(protocol_raw)
        result["runtime_source_files"]=modules
        result["preparation_identity"]=protocol["preparation_identity"]
        result["actual_resource_limits"]={key:list(resource.getrlimit(getattr(resource,key))) for key in
            ("RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE","RLIMIT_NOFILE")}
        result["cpu_affinity_count"]=len(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None
        expected_rlimits={"RLIMIT_CPU":[550,560],"RLIMIT_AS":[16*1024**3]*2,
                          "RLIMIT_FSIZE":[FILE_CAP]*2,"RLIMIT_NOFILE":[64]*2}
        need(result["actual_resource_limits"]==expected_rlimits
             and result["cpu_affinity_count"]==1 and os.nice(0)>=15,
             "Normal private CPU600 resource contract differs")
        result["qualification"]=qualification()
        need(result["qualification"]["status"]=="COMPLETED","Cloud small qualification failed")
        budget=BatchBudget(protocol["batch_limits"],started_wall=started_wall)
        for parent in PARENTS:
            budget.check(phase="parent_input",parent=parent)
            a,r,w,metadata=read_projected(input_root,parent+".full_projected.private.npz",
                protocol["projected_inputs"][parent+".full_projected.private.npz"],
                protocol["parent_sources"][parent])
            contract=protocol["contracts"][parent]
            need(contract["observations"]==contract["coordinates"]==224
                 and contract["record_count"]==840 and contract["row_shard_size"]==28,
                 "Actual q224/840 profile required")
            ledger=Ledger(output_root/(parent+".stats.jsonl"))
            entry={"status":"RUNNING","data_cache_valid":False}
            result["parents"][parent]=entry
            wall0,cpu0=time.monotonic(),time.process_time()
            try:
                assembled=compose_data(a,r,w,metadata,contract,protocol["contract_sha256"][parent],
                    protocol["implementation"],budget,ledger.emit)
                raw,cache_info=encode_cache(assembled,contract)
                decoded=decode_cache(raw,cache_info["sha256"],contract)
                need(all(decoded[k]==assembled[k] for k in
                    ("groups","pair_order","blocks","linear","constant","contract_sha256")),
                    "Stored exact full data cache does not reproduce source composition")
                write_atomic(output_root/(parent+".data_cache.bin"),raw)
                entry.update(status="COMPLETED_DATA_ONLY",data_cache_valid=True,
                             summary=assembled["summary"],data_cache=cache_info,
                             contract_sha256=protocol["contract_sha256"][parent])
                result["completed_parents"]+=1
                result["completed_source_records"]+=assembled["records_verified"]
            except BaseException as error:
                entry.update(status="FAILED",error_type=type(error).__name__,error=str(error),
                             failure_cursor=dict(budget.cursor))
                raise
            finally:
                entry["ledger"]=ledger.close()
                entry["cost"]={"cpu_seconds":time.process_time()-cpu0,"wall_seconds":time.monotonic()-wall0}
        need(result["completed_parents"]==2 and result["completed_source_records"]==1680,
             "Incomplete final batch")
        need("torch" not in sys.modules,"Torch imported during batch")
        result["status"]="COMPLETED_Q224_DATA_COMPOSITION_PRIOR_PENDING"
    except BaseException as error:
        result.update(status="FAILED",error_type=type(error).__name__,error=str(error),
                      traceback=traceback.format_exc())
    finally:
        if budget is not None:
            result["batch_budget"]=budget.snapshot()
        result["torch_imported"]="torch" in sys.modules
        result["cost"]={"process_cpu_seconds":time.process_time(),
                        "wall_since_bootstrap":time.monotonic()-started_wall,
                        "max_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
        result["partial_record_count_scope"]=(
            "completed_source_records counts fully completed parents only; partial parent prefix is in its flushed ledger")
        result["cumulative_work_scope"]=(
            "Counters are charged after each original bounded operation returns or raises; a batch budget failure may include that already executed operation.")
        write_atomic(output_root/"RESULT.json",canonical(result))
        files={}
        for name in OUTPUT_NAMES:
            if name!="ARTIFACTS.json":
                files[name]=identity((output_root/name).read_bytes())
        need(sum(x["bytes"] for x in files.values())<=96*1024*1024,"Total artifact cap")
        write_atomic(output_root/"ARTIFACTS.json",canonical({"schema":"pft.q224-artifact-manifest.v1",
            "status":result["status"],"files":files,"total_bytes_excluding_this_manifest":sum(x["bytes"] for x in files.values())}))
    return result

