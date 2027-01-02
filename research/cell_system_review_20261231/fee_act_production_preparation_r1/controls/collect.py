"""One complete/partial original archive; no failed stage is restarted."""
import os
from pathlib import Path
import time
import traceback
import custody as C
import qualification_common as Q
import prepare

def main(capsule,msha):
    started=time.monotonic();capsule,manifest,binding,protocol=Q.load_capsule(capsule,msha)
    authority=Q.actions(binding);work=prepare.work_for(authority,binding);root=work/"evidence"
    artifact=work.with_name(work.name+"-artifact");artifact.mkdir(mode=0o700)
    C.save(artifact/"COLLECTOR_INTENT.json",{"schema":"fee-act.production.collector-intent.r0","actions":authority,
        "sole_attempt":True,"capsule_sha256":msha,"numerical_calls":0})
    accepted=False;failure=None;closed=None;custody_error=None
    try:
        C.need(root.is_dir(),"original evidence root exists")
        for name in list(manifest["files"])+["CAPSULE_MANIFEST.json"]:
            C.write_new(root/"published_capsule"/C.relative(name),C.read(capsule/name,16*C.MiB),16*C.MiB)
        # If a B3 stage failed, retain its actually written partial products.
        # These never satisfy COMPLETE_FORMAL_NATIVE or a success acceptance.
        native=work/"native"
        native_raw_cap=(512 if protocol["operation_mode"]=="preparation-only" else 256)*C.MiB
        complete=root/"products/COMPLETE_FORMAL_NATIVE.zip"
        formal=Q.verified_native_custody(complete,root/"products/FORMAL_CUSTODY.json",native,raw_cap=native_raw_cap)
        C.save(root/"products/FORMAL_CUSTODY_REVIEW.json",formal,8*C.MiB)
        # Retain any unclosed COMPLETE zip verbatim. A distinct partial capture
        # is attempted only within the unchanged original byte/wall budget.
        if native.is_dir() and formal["verified"] is not True:
            files,_=C.namespace(native)
            if files:
                partial=Q.seal_tree(native,root/"products/PARTIAL_FORMAL_NATIVE.zip",native_raw_cap,archive_cap=256*C.MiB)
                C.save(root/"products/PARTIAL_FORMAL_CUSTODY.json",partial)
        failed=[name for name in C.namespace(root)[0] if "FAILURE" in Path(name).name.upper()]
        outer=C.strict(C.read(root/"OUTER_RESULT.json")) if (root/"OUTER_RESULT.json").exists() else None
        worker=C.strict(C.read(root/"WORKER_RESULT.json",4*C.MiB)) if (root/"WORKER_RESULT.json").exists() else None
        reader=C.strict(C.read(root/"SAVED_REVIEW_RESULT.json",8*C.MiB)) if (root/"SAVED_REVIEW_RESULT.json").exists() else None
        accepted=(formal["verified"] is True and not failed and type(outer) is dict and outer["accepted"] is True and
            type(worker) is dict and worker["status"]==("prepared-for-review" if
            protocol["operation_mode"]=="preparation-only" else "passed") and
            type(reader) is dict and reader["status"]=="passed" and
            (protocol["operation_mode"]!="preparation-only" or
             (reader.get("preparation_only") is True and worker["total_application_calls"]==0)))
        C.save(root/"COLLECTION_STATE.json",{"accepted_before_archive":accepted,"actual_failure_paths":sorted(failed),
            "has_outer":outer is not None,"has_worker":worker is not None,"has_reader":reader is not None})
    except BaseException as error:
        accepted=False;failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        if root.is_dir():
            C.save(root/"COLLECTOR_FAILURE.json",failure)
    # Archive whatever actual ordinary evidence exists even after validation or
    # preparation failed, subject to the original byte/wall budget. No success
    # marker is inferred from a partial archive.
    try:
        C.need(root.is_dir(),"original evidence was never created")
        closed=Q.seal_tree(root,artifact/"CLOSED_RAW.zip",512*C.MiB)
    except BaseException as error:
        accepted=False;custody_error={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    value={"schema":"fee-act.production.collector-result.r0","accepted":accepted,"operation_mode":protocol["operation_mode"],
        "failure":failure,"custody_error":custody_error,"closed":closed,"actions":authority,
        "elapsed_seconds":time.monotonic()-started,"new_native_calls":0,"final_upload_not_observed_here":True}
    C.save(artifact/"COLLECTOR_RESULT.json",value)
    C.fsync_dir(artifact)
    C.need(accepted and closed is not None and failure is None and custody_error is None and
           value["elapsed_seconds"]<240,"full original custody and qualification required")
