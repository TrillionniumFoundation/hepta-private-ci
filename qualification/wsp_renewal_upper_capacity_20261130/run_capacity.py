"""One owned replay of a fixed already seen world, before any new entropy."""
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile

ROOT=Path(__file__).resolve().parent
CAP=32<<20


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read_pin(path,expected,size=None):
    if Path(path).is_symlink():raise ValueError("owned regular input required")
    with Path(path).open("rb") as f:raw=f.read(CAP+1)
    if len(raw)>CAP or pin(raw)["sha256"]!=expected or (size is not None and len(raw)!=size):
        raise ValueError("complete source/input identity differs")
    return raw


def raw_save(path,raw):
    if len(raw)>CAP:raise ValueError("bounded capacity metadata")
    with Path(path).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    sync(Path(path).parent);return pin(raw)


def save(path,value):
    return raw_save(path,json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n")


def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def semantic_pins(protocol,locations):
    return {key:dict(path=str(locations["_semantic_"+key][0]),bytes=item["bytes"],sha256=item["sha256"])
            for key,item in protocol["semantic_sources"].items()}


def execute(config,origin,protocol_sha256):
    p=json.loads(read_pin(ROOT/"DRIVER_PROTOCOL.json",protocol_sha256))
    if p["status"]!="FROZEN_FOR_ONE_STUDY" or p["baseline_artifacts"] is None or p["cohort_members"] is None:
        raise ValueError("capacity remains DRAFT; no real inputs")
    if type(config["job_index"]) is not int or config["job_index"]!=1 or config.get("previous") is not None:
        raise ValueError("one fixed seen-world phase, no continuation or retry")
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
    modules,work,sources,result,ctx={},{},{},None,None
    completion,error,stage="FAILED_OR_UNKNOWN",None,"SOURCE_PROFILE_AND_COHORT"
    mode=lambda:None
    def budget():
        mode()
        if authority.process_cpu()>120 or time.monotonic()-origin["monotonic"]>150:
            raise TimeoutError("whole capacity phase120CPU/150wall")
    def alarm(_signum,_frame):raise TimeoutError("whole capacity phase150wall")
    try:
        locations=authority.authenticate(ROOT,Path(config["pinned"]),p)
        modules=authority.import_verified(locations);budget()
        capsule,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        profile=modules["cell_profile"].verify(p["execution_profile"],Path(config["profile_receipt"]),
            capsule,authority.same_runtime)
        if resource.getrlimit(resource.RLIMIT_FSIZE)!=(CAP,CAP):raise ValueError("original file profile")
        resource.setrlimit(resource.RLIMIT_CPU,(125,125));signal.signal(signal.SIGALRM,alarm)
        signal.setitimer(signal.ITIMER_REAL,max(.001,150-(time.monotonic()-origin["monotonic"])))
        cohort=modules["upper_cohort"];baseline=p["baseline_artifacts"]
        blobs={key:read_pin(config["baseline"][key],item["sha256"],item["bytes"]) for key,item in baseline.items()}
        prior=cohort.decode(read_pin(locations["_cohort_driver_protocol"][0],p["cohort_protocol_sha256"]))
        expected=modules["cell_owned_prior"].expected_launch(prior,p["cohort_protocol_sha256"],profile,p["baseline_request_sha256"])
        previous=dict(receipt_bytes=blobs["receipt"],receipt_sha256=baseline["receipt"]["sha256"],
            ledger_bytes=blobs["ledger"],ledger_sha256=baseline["ledger"]["sha256"])
        sources["original_cohort_owner"]=modules["cell_owned_prior"].bind_owned(blobs["launch"],baseline["launch"]["sha256"],
            blobs["status"],baseline["status"]["sha256"],blobs["archive"],blobs["summary"],expected,previous)
        owner=sources["original_cohort_owner"]
        if owner["scientific_cpu_seconds"]>120 or owner["scientific_wall_seconds"]>150:
            raise ValueError("original cohort narrow budget not qualified")
        receipt=cohort.decode(blobs["receipt"])
        if (receipt["schema"]!="hepta-fixed-upper-cohort-job-v1" or receipt["completion"]!="NORMAL_COMPLETION"
                or receipt["protocol_sha256"]!=p["cohort_protocol_sha256"] or receipt["error"] is not None):
            raise ValueError("original completed cohort receipt")
        retained={}
        with zipfile.ZipFile(io.BytesIO(blobs["archive"])) as archive:
            for name,item in p["cohort_members"].items():
                with archive.open(name) as f:raw=f.read(CAP+1)
                if pin(raw)!=item:raise ValueError("original cohort member pin differs")
                retained[name]=raw
        seal=cohort.decode(retained["COHORT_SEAL.json"])
        if seal!=receipt["result"] or seal["entropy_draws"]!=0 or seal["new_candidates"]!=0:
            raise ValueError("actual prior complete cohort seal differs")
        if pin(retained["HEADS.f64"])!=seal["complete_heads"] or len(retained["HEADS.f64"])!=9408:
            raise ValueError("complete original six-head payload")
        sources.update(execution_profile=profile,numeric_capsule=capsule,prior_cohort_members=p["cohort_members"])
        stage="ORIGINAL_FIXED_GRAPH_AND_CACHE"
        staging=config["staging_receipt"];raw=read_pin(staging["path"],staging["sha256"],staging["bytes"])
        staged=cohort.decode(raw)
        if staged["origin"]!=origin or staged["work"]["member_writes"]!=178:raise ValueError("same-origin178 staging")
        sources["staging_receipt"]=raw_save(out/"STAGING_RECEIPT.json",raw)
        sources["transport"]=authority.verify_input_objects(Path(config["objects"]),p["transport"])
        manifest=cohort.decode(read_pin(locations["_input_members"][0],p["input_members_sha256"]))
        pins={row["path"]:row for row in manifest["files"]}
        def data_sha(expected):
            match=[row for row in pins.values() if row["sha256"]==expected]
            if len(match)!=1:raise ValueError("unique original staged input")
            item=match[0];value=read_pin(Path(config["data"])/item["path"],expected,item["bytes"])
            work["staged_input_bytes_read"]=work.get("staged_input_bytes_read",0)+len(value);budget()
            return value
        original=cohort.decode(data_sha(p["original_protocol_sha256"]))
        fixed=p["fixed_case"];fit=original["fits"]["11"];row=fit["graphs"][0]
        if (row["world_index"]!=62 or row["row_start"]!=27755 or row["row_end"]!=28192
                or row["state_order_sha256"]!=fixed["state_order_sha256"]
                or row["graph"]["sha256"]!=fixed["graph"]["sha256"]
                or fit["hidden"]["sha256"]!=fixed["hidden_archive"]["sha256"]):
            raise ValueError("one original GEN case identity")
        parent=data_sha(fit["model"]["sha256"])
        if parent!=retained["PARENT_11.model.json.gz"]:raise ValueError("original parent bytes differ")
        base=cohort.model(parent,p["parent"],work.setdefault("model",{}),budget,"original fit11")
        if base["fit"]!=11:raise ValueError("original parent fit")
        np=importlib.import_module("numpy");heads={};head_pins={}
        for arm in cohort.ARMS:
            layout=[r for r in seal["head_layout"] if r["fit"]==11 and r["arm"]==arm]
            if len(layout)!=1:raise ValueError("unique sealed arm")
            item=layout[0];start=item["offset"];raw=retained["HEADS.f64"][start:start+item["bytes"]]
            expected=seal["pure_cohort"]["parents"]["11"][arm]["head_sha256"]
            if pin(raw)!=dict(bytes=1568,sha256=expected) or expected!=p["head_sha256"][arm]:
                raise ValueError("fixed original head identity")
            heads[arm]=np.frombuffer(raw,dtype="<f8").reshape(4,49).copy();head_pins[arm]=expected
        with gzip.GzipFile(fileobj=io.BytesIO(data_sha(fixed["graph"]["sha256"]))) as f:graph_raw=f.read(CAP+1)
        if len(graph_raw)>CAP:raise ValueError("bounded original graph")
        graph=cohort.decode(graph_raw)
        if graph["state_order_sha256"]!=fixed["state_order_sha256"]:raise ValueError("saved state order")
        with np.load(io.BytesIO(data_sha(fixed["hidden_archive"]["sha256"])),allow_pickle=False) as z:
            if z.files!=["H"]:raise ValueError("one original complete hidden member")
            H=z["H"][27755:28192].copy()
        paired=modules["paired_world"];domains=[]
        public_pin=p["original_seen_public"]
        if pin(paired.canonical(graph["public"]))!=public_pin:raise ValueError("frozen original seen public bytes")
        work["original_seen_public_pin_checks"]=1
        for domain in ("IID","OOD"):
            work["seen_support_classifications_attempted"]=work.get("seen_support_classifications_attempted",0)+1
            try:paired.seen_public_contract(graph["public"],domain,public_pin["sha256"])
            except ValueError:continue
            domains.append(domain)
        if len(domains)!=1:raise ValueError("fixed original schedule outside or ambiguous source support; no replacement")
        semantic=semantic_pins(p,locations)
        ctx=modules["own_context"].load(semantic);budget();stage="ONE_FIXED_SEEN_WORLD"
        result=modules["capacity_world"].measure(out/"retained",graph,H,base,heads,head_pins,domains[0],
            ctx,modules["value_graph"],modules["data_contract"],modules["exact_dag_certificate"],work.setdefault("capacity",{}),budget,seen_public_sha256=public_pin["sha256"])
        sources["original_case"]=fixed;sources["source_domain"]=domains[0];sources["original_seen_public"]=public_pin;save(out/"CAPACITY.json",result)
        authority.authenticate(ROOT,Path(config["pinned"]),p)
        final,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        if not authority.same_runtime(capsule,final):raise ValueError("numeric profile changed")
        budget();completion="NORMAL_COMPLETION"
    except BaseException:error=traceback.format_exc()
    # Generic packaging includes flat files. Move closed owned frame files, never invent a child-reap fact.
    try:
        if (out/"retained").exists():
            for path in sorted((out/"retained").iterdir()):
                if path.is_symlink() or not path.is_file() or (out/path.name).exists():raise ValueError("owned closed retention files")
                os.rename(path,out/path.name);work["retention_files_flattened"]=work.get("retention_files_flattened",0)+1
            sync(out/"retained");sync(out);(out/"retained").rmdir();sync(out)
    except BaseException:
        error=(error or "")+"\n"+traceback.format_exc();completion="FAILED_OR_UNKNOWN"
    if list((out.stat().st_dev,out.stat().st_ino))!=identity:raise RuntimeError("owned directory identity changed")
    ledger=save(out/"ATTEMPT_LEDGER.json",dict(study_identity=study,job_index=1,parents=[],
        no_child_phases=True,no_continuation=True,fixed_seen_world=[11,62]))
    receipt=save(out/"JOB_RECEIPT.json",dict(schema="hepta-seen-world-capacity-job-v1",study_identity=study,
        job_index=1,protocol_sha256=protocol_sha256,completion=completion,stage=stage,error=error,work=work,
        attempt_ledger_sha256=ledger["sha256"],result=result,sources=sources,
        original_work=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        original_arithmetic_audit=dict(ctx.arithmetic_audit) if ctx is not None else None,
        expected_hidden_calls=1,expected_head_calls=3,entropy_draws=0,new_worlds=0,production_promotions=0,
        cost_before_packaging=dict(cpu=authority.process_cpu(),wall=time.monotonic()-origin["monotonic"])))
    if "cell_archive" not in modules:raise RuntimeError("no authenticated packaging after source failure")
    delivered=modules["cell_archive"].package(dict(output=str(out),output_identity=identity,completion=completion,
        receipt=receipt,ledger=ledger,study_identity=study,job_index=1),Path(config["artifacts"]),origin,authority.process_cpu)
    budget();delivered["diagnosis_budget"]=dict(cpu_seconds=120,wall_seconds=150,
        qualification_requires_original_owned_final_cost_within_these_bounds=True)
    return delivered
