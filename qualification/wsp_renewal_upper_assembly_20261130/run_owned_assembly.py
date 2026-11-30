"""Seal all four complete private cloud programs after the one original draw."""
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
    if (p["status"]!="FROZEN_FOR_ONE_STUDY" or any(p["priors"][k] is None for k in ("cohort","draw"))
            or p["source_bundle"] is None or p["cloud_protocol"] is None):
        raise ValueError("owned four-code assembly remains DRAFT; no private inputs")
    if type(config["job_index"]) is not int or config["job_index"]!=1 or config.get("previous") is not None:
        raise ValueError("one complete original assembly phase")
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
    completion,error,stage="FAILED_OR_UNKNOWN",None,"SOURCE_PROFILE_AND_ORIGINAL_DRAW"
    mode=lambda:None
    def budget():
        mode()
        if authority.process_cpu()>120 or time.monotonic()-origin["monotonic"]>150:
            raise TimeoutError("whole four-code assembly120CPU/150wall")
    def alarm(_signum,_frame):raise TimeoutError("whole four-code assembly150wall")
    try:
        locations=authority.authenticate(ROOT,Path(config["pinned"]),p)
        modules=authority.import_verified(locations);budget()
        capsule,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        profile=modules["cell_profile"].verify(p["execution_profile"],Path(config["profile_receipt"]),
            capsule,authority.same_runtime)
        if resource.getrlimit(resource.RLIMIT_FSIZE)!=(CAP,CAP):raise ValueError("original file profile")
        resource.setrlimit(resource.RLIMIT_CPU,(125,125));signal.signal(signal.SIGALRM,alarm)
        signal.setitimer(signal.ITIMER_REAL,max(.001,150-(time.monotonic()-origin["monotonic"])))
        U=modules["upper_cohort"];I=modules["draw_inputs"];A=modules["cloud_assembly"]
        prior={k:I.prior(k,config,p,locations,modules,profile,work.setdefault("prior",{}),budget)
            for k in ("cohort","draw")}
        cb,cr,cm,_=prior["cohort"];db,dr,dm,dp=prior["draw"]
        cohort=U.decode(cm["COHORT_SEAL.json"]);draw=U.decode(dm["DRAW_SEAL.json"])
        if (cr["schema"]!="hepta-fixed-upper-cohort-job-v1" or cr["result"]!=cohort
                or dr["schema"]!="hepta-fixed-upper-draw-job-v1" or dr["result"]!=draw
                or dr["entropy_calls"]!=1 or any(dr["original_work"].values())
                or dr["sources"]["prerequisites"]["cohort"]["original_final_sha256"]!=cb["original_final_sha256"]
                or dp["cloud_protocol"]!=p["cloud_protocol"] or dp["source_bundle"]!=p["source_bundle"]):
            raise ValueError("complete original cohort/draw/source family differs")
        staging=config["staging_receipt"];raw=I.read(staging["path"],{k:staging[k] for k in ("bytes","sha256")},work,budget)
        if U.decode(raw)["origin"]!=origin or U.decode(raw)["work"]["member_writes"]!=178:
            raise ValueError("same-origin complete staging")
        sources["staging_receipt"]=save(out/"STAGING_RECEIPT.json",raw,work)
        sources["transport"]=authority.verify_input_objects(Path(config["objects"]),p["transport"])
        sources["prerequisites"]={k:v[0] for k,v in prior.items()}
        cloud_raw=I.read(locations["_cloud_protocol"][0],p["cloud_protocol"],work,budget)
        bundle=I.read(locations["_source_bundle"][0],{k:p["source_bundle"][k] for k in ("bytes","sha256")},work,budget)
        current,request_raw,launch_raw=I.controller(config,p,protocol_sha256,profile,ROOT/"run_owned_assembly.py",
            work.setdefault("controller",{}),budget)
        sources["current_controller"]=current
        save(out/"ORIGINAL_ASSEMBLY_REQUEST.json",request_raw,work);save(out/"ORIGINAL_ASSEMBLY_LAUNCH.json",launch_raw,work)
        originals=dict(protocol=cloud_raw,cohort=cm["COHORT_SEAL.json"],history=cm["HISTORY_UNION.json"],
            draw=dm["DRAW_SEAL.json"],worlds=dm["WORLDS_FROZEN.json"],entropy=dm["ENTROPY.bin"])
        expected=dict(pins={k:pin(v) for k,v in originals.items()},
            controller_request_sha256=p["priors"]["draw"]["request_sha256"],
            draw_protocol_sha256=p["priors"]["draw"]["protocol"]["sha256"],
            cohort_owner_final_sha256=cb["original_final_sha256"],draw_owner_final_sha256=db["original_final_sha256"],
            bootstrap_sha256=p["bootstrap"]["sha256"])
        stage="ALL2048_TO_FOUR_COMPLETE_PRIVATE_PROGRAMS"
        report,codes=A.assemble(protocol_raw=originals["protocol"],cohort_raw=originals["cohort"],
            history_raw=originals["history"],draw_raw=originals["draw"],worlds_raw=originals["worlds"],
            entropy=originals["entropy"],heads_raw=cm["HEADS.f64"],
            parents={fit:cm["PARENT_"+str(fit)+".model.json.gz"] for fit in (11,23)},
            bundle_raw=bundle,bundle_location=p["source_bundle"],expected=expected,
            work=work.setdefault("assembly",{}),budget=budget)
        if set(codes)!={"0","1","2","3"}:raise ValueError("complete original four-code family")
        saved=[]
        for item in report["jobs"]:
            ordinal=str(item["ordinal"]);raw=codes[ordinal];budget()
            if pin(raw)!=item["code"] or len(raw)>262144:raise ValueError("actual complete code differs")
            saved.append(dict(ordinal=item["ordinal"],filename="JOB_"+ordinal+".py",
                **save(out/("JOB_"+ordinal+".py"),raw,work)))
        report_pin=record(out/"ASSEMBLY.json",report,work)
        result=dict(schema="hepta-fixed-upper-owned-four-code-seal-v1",assembly=report_pin,programs=saved,
            source_bundle=p["source_bundle"],scientific_protocol=p["cloud_protocol"],
            original_draw_owner_final_sha256=db["original_final_sha256"],
            original_cohort_owner_final_sha256=cb["original_final_sha256"],
            all_four_actual_code_bytes_verified=True,actual_entropy_calls=0,
            actual_graph_builds=0,actual_model_forwards=0,jobs_submitted=0,
            provider_authority_authenticated_here=False,original_external_owner_terminal_required=True,
            next_gate="Only original formal provider submission/status/collect can qualify these exact programs.")
        authority.authenticate(ROOT,Path(config["pinned"]),p)
        final,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        if not authority.same_runtime(capsule,final) or any(modules["value_graph"].WORK.values()):
            raise ValueError("unexpected numerical profile or scientific work")
        record(out/"FOUR_CODE_SEAL.json",result,work);budget();completion="NORMAL_COMPLETION"
    except BaseException:error=traceback.format_exc()
    if [out.stat().st_dev,out.stat().st_ino]!=identity:raise RuntimeError("owned assembly directory changed")
    ledger=record(out/"ATTEMPT_LEDGER.json",dict(study_identity=study,job_index=1,parents=[],
        no_child_phases=True,no_continuation=True,no_resampling=True),work)
    receipt=record(out/"JOB_RECEIPT.json",dict(schema="hepta-fixed-upper-four-code-job-v1",study_identity=study,
        job_index=1,protocol_sha256=protocol_sha256,completion=completion,stage=stage,error=error,work=work,
        attempt_ledger_sha256=ledger["sha256"],result=result,sources=sources,
        original_work=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        expected_model_forwards=0,expected_graph_builds=0,entropy_calls=0,new_candidates=0,jobs_submitted=0,
        cost_before_packaging=dict(cpu=authority.process_cpu(),wall=time.monotonic()-origin["monotonic"])),work)
    if "cell_archive" not in modules:raise RuntimeError("no authenticated packaging after source failure")
    delivered=modules["cell_archive"].package(dict(output=str(out),output_identity=identity,completion=completion,
        receipt=receipt,ledger=ledger,study_identity=study,job_index=1),Path(config["artifacts"]),origin,authority.process_cpu)
    budget();delivered["diagnosis_budget"]=dict(cpu_seconds=120,wall_seconds=150,
        qualification_requires_original_owned_final_cost_within_these_bounds=True)
    return delivered
