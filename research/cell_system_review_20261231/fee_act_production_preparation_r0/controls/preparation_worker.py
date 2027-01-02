"""Fixed preparation-only B3/fix/fmt/locks; no application or test dispatch."""
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import custody as C
import qualification_common as Q
import prepare
import preparation_common as PC

def main(capsule,msha):
    started=time.monotonic()
    capsule,manifest,binding,protocol=Q.load_capsule(capsule,msha)
    C.need(protocol.get("operation_mode")=="preparation-only" and
           binding.get("operation_mode")=="preparation-only","independent preparation binding")
    root=Path(os.environ["ACT_EVIDENCE"]);source=Path(os.environ["ACT_SOURCE"])
    compiler=Path(os.environ["ACT_COMPILER"]);current=Path(os.environ["CODEX_HIA_NATIVE_LIB_DIR"])
    native_root=current.parent
    C.need(current==Path(os.environ["ACT_WORK"])/"native/current","two-build bounded native root")
    state={"schema":"fee-act.production.preparation-worker.r0","status":"running",
        "formal_build_invocations":0,"raw_caller_started":False,"typed_caller_started":False,
        "raw_application_calls":0,"typed_ACT_calls":0,"typed_forecast_calls":0,
        "total_application_calls":0,"test_runner_invocations":0,"owner_calls":0,"new_samples":0}
    C.save(root/"WORKER_STARTED.json",{"pid":os.getpid(),"ppid":os.getppid(),"schema":state["schema"]})
    permit=root/"ORIGINAL_SERVICE_PERMIT.json"
    while not permit.exists():
        C.need(time.monotonic()-started<15,"original service handshake deadline")
        time.sleep(.02)
    authorization=C.strict(C.read(permit))
    C.need(authorization["main_pid"]==os.getpid() and authorization["manifest_sha256"]==msha and
        authorization["observed_running"] is True,"held original service permit")
    frozen=C.strict(C.read(root/"FROZEN_ENVIRONMENT.private.json",4*C.MiB))
    C.need(all(os.environ.get(k)==v for k,v in frozen["environment"].items()),"exact worker environment")
    sinv=C.strict(C.read(root/"SOURCE_FINAL_INVENTORY.json",16*C.MiB))
    base=C.strict(C.read(root/"SOURCE_BASE_INVENTORY.json",16*C.MiB))
    cinv=C.strict(C.read(root/"COMPILER_INVENTORY.json",16*C.MiB))
    harnesses=C.strict(C.read(root/"HARNESS_OVERLAYS.json"))
    overlay=C.strict(C.read(capsule/"inputs/SOURCE_OVERLAY.json",4*C.MiB))
    input_snapshot=C.strict(C.read(root/"PREPARED_INPUT_SNAPSHOT.json",8*C.MiB))
    import held_commands as H
    H.START=started;H.DEADLINE=started+7185
    # Same monitor and held-leader functions. Its native capacity now covers
    # both original build directories together, with the original 4 GiB cap.
    H.NATIVE=native_root
    phases=[]
    def phase(label,argv,seconds,cpu=(1800,1900),address_space=None,file_cap=256*C.MiB,cwd=None):
        Q.verify_tools(frozen["tools"])
        request={"schema":"fee-act.production.phase-request.r0","argv":[str(x) for x in argv],
            "CPU_soft_hard":list(cpu),"AS_bytes":address_space,"file_bytes":file_cap,
            "wall_seconds":seconds,"retry":0}
        path=root/"stages"/(label+".phase.json");C.save(path,request)
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        code=H.run(label,[frozen["tools"]["python3"]["path"],"-I","-S","-B",
                         str(capsule/"controls/stage_entry.py"),str(path)],seconds+2,
                         cwd=source/"codex-rs" if cwd is None else cwd)
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        item={"label":label,"returncode":code,"reaped_children_user_cpu_delta":after.ru_utime-before.ru_utime,
              "reaped_children_system_cpu_delta":after.ru_stime-before.ru_stime,
              "per_process_limits":request,"maximum_children_rss_kib":after.ru_maxrss}
        phases.append(item);C.save(root/"stages"/(label+".resource.json"),item)
        C.need(code==0,"original phase failed, no retry: "+label)
        return root/"stages"/(label+".stdout")
    T={k:v["selected_path"] for k,v in frozen["tools"].items()}
    mutable=None
    try:
        C.save(root/"ENVIRONMENT_BEFORE.json",prepare.audit_environment(frozen))
        C.save(root/"SOURCE_BEFORE.json",Q.recheck_inventory(source,sinv,harnesses))
        C.save(root/"COMPILER_BEFORE.json",Q.recheck_inventory(compiler,cinv))
        C.need(Q.product_inventory(root/"prepared")==input_snapshot,"original byte-only inputs")
        C.save(root/"PREPARED_INPUTS_BEFORE.json",input_snapshot,8*C.MiB)
        mutable=PC.mutable_start(source,overlay,harnesses)
        C.save(root/"preparation/MUTABLE_BEFORE.json",mutable,128*C.MiB)
        bindings={}
        state["formal_build_invocations"]+=1
        phase("preparation_B3_initial",[T["python3"],"-B",source/"hia/build.py",
            "--hepta-root",compiler,"--output",current],1200,cpu=(1800,1900),cwd=source)
        bindings["initial"]=PC.formal_binding(current,source)
        original_native=Q.product_inventory(current)
        C.save(root/"preparation/INITIAL_NATIVE_INVENTORY.json",original_native,8*C.MiB)
        C.save(root/"preparation/INITIAL_FORMAL_BINDING.json",bindings["initial"])
        features="codex-hepta-neuron/fee-aware-act-native,codex-hepta-neuron/gaussian-pairwise-forecast-native"
        scoped=["-p","codex-hepta-neuron","-p","codex-utils-hia-native","--locked","--offline","--features",features]
        phase("preparation_fix",[T["just"],"fix",*scoped],2400)
        PC.capture_revision(source,sinv,harnesses,mutable,root,"after_fix",started+7175)
        phase("preparation_fmt",[T["just"],"fmt"],600)
        PC.capture_revision(source,sinv,harnesses,mutable,root,"after_fmt",started+7175)
        phase("preparation_bazel_update",[T["just"],"bazel-lock-update"],900,cwd=source)
        final=PC.capture_revision(source,sinv,harnesses,mutable,root,"after_locks",started+7175)
        phase("preparation_fmt_check",[T["just"],"fmt","--check"],600)
        phase("preparation_bazel_check",[T["just"],"bazel-lock-check"],300,cwd=source)
        final_inventory=PC.actual_inventory(final,sinv,harnesses)
        final_harness={r["path"]:{k:r[k] for k in ("bytes","sha256")} for r in final["files"] if r["path"] in harnesses}
        C.save(root/"preparation/FINAL_SOURCE_INVENTORY.json",final_inventory,16*C.MiB)
        C.save(root/"preparation/FINAL_HARNESS_PINS.json",final_harness)
        Q.recheck_inventory(source,final_inventory,final_harness)
        C.need(Q.product_inventory(current)==original_native,"initial B3 products unchanged by fix")
        initial=native_root/"initial"
        C.need(not initial.exists(),"new original initial-product location")
        os.rename(current,initial);C.fsync_dir(native_root)
        C.need(Q.product_inventory(initial)==original_native,"same initial products after rename")
        state["formal_build_invocations"]+=1
        phase("preparation_B3_final",[T["python3"],"-B",source/"hia/build.py",
            "--hepta-root",compiler,"--output",current],1200,cpu=(1800,1900),cwd=source)
        bindings["final"]=PC.formal_binding(current,source)
        C.save(root/"preparation/FINAL_FORMAL_BINDING.json",bindings["final"])
        phase("preparation_clippy",[T["just"],"clippy",*scoped],2400)
        Q.recheck_inventory(source,final_inventory,final_harness)
        Q.recheck_inventory(compiler,cinv)
        C.need(Q.product_inventory(initial)==original_native,"initial products remain exact")
        C.need(PC.formal_binding(current,source)==bindings["final"],"final formal binding unchanged")
        proposed,proposed_harness=PC.proposed_inputs(source,overlay,harnesses,mutable,final,base)
        C.save(root/"preparation/FORMATTED_SOURCE_OVERLAY.json",proposed,16*C.MiB)
        C.save(root/"preparation/FORMATTED_HARNESSES.json",proposed_harness,2*C.MiB)
        import difflib
        patch=[]
        for name in mutable["allowed_paths"]:
            old=mutable["files"][name]["content"];new=C.read(source/name,16*C.MiB).decode()
            patch.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                fromfile="preparation-input/"+name,tofile="preparation-output/"+name))
        C.write_new(root/"preparation/FIX_FMT_LOCK_TEXT.diff","".join(patch).encode(),16*C.MiB)
        # Exact mode changes and full before/after text have separate originals.
        C.save(root/"preparation/PHASE_RESULTS.json",phases,4*C.MiB)
        C.save(root/"preparation/FORMAL_BINDINGS.json",bindings)
        complete=Q.seal_tree(native_root,root/"products/COMPLETE_FORMAL_NATIVE.zip",512*C.MiB,archive_cap=256*C.MiB)
        C.save(root/"products/FORMAL_CUSTODY.json",complete)
        C.save(root/"NATIVE_PRODUCTS_BEFORE.json",Q.product_inventory(native_root),8*C.MiB)
        C.save(root/"NATIVE_PRODUCTS_AFTER.json",Q.product_inventory(native_root),8*C.MiB)
        C.save(root/"ENVIRONMENT_AFTER.json",prepare.audit_environment(frozen))
        C.save(root/"SOURCE_AFTER.json",Q.recheck_inventory(source,final_inventory,final_harness))
        C.save(root/"COMPILER_AFTER.json",Q.recheck_inventory(compiler,cinv))
        C.need(Q.product_inventory(root/"prepared")==input_snapshot,"prepared bytes unchanged")
        C.save(root/"PREPARED_INPUTS_AFTER.json",input_snapshot,8*C.MiB)
        C.save(root/"preparation/PREPARATION_SCOPE.json",{
            "formal_build_invocations":2,"application_calls":0,"test_runner_invocations":0,
            "source_changes":len(final["changes"]),"proposed_source_files":len(proposed["files"]),
            "requires_qualification_count_revision":proposed["requires_qualification_count_revision"],
            "source_qualification_granted":False,"native_qualification_granted":False})
        phase("preparation_saved_reader",[T["python3"],"-I","-S","-B",
            capsule/"controls/entry.py","read_preparation",capsule,msha,root],90,
            cpu=(60,65),address_space=C.GiB,file_cap=32*C.MiB,cwd=source)
        C.need([p["label"] for p in phases]==protocol["preparation_phase_names"],
            "all exact preparation phases once")
        state.update(status="prepared-for-review",phases=phases,
            source_changes=final["changes"],proposed_source_files=len(proposed["files"]),
            source_qualification_granted=False,native_qualification_granted=False,
            elapsed_seconds=time.monotonic()-started)
        C.need(state["elapsed_seconds"]<7185,"whole preparation worker final wall")
        C.save(root/"WORKER_RESULT.json",state,4*C.MiB)
        for path in (root/"preparation",root/"stages",root/"products",root):C.fsync_dir(path)
        C.need(time.monotonic()-started<7185,"post-fsync preparation worker wall")
    except BaseException as error:
        # Preserve actual partial edits after a failed tool, without retrying
        # any formatter/build and within the original remaining deadline.
        state["partial_source_snapshot"]={"attempted":False}
        if mutable is not None and time.monotonic()<started+7160:
            try:
                partial=PC.capture_revision(source,sinv,harnesses,mutable,root,
                                            "failure_snapshot",started+7175)
                state["partial_source_snapshot"]={"attempted":True,"complete":True,
                    "changed_files":len(partial["changes"])}
            except BaseException as custody_error:
                state["partial_source_snapshot"]={"attempted":True,"complete":False,
                    "error":{"type":type(custody_error).__name__,"message":str(custody_error)}}
        state.update(status="failed",error={"type":type(error).__name__,"message":str(error),
            "traceback":traceback.format_exc()},phases=phases,elapsed_seconds=time.monotonic()-started)
        C.save(root/"FAILURE.json",state,8*C.MiB)
        raise
