"""Owned original-multiplier necessity diagnosis; no model/solver fallback."""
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


def read_pin(path,expected,size=None):
    if Path(path).is_symlink():raise ValueError("owned regular input required")
    with Path(path).open("rb") as stream:raw=stream.read(CAP+1)
    if len(raw)>CAP or hashlib.sha256(raw).hexdigest()!=expected or (size is not None and len(raw)!=size):
        raise ValueError("complete source/input identity differs")
    return raw


def write(path,value):
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    if len(raw)>CAP:raise ValueError("bounded owned record")
    with Path(path).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def execute(config,origin,protocol_sha256):
    p=json.loads(read_pin(ROOT/"DRIVER_PROTOCOL.json",protocol_sha256))
    if p["status"]!="FROZEN_FOR_ONE_STUDY" or p["baseline_artifacts"] is None or p["member_layout"] is None:
        raise ValueError("necessary diagnosis remains DRAFT; no real inputs")
    if type(config["job_index"]) is not int or config["job_index"]!=1 or config.get("previous") is not None:
        raise ValueError("one separately identified necessary diagnostic job; no continuation")
    # Authenticate the source authenticator before any research import.
    spec=p["research_dependencies"]["cell_authority"]
    path=ROOT.parent/spec["path"];read_pin(path,spec["sha256"])
    if "cell_authority" in sys.modules:raise ValueError("fresh curated process")
    imported=importlib.util.spec_from_file_location("cell_authority",path)
    authority=importlib.util.module_from_spec(imported)
    sys.modules["cell_authority"]=authority;imported.loader.exec_module(authority)
    authority.verify_origin(origin)
    out=Path(config["output"]);out.mkdir(mode=0o700,exist_ok=False)
    owned=out.stat();identity=[owned.st_dev,owned.st_ino]
    study=hashlib.sha256(b"hepta-fixed-b-cell-study-v1\0"+bytes.fromhex(protocol_sha256)).hexdigest()
    modules,work,results,sources={},{},{},{}
    completion,error,stage="FAILED_OR_UNKNOWN",None,"SOURCE_PROFILE_AND_PRIOR"
    mode=lambda:None
    def budget():
        mode()
        if authority.process_cpu()>120 or time.monotonic()-origin["monotonic"]>150:
            raise TimeoutError("complete necessary diagnosis120CPU/150wall limit")
    def alarm(_signum,_frame):raise TimeoutError("original necessary150wall deadline")
    try:
        locations=authority.authenticate(ROOT,Path(config["pinned"]),p)
        modules=authority.import_verified(locations)
        budget()
        capsule,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        bound_profile=modules["cell_profile"].verify(p["execution_profile"],
            Path(config["profile_receipt"]),capsule,authority.same_runtime)
        if resource.getrlimit(resource.RLIMIT_FSIZE)!=(CAP,CAP):
            raise ValueError("original file profile differs")
        resource.setrlimit(resource.RLIMIT_CPU,(125,125))
        signal.signal(signal.SIGALRM,alarm)
        signal.setitimer(signal.ITIMER_REAL,max(.001,150-(time.monotonic()-origin["monotonic"])))
        baseline=p["baseline_artifacts"];prior=config["baseline"]
        blobs={name:read_pin(prior[name],pin["sha256"],pin["bytes"])
            for name,pin in baseline.items()}
        original_protocol=json.loads(read_pin(locations["_baseline_protocol"][0],
            p["baseline_protocol_sha256"]))
        previous=dict(receipt_bytes=blobs["receipt"],receipt_sha256=baseline["receipt"]["sha256"],
            ledger_bytes=blobs["ledger"],ledger_sha256=baseline["ledger"]["sha256"])
        expected=modules["cell_owned_prior"].expected_launch(original_protocol,
            p["baseline_protocol_sha256"],bound_profile,p["baseline_request_sha256"])
        prior_binding=modules["cell_owned_prior"].bind_owned(blobs["launch"],
            baseline["launch"]["sha256"],blobs["status"],baseline["status"]["sha256"],
            blobs["archive"],blobs["summary"],expected,previous)
        checked=json.loads(blobs["receipt"])
        if (checked["preflight_qualified"] is not True
                or checked["full_six_score_bit_parity_passes"]!=160
                or checked["fixed_b_exact_DPs_completed"]!=160):
            raise ValueError("original all160 successful numerical preflight required")
        sources["prior_binding"]=prior_binding;sources["execution_profile"]=bound_profile
        staging=config["staging_receipt"]
        raw=read_pin(staging["path"],staging["sha256"],staging["bytes"])
        record=json.loads(raw)
        if record["origin"]!=origin or record["work"]["member_writes"]!=178:
            raise ValueError("original same-process complete staging receipt")
        with (out/"STAGING_RECEIPT.json").open("xb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        modules["cell_io"].sync(out/"STAGING_RECEIPT.json")
        sources["staging_receipt"]={k:staging[k] for k in ("bytes","sha256")}
        sources["transport"]=authority.verify_input_objects(Path(config["objects"]),p["transport"])
        manifest=json.loads(read_pin(ROOT/"INPUT_MEMBERS.json",p["input_members_sha256"]))
        pins={row["path"]:row for row in manifest["files"]}
        def data(relative):
            pin=pins[relative]
            raw=read_pin(Path(config["data"])/relative,pin["sha256"],pin["bytes"])
            work["original_input_bytes_read"]=work.get("original_input_bytes_read",0)+len(raw)
            budget();return json.loads(raw)
        original,bank=data("ORIGINAL_PROTOCOL.json"),data("bank/RESULT.json")
        if original["fit_ids"]!=[11,23,37,53,71] or p["fits"]!=[37,53,71]:
            raise ValueError("fixed original case and positive-control family")
        adapter=modules["original_adapter"]
        members,member_manifest=adapter.archive_members(blobs["archive"],baseline["archive"],work,budget)
        if member_manifest!=p["original_member_manifest"]:
            raise ValueError("original complete member manifest identity")
        for specs in p["member_layout"].values():
            for spec in specs.values():
                if adapter.pin(members[spec["path"]])!={k:spec[k] for k in ("bytes","sha256")}:
                    raise ValueError("original independently read member identity")
        sources["original_member_manifest"]=member_manifest
        reconstruction_sources={key:p["research_dependencies"][name]["sha256"] for key,name in (
            ("audit","necessary_dual"),("minimum_hit","minimum_hit"),("support","optimal_support"),
            ("policy_cell","policy_cell"),("exact_graph","exact_dag_certificate"),("dual","safe_q"))}
        for fit in p["fits"]:
            stage="FIT_"+str(fit);budget()
            parent_work=work.setdefault(str(fit),{})
            score_pin=p["score_archives"][str(fit)]
            parent,worlds=modules["cached_family"].load_family(fit,Path(config["data"]),
                authority.inside(config["score_root"],score_pin["path"]),score_pin,
                p["target_archive_sha256"][str(fit)],original,bank,modules,parent_work,budget)
            names={key:spec["path"] for key,spec in p["member_layout"][str(fit)].items()}
            result=adapter.audit_parent(fit,parent,worlds,members,names,
                p["expected_parents"][str(fit)],checked["parents"][str(fit)],reconstruction_sources,
                p["baseline_protocol_sha256"],parent_work,budget,positive_control=(fit==53))
            result.update(original_model_sha256=original["fits"][str(fit)]["model"]["sha256"],
                original_hidden_sha256=original["fits"][str(fit)]["hidden"]["sha256"],
                original_score_archive_sha256=score_pin["sha256"],
                owned_driver_source_closure_authenticated=True,
                original_owned_terminal_authenticated=True,
                numerical_capsule_authenticated=True,
                original_work=dict(modules["value_graph"].WORK),work=parent_work)
            results[str(fit)]=result;write(out/("FIT_"+str(fit)+".json"),result)
            budget()
        authority.authenticate(ROOT,Path(config["pinned"]),p)
        final,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        if not authority.same_runtime(capsule,final):
            raise ValueError("original numerical capsule changed")
        if any(modules["value_graph"].WORK.get(name,0) for name in
               ("hidden_forward_calls","readout_forward_calls","own_graphs","own_optimal_DPs","complete_policy_DPs")):
            raise ValueError("unexpected neural/graph work in zero-forward diagnosis")
        budget();completion="NORMAL_COMPLETION"
    except BaseException:
        error=traceback.format_exc()
    current=out.stat()
    if [current.st_dev,current.st_ino]!=identity:
        raise RuntimeError("owned diagnosis directory changed")
    # No parent process was created. Diagnostic records do not masquerade as QP attempts.
    ledger=dict(study_identity=study,job_index=1,parents=[],
        diagnostic_parents=[dict(fit=f,status=results.get(str(f),{}).get("status","NOT_COMPLETED"))
            for f in p["fits"]],no_child_phases=True,no_continuation=True)
    ledger_pin=write(out/"ATTEMPT_LEDGER.json",ledger)
    receipt=dict(schema="hepta-original-necessary-dual-job-v1",study_identity=study,job_index=1,
        protocol_sha256=protocol_sha256,completion=completion,stage=stage,error=error,
        attempt_ledger_sha256=ledger_pin["sha256"],sources=sources,results=results,work=work,
        original_work=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        expected_model_forwards=0,gradients=0,optimizer_calls=0,parameter_writes=0,
        new_worlds=0,production_promotions=0,
        cost_before_packaging=dict(cpu=authority.process_cpu(),wall=time.monotonic()-origin["monotonic"]))
    receipt_pin=write(out/"JOB_RECEIPT.json",receipt)
    if "cell_archive" not in modules:
        raise RuntimeError("no authenticated artifact module after source failure")
    envelope=dict(output=str(out),output_identity=identity,completion=completion,
        receipt=receipt_pin,ledger=ledger_pin,study_identity=study,job_index=1)
    delivered=modules["cell_archive"].package(envelope,Path(config["artifacts"]),origin,authority.process_cpu)
    budget()
    delivered["diagnosis_budget"]=dict(cpu_seconds=120,wall_seconds=150,
        qualification_requires_original_owned_final_cost_within_these_bounds=True)
    return delivered
