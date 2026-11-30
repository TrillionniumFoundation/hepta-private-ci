"""Bind four original readback owners and report the frozen family, with no science."""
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
    if (p["status"]!="FROZEN_FOR_ONE_STUDY" or any(p["priors"][str(i)] is None for i in range(4))
            or p["cloud_protocol"] is None):
        raise ValueError("owned four-family inference remains DRAFT")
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
    modules,work,sources,result,prefix={},{},{},None,[]
    completion,error,stage="FAILED_OR_UNKNOWN",None,"SOURCE_PROFILE_AND_ORIGINAL_SEALS"
    mode=lambda:None
    def budget():
        mode()
        if authority.process_cpu()>120 or time.monotonic()-origin["monotonic"]>150:
            raise TimeoutError("whole retained readback120CPU/150wall")
    def alarm(_signum,_frame):raise TimeoutError("whole retained family150wall")
    try:
        locations=authority.authenticate(ROOT,Path(config["pinned"]),p)
        modules=authority.import_verified(locations);budget()
        capsule,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        profile=modules["cell_profile"].verify(p["execution_profile"],Path(config["profile_receipt"]),capsule,authority.same_runtime)
        if resource.getrlimit(resource.RLIMIT_FSIZE)!=(CAP,CAP):raise ValueError("original output file profile")
        resource.setrlimit(resource.RLIMIT_CPU,(125,125));signal.signal(signal.SIGALRM,alarm)
        signal.setitimer(signal.ITIMER_REAL,max(.001,150-(time.monotonic()-origin["monotonic"])))
        U,I,F=modules["upper_cohort"],modules["draw_inputs"],modules["family_result"]
        prior={str(i):F.prior(str(i),config,p,locations,modules,profile,work.setdefault("prior",{}),budget)
            for i in range(4)}
        staging=config["staging_receipt"];raw=I.read(staging["path"],{k:staging[k] for k in ("bytes","sha256")},work,budget)
        if U.decode(raw)["origin"]!=origin or U.decode(raw)["work"]["member_writes"]!=178:
            raise ValueError("same-origin complete staging")
        sources["staging_receipt"]=save(out/"STAGING_RECEIPT.json",raw,work)
        sources["transport"]=authority.verify_input_objects(Path(config["objects"]),p["transport"])
        sources["prerequisites"]={k:v[0] for k,v in prior.items()}
        current,request_raw,launch_raw=I.controller(config,p,protocol_sha256,profile,ROOT/"run_family.py",
            work.setdefault("controller",{}),budget)
        sources["current_controller"]=current
        save(out/"ORIGINAL_READER_REQUEST.json",request_raw,work);save(out/"ORIGINAL_READER_LAUNCH.json",launch_raw,work)
        cloud_raw=I.read(locations["_cloud_protocol"][0],p["cloud_protocol"],work,budget)
        original_raw=I.read(Path(config["data"])/"ORIGINAL_PROTOCOL.json",p["original_protocol"],work,budget)
        sources["original_quality_protocol"]=save(out/"ORIGINAL_QUALITY_PROTOCOL.json",original_raw,work)
        for i,(_,receipt,members,_) in prior.items():
            directory=out/("STRATUM_"+i);directory.mkdir(mode=0o700)
            for name in ("RETAINED_SEAL.json","STRATUM.json","DIRECT_COLLECTION.json"):
                save(directory/name,members[name],work)
        stage="ALL_FOUR_OWNERS_BEFORE_FROZEN_FAMILY_TESTS"
        result=F.evaluate(prior,p,cloud_raw,original_raw,work.setdefault("family",{}),budget,prefix)
        authority.authenticate(ROOT,Path(config["pinned"]),p)
        final,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        if not authority.same_runtime(capsule,final) or any(modules["value_graph"].WORK.values()):
            raise ValueError("unexpected numerical profile or scientific work")
        record(out/"FAMILY_RESULT.json",result,work);budget();completion="NORMAL_COMPLETION"
    except BaseException:error=traceback.format_exc()
    if [out.stat().st_dev,out.stat().st_ino]!=identity:raise RuntimeError("owned readback directory changed")
    record(out/"VERIFIED_STRATUM_PREFIX.json",dict(strata=prefix,complete=completion=="NORMAL_COMPLETION"),work)
    ledger=record(out/"ATTEMPT_LEDGER.json",dict(study_identity=study,job_index=1,parents=[],
        no_child_phases=True,no_continuation=True,no_resampling=True),work)
    receipt=record(out/"JOB_RECEIPT.json",dict(schema="hepta-upper-owned-family-job-v1",study_identity=study,
        job_index=1,protocol_sha256=protocol_sha256,completion=completion,stage=stage,error=error,work=work,
        attempt_ledger_sha256=ledger["sha256"],result=result,sources=sources,
        original_work=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        expected_new_model_calls=0,expected_new_policy_DPs=0,entropy_calls=0,jobs_submitted=0,
        cost_before_packaging=dict(cpu=authority.process_cpu(),wall=time.monotonic()-origin["monotonic"])),work)
    if "cell_archive" not in modules:raise RuntimeError("no authenticated packaging after source failure")
    delivered=modules["cell_archive"].package(dict(output=str(out),output_identity=identity,completion=completion,
        receipt=receipt,ledger=ledger,study_identity=study,job_index=1),Path(config["artifacts"]),origin,authority.process_cpu)
    budget();delivered["diagnosis_budget"]=dict(cpu_seconds=120,wall_seconds=150,
        qualification_requires_original_owned_final_cost_within_these_bounds=True)
    return delivered
