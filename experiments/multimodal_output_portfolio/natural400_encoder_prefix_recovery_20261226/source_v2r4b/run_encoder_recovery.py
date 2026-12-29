"""One root-authorized encoder continuation; no replay, target access or phase chaining."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import resource
import shutil
import sys
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"vendor_encoder_v3"))
sys.path.insert(0,str(HERE))
from fresh_io import canonical, parse, stable, write, Output
from range_encode_common import PublicReader
from erp_words import need, identity
from erp_prior import admit_fixed, expand_prefix, copy_public_inputs
from erp_support import source_originals, preserve, usage, Phases

COMMIT = re.compile(r"[0-9a-f]{40}\Z")

def main():
    parser = argparse.ArgumentParser()
    for name in ("source-manifest","commit","publication","inputs","inputs-sha256"):
        parser.add_argument("--"+name,required=True)
    args = parser.parse_args()
    originals = source_originals(HERE,args.source_manifest)
    plan = parse(originals["PLAN_FIXED.json"])
    fixed = parse(originals["PRIOR_FIXED.json"])
    contract = parse(originals["SHARED_STORAGE_CONTRACT.json"])
    need(plan["schema"] == "natural400.encoder-prefix-recovery.plan.v1"
         and str(HERE) == plan["source_root"] and sys.flags.isolated and sys.dont_write_bytecode
         and sys.flags.no_user_site and COMMIT.fullmatch(args.commit) is not None,
         "Frozen isolated bytecode-disabled independent recovery entry")
    need(args.publication == plan["publication"] and args.inputs == plan["input_binding"],
         "Only this producer's explicit root authorization and actual input")
    outroot = Path(plan["output"])
    need(outroot.is_absolute() and outroot.resolve() == outroot
         and outroot.parent == Path(plan["workspace"]) and outroot.parent.is_dir(),
         "One new owned recovery output")
    need(shutil.disk_usage(outroot.parent).free >= plan["free_bytes"],
         "Preserve all new bytes and the complete archive within fixed free space")
    os.umask(0o077)
    output = Output(outroot,plan["work_seconds"],plan["output_bytes"])
    phases = Phases()
    job = os.environ.get("HEPTA_RUNTIME_JOB_ID")
    primary = None;errors=[];store=None;encoded=None;proof=None;archive=None
    pubraw = inputs_raw = None;source_identity=None;storage_gate=None
    def error(stage,value):
        row={"stage":stage,"type":type(value).__name__,"message":str(value)}
        errors.append(row)
        try:sys.stderr.write(canonical(row).decode());sys.stderr.flush()
        except BaseException:pass
    def save_sources():
        for name,body in originals.items():output.put("source/"+name,body)
    try:
        phases.call("source_original_copy",save_sources)
        pubraw = stable(args.publication,262144)
        output.put("ROOT_ACTUAL_PUBLICATION.original.json",pubraw)
        pub = parse(pubraw)
        need(pub.get("schema") == "natural400.encoder-prefix-recovery.root-publication.v1"
             and pub.get("actual_source_commit") == args.commit
             and pub.get("source_manifest_sha256") == args.source_manifest
             and pub.get("all_source_bytes_verified") is True
             and pub.get("execution_authorized") is True
             and pub.get("host") == "desktop" and pub.get("role") == "recover_encoder_saved_prefix"
             and pub.get("output") == str(outroot)
             and pub.get("normal_h_idempotency_key") == plan["normal_h_idempotency_key"]
             and pub.get("input_binding_sha256") == args.inputs_sha256
             and pub.get("original_failed_normal_job_id") == fixed["normal_job"]
             and pub.get("same_original_cohort_accepted_by_root") is True
             and pub.get("model_and_environment_complete_accepted_by_root") is True
             and pub.get("actual_group_qualification_complete_accepted_by_root") is True
             and pub.get("new_operation_counts") == {"processor":34,"model_forward":34,"pooling":35}
             and not pub.get("source_only_template",False),
             "Actual source review, complete predecessors and this one-run authority")
        inputs_raw = stable(args.inputs,2*1024**2)
        output.put("INPUT_BINDING.original.json",inputs_raw)
        need(sha256(inputs_raw).hexdigest() == args.inputs_sha256,
             "Exact root-frozen recovery input binding")
        inputs = parse(inputs_raw)
        need(type(inputs) is dict and set(inputs) == {"schema","prior_fixed_sha256",
             "original_input_binding_sha256","group_qualification"}
             and inputs["schema"] == "natural400.encoder-prefix-recovery.inputs.v1"
             and inputs["prior_fixed_sha256"] == sha256(originals["PRIOR_FIXED.json"]).hexdigest()
             and inputs["original_input_binding_sha256"] == plan["original_input_binding_sha256"],
             "No new rows, private target root or alternate old prefix")
        need(type(job) is str and bool(job)
             and not [k for k in os.environ if k.startswith("HEPTA_") and k!="HEPTA_RUNTIME_JOB_ID"],
             "Preserve the one normally inherited job identity")
        affinity=sorted(os.sched_getaffinity(0));need(bool(affinity),"Available CPU")
        os.sched_setaffinity(0,{affinity[0]})
        if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
        requested={"CPU":(plan["cpu_seconds"],plan["cpu_seconds"]+30),
                   "AS":(plan["memory_bytes"],)*2,"FSIZE":(plan["archive_bytes"],)*2,
                   "NOFILE":(128,128),"CORE":(0,0)}
        actual={}
        for name,wanted in requested.items():
            resource.setrlimit(getattr(resource,"RLIMIT_"+name),wanted)
            actual[name]=list(resource.getrlimit(getattr(resource,"RLIMIT_"+name)))
            need(actual[name]==list(wanted),"Actual resource-limit readback")
        for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
                    "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","RAYON_NUM_THREADS"):
            os.environ[key]="1"
        source_identity={"actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest,
            "input_binding_sha256":args.inputs_sha256,"normal_job":job,
            "original_failed_source_commit":fixed["source_commit"],
            "original_failed_source_manifest_sha256":fixed["source_manifest_sha256"],
            "original_failed_normal_job":fixed["normal_job"]}
        output.json("ADMISSION.json",{"role":"recover_encoder_saved_prefix",**source_identity,
            "publication_sha256":sha256(pubraw).hexdigest(),"requested_plan":plan,
            "requested_rlimits":{k:list(v) for k,v in requested.items()},"actual_rlimits":actual,
            "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
            "old_failed_status_not_changed":True,"target_reads":0,
            "root_authority_is_not_cryptographic_attestation":True})
        from erp_storage_gate import admit
        storage_gate=phases.call("actual_pure10_storage_admission",admit,
                                inputs["group_qualification"],contract,originals,output)
        admitted=phases.call("original_failed_prefix_and_readonly_audit",admit_fixed,
                            fixed,originals,output)
        reader=PublicReader(output)
        vendor={name.split("/",1)[1]:body for name,body in originals.items()
                if name.startswith("vendor_encoder_v3/")}
        from range_encoder_assets import environment,model
        api,lock=phases.call("actual_environment_admission",environment,
                            admitted["inputs"]["environment"],vendor,reader,output)
        modelroot=phases.call("actual_complete_model_authority",model,
                             admitted["inputs"]["model"],vendor,reader,output)
        # Only now may the exact legacy reader import NumPy; no model is invoked.
        prior=phases.call("legacy_full_prefix_expansion",expand_prefix,
                          fixed,admitted,HERE/"vendor_encoder_v3",output)
        observed,observed_desc,cohort=phases.call("copy_original_public_cohort",copy_public_inputs,admitted,output)
        output.json("ALL_PUBLIC_INPUTS_READY.json",{"complete_rows":16,"public_payloads":64,
            "observed_manifest":observed_desc,"cohort":cohort,
            "original_input_binding_sha256":inputs["original_input_binding_sha256"],
            "original_normal_job":fixed["normal_job"],"original_status":"FAILED",
            "old_stage_counts":fixed["expected_counts"],"old_pairs":29,
            "old_hook_delta_missing_for_thirtieth_forward":True,
            "new_model_forwards_so_far":0,"target_reads":0})
        from n4_retention import Store
        store=Store(outroot/"returns",pure_profile=contract["pure_profile"],
                    seconds=plan["work_seconds"],raw_cap=plan["return_raw_bytes"])
        store.deadline=min(store.deadline,output.deadline)
        store.capture("fresh_encoder_observed_manifest",observed)
        store.capture("recovery_actual_prior_and_storage_identity",{
            "original_failed_archive":fixed["archive"],"original_failed_frames":fixed["frames"],
            "original_failed_normal_job":fixed["normal_job"],"storage_qualification":storage_gate})
        from erp_encode import run
        encoded=phases.call("one_pending_pool_and_fixed_34_forward_suffix",run,prior,fixed,
                            observed,observed_desc["sha256"],modelroot,api,lock,
                            output=output,store=store,source_identity=source_identity)
        output.json("ENCODER_RETURN.original.json",encoded)
        close=phases.call("group_store_close_and_readback",store.close)
        output.json("GROUP_CLOSE_RETURN.original.json",close)
        from erp_success import read_success
        proof=phases.call("complete_cross_producer_readback",read_success,
                         outroot,encoded,prior,fixed,observed,output.check)
        output.json("SAVED_RETURN_READBACK.json",proof)
        need(proof["passed"] is True,"Complete cross-producer original-byte readback")
        output.json("RESULT.json",{"schema":"natural400.encoder-prefix-recovery.result.v1",
            "status":"PASSED",**source_identity,"result":encoded,
            "storage_qualification":storage_gate,"saved_readback_complete":True,
            "old_original_status":"FAILED","new_processor_calls":34,
            "new_model_forward_calls":34,"new_pooling_calls":35,
            "old_pairs_copied_exactly":29,"combined_actual_foundation_forwards":64,
            "cross_producer_named_returns":257,"whole_dataset_hook_counts_fully_observed":False,
            "target_reads":0,"model_parameters_trained":False,"old_failed_success_relabelled":False,
            "outer_archive_and_normal_success_separately_required":True})
    except BaseException as caught:
        primary={"type":type(caught).__name__,"message":str(caught),"traceback":traceback.format_exc()}
        try:output.json("FAILURE.json",primary)
        except BaseException as other:error("failure_retention",other)
        try:sys.stderr.write(primary["traceback"]+"\n");sys.stderr.flush()
        except BaseException as other:error("failure_stderr",other)
    finally:
        if store is not None:
            if not store.close_attempted:
                try:
                    close=store.close()
                    output.json("GROUP_CLOSE_AFTER_FAILURE.original.json",close)
                except BaseException as other:error("return_store_close",other)
            elif store.close_error is not None:
                error("original_group_close_failure",store.close_error)
            try:
                output.json("ACTUAL_STORAGE_PREFIX.json",{
                    "frontier":store.writer.frontier(),"close_report":store.close_report,
                    "close_error":None if store.close_error is None else
                        {"type":type(store.close_error).__name__,"message":str(store.close_error)},
                    "captures_attempted":store.capture_sequence,"captures_recorded":store.captures_recorded,
                    "captures_durable":store.captures_retained,"events_recorded":store.events_recorded,
                    "events_durable":store.events_durable,"storage_timing":store.timing_report(),
                    "recorded_is_not_durable":True,"abrupt_kill_counts_not_observed":None})
            except BaseException as other:error("storage_prefix",other)
        try:
            after={name:identity(stable(HERE/name,1024**2)) for name in originals}
            same=after=={name:identity(body) for name,body in originals.items()}
            output.json("SOURCE_AFTER.json",{"same":same,"files":after})
            need(same,"Frozen recovery source changed")
        except BaseException as other:error("source_after",other)
        try:
            wanted={"publication":pubraw,"inputs":inputs_raw}
            observed_inputs={}
            for label,path in (("publication",args.publication),("inputs",args.inputs)):
                body=stable(path,2*1024**2)
                observed_inputs[label]=identity(body)
                if wanted[label] is not None:need(body==wanted[label],"Actual input/authority changed")
            output.json("INPUT_AFTER.json",{"same":True,"files":observed_inputs})
        except BaseException as other:error("input_after",other)
        try:need(os.environ.get("HEPTA_RUNTIME_JOB_ID")==job,"Normal job identity changed")
        except BaseException as other:error("normal_job_after",other)
        try:output.json("ACTUAL_RESOURCE_USAGE.json",phases.report())
        except BaseException as other:error("resource_usage_retention",other)
        try:
            output.finish("PASSED" if primary is None and not errors else "FAILED",
                None if primary is None and not errors else {"primary":primary,"finalization_errors":list(errors)})
        except BaseException as other:error("phase_finalization",other)
        try:archive=preserve(outroot,plan,primary,errors)
        except BaseException as other:error("full_prefix_archive",other)
    passed=primary is None and not errors and proof is not None and proof.get("passed") is True
    passed=passed and archive is not None and archive.get("preservation_passed") is True
    receipt={"schema":"natural400.encoder-prefix-recovery.receipt.v1",
        "status":"PASSED" if passed else "FAILED","normal_job_before":job,
        "normal_job_after":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest,
        "input_binding_sha256":args.inputs_sha256,"primary_error":primary,"finalization_errors":errors,
        "original_archive":archive,"actual_final_usage":usage(),"target_reads":0,
        "original_encoder_status":"FAILED","automatic_retry":False,
        "normal_exit0_complete_durable_required_separately":True}
    try:write(outroot/"RECEIPT.json",canonical(receipt))
    except BaseException as other:error("receipt",other);passed=False
    try:
        print(canonical({"status":"PASSED" if passed else "FAILED","normal_job":job,
            "original_archive":archive,"target_reads":0,"original_encoder_status":"FAILED",
            "new_foundation_forwards":None if encoded is None else encoded["new_foundation_forwards"],
            "combined_foundation_forwards":64 if passed else None}).decode(),end="",flush=True)
    except BaseException as other:error("normal_stdout",other);passed=False
    return 0 if passed and not errors else 1

if __name__=="__main__":raise SystemExit(main())
