"""One owned, zero-entropy seal of the already selected two-parent cohort."""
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
    with Path(path).open("rb") as stream:raw=stream.read(CAP+1)
    if len(raw)>CAP or pin(raw)["sha256"]!=expected or (size is not None and len(raw)!=size):
        raise ValueError("complete source/input identity differs")
    return raw


def raw_save(path,raw):
    if len(raw)>CAP:raise ValueError("bounded owned record")
    with Path(path).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)


def save(path,value):
    return raw_save(path,json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n")


def execute(config,origin,protocol_sha256):
    p=json.loads(read_pin(ROOT/"DRIVER_PROTOCOL.json",protocol_sha256))
    if p["status"]!="FROZEN_FOR_ONE_STUDY" or p["baseline_artifacts"] is None:
        raise ValueError("cohort seal remains DRAFT; no real inputs")
    if type(config["job_index"]) is not int or config["job_index"]!=1 or config.get("previous") is not None:
        raise ValueError("one cohort seal, no continuation or automatic retry")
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
    completion,error,stage="FAILED_OR_UNKNOWN",None,"SOURCE_PROFILE_AND_PRIOR"
    mode=lambda:None
    def budget():
        mode()
        if authority.process_cpu()>120 or time.monotonic()-origin["monotonic"]>150:
            raise TimeoutError("whole cohort seal120CPU/150wall limit")
    def alarm(_signum,_frame):raise TimeoutError("whole cohort seal150wall deadline")
    try:
        locations=authority.authenticate(ROOT,Path(config["pinned"]),p)
        modules=authority.import_verified(locations);budget()
        capsule,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        profile=modules["cell_profile"].verify(p["execution_profile"],Path(config["profile_receipt"]),
            capsule,authority.same_runtime)
        if resource.getrlimit(resource.RLIMIT_FSIZE)!=(CAP,CAP):raise ValueError("original file profile differs")
        resource.setrlimit(resource.RLIMIT_CPU,(125,125));signal.signal(signal.SIGALRM,alarm)
        signal.setitimer(signal.ITIMER_REAL,max(.001,150-(time.monotonic()-origin["monotonic"])))
        cohort=modules["upper_cohort"]
        contract=cohort.decode(read_pin(locations["_cohort_contract"][0],p["cohort_contract_sha256"]))
        baseline=p["baseline_artifacts"]
        blobs={key:read_pin(config["baseline"][key],item["sha256"],item["bytes"]) for key,item in baseline.items()}
        previous_protocol=cohort.decode(read_pin(locations["_baseline_protocol"][0],p["baseline_protocol_sha256"]))
        expected=modules["cell_owned_prior"].expected_launch(previous_protocol,p["baseline_protocol_sha256"],
            profile,p["baseline_request_sha256"])
        previous=dict(receipt_bytes=blobs["receipt"],receipt_sha256=baseline["receipt"]["sha256"],
            ledger_bytes=blobs["ledger"],ledger_sha256=baseline["ledger"]["sha256"])
        sources["original_q_owner"]=modules["cell_owned_prior"].bind_owned(blobs["launch"],baseline["launch"]["sha256"],
            blobs["status"],baseline["status"]["sha256"],blobs["archive"],blobs["summary"],expected,previous)
        checked=cohort.decode(blobs["receipt"])
        if (checked["protocol_sha256"]!=p["baseline_protocol_sha256"] or checked["preflight_qualified"] is not True
                or checked["full_six_score_bit_parity_passes"]!=160 or checked["fixed_b_exact_DPs_completed"]!=160):
            raise ValueError("original completed all160 qualification required")
        sources["execution_profile"]=profile;sources["numeric_capsule"]=capsule
        staging=config["staging_receipt"];raw=read_pin(staging["path"],staging["sha256"],staging["bytes"])
        staged=cohort.decode(raw)
        if staged["origin"]!=origin or staged["work"]["member_writes"]!=178:
            raise ValueError("same-process full staging required")
        sources["staging_receipt"]=raw_save(out/"STAGING_RECEIPT.json",raw)
        sources["transport"]=authority.verify_input_objects(Path(config["objects"]),p["transport"])
        manifest=cohort.decode(read_pin(ROOT/"INPUT_MEMBERS.json",p["input_members_sha256"]))
        pins={row["path"]:row for row in manifest["files"]}
        def data(relative):
            item=pins[relative]
            value=read_pin(Path(config["data"])/relative,item["sha256"],item["bytes"])
            work["staged_input_bytes_read"]=work.get("staged_input_bytes_read",0)+len(value)
            budget();return value
        original_raw=data("ORIGINAL_PROTOCOL.json")
        if pin(original_raw)["sha256"]!=contract["original_protocol_sha256"]:
            raise ValueError("original protocol identity differs")
        original=cohort.decode(original_raw)
        if original["fit_ids"]!=[11,23,37,53,71] or contract["fits"]!=[11,23]:
            raise ValueError("fixed complete parent family")
        costpins=contract["construction_cost_sources"]
        if costpins["q_original_receipt"]!=baseline["receipt"] or costpins["q_original_owner"]!=baseline["status"]:
            raise ValueError("original Q construction provenance differs")
        bp=cohort.decode(read_pin(config["bp_result"],**dict(expected=costpins["bp_original_result"]["sha256"],
            size=costpins["bp_original_result"]["bytes"])))
        bp_summary=cohort.decode(read_pin(locations["_bp_summary"][0],costpins["bp_public_summary_sha256"]))
        if (bp["schema"]!="hepta-renewal-confirmation-bp-generation-v1" or bp["execution_protocol_sha256"]!=p["bp_protocol_sha256"]
                or bp["frozen_budget_sha256"]!=p["bp_budget_sha256"] or set(bp["parents"])!={"11","23","37","53","71"}):
            raise ValueError("original BP completed source/parent family differs")
        for fit,record in bp["parents"].items():
            child=record["child_result"];public=bp_summary["parents"][fit]
            if (record["returncode"]!=0 or record["timeout"] is not False or record["retries"]!=0
                    or record["admitted"] is not False or record["routing"]!="KEEP" or child["status"]!="PHASE_COMPLETED"
                    or child["raw_candidate"]["model_sha256"]!=public["raw_model_sha256"]
                    or child["raw_candidate"]["head_sha256"]!=public["raw_head_sha256"]
                    or child["phase_cpu_seconds"]!=public["phase_cpu_seconds"]
                    or record["child_process_cpu_seconds"]!=public["process_cpu_seconds"]):
                raise ValueError("original BP raw head, rejection or cost identity differs")
        stage="AUTHENTICATE_FIXED_SIX_MODELS";raw_models={};specs={};q_costs={}
        with zipfile.ZipFile(io.BytesIO(blobs["archive"])) as archive:
            for case in contract["cases"]:
                fit=case["fit"];key=str(fit);old=checked["parents"][key];candidate=old["raw_result"]["candidate"]
                if (old["phase_qualified"] is not True or old["raw_result"]["status"]!="FIXED_B_CELL_AND_UPPER_ATTAINED"
                        or candidate["fixed_support_cell_qualified"] is not True or candidate["original_generation_quality_gate"] is not True
                        or candidate["model_sha256"]!=case["direct_model_sha256"] or candidate["head_sha256"]!=case["direct_head_sha256"]):
                    raise ValueError("original selected direct head differs")
                model_sha=original["fits"][key]["model"]["sha256"]
                matching=[name for name,item in pins.items() if item["sha256"]==model_sha]
                if len(matching)!=1:raise ValueError("unique original parent member required")
                parent=data(matching[0])
                with archive.open(key+"/CANDIDATE.model.json.gz") as stream:direct=stream.read((1<<20)+1)
                rawbp=read_pin(config["bp_models"][key],case["bp_raw_model_sha256"])
                bp_candidate=bp["parents"][key]["child_result"]["raw_candidate"]
                if bp_candidate["model_sha256"]!=case["bp_raw_model_sha256"] or bp_candidate["head_sha256"]!=case["bp_raw_head_sha256"]:
                    raise ValueError("preselected descriptive BP head differs")
                raw_models[fit]=dict(zip(cohort.ARMS,(parent,direct,rawbp)))
                specs[fit]=dict(zip(cohort.ARMS,(dict(sha256=model_sha,head_sha256=case["parent_head_sha256"]),
                    dict(sha256=case["direct_model_sha256"],head_sha256=case["direct_head_sha256"]),
                    dict(sha256=case["bp_raw_model_sha256"],head_sha256=case["bp_raw_head_sha256"]))))
                q_costs[key]=dict(process=old["process"],phase_body_cpu_seconds=old["raw_result"]["phase_body_cpu_seconds"],
                    phase_body_wall_seconds=old["raw_result"]["phase_body_wall_seconds"])
        report,heads=cohort.authenticate_heads(raw_models,specs,work.setdefault("heads",{}),budget)
        stage="AUTHENTICATE_SEEN_HISTORY"
        histories={name:read_pin(config[name],item["sha256"],item["bytes"]) for name,item in contract["history_pins"].items()}
        history,history_raw=cohort.history_union(histories["history"],histories["old_worlds"],
            contract["history_pins"],original["schedule_fields"],work.setdefault("history",{}),budget)
        history_pin=raw_save(out/"HISTORY_UNION.json",history_raw);budget()
        head_payload=b"";layout=[]
        for fit in cohort.FITS:
            raw_save(out/("PARENT_"+str(fit)+".model.json.gz"),raw_models[fit]["KEEP"])
            for arm in cohort.ARMS:
                raw=heads[fit][arm].tobytes();layout.append(dict(fit=fit,arm=arm,offset=len(head_payload),**pin(raw)))
                head_payload+=raw
        head_pin=raw_save(out/"HEADS.f64",head_payload)
        if read_pin(out/"HEADS.f64",head_pin["sha256"],head_pin["bytes"])!=head_payload:
            raise ValueError("saved complete head payload changed")
        result=dict(schema="hepta-fixed-upper-owned-cohort-seal-v1",pure_cohort=report,pure_history=history,
            complete_heads=head_pin,head_layout=layout,complete_history=history_pin,schedule_fields=original["schedule_fields"],
            original_q_costs=q_costs,original_bp_costs=dict(totals=bp_summary["totals"],
                whole_supervisor_child_usage=bp_summary["whole_supervisor_child_usage"],parents=bp_summary["parents"]),
            construction_cost_sources=costpins,sources=sources,protocol_sha256=protocol_sha256,
            expected_pin_sources_authenticated=True,original_cost_records_authenticated=True,
            entropy_draws=0,new_worlds=0,new_candidates=0,expected_model_forwards=0,expected_neural_gradients=0,
            scope="Preparation only; requires this job's original successful owned terminal. No fresh qualification or matched-actual-cost claim.")
        save(out/"COHORT_SEAL.json",result);budget()
        authority.authenticate(ROOT,Path(config["pinned"]),p)
        final,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        if not authority.same_runtime(capsule,final):raise ValueError("numeric profile changed")
        if any(modules["value_graph"].WORK.values()):raise ValueError("unexpected scientific computation in metadata-only seal")
        budget();completion="NORMAL_COMPLETION"
    except BaseException:error=traceback.format_exc()
    stat=out.stat()
    if [stat.st_dev,stat.st_ino]!=identity:raise RuntimeError("owned seal directory changed")
    ledger=save(out/"ATTEMPT_LEDGER.json",dict(study_identity=study,job_index=1,parents=[],
        no_child_phases=True,no_continuation=True,fixed_cohort=[11,23]))
    receipt=save(out/"JOB_RECEIPT.json",dict(schema="hepta-fixed-upper-cohort-job-v1",study_identity=study,
        job_index=1,protocol_sha256=protocol_sha256,completion=completion,stage=stage,error=error,work=work,
        attempt_ledger_sha256=ledger["sha256"],result=result,sources=sources,
        original_work=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        expected_model_forwards=0,entropy_draws=0,new_worlds=0,production_promotions=0,
        cost_before_packaging=dict(cpu=authority.process_cpu(),wall=time.monotonic()-origin["monotonic"])))
    if "cell_archive" not in modules:raise RuntimeError("no authenticated packaging after source failure")
    delivered=modules["cell_archive"].package(dict(output=str(out),output_identity=identity,completion=completion,
        receipt=receipt,ledger=ledger,study_identity=study,job_index=1),Path(config["artifacts"]),origin,authority.process_cpu)
    budget();delivered["diagnosis_budget"]=dict(cpu_seconds=120,wall_seconds=150,
        qualification_requires_original_owned_final_cost_within_these_bounds=True)
    return delivered
