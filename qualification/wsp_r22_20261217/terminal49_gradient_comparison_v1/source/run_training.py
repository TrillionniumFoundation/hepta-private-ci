"""One frozen GD/Adam comparison on the same64 targets and49-word ball.

This performs gradient training on previously exposed development data.
No fresh entropy, new encoder pass, or original/live weight write occurs.
"""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types

HERE=Path(__file__).resolve().parent
THREADS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
         "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
CODE_BINDINGS=("run_training.py","gradient_core.py","gradient_validation.py","qualify_gradient.py","PROTOCOL_FROZEN.json","run_realize.py","realize_core.py","realize_io.py","owned_shadow.py","qualify.py","PROTOCOL.json","policy_core.py","retained_io.py","resume_ir.py","CB_V2_PROTOCOL.json","CB_V2_SOURCE_LOCK.json","qual_projection.py","qual_route_t6.py","qual_terminal_substitution.py","qual_objective.py")

def need(ok,message):
    if not ok:raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def source_read(path,maximum=1048576):
    p=Path(path);fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size<=maximum,"bounded source file")
        chunks=[];n=0
        while True:
            b=os.read(fd,min(1048576,maximum+1-n))
            if not b:break
            chunks.append(b);n+=len(b);need(n<=maximum,"bounded source extent")
        stable=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(stable(before)==stable(os.fstat(fd))==stable(p.lstat()),"stable source inode")
        return b"".join(chunks)
    finally:os.close(fd)

def package(expected):
    need(type(expected) is str and len(expected)==64
         and all(c in "0123456789abcdef" for c in expected),"full source-lock argument")
    raw=source_read(HERE/"SOURCE_LOCK.json")
    need(identity(raw)["sha256"]==expected,"outer request pins source lock")
    lock=json.loads(raw);need(lock["schema"]=="hepta.wsp.r22.terminal-weight-realization.source-lock.v1",
                              "source-lock schema")
    files={};size=0
    for name,pin in lock["files"].items():
        need(Path(name).name==name and name!="SOURCE_LOCK.json","flat package source")
        b=source_read(HERE/name);need(identity(b)==pin,"exact source pin:"+name)
        files[name]=b;size+=len(b);need(size<=2097152,"source bundle limit")
    need(set(CODE_BINDINGS)|{"QUALIFICATION.json"}<=set(files),"complete qualified source")
    return files,identity(raw)

def module(name,raw,path):
    need(name not in sys.modules,"fresh pinned module namespace:"+name)
    m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,m.__file__,"exec"),m.__dict__)
    return m

def cgroup(exe):
    memberships=[l.split("::",1)[1] for l in Path("/proc/self/cgroup").read_text().splitlines()
                 if l.startswith("0::")]
    need(len(memberships)==1,"one cgroup-v2 membership")
    root=Path("/sys/fs/cgroup").resolve();leaf=(root/memberships[0].lstrip("/")).resolve()
    need(leaf==root or root in leaf.parents,"mounted cgroup")
    memory=[];cpu=[]
    for node in (leaf,*leaf.parents):
        if node!=root and root not in node.parents:break
        if (node/"memory.max").is_file():
            s=(node/"memory.max").read_text().strip()
            if s!="max":memory.append(int(s))
        if (node/"cpu.max").is_file():
            q,p=(node/"cpu.max").read_text().split()
            if q!="max":cpu.append(F(int(q),int(p)))
        if node==root:break
    need(memory and min(memory)<=exe["memory_max_bytes"],"finite enforced memory cap")
    need(cpu and min(cpu)<=F(exe["cpu_quota_percent"],100),"finite enforced CPU quota")
    return {"cgroup":memberships[0],"effective_memory_max_bytes":min(memory),
            "effective_CPU_cores_exact":str(min(cpu))}

def main(expected):
    start=time.monotonic();cpu_start=time.process_time();os.umask(0o077)
    sys.dont_write_bytecode=True;sys.set_int_max_str_digits(10000)
    files,package_pin=package(expected)
    io=module("retained_io",files["retained_io.py"],HERE/"retained_io.py")
    policy=module("policy_core",files["policy_core.py"],HERE/"policy_core.py")
    resume=module("resume_ir",files["resume_ir.py"],HERE/"resume_ir.py")
    core=module("realize_core",files["realize_core.py"],HERE/"realize_core.py")
    adapter=module("realize_io",files["realize_io.py"],HERE/"realize_io.py")
    shadow=module("owned_shadow",files["owned_shadow.py"],HERE/"owned_shadow.py")
    training=module("gradient_core",files["gradient_core.py"],HERE/"gradient_core.py")
    validation=module("gradient_validation",files["gradient_validation.py"],HERE/"gradient_validation.py")
    protocol=io.parse(files["PROTOCOL.json"]);cb=io.parse(files["CB_V2_PROTOCOL.json"])
    need(identity(files["PROTOCOL_FROZEN.json"])==protocol["frozen_gradient_protocol"],
         "original pre-result gradient-comparison protocol bytes")
    need(os.environ.get("PYTHONPATH")==protocol["execution"]["PYTHONPATH"],
         "same original bound numeric dependency paths")
    need(identity(files["CB_V2_PROTOCOL.json"])==protocol["target"]["protocol"]
         and identity(files["CB_V2_SOURCE_LOCK.json"])==protocol["target"]["source_lock"],
         "exact prepublished CB-v2 protocol/source identity")
    cb_lock=io.parse(files["CB_V2_SOURCE_LOCK.json"])
    need(all(identity(files[n])==cb_lock["files"][n] for n in
             ("policy_core.py","retained_io.py","resume_ir.py")),
         "unchanged qualified CB-v2 arithmetic/reader/importer")
    q=io.parse(files["QUALIFICATION.json"])
    need(q["status"]=="PASS" and q["source_sha256"]==
         {n:identity(files[n])["sha256"] for n in CODE_BINDINGS}
         and q["scientific_input_files_read"]==0 and q["actual_model_calls"]==0,
         "actual source-bound constructed qualification")
    need(F(protocol["method"]["real_margin_exact"])==core.MARGIN
         and F(protocol["method"]["proposal_margin_exact"])==core.PROPOSAL_MARGIN
         and tuple(protocol["method"]["checkpoints"])==core.CHECKPOINTS
         and protocol["method"]["sweeps"]==core.CHECKPOINTS[-1],
         "exact shared margin/checkpoint definitions")
    exe=protocol["execution"]
    need(sys.version_info[:3]==(3,12,16) and sys.byteorder=="little","fixed ROG Python")
    original=io.source_bundle(cb["original_source"]["directory"],cb)
    need(all(files["qual_"+name+".py"]==original["vendor/"+name+".py"]
             for name in ("projection","route_t6","terminal_substitution","objective")),
         "qualification used the unchanged original source functions")
    binding=io.parse(original["vendor/RUNTIME_BINDING.json"])
    python=binding["python"]
    need(Path(sys.executable).resolve()==Path(exe["python_path"]).resolve()
         and python["sha256"]==exe["python_sha256"],"same pinned original interpreter")
    io.read_bound(python["path"],{k:python[k] for k in ("bytes","sha256")},32*1024*1024)
    os.sched_setaffinity(0,set(exe["cpu_affinity"]))
    need(os.sched_getaffinity(0)==set(exe["cpu_affinity"])
         and all(os.environ.get(k)=="1" for k in THREADS),"frozen actual thread/CPU profile")
    for kind,want in ((resource.RLIMIT_AS,(exe["address_space_bytes"],)*2),
                      (resource.RLIMIT_CPU,(exe["cpu_soft_seconds"],exe["cpu_hard_seconds"])),
                      (resource.RLIMIT_FSIZE,(protocol["caps"]["output_file_bytes"],)*2),
                      (resource.RLIMIT_CORE,(0,0))):
        old=resource.getrlimit(kind)
        need(old[1]==resource.RLIM_INFINITY or old[1]>=want[1],"no raising inherited hard limit")
        resource.setrlimit(kind,want)
    if os.getpriority(os.PRIO_PROCESS,0)<exe["nice"]:
        os.nice(exe["nice"]-os.getpriority(os.PRIO_PROCESS,0))
    resources=cgroup(exe)
    out=Path(protocol["output_directory"])
    need(out.is_absolute() and out.parent.resolve()==out.parent,"owned output parent")
    disk=os.statvfs(out.parent)
    need(disk.f_bavail*disk.f_frsize>=exe["minimum_free_output_bytes"],"free evidence reserve")
    def alarm(*_):raise TimeoutError("frozen700-second finalization alarm")
    signal.signal(signal.SIGALRM,alarm);signal.alarm(exe["alarm_seconds"])
    def check():
        if time.monotonic()-start>exe["science_seconds"]:
            raise TimeoutError("frozen650-second science cap")
    snapshot=out/"frozen_original"
    modules=io.bind_modules(original,snapshot)
    common=modules["common"];e=common.Evidence(out)
    cost=defaultdict(int);phase="source admission"
    try:
        e.save("STARTED.json",{"source_lock":package_pin,"protocol":identity(files["PROTOCOL.json"]),
                "target_v2_COMPLETE":protocol["target"]["complete"],"new_holdout":False,
                "original_source_writes":0,"production_writes":0})
        for name,raw in sorted(original.items()):e.raw("frozen_original/"+name,raw)
        for name,raw in sorted(files.items()):e.raw("frozen_package/"+name,raw)
        e.save("RESOURCE_ADMISSION.json",resources)
        phase="sealed abstract-target and old-IR admission"
        target=adapter.read_target(protocol,io,policy,common,check,e.raw,cost)
        ir,root_records,hidden_document,topology,statistics,provenance=resume.read_prior(
            cb,io,policy,modules["terminal_substitution"],cost,check,e.raw)
        need(set(target["actions"])==set(ir["active_classes"]),"same active-class target universe")
        phase="original302 data and whole64 law admission"
        worlds,classes=io.load_worlds(original,snapshot,modules,cb,cost,check,e.save)
        fresh=policy.build_ir(worlds,modules["terminal_substitution"],cb["caps"],check)
        need([policy.export_root(r) for r in fresh["roots"]]==root_records
             and classes.export_active(fresh["active_classes"])==hidden_document["active_classes"],
             "fresh original302 IR and hidden exactly match sealed target inputs")
        adapter.attach_full_original_outputs(worlds,original,io,modules,cost,check)
        parent=adapter.read_parent_again(original,io,modules,cost)
        original_head,head_pin=adapter.original_branch(original,cb,io,modules,cost)
        need(identity(original_head)=={"bytes":protocol["parameter_family"]["payload_bytes"],
             "sha256":protocol["parameter_family"]["source_payload_sha256"]},
             "fixed complete projected branch identity")
        by_id=adapter.class_and_world_cache(classes,worlds)
        phase="original numerical profile and cached full4x48 control"
        import numpy as np
        numeric=module("numeric_profile",original["vendor/numeric_profile.py"],
                       snapshot/"vendor/numeric_profile.py")
        before=numeric.numeric_profile(np,binding["numeric_profile"])
        e.save("NUMERIC_PROFILE_BEFORE.json",before)
        prepared=modules["projection"].prepare_parent(np,parent)
        need(b"".join(prepared["projected"][k].tobytes(order="C")
                       for k in modules["projection"].SHAPES)==original_head,
             "actual branch exactly reconstructed from immutable parent")
        baseline=adapter.baseline_head_gate(np,original_head,worlds,by_id,core,modules,cost,check)
        e.save("ORIGINAL_HEAD_GATE.json",baseline)
        ids=sorted(target["actions"])
        hidden=[list(__import__("struct").unpack("<48d",by_id[k]["hidden"])) for k in ids]
        problem=core.prepare(hidden,[target["actions"][k] for k in ids],
                             core.source_coordinates(original_head))
        e.save("TARGET_BINDING.json",{
            "target_complete":protocol["target"]["complete"],
            "active_assignment_identity":target["active_assignment_identity"],
            "source_head":identity(original_head),"active_classes":len(ids),
            "hidden48_identity":identity(common.canonical(hidden_document["active_classes"])),
            "inactive_T6_actions_free":True,"independent_original_law_admission":64})
        # Bind completed direct evidence without rerunning or altering its candidate.
        phase="completed direct comparator identity"
        direct={}
        dp=protocol["direct_comparator"]
        for name,key in (("COMPLETE.json","complete"),("MANIFEST.json","manifest"),("RESULTS.json","result")):
            raw=io.read_bound(Path(dp["directory"])/name,dp[key],protocol["caps"]["input_file_bytes"])
            e.raw("direct_reference/"+name,raw);direct[name]=io.parse(raw)
            cost["direct_reference_files_read"]+=1;cost["direct_reference_bytes_read"]+=len(raw)
        need(direct["COMPLETE.json"]["results"]==dp["result"]
             and direct["COMPLETE.json"]["manifest"]==dp["manifest"],
             "completed direct result/manifest links")
        dr=direct["RESULTS.json"]
        need(dr["status"]=="ACTUAL_F64_TERMINAL_OPTIMUM_WITNESS"
             and dr["source_lock"]==dp["source_lock"]
             and dr["source_head"]==identity(original_head)
             and dr["target_v2_complete"]==protocol["target"]["complete"]
             and dr["target_active_assignment"]==target["active_assignment_identity"],
             "same completed direct target/source")
        direct49=[x for x in dr["serialized_actual_arms"] if x["name"]=="NEW49_ROW_BALL"]
        need(len(direct49)==1 and direct49[0]["candidate"]==dp["candidate"]
             and direct49[0]["active_targets_match"] is True
             and direct49[0]["development_gate"]==target["full_witness"]["gate"],
             "unique immutable direct49 comparator, no candidate selection")
        arms=[]
        for name in ("GD","ADAM"):
            check();phase="fixed "+name+" gradient training"
            trace=[]
            def attempted(record):
                cost["gradient_steps_attempted"]+=1
            def record_step(record):
                trace.append(record)
                if record["status"]=="VALID_IN_BALL_ITERATE":
                    cost["gradient_parameter_updates_completed"]+=1
            def record_checkpoint(record):
                e.save("private/"+name+"/checkpoint_"+str(record["step"]).zfill(4)+".json",record)
            try:
                fitted=training.fit(np,core,problem,original_head,name,
                    emit_step=record_step,emit_checkpoint=record_checkpoint,check=check,
                    emit_attempt=attempted)
            finally:
                e.save("private/"+name+"/STEP_TRACE.json",trace)
            e.save("private/"+name+"/METHOD_RESULT.json",fitted)
            chosen=fitted["candidate"]
            raw=core.serialize(original_head,chosen)
            mask=core.verify_image(original_head,raw)
            need(identity(raw)["sha256"]==fitted["candidate_sha256"],"chosen complete payload SHA")
            pin=e.raw("private/"+name+"/SELECTED.HEAD.f64",raw)
            need(io.read_bound(out/("private/"+name+"/SELECTED.HEAD.f64"),pin,65536)==raw,
                 "selected complete bytes read back")
            phase="actual "+name+" candidate all-row/all-root/inverse"
            shadow_path="private/"+name+"/SHADOW.HEAD.f64"
            e.raw(shadow_path,original_head)
            def validate(observed):
                need(observed==raw and identity(observed)==pin,"callback uses actual current candidate bytes")
                return validation.evaluate_fixed_candidate(
                    np,observed,original_head,worlds,by_id,target,core,modules,cost,check)
            actual,receipt=shadow.cycle(out/shadow_path,original_head,raw,validate)
            need(receipt["inverse_restored"] is True
                 and receipt["restored"]==identity(original_head),"candidate private inverse complete")
            cost["private_candidate_applications_completed"]+=1
            cost["private_inverse_restorations_completed"]+=1
            need(actual["original64_root_evaluations"]==64,"no target-mismatch early root skip")
            need(io.read_bound(head_pin["path"],head_pin["pin"],65536)==original_head,
                 "original source untouched")
            details={"method":name,"candidate":pin,"optimization":fitted,
                     "mask_and_budget":mask,"actual_validation":actual,
                     "private_apply_inverse":receipt,"production_adoption":False}
            e.save("private/"+name+"/ARM_RESULT.json",details)
            arms.append({"method":name,"candidate":pin,"optimizer_status":fitted["status"],
                "selected_step":fitted["selected_step"],
                "gradient_steps_attempted":fitted["gradient_steps_attempted"],
                "gradient_steps_completed":fitted["gradient_steps_completed"],
                "projection_steps":fitted["projection_steps"],
                "projection_nextafter_adjustments":fitted["projection_nextafter_adjustments"],
                "checkpoint_steps":fitted["checkpoint_steps"],
                "method_wall_seconds":fitted["method_wall_seconds"],
                "method_cpu_seconds":fitted["method_cpu_seconds"],
                "exact_admission":fitted["exact_admission"],
                "mask_and_budget":mask,
                "matches_all_active_targets":actual["matches_all_active_targets"],
                "active_target_mismatch_rows":len(actual["active_target_mismatch_rows"]),
                "actual_cached_hidden_rows":actual["actual_cached_hidden_rows"],
                "original64_root_evaluations":actual["original64_root_evaluations"],
                "development_gate":actual["development_gate"],
                "realizes_common_policy_optimum":actual["realizes_common_policy_optimum"],
                "private_source_restored":receipt["restored"],
                "quality_used_for_candidate_selection":False,
                "production_adoption":False})
        modules["projection"].verify_prepared(prepared)
        need(identity(common.canonical(parent))==modules["projection"].PARENT,
             "complete original parent object unmodified")
        need(io.read_bound(head_pin["path"],head_pin["pin"],65536)==original_head,
             "original source branch unchanged")
        need(io.source_bundle(cb["original_source"]["directory"],cb)==original
             and package(expected)[0]==files,"all old/new source files unchanged")
        after=numeric.numeric_profile(np,binding["numeric_profile"])
        need(before==after,"same numerical runtime after both optimizers")
        e.save("NUMERIC_PROFILE_AFTER.json",after);check()
        result={"schema":"hepta.wsp.r22.terminal49-gradient-comparison.result.v1",
                "status":"COMPLETE_FIXED_GD_ADAM_COMPARISON",
                "source_lock":package_pin,"protocol":identity(files["PROTOCOL.json"]),
                "frozen_gradient_protocol":identity(files["PROTOCOL_FROZEN.json"]),
                "source_head":identity(original_head),
                "target_v2_complete":protocol["target"]["complete"],
                "target_active_assignment":target["active_assignment_identity"],
                "gradient_arms":arms,"fixed_direct49":direct49[0],
                "fixed_direct_result":dp["result"],"direct_prior_counts":dr["counts"],
                "direct_prior_total_wall_seconds":dr["scientific_seconds"],
                "direct_prior_total_cpu_seconds":dr["cpu_seconds"],
                "direct_QP_only_timing":None,
                "direct_QP_only_timing_note":"Not separately measured in the completed direct job; not inferred or rerun.",
                "direct_original_scalar_and_v1_import_failure_costs_remain_retained":True,
                "objectives_differ":"Hard-halfspace min-norm QP versus full-batch squared-hinge projected gradients; same targets, coordinates and budget.",
                "counts":dict(cost),"scientific_seconds":time.monotonic()-start,
                "cpu_seconds":time.process_time()-cpu_start,
                "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                "gradient_training":True,"new_encoder_or_first_layer_calls":0,
                "new_holdout":False,"RNG_consumed":False,"production_writes":0,
                "automatic_adoption":False,
                "scope":"Posthoc old development data, all cached4x48 rows and original64 exact root laws. No fresh32, full encoder, all-model optimum or effect attributed solely to absence/presence of gradients."}
        e.complete(result)
        print(json.dumps({"status":result["status"],"result":e.files["RESULTS.json"],
              "complete":e.files["COMPLETE.json"],"counts":dict(cost),
              "seconds":result["scientific_seconds"]},sort_keys=True),flush=True)
    except BaseException as error:
        failed={"status":"FAILED_OR_INCOMPLETE_NO_FALSE_COMPARISON_CLAIM",
                "phase":phase,"error_type":type(error).__name__,"error":str(error),
                "traceback":traceback.format_exc(),"counts":dict(cost),
                "source_lock":package_pin,"production_writes":0,"automatic_retry":False}
        try:e.save("FAILED.json",failed)
        except BaseException as write_error:failed["failure_receipt_error"]=str(write_error)
        print(json.dumps(failed,sort_keys=True),flush=True)
        raise
    finally:signal.alarm(0)

if __name__=="__main__":
    need(not sys.flags.optimize,"real runner and qualification reject Python -O")
    need(len(sys.argv)==2,"one exact source-lock SHA argument")
    main(sys.argv[1])
