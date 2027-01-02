"""Independent saved-byte preparation acceptance; no compiler or application imports."""
import hashlib
from pathlib import Path
import resource
import signal
import time
import custody as C
import qualification_common as Q

def main(capsule,msha,directory):
    start=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(60,65))
    resource.setrlimit(resource.RLIMIT_AS,(C.GiB,C.GiB))
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    C.need(not ({signal.SIGALRM,signal.SIGXCPU}&signal.pthread_sigmask(signal.SIG_BLOCK,set())),
           "actual preparation reader signal mask")
    signal.alarm(90)
    capsule,_,binding,protocol=Q.load_capsule(capsule,msha)
    C.need(protocol.get("operation_mode")=="preparation-only","separate preparation result")
    root=Path(directory).resolve(strict=True)
    def read(name,cap=16*C.MiB):return C.strict(C.read(root/name,cap))
    initial=read("SOURCE_FINAL_INVENTORY.json")
    base=read("SOURCE_BASE_INVENTORY.json")
    final=read("preparation/FINAL_SOURCE_INVENTORY.json")
    base_links=Q.source_link_rows(base)
    C.need(Q.source_link_rows(initial)==Q.source_link_rows(final)==base_links,
           "same complete original source symlink before overlay and after preparation")
    mutable=read("preparation/MUTABLE_BEFORE.json",128*C.MiB)
    harness_before=read("HARNESS_OVERLAYS.json")
    harness_after=read("preparation/FINAL_HARNESS_PINS.json")
    proposal=read("preparation/FORMATTED_SOURCE_OVERLAY.json")
    proposed_harness=read("preparation/FORMATTED_HARNESSES.json")
    overlay=C.strict(C.read(capsule/"inputs/SOURCE_OVERLAY.json",4*C.MiB))
    original_rows=Q.unique_source_rows(overlay["files"],23)
    actual_parents=read("ACTUAL_PRODUCTION_PARENT_IMAGES.json")
    rebase=read("SOURCE_REBASE_AUDIT.json",2*C.MiB)
    merge_raw=C.read(capsule/"inputs/SOURCE_REBASE_REVIEW.json",2*C.MiB)
    C.need(rebase["review"]==C.pin(merge_raw) and
        rebase["actual_parent"]==actual_parents["base_commit"]==binding["production_parent_commit"] and
        rebase["historical_parents"]==15 and rebase["paths"]==23,
        "actual three-way parent audit retained")
    parent_rows=actual_parents["files"];parent_by={r["path"]:r for r in parent_rows}
    base_rows={r["path"]:r for r in base["files"]}
    expected_parent={r["path"] for r in original_rows if r["before"] is not None}
    C.need(len(parent_rows)==len(parent_by) and set(parent_by)==expected_parent,
           "complete actual parents for all existing candidate paths")
    for name,row in parent_by.items():
        raw=row["content"].encode()
        C.need(C.pin(raw)=={k:row[k] for k in ("bytes","sha256")} and
            hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"] and
            all(row[k]==base_rows[name][k] for k in ("mode","bytes","sha256","git_blob")),
            "all actual parent text equals complete original Git inventory")
    C.need(len(base["files"])==len({r["path"] for r in base["files"]}),"unique original source")
    maps=[]
    for inventory in (initial,final):
        rows=inventory["files"]
        C.need(len(rows)==len({r["path"] for r in rows}) and
               inventory["bytes"]==sum(r["bytes"] for r in rows),"complete source inventory")
        maps.append({r["path"]:r for r in rows})
    before,after=maps
    C.need(set(before)==set(after) and final["revision"]==initial["revision"]==base["revision"]==
           binding["production_parent_commit"],"same exact source parent and namespace")
    allowed=set(mutable["allowed_paths"]);changes=[]
    for name in before:
        if before[name]!=after[name]:
            C.need(name in allowed,"changed source lies in exact reviewed preparation scope")
            changes.append(name)
    C.need(before["hia/fee_aware_act.hepta"]==after["hia/fee_aware_act.hepta"] and
           {k:after["hia/fee_aware_act.hepta"][k] for k in ("bytes","sha256")}==Q.CORE,
           "unchanged exact Core")
    C.need(set(harness_before)==set(harness_after)==
           {r["path"] for r in proposed_harness["files"]},"two exact original harness paths")
    all_final={**after,**{r["path"]:r for r in proposed_harness["files"]}}
    all_before={**before,**{n:{"path":n,**mutable["files"][n]} for n in harness_before}}
    for row in proposed_harness["files"]:
        raw=row["content"].encode()
        C.need(C.pin(raw)=={k:row[k] for k in ("bytes","sha256")}==harness_after[row["path"]],
               "full final harness content")
        C.need(row["before"]==harness_before[row["path"]],"exact original harness input")
    wanted_allowed=({r["path"] for r in original_rows}-{"hia/fee_aware_act.hepta"})|set(harness_before)|{
        "codex-rs/Cargo.lock","MODULE.bazel.lock"}
    C.need(allowed==wanted_allowed and set(mutable["files"])==allowed,"exact mutable path scope")
    for name,row in mutable["files"].items():
        raw=row["content"].encode()
        C.need(C.pin(raw)=={k:row[k] for k in ("bytes","sha256")},"original mutable full bytes")
        C.need(all(row[k]==all_before[name][k] for k in ("mode","bytes","sha256","git_blob")),
               "original mutable identity agrees with source inventory")
    proposed=proposal["files"];names=[r["path"] for r in proposed]
    C.need(len(names)==len(set(names)) and len(names) in (23,24,25),"unique proposed bounded rows")
    original={r["path"]:r for r in original_rows};base_by={r["path"]:r for r in base["files"]}
    C.need(set(original)<=set(names)<=set(original)|{"codex-rs/Cargo.lock","MODULE.bazel.lock"},
           "only original candidate plus actual changed locks")
    for row in proposed:
        name=row["path"];raw=row["content"].encode();before_row=row["before"]
        C.need(C.pin(raw)=={k:row[k] for k in ("bytes","sha256")} and
               hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"],
               "full proposed source bytes and Git object")
        C.need(all(row[k]==after[name][k] for k in ("mode","bytes","sha256","git_blob")),
               "proposed source equals complete final inventory")
        if name in original:C.need(before_row==original[name]["before"],"exact original parent byte preimage")
        else:
            C.need(name in changes and before_row=={"path":name,**mutable["files"][name]},
                   "added row is actual changed lock with original before bytes")
        if before_row is None:C.need(name not in base_by,"new original candidate path")
        else:C.need(all(before_row[k]==base_by[name][k] for k in ("bytes","sha256","git_blob")),
                    "parent content identity, never the formatted input substituted as parent")
    C.need(proposal["status"]==proposed_harness["status"]=="review-required-not-qualified" and
           proposal["application_calls"]==proposed_harness["application_calls"]==0 and
           proposal["requires_qualification_count_revision"]==(len(proposed)!=23),
           "no implicit candidate promotion or count change")
    for label in ("after_fix","after_fmt","after_locks"):
        revision=read("preparation/"+label+".inventory.json")
        C.need(revision["label"]==label and revision["base_revision"]==initial["revision"],
               "original preparation stage revision")
        rows=revision["files"];by_name={r["path"]:r for r in rows}
        C.need(Q.source_link_rows({"revision":revision["base_revision"],"files":rows})==base_links,
               "every intermediate source revision retains the original link object")
        C.need(len(rows)==len(by_name) and set(by_name)==set(all_before) and
               revision["bytes"]==sum(r["bytes"] for r in rows),"complete intermediate inventory")
        observed_changes={n for n in by_name if any(by_name[n][k]!=all_before[n][k]
            for k in ("mode","bytes","sha256","git_blob"))}
        C.need(observed_changes=={r["path"] for r in revision["changes"]} and
               len(observed_changes)==len(revision["changes"]),"complete source diff coverage")
        for change in revision["changes"]:
            n=change["path"]
            C.need(n in allowed and change["allowed"] is True,"declared preparation edit")
            C.need(change["before"]=={k:all_before[n][k] for k in ("mode","bytes","sha256","git_blob")} and
                   change["after"]=={k:by_name[n][k] for k in ("mode","bytes","sha256","git_blob")},
                   "exact before and after revision identity")
            C.need(change["saved_path"]=="preparation/changed/"+label+"/"+n and
                   C.pin(C.read(root/change["saved_path"],16*C.MiB))==
                   {k:by_name[n][k] for k in ("bytes","sha256")},"all actual changed bytes preserved")
        if label=="after_locks":
            C.need(all(all(by_name[n][k]==all_final[n][k] for k in ("mode","bytes","sha256","git_blob"))
                       for n in by_name),"final source equals final intermediate revision")
    import difflib
    patch=[]
    contents={r["path"]:r["content"] for r in proposed+proposed_harness["files"]}
    for name in sorted(allowed):
        old=mutable["files"][name]["content"]
        # Unchanged lock files are correctly absent from the proposed overlay.
        new=contents.get(name,old)
        patch.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
            fromfile="preparation-input/"+name,tofile="preparation-output/"+name))
    C.need(C.read(root/"preparation/FIX_FMT_LOCK_TEXT.diff",16*C.MiB)=="".join(patch).encode(),
           "complete exact fix/fmt/lock text diff")
    phases=read("preparation/PHASE_RESULTS.json",4*C.MiB)
    C.need([r["label"] for r in phases]==protocol["preparation_phase_names"][:-1] and
           all(r["returncode"]==0 for r in phases),"all eight original preparation commands once")
    C.need(read("COMPILER_BEFORE.json")==read("COMPILER_AFTER.json") and
           read("ENVIRONMENT_BEFORE.json")==read("ENVIRONMENT_AFTER.json") and
           read("PREPARED_INPUTS_BEFORE.json")==read("PREPARED_INPUTS_AFTER.json") and
           read("NATIVE_PRODUCTS_BEFORE.json")==read("NATIVE_PRODUCTS_AFTER.json"),
           "complete original immutable evidence before and after")
    C.need(read("SOURCE_BEFORE.json")["inventory_sha256"]==C.pin(C.encode(initial))["sha256"] and
           read("SOURCE_AFTER.json")["inventory_sha256"]==C.pin(C.encode(final))["sha256"],
           "each source guard refers to its explicit before/final inventory")
    frozen=read("FROZEN_ENVIRONMENT.private.json",4*C.MiB)
    native=Path(frozen["environment"]["CODEX_HIA_NATIVE_LIB_DIR"]).parent
    closed=Q.verified_native_custody(root/"products/COMPLETE_FORMAL_NATIVE.zip",
                                  root/"products/FORMAL_CUSTODY.json",native,raw_cap=512*C.MiB)
    C.need(closed["verified"] is True,"all complete original native products and receipt")
    bindings=read("preparation/FORMAL_BINDINGS.json")
    C.need(set(bindings)=={"initial","final"},"two explicit preparation build generations")
    for name,directory in (("initial","initial"),("final","current")):
        raw=C.read(native/directory/"build.json",32*C.MiB)
        report=C.strict(raw);b=bindings[name]
        C.need(C.pin(raw)==b["report"] and report["status"]=="built" and
               report["build_mode"]=="native-selfhost" and report["compiler_fixed_point"] is True and
               b["modules"]==len(report["modules"])==194 and b["platform_components"]==2 and
               set(report["platform_components"])=={"fd_transfer","fd_sync"} and
               b["bootstrap_sha256"]==report["compiler_sha256"]==Q.BOOTSTRAP and
               b["application_calls"]==0,"actual complete formal build binding")
        C.need(len(report["bootstrap_generations"])==3 and
               all(r["produced_sha256"]==Q.BOOTSTRAP for r in report["bootstrap_generations"]),
               "each original build has complete fixed point")
    scope=read("preparation/PREPARATION_SCOPE.json")
    C.need(scope["formal_build_invocations"]==2 and scope["application_calls"]==
           scope["test_runner_invocations"]==0 and scope["source_qualification_granted"] is False and
           scope["native_qualification_granted"] is False,"preparation has no application qualification")
    files,_=C.namespace(root)
    C.need(not any(n.startswith(("raw/","typed/")) or "FAILURE" in Path(n).name.upper() for n in files),
           "no application output or hidden failed preparation")
    result={"schema":"fee-act.production.preparation-saved-review.r0","status":"passed",
        "preparation_only":True,"source_files":len(before),"compiler_files":3546,
        "proposed_source_files":len(proposed),"changed_source_files":len(changes),
        "formal_build_invocations":2,"complete_formal_custody":closed,
        "new_native_application_calls":0,"new_numeric_algorithm_calls":0,
        "new_test_runner_calls":0,"all_original_commands_before_reader":len(phases),
        "source_qualification_granted":False,"native_qualification_granted":False,
        "elapsed_seconds":time.monotonic()-start}
    C.need(result["elapsed_seconds"]<90,"preparation reader wall")
    C.save(root/"SAVED_REVIEW_RESULT.json",result,8*C.MiB);C.fsync_dir(root)
    C.need(time.monotonic()-start<90,"preparation reader post-fsync wall")
