"""Independent immutable-original readback; no scientific task imports or replay."""
import hashlib
from pathlib import Path
import time
from audit_io import AuditIO
from audit_results import validate
from audit_frames import audit_frames
from checked_io import write_bytes,write_json

def _run(source,output,deadline,io):
    source,output=Path(source),Path(output)
    pins=io.read_json(source/"PINS.json")
    original=Path(pins["original_root"])
    if output==original or output.is_relative_to(original):
        raise ValueError("Audit must not write within the original execution")
    returns=output/"checks";returns.mkdir(parents=True,exist_ok=False)
    serial=0;checks=[]
    def write(name,value):
        io.gate();write_json(output/name,value)
    def save(name,value,passed):
        nonlocal serial
        serial+=1
        row={"check":name,"passed":bool(passed),"observed":value}
        write_json(returns/("%04d_%s.json"%(serial,name)),row)
        checks.append({"check":name,"passed":bool(passed)})
        if not passed:raise AssertionError("Read-only original verification: "+name)
    outer_manifest=io.manifest(original,"FILE_MANIFEST.json",pins["outer_manifest_sha256"])
    write("ORIGINAL_OUTER_MANIFEST.json",outer_manifest)
    science=original/"science"
    science_manifest=io.manifest(science,"FILE_MANIFEST.json",pins["science_manifest_sha256"])
    write("ORIGINAL_SCIENCE_MANIFEST.json",science_manifest)
    sm=io.manifest(original/"source","SOURCE_MANIFEST.json",pins["source_manifest_sha256"])
    em=io.manifest(original/"executor","EXECUTOR_MANIFEST.json",pins["executor_manifest_sha256"])
    for rel,wanted in pins["fixed_files"].items():
        save("fixed_"+Path(rel).name.replace(".","_"),
             {"observed":io.records[str(original/rel)],"expected":wanted},
             io.records[str(original/rel)]==wanted)
    publication=io.read_json(original/"PUBLICATION.original.json")
    expected_source={**sm["files"],"SOURCE_MANIFEST.json":io.records[str(original/"source/SOURCE_MANIFEST.json")]}
    expected_executor={**em["files"],"EXECUTOR_MANIFEST.json":io.records[str(original/"executor/EXECUTOR_MANIFEST.json")]}
    save("original_publication",publication,
        publication.get("commit")==pins["original_source_commit"]
        and publication.get("publication_verified") is True
        and publication.get("repository")=="TrillionniumFoundation/hepta-private-ci"
        and publication.get("science")=={"manifest_sha256":pins["source_manifest_sha256"],"files":expected_source}
        and publication.get("executor")=={"manifest_sha256":pins["executor_manifest_sha256"],"files":expected_executor})
    objects={name:io.read_json(science/name) for name in (
        "RESULT.json","KERNEL_RESULT.original.json","PROCESS.json","ACTUAL_COUNTS.json",
        "ADMISSION.json","ENVIRONMENT_BEFORE.json","ENVIRONMENT_AFTER.json","SOURCE_AFTER.json")}
    result=objects["RESULT.json"];process=objects["PROCESS.json"]
    plan=io.read_json(original/"executor/PLAN_FIXED.json")
    outer=io.read_json(original/"EXECUTION.json")
    admission=objects["ADMISSION.json"];before=objects["ENVIRONMENT_BEFORE.json"];after=objects["ENVIRONMENT_AFTER.json"]
    save("source_and_environment_binding",{"admission":admission,"before":before,"after":after,
         "source_after":objects["SOURCE_AFTER.json"]},
         result.get("source_manifest")==pins["source_manifest_sha256"]
         and result.get("published_commit")==pins["original_source_commit"]
         and admission.get("source_manifest")==pins["source_manifest_sha256"]
         and admission.get("published_commit")==pins["original_source_commit"]
         and admission.get("runtime_job_id")==pins["original_job_id"]
         and admission.get("limits",{}).get("actual_limits")==plan["resources"]["child_limits"]
         and admission.get("limits",{}).get("requested_limits")==plan["resources"]["child_limits"]
         and before.get("runtime_job_id")==admission.get("runtime_job_id")
         and after.get("runtime_job_id")==before.get("runtime_job_id")
         and after.get("all_before_files_unchanged") is True
         and before.get("process",{}).get("affinity")==after.get("process",{}).get("affinity")
         and len(before.get("process",{}).get("affinity",[]))==1
         and before["process"]["nice"]==15 and after["process"]["nice"]==15
         and objects["SOURCE_AFTER.json"]=={"files":sm["files"],"unchanged":True})
    save("no_primary_or_storage_failure_marker",{
        "primary":(science/"FAILURE.json").exists(),
        "storage":(science/"records/STORAGE_FAILURE.json").exists()},
        not (science/"FAILURE.json").exists() and not (science/"records/STORAGE_FAILURE.json").exists())
    small=output/"retained_small";small.mkdir()
    for name in objects:
        raw=(science/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=io.records[str(science/name)]["sha256"]:
            raise ValueError("Small original changed before exact copy")
        write_bytes(small/name,raw)
    numeric=validate(result,objects["KERNEL_RESULT.original.json"],process,
        objects["ACTUAL_COUNTS.json"],plan,admission,outer,save)
    frames=audit_frames(science/"records",result,save,write,io.gate)
    storage=io.read_json(science/"storage_qualification/RESULT.json")
    save("original_storage_subgate",storage,
         storage==result.get("storage_gate") and storage.get("passed") is True
         and storage.get("case_names")==plan["storage_case_names"]
         and storage.get("case_groups")==8
         and all(r.get("passed") is True for r in storage.get("cases",[])))
    science_archive=io.archive(original/"science.original.zip",science,science_manifest)
    science_receipt=io.read_json(original/"science.RECEIPT.json")
    save("original_science_archive",{"observed":science_archive,"receipt":science_receipt},
         science_receipt.get("passed") is False and science_receipt.get("process")==process
         and science_receipt.get("archive",{}).get("archive_record")==science_archive["file"]
         and science_receipt.get("archive",{}).get("preservation_passed") is True
         and science_receipt.get("archive",{}).get("within_fixed_cap") is True)
    outer_archive=io.archive(original.parent/(original.name+".original.zip"),original,outer_manifest)
    outer_receipt=io.read_json(original.parent/(original.name+".RECEIPT.json"))
    save("original_outer_archive",{"observed":outer_archive,"receipt":outer_receipt},
         outer_receipt.get("passed") is False
         and outer_receipt.get("archive",{}).get("archive_record")==outer_archive["file"]
         and outer_receipt.get("archive",{}).get("preservation_passed") is True
         and outer_receipt.get("archive",{}).get("within_fixed_cap") is True)
    finalizer=pins["finalizer"];froot=Path(finalizer["root"])
    fresult=io.read_json(froot/"science/RESULT.json",finalizer["result"]["sha256"])
    observed=io.records[str(froot/"science/RESULT.json")]
    factual={"fixture_call_attempted":6,"fixture_call_returned":6,
        "old_finish_attempted":1,"old_finish_returned":0,
        "fixed_finish_attempted":3,"fixed_finish_returned":2,
        "store_close_attempted":4,"store_close_returned":3,
        "injected_sync_attempted":2,"injected_sync_returned":1,
        "model_calls":0,"numerical_kernel_calls":0,"old_result_reads":0}
    save("separate_actual_finalizer_gate",{"observed_file":observed,"result":fresult},
        observed==finalizer["result"] and fresult.get("passed") is True
        and fresult.get("published_commit")==finalizer["source_commit"]
        and fresult.get("source_manifest")==finalizer["source_manifest"]
        and fresult.get("case_names")==["original_integer_key_failure","fixed_empty_index",
            "fixed_nested_sparse_large_ids","fixed_index_sync_failure"]
        and fresult.get("case_groups")==4 and fresult.get("actual")==factual
        and all(r.get("passed") is True for r in fresult.get("cases",[]))
        and fresult.get("original_fullchain_status_remains")=="FAILED")
    observed_fzip=io.file(froot.parent/(froot.name+".original.zip"))
    save("finalizer_original_archive_identity",{"observed":observed_fzip,"expected":finalizer["outer_archive"]},
         observed_fzip==finalizer["outer_archive"])
    write_bytes(small/"FINALIZER_RESULT.original.json",(froot/"science/RESULT.json").read_bytes())
    unchanged=io.unchanged()
    write("VERIFIED_ORIGINAL_FILES.json",{"files":io.records,"unchanged":unchanged,
        "all_hashes_are_observed_not_planned":True})
    return {"schema":"hepta.natural400.completed-fullchain-independent-readback.v1",
        "passed":True,"original_overall_status":"FAILED",
        "original_numerical_subgate_complete":True,"original_index_seal_failed":True,
        "originals_modified":False,"original_numerical_matrix_replayed":False,
        "independent_new_finalizer_gate_retained":True,"root_pins":pins,
        "checks":checks,"numeric_readback":numeric,"frames":frames,
        "science_archive":science_archive,"outer_archive":outer_archive,
        "actual_readback_IO":io.counters(),"original_continuity":unchanged,
        "new_model_calls":0,"new_backward_calls":0,"new_codec_calls":0,
        "new_bank_or_target_reads":0,"new_QP_or_exp_log_calls":0,
        "interpretation":"Separate finite retained-result and finalizer evidence; never relabel the old overall FAILED as PASSED."}

def run(source,output,deadline):
    io=AuditIO(deadline);primary=None
    try:
        return _run(source,output,deadline,io)
    except BaseException as error:
        primary=error
        raise
    finally:
        try:
            write_json(Path(output)/"AUDIT_IO_PREFIX.json",{
                "observed_records":io.records,"counters":io.counters(),
                "primary_error":None if primary is None else
                    {"type":type(primary).__name__,"message":str(primary)},
                "prefix_is_not_an_audit_success_claim":True})
        except BaseException as secondary:
            if primary is None:raise
            from checked_io import report_error
            report_error([],"audit_io_prefix_secondary",secondary)
