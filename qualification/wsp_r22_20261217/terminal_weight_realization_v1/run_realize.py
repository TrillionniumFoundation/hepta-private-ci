"""One frozen, bounded actual terminal-row realization attempt.

Only retained development data, fixed CB-v2 targets, and a private parameter
image are used. No encoder, first-layer call, gradient, new law, live write,
holdout read, or production adoption occurs.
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
CODE_BINDINGS=("run_realize.py","realize_core.py","realize_io.py","owned_shadow.py",
               "qualify.py","PROTOCOL.json","policy_core.py","retained_io.py",
               "resume_ir.py","CB_V2_PROTOCOL.json","CB_V2_SOURCE_LOCK.json",
               "qual_projection.py","qual_route_t6.py","qual_terminal_substitution.py",
               "qual_objective.py")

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
    protocol=io.parse(files["PROTOCOL.json"]);cb=io.parse(files["CB_V2_PROTOCOL.json"])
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
         "exact frozen solver parameters")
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
        arms=[];success=False;row_result=None
        def execute(name,coordinates,bias_only,primal):
            check()
            raw=core.serialize(original_head,coordinates,bias_only=bias_only)
            mask=core.verify_image(original_head,raw,bias_only=bias_only)
            pin=e.raw("private/checkpoints/"+name+".HEAD.f64",raw)
            back=io.read_bound(out/"private/checkpoints"/(name+".HEAD.f64"),pin,65536)
            need(back==raw,"whole candidate serialization/readback")
            shadow_name="private/shadow_"+name+".HEAD.f64"
            e.raw(shadow_name,original_head)
            def validate(observed):
                need(identity(observed)==pin and observed==raw,"callback consumes actual candidate image")
                return adapter.candidate_forward_and_roots(
                    np,observed,original_head,worlds,by_id,target,core,modules,cost,check)
            result,receipt=shadow.cycle(out/shadow_name,original_head,raw,validate)
            need(receipt["inverse_restored"] is True
                 and receipt["restored"]==identity(original_head),"verified private inverse")
            cost["private_candidate_applications_completed"]+=1
            cost["private_inverse_restorations_completed"]+=1
            need(io.read_bound(head_pin["path"],head_pin["pin"],65536)==original_head,
                 "original head source still byte-identical")
            details={"name":name,"candidate":pin,"mask_and_budget":mask,
                     "exact_real_admission":primal,"actual_validation":result,
                     "private_apply_inverse":receipt,"production_adoption":False}
            e.save("private/arms/"+name+".json",details)
            summary={"name":name,"candidate":pin,"mask_and_budget":mask,
                     "actual_validation_status":result["status"],
                     "active_targets_match":result["matches_all_active_targets"],
                     "actual_cached_hidden_rows":result["actual_cached_hidden_rows"],
                     "original64_root_evaluations":result["original64_root_evaluations"],
                     "development_gate":result["development_gate"],
                     "private_source_restored":receipt["restored"],
                     "source_and_protected_bytes_unchanged":True,
                     "production_adoption":False}
            arms.append(summary)
            return result["status"]=="ACTUAL_F64_WEIGHT_WITNESS_OF_EXACT_COMMON_POLICY_OPTIMUM"
        phase="original scalar-bias real interval"
        scalar=core.bias_interval(problem)
        e.save("private/SCALAR_REAL_INTERVAL.json",scalar)
        if scalar["candidate"] is not None:
            phase="actual scalar candidate apply/forward/root/inverse"
            success=execute("ORIGINAL_BIAS_ONLY",scalar["candidate"],True,scalar["admission"])
        if not success:
            phase="finite49-dimensional convex proposal"
            def emit(record):e.save("private/qp/checkpoint_"+str(record["sweep"]).zfill(4)+".json",record)
            row_result=core.solve(np,problem,emit,check)
            e.save("private/ROW_PROPOSAL.json",row_result)
            cost["closed_form_dual_coordinate_updates"]=row_result["coordinate_updates"]
            if row_result["candidate"] is not None:
                phase="actual49-word candidate apply/forward/root/inverse"
                success=execute("NEW49_ROW_BALL",row_result["candidate"],False,row_result["admission"])
        modules["projection"].verify_prepared(prepared)
        need(identity(common.canonical(parent))==modules["projection"].PARENT,
             "complete original parent object unmodified")
        need(io.read_bound(head_pin["path"],head_pin["pin"],65536)==original_head,
             "original source branch unchanged after all arms")
        need(io.source_bundle(cb["original_source"]["directory"],cb)==original
             and package(expected)[0]==files,"all old/new source files unchanged")
        after=numeric.numeric_profile(np,binding["numeric_profile"])
        need(before==after,"exact original numerical runtime unchanged")
        e.save("NUMERIC_PROFILE_AFTER.json",after)
        check()
        result={"schema":"hepta.wsp.r22.terminal-weight-realization.result.v1",
                "status":"ACTUAL_F64_TERMINAL_OPTIMUM_WITNESS" if success else "WEIGHT_REALIZATION_UNRESOLVED",
                "source_lock":package_pin,"protocol":identity(files["PROTOCOL.json"]),
                "source_head":identity(original_head),"target_v2_complete":protocol["target"]["complete"],
                "target_active_assignment":target["active_assignment_identity"],
                "scalar_interval_status":scalar["status"],
                "expanded_row_status":"SKIPPED_NARROWER_SCALAR_ALREADY_REALIZES_OPTIMUM" if row_result is None else row_result["status"],
                "serialized_actual_arms":arms,
                "actual_shared_weight_witness":success,
                "minimum_norm_global_optimality_claimed":False,
                "new_family_distinct_from_original_bias_profile":True,
                "all_physical_F64_parameter_infeasibility_claimed":False,
                "original_encoder_or_first_layer_calls":0,"backprop_calls":0,
                "gradient_training_steps":0,"new_graph_or_DP_or_occupancy_calls":0,
                "new_holdout":False,"production_writes":0,"automatic_adoption":False,
                "counts":dict(cost),"scientific_seconds":time.monotonic()-start,
                "cpu_seconds":time.process_time()-cpu_start,
                "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                "scope":"Actual F64 final-head on old cached projected hidden; fixed original A prefix and original64 whole-law root gates. Does not certify a full new encoder forward, new data, production, or all-network optimum."}
        e.complete(result)
        print(json.dumps({"status":result["status"],"result":e.files["RESULTS.json"],
              "complete":e.files["COMPLETE.json"],"counts":dict(cost),
              "seconds":result["scientific_seconds"]},sort_keys=True),flush=True)
    except BaseException as error:
        failed={"status":"FAILED_OR_INCOMPLETE_NO_FALSE_WEIGHT_OR_QUALITY_CLAIM",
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
