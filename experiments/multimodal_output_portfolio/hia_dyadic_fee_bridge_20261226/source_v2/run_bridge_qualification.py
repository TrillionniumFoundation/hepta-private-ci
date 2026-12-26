"""One host50 plus one fresh supplied-ELF proof plus 28 native bridge calls."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
import time

ENTERED=time.monotonic()
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from admission import load_source,recheck_materialization
from retention import Store,json_write,raw_write,manifest,failure
from runtime_job_identity import observe_job,require_same_job
from bridge_execution_contract import (
    SOURCE_PROFILE,EXPECTED_COUNTS,EXPECTED_EXACT_RECORDS,checked_publication,inherited_environment)
from bridge_exact_records import canonical_bytes
from bridge_host_records import ExactRecords

def run(args):
    job_before=observe_job(os.environ)
    if job_before["job_id"]!=args.runtime_job_id:
        raise ValueError("Child did not inherit the one original outer job")
    source=load_source(HERE,args.source_manifest)
    publication,publication_raw=checked_publication(args.publication,
        args.publication_sha256,args.commit,args.source_manifest,source["files"])
    lock,environment_use=inherited_environment(args.environment_lock,
        args.environment_sha256,args.source_manifest,job_before)
    materialization_raw=Path(args.materialization).read_bytes()
    materialization=json.loads(materialization_raw)
    if materialization["source_manifest_sha256"]!=args.source_manifest:
        raise ValueError("Actual isolated source materialization differs")
    recheck_materialization(args.hepta_root,materialization)
    requested={"RLIMIT_AS":(4<<30,4<<30),"RLIMIT_CPU":(280,290),
        "RLIMIT_FSIZE":(32<<20,32<<20),"RLIMIT_NOFILE":(128,128),"RLIMIT_CORE":(0,0)}
    for name,pair in requested.items():
        resource.setrlimit(getattr(resource,name),pair)
    limits={name:list(resource.getrlimit(getattr(resource,name))) for name in requested}
    if limits!={name:list(pair) for name,pair in requested.items()}:
        raise ValueError("Actual child resource limits differ")
    allowed=os.sched_getaffinity(0)
    if not allowed:
        raise ValueError("No owned CPU available")
    os.sched_setaffinity(0,{min(allowed)})
    store=Store(args.output,max(0.0,290-(time.monotonic()-ENTERED)))
    records=ExactRecords(store)
    keepers=[]
    actual={"host_computations_returned":0,"fresh_proofs_returned":0,
        "sealed_load_returned":0,"native_argument_admissions":0,
        "native_computations_returned":0,"native_returns_retained":0,
        "native_comparisons_returned":0}
    errors=[]
    caught=outcome=job_after=None
    host_result=None
    def retain_final_job():
        nonlocal job_after
        job_after=observe_job(os.environ)
        json_write(store.root/"RUNTIME_JOB_AFTER.json",job_after)
        require_same_job(job_before,job_after)
    def host_operation():
        from qualify_bridge_host import run as qualify_host
        returned=qualify_host(check=records.check,retain=records.retain)
        actual["host_computations_returned"]+=1
        return returned
    try:
        raw_write(store.root/"PUBLICATION.original.json",publication_raw)
        json_write(store.root/"ADMISSION.json",{
            "schema":"hia.exp-fee-bridge.admission.v2","profile":SOURCE_PROFILE,
            "commit":args.commit,"source_manifest_sha256":args.source_manifest,
            "environment_sha256":args.environment_sha256,"environment":lock,
            "environment_use":environment_use,
            "publication_sha256":args.publication_sha256,
            "publication_tree":publication["tree"],"runtime_job_before":job_before,
            "requested_limits":requested,"actual_limits":limits,
            "affinity":sorted(os.sched_getaffinity(0)),
            "nice":os.getpriority(os.PRIO_PROCESS,0),
            "materialization_sha256":sha256(materialization_raw).hexdigest(),
            "initialization_elapsed_seconds":time.monotonic()-ENTERED})
        if os.getpriority(os.PRIO_PROCESS,0)!=15:
            raise ValueError("One-shot qualification requires nice 15")
        host_result=store.call("host_bridge_qualification",host_operation,
            lambda value:raw_write(store.root/"HOST_RESULT.exact.json",canonical_bytes(value)))
        if (host_result.get("passed") is not True
                or host_result["actual_counts"]!=host_result["expected_counts"]
                or host_result["actual_counts"]["case_completed"]!=50
                or len(host_result["rows"])!=50 or records.errors):
            raise ValueError("Actual host50 prerequisite failed")
        # Hepta import, build, proof and load occur only after the host gate.
        sys.path.insert(1,str(Path(args.hepta_root).resolve()))
        from hepta.hia_safe_core import _checker_source_identity
        from bridge_fresh_native import build_one,run_28
        before=_checker_source_identity()
        json_write(store.root/"CHECKER_BEFORE.json",before)
        original_proof=json.loads((HERE/"ORIGINAL_GATE_PROOF.json").read_bytes())
        if before!=original_proof["source_identity"]:
            raise ValueError("The original independent checker closure changed")
        item=build_one(store,HERE,lock["linker"]["path"])
        actual["fresh_proofs_returned"]+=1
        native=run_28(store,host_result,item,records,actual,keepers)
        after=_checker_source_identity()
        json_write(store.root/"CHECKER_AFTER.json",after)
        recheck_materialization(args.hepta_root,materialization)
        if before!=after:
            raise ValueError("Independent checker source changed during the one run")
        job_science_end=observe_job(os.environ)
        json_write(store.root/"RUNTIME_JOB_SCIENCE_END.json",job_science_end)
        require_same_job(job_before,job_science_end)
        expected_actual={"host_computations_returned":1,"fresh_proofs_returned":1,
            "sealed_load_returned":1,"native_argument_admissions":28,
            "native_computations_returned":28,"native_returns_retained":28,
            "native_comparisons_returned":28}
        if (store.counts!=EXPECTED_COUNTS or actual!=expected_actual or len(native)!=28
                or records.errors or records.attempted!=records.completed
                or records.completed!=EXPECTED_EXACT_RECORDS):
            raise ValueError("Actual named calls/returned/preserved ledger differs")
        compared_divisions=sum(row["comparison"]["quantization_reconstruction_divisions"]
                               for row in native)
        if compared_divisions!=112:
            raise ValueError("New native passive reconstruction count differs")
        outcome={"schema":"hia.exp-fee-bridge.qualification.v2","profile":SOURCE_PROFILE,
            "passed":True,"commit":args.commit,
            "source_manifest_sha256":args.source_manifest,
            "environment_sha256":args.environment_sha256,"environment_use":environment_use,
            "publication_sha256":args.publication_sha256,
            "runtime_job_before":job_before,"runtime_job_after":job_science_end,
            "host_case_count":50,"host_actual_counts":dict(host_result["actual_counts"]),
            "positive_artifacts":1,"fresh_obligation_count":len(item["proof"]["obligations"]),
            "fresh_proof_subject":item["proof"]["subject"],
            "fresh_image_binding":item["proof"]["image_binding"],
            "fresh_proof_status":item["proof"]["status"],
            "canonical_emit_api_calls_including_compile":2,
            "native_return_count":len(native),"native_return_rows":native,
            "native_comparison_quantization_divisions":compared_divisions,
            "counts":dict(store.counts),"actual_boundaries":dict(actual),
            "exact_records_attempted_before_finalization":records.attempted,
            "exact_records_completed_before_finalization":records.completed,
            "exact_records_bytes_before_finalization":records.bytes,
            "counter_scope":"Named wrappers and completed return boundaries; not all integer/Fraction/gcd instructions",
            "old_35_obligation_matrix_replayed":False,
            "old_1152_native_matrix_replayed":False,
            "new_vm_calls":0,"new_model_calls":0,"bank_reads":0,
            "agent_service_profile_issued":False,"production_runtime_changed":False,
            "adopted":False,"producer_is_python_integer":True,
            "finite_native_not_an_all_input_proof":True,
            "independent_isa_model_is_trusted_python":True,
            "scientific_elapsed_seconds":time.monotonic()-store.started}
        json_write(store.root/"RESULT.json",outcome)
        store.event("result_persisted",passed=True)
    except BaseException as exc:
        caught=failure(exc)
        try:
            json_write(store.root/"FAILURE.json",{
                **caught,"actual_boundaries":dict(actual),"counts":dict(store.counts),
                "host_actual_counts":None if host_result is None else host_result["actual_counts"],
                "unknown_host_prefix_is_in_exact_records":host_result is None})
        except BaseException as secondary:
            errors.append({"phase":"failure_write",**failure(secondary)})
    finally:
        # Each finalization is attempted independently; none reruns science.
        for label,action in (
            ("runtime_job",retain_final_job),
            ("exact_record_index",records.close),
            ("journal_close",lambda:store.event("journal_close",error=caught,
                counts=store.counts,actual_boundaries=actual,retention_errors=records.errors)),
            ("process",lambda:json_write(store.root/"PROCESS.json",{
                "status":"PASSED" if caught is None and outcome is not None and not errors else "FAILED",
                "error":caught,"finalization_errors":list(errors),
                "runtime_job_before":job_before,"runtime_job_after":job_after,
                "counts":dict(store.counts),"actual_boundaries":dict(actual),
                "exact_records_attempted":records.attempted,
                "exact_records_completed":records.completed,
                "exact_record_errors":records.errors,
                "wall_seconds":time.monotonic()-ENTERED})),
            ("manifest",lambda:json_write(store.root/"FILE_MANIFEST.json",manifest(store.root,errors)))):
            try:
                action()
            except BaseException as exc:
                errors.append({"phase":label,**failure(exc)})
                print(json.dumps(errors[-1]),file=sys.stderr,flush=True)
    # keepers deliberately live until this process exits; no pathname reuse.
    return 0 if caught is None and outcome is not None and not errors else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("commit","source-manifest","environment-lock","environment-sha256",
                 "materialization","hepta-root","output","runtime-job-id",
                 "publication","publication-sha256"):
        parser.add_argument("--"+name,required=True)
    raise SystemExit(run(parser.parse_args()))
