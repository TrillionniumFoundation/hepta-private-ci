"""Verify one complete retained stratum without any scientific recomputation."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parent
CAP=32<<20


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read_pin(path,expected,size=None):
    if Path(path).is_symlink():raise ValueError("owned regular input")
    with Path(path).open("rb") as f:raw=f.read(CAP+1)
    if len(raw)>CAP or pin(raw)["sha256"]!=expected or (size is not None and len(raw)!=size):
        raise ValueError("complete original source/input identity")
    return raw


def save(path,raw,work):
    work["artifact_writes_attempted"]=work.get("artifact_writes_attempted",0)+1
    if type(raw) is not bytes or len(raw)>CAP:raise ValueError("bounded complete owned artifact")
    with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    if Path(path).read_bytes()!=raw:raise ValueError("complete owned artifact readback")
    work["artifact_bytes_verified"]=work.get("artifact_bytes_verified",0)+len(raw)
    work["artifact_writes_completed"]=work.get("artifact_writes_completed",0)+1
    return pin(raw)


def record(path,value,work):
    return save(path,json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n",work)


def execute(config,origin,protocol_sha256):
    p=json.loads(read_pin(ROOT/"DRIVER_PROTOCOL.json",protocol_sha256))
    if (p["status"]!="FROZEN_FOR_ONE_STUDY" or any(p["priors"][k] is None for k in ("cohort","draw","assembly"))
            or p["cloud_protocol"] is None or p["direct_contract"] is None):
        raise ValueError("owned retained readback remains DRAFT")
    if type(config["job_index"]) is not int or config["job_index"]!=1 or config.get("previous") is not None:
        raise ValueError("one readback phase; no scientific continuation")
    spec=p["research_dependencies"]["cell_authority"];path=ROOT.parent/spec["path"]
    read_pin(path,spec["sha256"])
    if "cell_authority" in sys.modules:raise ValueError("fresh curated process")
    imported=importlib.util.spec_from_file_location("cell_authority",path)
    authority=importlib.util.module_from_spec(imported);sys.modules["cell_authority"]=authority
    imported.loader.exec_module(authority);authority.verify_origin(origin)
    out=Path(config["output"]);out.mkdir(mode=0o700,exist_ok=False)
    stat=out.stat();identity=[stat.st_dev,stat.st_ino]
    study=hashlib.sha256(b"hepta-fixed-b-cell-study-v1\0"+bytes.fromhex(protocol_sha256)).hexdigest()
    modules,work,sources,result,reader={},{},{},None,None
    completion,error,stage="FAILED_OR_UNKNOWN",None,"SOURCE_PROFILE_AND_ORIGINAL_SEALS"
    mode=lambda:None
    def budget():
        mode()
        if authority.process_cpu()>240 or time.monotonic()-origin["monotonic"]>300:
            raise TimeoutError("whole retained readback240CPU/300wall")
    def alarm(_signum,_frame):raise TimeoutError("whole retained readback300wall")
    try:
        locations=authority.authenticate(ROOT,Path(config["pinned"]),p)
        modules=authority.import_verified(locations);budget()
        capsule,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        profile=modules["cell_profile"].verify(p["execution_profile"],Path(config["profile_receipt"]),capsule,authority.same_runtime)
        if resource.getrlimit(resource.RLIMIT_FSIZE)!=(CAP,CAP):raise ValueError("original output file profile")
        resource.setrlimit(resource.RLIMIT_CPU,(245,245));signal.signal(signal.SIGALRM,alarm)
        signal.setitimer(signal.ITIMER_REAL,max(.001,300-(time.monotonic()-origin["monotonic"])))
        U,I=modules["upper_cohort"],modules["draw_inputs"]
        prior={k:I.prior(k,config,p,locations,modules,profile,work.setdefault("prior",{}),budget)
            for k in ("cohort","draw","assembly")}
        staging=config["staging_receipt"];raw=I.read(staging["path"],{k:staging[k] for k in ("bytes","sha256")},work,budget)
        if U.decode(raw)["origin"]!=origin or U.decode(raw)["work"]["member_writes"]!=178:
            raise ValueError("same-origin complete staging")
        sources["staging_receipt"]=save(out/"STAGING_RECEIPT.json",raw,work)
        sources["transport"]=authority.verify_input_objects(Path(config["objects"]),p["transport"])
        sources["prerequisites"]={k:v[0] for k,v in prior.items()}
        current,request_raw,launch_raw=I.controller(config,p,protocol_sha256,profile,ROOT/"run_retained.py",
            work.setdefault("controller",{}),budget)
        sources["current_controller"]=current
        save(out/"ORIGINAL_READER_REQUEST.json",request_raw,work);save(out/"ORIGINAL_READER_LAUNCH.json",launch_raw,work)
        cloud_raw=I.read(locations["_cloud_protocol"][0],p["cloud_protocol"],work,budget)
        job,rows,base_sha,family=modules["retained_inputs"].bind(prior,cloud_raw,p["ordinal"],
            work.setdefault("source_family",{}),budget)
        contract_raw=I.read(config["direct_contract"],p["direct_contract"],work,budget)
        expected=U.decode(contract_raw);save(out/"DIRECT_CONTRACT.json",contract_raw,work)
        originals={};directory=out/"PROVIDER";directory.mkdir(mode=0o700)
        for name in ("create","bind","inspect_key","status","release"):
            originals[name]=I.read(config["direct_originals"][name],expected["receipts"][name],work,budget)
            save(directory/(name+".json"),originals[name],work)
        originals["fetches"]={}
        for i,name in enumerate(sorted(expected["fetches"])):
            raw=I.read(config["direct_originals"]["fetches"][name],expected["fetches"][name],work,budget)
            originals["fetches"][name]=raw;save(directory/("fetch_"+str(i).zfill(2)+".json"),raw,work)
        sources["direct_contract"]=p["direct_contract"];stage="ORIGINAL34_FILES_AND_ALL512_WORLDS"
        reader=modules["retained_batch"].RetainedBatch(job,cloud_raw,rows,base_sha,work.setdefault("readback",{}),budget)
        collection=modules["direct_collection"].collect_local(config["retained"],originals,expected,job,reader,
            work.setdefault("collection",{}),budget)
        stratum=reader.finish(collection);record(out/"DIRECT_COLLECTION.json",collection,work)
        stratum_pin=record(out/"STRATUM.json",stratum,work)
        result=dict(schema="hepta-upper-owned-retained-stratum-v1",ordinal=p["ordinal"],fit=job["fit"],domain=job["domain"],
            stratum=stratum_pin,family=family,original_direct_receipts=collection["original_receipts"],
            collection_record_sha256=collection["record_sha256"],complete_worlds=512,
            all_original_artifacts_verified=True,original_provider_authenticity_checked_here=False,
            raw_original_files_remain_immutable_outside_this_summary_archive=True,
            expected_new_model_calls=0,expected_new_policy_DPs=0,entropy_draws=0,scientific_retries=0,
            original_external_owner_terminal_and_cost_required=True,statistical_claim_eligible=False)
        authority.authenticate(ROOT,Path(config["pinned"]),p)
        final,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        if not authority.same_runtime(capsule,final) or any(modules["value_graph"].WORK.values()):
            raise ValueError("unexpected numerical profile or scientific work")
        record(out/"RETAINED_SEAL.json",result,work);budget();completion="NORMAL_COMPLETION"
    except BaseException:error=traceback.format_exc()
    if [out.stat().st_dev,out.stat().st_ino]!=identity:raise RuntimeError("owned readback directory changed")
    if reader is not None:
        record(out/"VERIFIED_WORLD_PREFIX.json",dict(worlds=reader.worlds,completed=reader.completed,
            failed=reader.failed,groups_seen=reader.groups_seen,states=reader.states),work)
    ledger=record(out/"ATTEMPT_LEDGER.json",dict(study_identity=study,job_index=1,parents=[],
        no_child_phases=True,no_continuation=True,no_resampling=True),work)
    receipt=record(out/"JOB_RECEIPT.json",dict(schema="hepta-upper-retained-readback-job-v1",study_identity=study,
        job_index=1,protocol_sha256=protocol_sha256,completion=completion,stage=stage,error=error,work=work,
        attempt_ledger_sha256=ledger["sha256"],result=result,sources=sources,
        original_work=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        expected_new_model_calls=0,expected_new_policy_DPs=0,entropy_calls=0,jobs_submitted=0,
        cost_before_packaging=dict(cpu=authority.process_cpu(),wall=time.monotonic()-origin["monotonic"])),work)
    if "cell_archive" not in modules:raise RuntimeError("no authenticated packaging after source failure")
    delivered=modules["cell_archive"].package(dict(output=str(out),output_identity=identity,completion=completion,
        receipt=receipt,ledger=ledger,study_identity=study,job_index=1),Path(config["artifacts"]),origin,authority.process_cpu)
    budget();delivered["diagnosis_budget"]=dict(cpu_seconds=240,wall_seconds=300,
        qualification_requires_original_owned_final_cost_within_these_bounds=True)
    return delivered
