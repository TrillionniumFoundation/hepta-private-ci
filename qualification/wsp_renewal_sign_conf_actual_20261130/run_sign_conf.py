"""Two new terminal interventions on authenticated original Bank caches."""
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


def persist_world(out,fit,index,row,prefix,modules,work):
    arrays={};row["completed_prefix"]={}
    if "certificate" in prefix:row["certificate"]=prefix["certificate"]
    for name in ("SIGN","CONF"):
        if name in prefix:
            row["completed_prefix"][name]=prefix[name]["report"]
            for key,value in prefix[name]["detail"].items():arrays[name+"/"+key]=value
    if arrays:
        work["prefix_array_writes_attempted"]=work.get("prefix_array_writes_attempted",0)+1
        ap=modules["data_contract"].save_arrays(out/(str(fit)+"_"+str(index)+".npz"),**arrays)
        modules["cell_io"].sync(ap["path"])
        row["raw_prefix"]={k:ap[k] for k in ("bytes","sha256")}
        work["prefix_array_writes_completed"]=work.get("prefix_array_writes_completed",0)+1
    row["work_prefix"]=dict(work)
    write(out/(str(fit)+"_"+str(index)+".json"),row)


def execute(config,origin,protocol_sha256):
    p=json.loads(read_pin(ROOT/"DRIVER_PROTOCOL.json",protocol_sha256))
    if p["status"]!="FROZEN_FOR_ONE_STUDY" or p["baseline_artifacts"] is None:
        raise ValueError("SIGN/CONF diagnosis remains DRAFT; no real inputs")
    if type(config["job_index"]) is not int or config["job_index"]!=1 or config.get("previous") is not None:
        raise ValueError("one separately identified SIGN/CONF job; no continuation")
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
            raise TimeoutError("complete SIGN/CONF diagnosis120CPU/150wall limit")
    def alarm(_signum,_frame):raise TimeoutError("original SIGN/CONF150wall deadline")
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
        if original["fit_ids"]!=p["fits"] or p["fits"]!=[11,23,37,53,71]:
            raise ValueError("original all-parent family")
        public=json.loads(read_pin(locations["_bank_public"][0],p["bank_public_sha256"]))
        public_rows={row["fit"]:row["private_evidence"] for row in public["rows"]}
        if (public["source"]["original_result_sha256"]!=pins["bank/RESULT.json"]["sha256"]
                or public["source"]["original_result_bytes"]!=pins["bank/RESULT.json"]["bytes"]):
            raise ValueError("original public Bank provenance differs")
        for fit in p["fits"]:
            stage="FIT_"+str(fit);budget()
            parent_work=work.setdefault(str(fit),{})
            parent_work["gen_input_reader_calls_attempted"]=1
            base,items=modules["study_io"].gen_items(original,Path(config["data"])/"inputs",fit)
            parent_work["gen_input_reader_calls_completed"]=1
            if len(items)!=32:raise ValueError("complete original32-world parent required")
            cache=p["bank_bundles"][str(fit)];known=public_rows[fit]
            if (cache["scores"]["sha256"]!=known["scores_npz_sha256"]
                    or cache["actions"]["sha256"]!=known["actions_occupancy_npz_sha256"]
                    or cache["reports"]["sha256"]!=known["world_reports_sha256"]
                    or cache["reports"]["bytes"]!=known["world_reports_bytes"]):
                raise ValueError("frozen public cache/report provenance differs")
            bundle=modules["bank_bundle"].load(config["bank_root"],cache,
                bank["parents"][str(fit)],items,parent_work,budget)
            result=dict(fit=fit,status="INCOMPLETE",worlds=[],
                original_model_sha256=original["fits"][str(fit)]["model"]["sha256"],
                original_hidden_sha256=original["fits"][str(fit)]["hidden"]["sha256"],
                bank_files=cache,work=parent_work)
            results[str(fit)]=result
            for item in items:
                budget();index=item["world_index"];stage="FIT_"+str(fit)+"_WORLD_"+str(index)
                prefix={};stored=bundle[index]
                row=dict(world_index=index,graph_sha256=item["graph_pin"]["sha256"],status="INCOMPLETE")
                result["worlds"].append(row)
                try:
                    report,_=modules["score_decomposition"].evaluate(item["graph"],
                        stored["scores"]["KEEP"],stored["scores"]["FULL"],stored["saved"],
                        modules["value_graph"],modules["exact_dag_certificate"],parent_work,prefix,budget)
                    row.update(report,status="COMPLETE",source_authority=True)
                finally:
                    persist_world(out,fit,index,row,prefix,modules,parent_work)
            result["status"]="SIGN_CONF_COMPLETE"
            result["contrasts"]={}
            for key in result["worlds"][0]["utility_contrasts"]:
                values=[row["utility_contrasts"][key] for row in result["worlds"]]
                result["contrasts"][key]=dict(mean=float(modules["bank_bundle"].np.mean(values)),minimum=min(values),maximum=max(values))
            result["original_generation_gate_diagnostic"]={}
            for arm in ("SIGN","CONF"):
                values=[row["reports"][arm]["utility"]-row["reports"]["KEEP"]["utility"] for row in result["worlds"]]
                mean=float(modules["bank_bundle"].np.mean(values))
                result["original_generation_gate_diagnostic"][arm]=dict(mean=mean,worst=min(values),
                    passed=mean>original["mean_improvement_threshold"] and min(values)>=-original["maximum_selection_world_loss"],
                    weight_edit=False,adoption=False)
            write(out/("FIT_"+str(fit)+".json"),result);budget()
        authority.authenticate(ROOT,Path(config["pinned"]),p)
        final,mode=authority.numeric_profile(modules,Path(config["data"])/"numeric/mxcsr.so",p["mxcsr_sha256"])
        if not authority.same_runtime(capsule,final):
            raise ValueError("original numerical capsule changed")
        if (modules["value_graph"].WORK["complete_policy_DPs"]!=320 or any(
                modules["value_graph"].WORK.get(name,0) for name in
                ("hidden_forward_calls","readout_forward_calls","own_graphs","own_optimal_DPs"))):
            raise ValueError("two new policy DPs per world and zero inference required")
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
    receipt=dict(schema="hepta-original-gen-sign-confidence-job-v1",study_identity=study,job_index=1,
        protocol_sha256=protocol_sha256,completion=completion,stage=stage,error=error,
        attempt_ledger_sha256=ledger_pin["sha256"],sources=sources,results=results,work=work,
        original_work=dict(modules["value_graph"].WORK) if "value_graph" in modules else None,
        expected_model_forwards=0,expected_new_policy_DPs=320,expected_new_occupancy_passes=320,
        expected_exact_graph_validations=160,expected_exact_policy_DPs=0,
        gradients=0,optimizer_calls=0,parameter_writes=0,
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

