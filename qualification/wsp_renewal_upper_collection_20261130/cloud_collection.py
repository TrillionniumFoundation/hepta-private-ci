"""Read original collected Colab evidence; no provider operation or scientific call."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat

ROUTER_SHA="e5714a2f818453079ed49fa36cc46935df7cf30edff0621d2fe339629f4c46ac"
PROFILE=dict(schema="hepta-colab-resource-v1",name="research-3600s-128m-v1",
    limits=dict(max_wall_seconds=3600,max_artifact_bytes=134217728,max_output_bytes=8388608),
    sha256="9f75cbf3fc26a1b8f99e79fd89c6446f5d021cd4e94cfc6bcab66dcbc9143eb3")
NAMES=tuple([f"retained/GROUP_{i:02}.frames" for i in range(29)]+
    ["retained/CURRENT_WORLD.bin","retained/MANIFEST.json","retained/LEDGER.jsonl"])
HEX=re.compile("[0-9a-f]{64}")


def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def decode(raw):
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:raise ValueError("duplicate JSON key")
            result[k]=v
        return result
    def invalid(_):raise ValueError("nonfinite JSON number")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def tick(work,budget,key,n=1):
    work[key]=work.get(key,0)+n;budget()


def number(x):
    if type(x) not in (int,float) or not math.isfinite(x) or x<0:
        raise ValueError("finite nonnegative actual cost")
    return x


def bind_router(raw,expected,job,work,budget=lambda:None):
    tick(work,budget,"router_receipts_attempted")
    if len(raw)>4<<20 or pin(raw)!=expected["receipt"] or expected["router_source_sha256"]!=ROUTER_SHA:
        raise ValueError("complete original formal router source/receipt binding")
    envelope=decode(raw)
    if envelope.get("ok") is not True:raise ValueError("original router operation failed")
    r=envelope["result"];intent=r["intent"];receipts=r["receipts"];effects=r["effects"]
    request_id=expected["request_id"];key="hc-"+hashlib.sha256(request_id.encode()).hexdigest()[:40]
    if (r["schema"]!="hepta-compute-job-v1" or r["router_version"]!="0.1.2"
            or r["request_id"]!=request_id or r["provider"]!="colab" or r["state"]!="COLLECTED"
            or r["account"]!=expected["account"] or r["account_identity_sha256"]!=expected["account_identity_sha256"]
            or r["provider_request_id"]!=key or r["provision_key"]!=key
            or not HEX.fullmatch(expected["account_identity_sha256"])
            or r["digest"]!=hashlib.sha256(canonical(intent)).hexdigest()
            or r["outcome"]["compute_succeeded"] is not True
            or r["outcome"]["provider_terminal_state"]!="succeeded"):
        raise ValueError("original fixed account/source successful collection required")
    if (intent["source_sha256"]!=job["code"]["sha256"] or intent["requested_provider"]!="colab"
            or intent["requested_account"]!=expected["account"] or intent["accelerator"]!="cpu"
            or type(intent["timeout"]) is not int or intent["timeout"]!=600
            or intent["colab_resource_profile"]!=PROFILE["name"] or intent["artifacts"]!=sorted(NAMES)
            or set(effects)!={"allocate","bind","submit_local","run","release"}
            or any(effects[k]["status"]!="confirmed" for k in effects if k!="run")
            or effects["run"]["status"] not in ("confirmed","unknown","started")):
        raise ValueError("fixed whole program/profile/effect history")
    allocation,bound,local,observed,released=map(receipts.__getitem__,
        ("allocate","bind","submit_local","observation","release"))
    if (allocation["key"]!=key or allocation["owned_runtime"] is not True
            or type(allocation["runtime_submit_attempts"]) is not int or allocation["runtime_submit_attempts"]!=1
            or allocation["phase"] not in ("runtime_ready","kernel_ready","bound")
            or allocation["resource_contract"]!=PROFILE or bound["resource_contract"]!=PROFILE
            or bound["bound_resource_contract_sha256"]!=PROFILE["sha256"] or bound["phase"]!="bound"
            or released["phase"]!="released" or observed["state"]!="succeeded"
            or observed["cloud_execution_stopped"] is not True
            or type(observed["submit_attempts"]) is not int or observed["submit_attempts"]!=1
            or observed["code_sha256"]!=job["code"]["sha256"]):
        raise ValueError("original owned allocation/binding/stopped terminal/release")
    for k in ("job_id","payload_sha256","code_sha256","endpoint","kernel_id","session_id"):
        if type(observed[k]) is not str or not observed[k] or observed[k]!=local[k]:
            raise ValueError("original adapter identity changed")
    if observed["job_id"]!=r["adapter_job_id"] or observed["endpoint"]!=allocation["endpoint"]:
        raise ValueError("original provision/job binding changed")
    output=r["outputs"];files=output["files"];logs=output["logs"]
    if (output["missing_expected_artifacts"] or len(files)!=32
            or sorted(x["name"] for x in files)!=sorted(NAMES) or set(logs)!={"stdout","stderr"}):
        raise ValueError("all original32 artifacts and two complete logs required")
    for entry in files:
        manifest=r["artifact_manifest"][entry["name"]]
        if type(entry["bytes"]) is not int or entry["bytes"]!=manifest["size"] or entry["sha256"]!=manifest["sha256"]:
            raise ValueError("original provider and collected artifact identities differ")
    tick(work,budget,"router_receipts_completed")
    return r


def read_entry(path,item,cap,work,budget):
    tick(work,budget,"retained_file_reads_attempted")
    path=Path(path)
    if not path.is_absolute() or path.is_symlink() or path.resolve()!=path:
        raise ValueError("original complete regular collected file")
    with path.open("rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):raise ValueError("regular collected file")
        raw=f.read(cap+1)
    if len(raw)>cap or pin(raw)!={k:item[k] for k in ("bytes","sha256")}:
        raise ValueError("actual whole collected bytes differ")
    tick(work,budget,"retained_file_bytes_verified",len(raw))
    tick(work,budget,"retained_file_reads_completed")
    return raw


def collect_local(directory,raw,expected,job,consume,work,budget=lambda:None):
    """Trusted read-only callback gets only whole-verified original files, once."""
    record=bind_router(raw,expected,job,work,budget)
    root=Path(directory)
    if not root.is_absolute() or root.is_symlink() or root.resolve()!=root or record["outputs"]["directory"]!=str(root):
        raise ValueError("original router retained directory")
    metadata={};declared=groups=0
    files={r["name"]:r for r in record["outputs"]["files"]}
    order=NAMES[29:]+NAMES[:29]  # Authenticate the manifest/ledger before frame consumers.
    for name in order:
        item=files[name];path=root/"artifacts"/name
        if item["path"]!=str(path):raise ValueError("original artifact path differs")
        cap=64<<20 if name.endswith(".frames") else (32<<20 if name.endswith(".bin") else 4<<20)
        data=read_entry(path,item,cap,work,budget)
        declared+=len(data)
        if name.endswith(".frames"):groups+=len(data)
        if declared>488<<20 or groups>448<<20:raise ValueError("original declared/group capacity")
        tick(work,budget,"retained_callbacks_attempted");consume(name,data)
        tick(work,budget,"retained_callbacks_completed")
        metadata[name]=pin(data)
    logs={}
    for stream in ("stdout","stderr"):
        item=record["outputs"]["logs"][stream];path=root/"logs"/(stream+".log")
        if item.get("complete") is not True or item["path"]!=str(path):raise ValueError("complete original logs")
        logs[stream]=read_entry(path,item,8<<20,work,budget)
    stdout=[decode(line) for line in logs["stdout"].splitlines() if line]
    if len(stdout)!=1 or stdout[0].get("schema")!="hepta-upper-cloud-body-result-v1":
        raise ValueError("one complete original scientific stdout record")
    body=stdout[0];exits=[]
    for line in logs["stderr"].splitlines():
        if line.startswith(b'{"bootstrap_exit_observed"'):exits.append(decode(line))
    if len(exits)!=1:raise ValueError("one complete original bootstrap exit observation")
    tail=exits[0]
    if (tail["bootstrap_exit_observed"] is not True or tail["error"] is not None
            or number(tail["cpu_seconds"])>480 or number(tail["wall_seconds"])>540
            or body["body_completed"] is not True or body["complete_worlds"]!=512
            or (body["fit"],body["domain"])!=(job["fit"],job["domain"])
            or number(body["cpu_prefix_seconds"])>tail["cpu_seconds"]
            or number(body["wall_prefix_seconds"])>tail["wall_seconds"]):
        raise ValueError("original scientific completion and final waited-cost bounds")
    tick(work,budget,"complete_collections_verified")
    return dict(schema="hepta-upper-collected-local-v1",record_sha256=pin(raw)["sha256"],
        artifacts=metadata,body=body,bootstrap_exit=tail,
        science_cost_scope="Original process self and waited children; provider stopped-group evidence is separate.",
        historical_run_response_status=record["effects"]["run"]["status"],
        original_provider_authenticity_checked_here=False,local_consistency_complete=True,
        provider_source_sha256=ROUTER_SHA,model_calls=0,graph_builds=0,policy_DPs=0,
        entropy_draws=0,production_adoptions=0)
