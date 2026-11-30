"""One owned pre-entropy admission and one durable complete schedule draw."""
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


def save(path,raw):
    if type(raw) is not bytes or len(raw)>CAP:raise ValueError("bounded complete owned record")
    with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)


def record(path,value):
    return save(path,json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n")


def execute(config,origin,protocol_sha256):
    p=json.loads(read_pin(ROOT/"DRIVER_PROTOCOL.json",protocol_sha256))
    if (p["status"]!="FROZEN_FOR_ONE_STUDY" or any(p["priors"][k] is None for k in ("cohort","capacity"))
            or p["resource_admission"] is None or p["source_bundle"] is None or p["cloud_protocol"] is None):
        raise ValueError("unique draw remains DRAFT; no entropy or private inputs")
    if type(config["job_index"]) is not int or config["job_index"]!=1 or config.get("previous") is not None:
        raise ValueError("one original controller; no resampling or continuation")
    spec=p["research_dependencies"]["cell_authority"];path=ROOT.parent/spec["path"]
    read_pin(path,spec["sha256"])
    if "cell_authority" in sys.modules:raise ValueError("fresh curated process")
    imported=importlib.util.spec_from_file_location("cell_authority",path)
    authority=importlib.util.module_from_spec(imported)
    sys.modules["cell_authority"]=authority;imported.loader.exec_module(authority)
    authority.verify_origin(origin)
    out=Path(config["output"]);out.mkdir(mode=0o700,exist_ok=False)
    stat=out.stat();identity=[stat.st_dev,stat.st_ino]
    study=hashlib.sha256(b"hepta-fixed-b-cell-study-v1\0"+bytes.fromhex(protocol_sha256)).hexdigest()
    modules,work,sources,result={},{},{},None
    completion,error,stage="FAILED_OR_UNKNOWN",None,"SOURCE_AND_TWO_ORIGINAL_PREREQUISITES"
    mode=lambda:None
    def budget():
        mode()
        if authority.process_cpu()>120 or time.monotonic()-origin["monotonic"]>150:
            raise TimeoutError("whole original draw120CPU/150wall")
    def alarm(_signum,_frame):raise TimeoutError("whole original draw150wall")
    try:
        locations=authority.authenticate(ROOT,Path(config["pinned"]),p)
        modules=authority.import_verified(locations);budget()
        capsule,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        profile=modules["cell_profile"].verify(p["execution_profile"],Path(config["profile_receipt"]),
            capsule,authority.same_runtime)
        if resource.getrlimit(resource.RLIMIT_FSIZE)!=(CAP,CAP):raise ValueError("original file profile")
        resource.setrlimit(resource.RLIMIT_CPU,(125,125));signal.signal(signal.SIGALRM,alarm)
        signal.setitimer(signal.ITIMER_REAL,max(.001,150-(time.monotonic()-origin["monotonic"])))
        U=modules["upper_cohort"];I=modules["draw_inputs"]
        prior={k:I.prior(k,config,p,locations,modules,profile,work.setdefault("prior",{}),budget)
            for k in ("cohort","capacity")}
        bound,receipt,members,cohort_protocol=prior["cohort"]
        seal=U.decode(members["COHORT_SEAL.json"])
        if (receipt["schema"]!="hepta-fixed-upper-cohort-job-v1" or receipt["result"]!=seal
                or seal["schema"]!="hepta-fixed-upper-owned-cohort-seal-v1" or seal["entropy_draws"]!=0
                or seal["expected_pin_sources_authenticated"] is not True
                or seal["original_cost_records_authenticated"] is not True or seal["new_candidates"]!=0
                or pin(members["HISTORY_UNION.json"])!=seal["complete_history"]
                or pin(members["HEADS.f64"])!=seal["complete_heads"]):
            raise ValueError("complete original zero-entropy cohort")
        cloud_raw=I.read(locations["_cloud_protocol"][0],p["cloud_protocol"],work,budget)
        cloud=U.decode(cloud_raw)
        observation=I.capacity_gate(prior["capacity"][1],prior["capacity"][2],
            prior["capacity"][3],bound,p,cloud)
        sources["prerequisites"]={k:v[0] for k,v in prior.items()}
        sources["fixed_world_capacity"]=dict(pin= p["priors"]["capacity"]["members"]["CAPACITY.json"],
            states=observation["states"],current_bytes=observation["current_bytes"],
            full_group_bytes=observation["full_group_bytes"],all512_capacity_guaranteed=False)
        stage="SAME_ORIGIN_INPUT_AND_FROZEN_FORMAL_ADMISSION"
        staging=config["staging_receipt"];raw=I.read(staging["path"],{k:staging[k] for k in ("bytes","sha256")},work,budget)
        if U.decode(raw)["origin"]!=origin or U.decode(raw)["work"]["member_writes"]!=178:
            raise ValueError("same-origin original complete staging")
        sources["staging_receipt"]=save(out/"STAGING_RECEIPT.json",raw)
        sources["transport"]=authority.verify_input_objects(Path(config["objects"]),p["transport"])
        original_raw=I.read(Path(config["data"])/"ORIGINAL_PROTOCOL.json",p["original_protocol"],work,budget)
        original=U.decode(original_raw)
        if original["schedule_fields"]!=seal["schedule_fields"] or original["schedule_fields"]!=cloud["schedule_fields"]:
            raise ValueError("original exact schedule-field contract")
        # This is an exact pin to a separately authenticated formal admission, not provider authentication here.
        resource_raw=I.read(config["resource_admission"],p["resource_admission"],work,budget)
        if cloud["resource_admission"]!=p["resource_admission"]:
            raise ValueError("frozen scientific resource receipt differs")
        sources["formal_resource_receipt"]=save(out/"FORMAL_RESOURCE_ADMISSION.json",resource_raw)
        sources["resource_provider_authority_checked_here"]=False
        bundle=I.read(locations["_source_bundle"][0],
            {k:p["source_bundle"][k] for k in ("bytes","sha256")},work,budget)
        bootstrap=I.read(locations["_cloud_bootstrap"][0],p["bootstrap"],work,budget)
        parents={fit:members["PARENT_"+str(fit)+".model.json.gz"] for fit in (11,23)}
        measured=modules["draw_capacity"].check(cloud_raw,members["COHORT_SEAL.json"],
            members["HISTORY_UNION.json"],members["HEADS.f64"],parents,bundle,p["source_bundle"],
            bootstrap,work.setdefault("preentropy_code_capacity",{}),budget)
        sources["complete_known_input_capacity"]=record(out/"PRE_ENTROPY_CODE_CAPACITY.json",measured)
        current,request_raw,launch_raw=I.controller(config,p,protocol_sha256,profile,ROOT/"run_owned_draw.py",
            work.setdefault("controller",{}),budget)
        sources["current_controller"]=current
        save(out/"ORIGINAL_CONTROLLER_REQUEST.json",request_raw);save(out/"ORIGINAL_CONTROLLER_LAUNCH.json",launch_raw)
        authority.authenticate(ROOT,Path(config["pinned"]),p);budget()
        if any(modules["value_graph"].WORK.values()):raise ValueError("unexpected computation before entropy")
        stage="ONE_ORIGINAL_ENTROPY_AND_ALL2048"
        result=modules["upper_draw"].seal(out,members["HISTORY_UNION.json"],seal["complete_history"],
            pin(members["COHORT_SEAL.json"])["sha256"],seal["schedule_fields"],
            dict(controller_request_sha256=current["request_sha256"],protocol_sha256=protocol_sha256,
                scientific_protocol_sha256=p["cloud_protocol"]["sha256"]),work.setdefault("draw",{}),budget)
        authority.authenticate(ROOT,Path(config["pinned"]),p)
        final,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        if not authority.same_runtime(capsule,final):raise ValueError("numeric profile changed")
        if any(modules["value_graph"].WORK.values()):raise ValueError("unexpected scientific calls in draw phase")
        budget();completion="NORMAL_COMPLETION"
    except BaseException:error=traceback.format_exc()
    if [out.stat().st_dev,out.stat().st_ino]!=identity:raise RuntimeError("owned draw directory changed")
    ledger=record(out/"ATTEMPT_LEDGER.json",dict(study_identity=study,job_index=1,parents=[],
        no_child_phases=True,no_continuation=True,no_resampling=True,
        entropy_calls_attempted=work.get("draw",{}).get("entropy_calls_attempted",0)))
    receipt=record(out/"JOB_RECEIPT.json",dict(schema="hepta-fixed-upper-draw-job-v1",study_identity=study,
        job_index=1,protocol_sha256=protocol_sha256,completion=completion,stage=stage,error=error,work=work,
        attempt_ledger_sha256=ledger["sha256"],result=result,sources=sources,
        original_work=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        expected_model_forwards=0,expected_graph_builds=0,new_candidates=0,production_promotions=0,
        entropy_calls=work.get("draw",{}).get("entropy_calls_completed"),
        cost_before_packaging=dict(cpu=authority.process_cpu(),wall=time.monotonic()-origin["monotonic"])))
    if "cell_archive" not in modules:raise RuntimeError("no authenticated packaging after source failure")
    delivered=modules["cell_archive"].package(dict(output=str(out),output_identity=identity,completion=completion,
        receipt=receipt,ledger=ledger,study_identity=study,job_index=1),Path(config["artifacts"]),origin,authority.process_cpu)
    budget();delivered["diagnosis_budget"]=dict(cpu_seconds=120,wall_seconds=150,
        qualification_requires_original_owned_final_cost_within_these_bounds=True)
    return delivered
