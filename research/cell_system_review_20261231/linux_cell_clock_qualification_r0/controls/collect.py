"""Close original clock evidence, retaining failures; never rerun a phase."""
import os
from pathlib import Path
import time
import traceback
import custody as C
import clock_common as K
import archive_stream as A

def verified_products(root,end):
    complete=root/"products/COMPLETE_PRODUCTS.zip";receipt=root/"products/PRODUCT_CUSTODY.json"
    if not complete.exists() or not receipt.exists():
        return {"verified":False,"complete_archive_exists":complete.exists(),"receipt_exists":receipt.exists()}
    try:
        wanted=C.strict(C.read(receipt))
        checked=A.verify_zip(complete,wanted["archive"],end)
        C.need(checked==wanted,"full original product receipt equality")
        return {"verified":True,"complete":checked}
    except BaseException as error:
        return {"verified":False,"complete_archive_exists":True,"receipt_exists":True,
                "error":{"type":type(error).__name__,"message":str(error)}}

def main(capsule,msha):
    started=time.monotonic();end=started+240
    capsule,manifest,binding,protocol=K.load_capsule(capsule,msha)
    authority=K.actions(binding);work=K.work_for(authority,binding);root=work/"evidence"
    artifact=work.with_name(work.name+"-artifact");artifact.mkdir(mode=0o700)
    C.save(artifact/"COLLECTOR_INTENT.json",{"schema":"hepta.clock4.collector-intent.r0","actions":authority,
        "sole_attempt":True,"capsule_sha256":msha,"new_compiler_or_test_calls":0})
    accepted=False;failure=None;closed=None;custody_error=None
    try:
        C.need(root.is_dir(),"original evidence exists");K.free_guard(root)
        C.save(root/"LOG_BOUNDS_BEFORE_COLLECTION.json",K.log_bounds(root))
        for name in [*manifest["files"],"CAPSULE_MANIFEST.json"]:
            C.write_new(root/"published_capsule"/C.relative(name),C.read(capsule/name,32*C.MiB),32*C.MiB)
        products=work/"products";formal=verified_products(root,end)
        C.save(root/"products/PRODUCT_CUSTODY_REVIEW.json",formal,8*C.MiB)
        # A file merely named COMPLETE never suppresses failed-product custody.
        # Its original bytes are retained, and a new partial ZIP is independent.
        if products.is_dir() and formal["verified"] is not True:
            files,_=C.namespace(products)
            if files and time.monotonic()<end-15:
                partial=A.seal_tree(products,root/"products/PARTIAL_PRODUCTS.zip",end-10)
                C.save(root/"products/PARTIAL_PRODUCT_CUSTODY.json",partial)
        failed=[n for n in C.namespace(root)[0] if "FAILURE" in Path(n).name.upper()]
        def optional(name,cap=8*C.MiB):
            p=root/name;return C.strict(C.read(p,cap)) if p.exists() else None
        outer=optional("OUTER_RESULT.json");worker=optional("WORKER_RESULT.json");reader=optional("SAVED_REVIEW_RESULT.json")
        accepted=(formal["verified"] is True and not failed and type(outer) is dict and outer["accepted"] is True and
            type(worker) is dict and worker["status"]=="passed" and worker["clock_tests"]==7 and
            worker["test_runner_invocations"]==1 and worker["ordinary_default_lib_builds_completed"]==1 and
            type(reader) is dict and reader["status"]=="passed" and reader["clock_tests"]==7 and
            reader["full_test_ELF_verified"] is True)
        C.save(root/"COLLECTION_STATE.json",{"accepted_before_archive":accepted,"actual_failure_paths":sorted(failed),
            "has_outer":outer is not None,"has_worker":worker is not None,"has_reader":reader is not None})
    except BaseException as error:
        accepted=False;failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        if root.is_dir():C.save(root/"COLLECTOR_FAILURE.json",failure)
    # Bounded best effort after any failure. Original partial archives remain;
    # no invented footer, retry, trimming or lower space floor is allowed.
    try:
        C.need(root.is_dir(),"original evidence was never created");K.free_guard(root)
        closed=A.seal_tree(root,artifact/"CLOSED_RAW.zip",end-5,
            raw_cap=A.EVIDENCE_CAP,zip_cap=3*C.GiB,member_cap=A.ZIP_CAP)
    except BaseException as error:
        accepted=False;custody_error={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    value={"schema":"hepta.clock4.collector-result.r0","accepted":accepted,"operation_mode":"clock4-qualification",
        "failure":failure,"custody_error":custody_error,"closed":closed,"actions":authority,
        "elapsed_seconds":time.monotonic()-started,"new_compiler_or_test_calls":0,"final_upload_not_observed_here":True}
    C.save(artifact/"COLLECTOR_RESULT.json",value);C.fsync_dir(artifact)
    A.deadline(end);K.free_guard(artifact)
    C.need(accepted and closed is not None and failure is None and custody_error is None,
        "full original custody, tests and original provider authority required")
