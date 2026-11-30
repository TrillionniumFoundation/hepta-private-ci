"""Owned exact value-aware filtration of one authenticated prior fit53 certificate."""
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
    if p["status"]!="FROZEN_FOR_ONE_STUDY" or p["baseline_artifacts"] is None or p["necessity_artifacts"] is None or p["quantitative_artifacts"] is None:
        raise ValueError("loss-filtration diagnosis remains DRAFT; no real inputs")
    if type(config["job_index"]) is not int or config["job_index"]!=1 or config.get("previous") is not None:
        raise ValueError("one separately identified loss-filtration diagnostic job; no continuation")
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
            raise TimeoutError("complete loss-filtration diagnosis120CPU/150wall limit")
    def alarm(_signum,_frame):raise TimeoutError("original loss-filtration150wall deadline")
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
        blobs_by_job={};receipts={};prior_sources={}
        for name,protocol_key,config_key in (("baseline","_baseline_protocol","baseline"),
                                           ("necessity","_necessity_protocol","necessity_baseline"),
                                           ("quantitative","_quantitative_protocol","quantitative_baseline")):
            baseline=p[name+"_artifacts"];prior=config[config_key]
            blobs={key:read_pin(prior[key],pin["sha256"],pin["bytes"])
                for key,pin in baseline.items()}
            previous_protocol=json.loads(read_pin(locations[protocol_key][0],p[name+"_protocol_sha256"]))
            previous=dict(receipt_bytes=blobs["receipt"],receipt_sha256=baseline["receipt"]["sha256"],
                ledger_bytes=blobs["ledger"],ledger_sha256=baseline["ledger"]["sha256"])
            expected=modules["cell_owned_prior"].expected_launch(previous_protocol,
                p[name+"_protocol_sha256"],bound_profile,p[name+"_request_sha256"])
            prior_sources[name]=modules["cell_owned_prior"].bind_owned(blobs["launch"],
                baseline["launch"]["sha256"],blobs["status"],baseline["status"]["sha256"],
                blobs["archive"],blobs["summary"],expected,previous)
            receipts[name]=json.loads(blobs["receipt"]);blobs_by_job[name]=blobs
            if receipts[name]["protocol_sha256"]!=p[name+"_protocol_sha256"]:
                raise ValueError("original complete protocol receipt differs")
            if name in ("necessity","quantitative") and (prior_sources[name]["scientific_cpu_seconds"]>120
                    or prior_sources[name]["scientific_wall_seconds"]>150):
                raise ValueError("original necessary diagnosis narrow external cost failed")
        checked=receipts["baseline"];necessary=receipts["necessity"]
        if (checked["preflight_qualified"] is not True or checked["full_six_score_bit_parity_passes"]!=160
                or checked["fixed_b_exact_DPs_completed"]!=160):
            raise ValueError("original successful all160 qualification required")
        if (necessary["schema"]!="hepta-original-necessary-dual-job-v1"
                or necessary["completion"]!="NORMAL_COMPLETION"
                or set(necessary["results"])!={"37","53","71"}
                or any(necessary["original_work"].values())):
            raise ValueError("original completed zero-forward necessity diagnosis required")
        quantitative=receipts["quantitative"]
        if (quantitative["schema"]!="hepta-saved-quantitative-regret-job-v1"
                or quantitative["completion"]!="NORMAL_COMPLETION"
                or set(quantitative["results"])!={"53"}
                or any(quantitative["original_work"].values())):
            raise ValueError("original completed zero-forward quantitative result required")
        sources["prior_bindings"]=prior_sources;sources["execution_profile"]=bound_profile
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
        original=data("ORIGINAL_PROTOCOL.json")
        if original["fit_ids"]!=[11,23,37,53,71] or p["fits"]!=[53]:
            raise ValueError("fixed original cases and positive control")
        saved_summary=json.loads(read_pin(locations["_necessity_summary"][0],p["necessity_summary_sha256"]))
        if (saved_summary["protocol_sha256"]!=p["necessity_protocol_sha256"]
                or saved_summary["original_complete_receipt"]!=p["necessity_artifacts"]["receipt"]
                or saved_summary["original_archive"]!=p["necessity_artifacts"]["archive"]):
            raise ValueError("frozen public aggregate and actual original artifacts differ")
        adapter=modules["original_adapter"];archives={}
        for name in ("baseline","necessity","quantitative"):
            members,member_manifest=adapter.archive_members(blobs_by_job[name]["archive"],
                p[name+"_artifacts"]["archive"],work.setdefault(name+"_archive",{}),budget)
            if member_manifest!=p[name+"_member_manifest"]:
                raise ValueError("complete original member manifest identity")
            archives[name]=members
        for fit in p["fits"]:
            stage="FIT_"+str(fit);budget();pw=work.setdefault(str(fit),{})
            modules["ray_saved"].count(pw,budget,"original_gen_reader_calls_attempted")
            base,items=modules["study_io"].gen_items(original,Path(config["data"])/"inputs",fit)
            modules["ray_saved"].count(pw,budget,"original_gen_reader_calls_completed")
            parent=modules["data_contract"].head(base)
            if len(items)!=32 or len({item["world_index"] for item in items})!=32:
                raise ValueError("original complete32 hidden slices")
            hidden={item["world_index"]:item["H"] for item in items}
            names={key:spec["path"] for key,spec in p["member_layout"][str(fit)].items()}
            result=modules["loss_saved"].audit_saved(fit,parent,hidden,archives["baseline"],names,
                checked["parents"][str(fit)],archives["necessity"]["FIT_"+str(fit)+".json"],
                necessary["results"][str(fit)],saved_summary["parents"][str(fit)],
                p["baseline_protocol_sha256"],archives["quantitative"]["FIT_53.json"],
                quantitative["results"]["53"],p["quantitative_fit"],pw,budget)
            result.update(original_model_sha256=original["fits"][str(fit)]["model"]["sha256"],
                original_hidden_sha256=original["fits"][str(fit)]["hidden"]["sha256"],
                original_owned_source_and_necessity_receipts_authenticated=True,
                original_quantitative_owner_authenticated=True,
                numerical_capsule_authenticated=True,owned_source_closure_authenticated=True,
                original_work=dict(modules["value_graph"].WORK),work=pw)
            results[str(fit)]=result;write(out/("FIT_"+str(fit)+".json"),result);budget()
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
    receipt=dict(schema="hepta-saved-loss-filtration-job-v1",study_identity=study,job_index=1,
        protocol_sha256=protocol_sha256,completion=completion,stage=stage,error=error,
        attempt_ledger_sha256=ledger_pin["sha256"],sources=sources,results=results,work=work,
        original_work=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        expected_model_forwards=0,expected_new_Bellman_DPs=0,expected_new_minimum_hit_DPs=0,
        expected_neural_gradients=0,expected_numeric_optimizer_calls=0,parameter_writes=0,
        new_worlds=0,production_promotions=0,exact_loss_cutoff_filtration=True,
        multiplier_ray_scaling_exact=True,ordered_F64_value_bound=False,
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
