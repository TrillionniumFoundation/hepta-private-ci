"""One v17 private CPU N12 caller. ROOT dispatches; no install or nested job.
Input: HEPTA_PRIVATE_INPUT_ROOT; five whole pinned private files named below.
Output: N12_RESULT.json in the existing work directory identified by
HEPTA_PRIVATE_INPUT_ATTESTATION; zero command-line arguments, mode0600.
Outer protocol must also retain hepta-input-attestation.json and
hepta-process-resources.json; this caller does not fabricate those records.
"""
import hashlib
import json
import math
import os
import resource
import stat
import sys
import time
import types

START_WALL = time.monotonic()
WORK_CPU_ABSOLUTE = 38.0
WORK_WALL = 48.0
MAX_OUTPUT = 3*1024*1024
PINS = {
 "private_policy_material.json": (55519,"64a67587b841437fff644365943534b186b78437e7a88010bcd895aafebc6e9b"),
 "guarded_count_union_target.json": (292301,"8d8d4e065830de7727abbcb07a5777ba5a3460a3cd8d9a9301d833cc88e333b6"),
 "original_exact_geometry.py": (6580,"c02dadbcbcc76e91e649518966f304070fa0199fc12436c5f50f634bc6bdf27e"),
 "minimax_count_union.py": (60513,"8f6195b707cb8f7a9a5ea80c6146742bdf11370bd3c015b3f95cfe922396e9d5"),
 "N10_actual_private_result.json": (1112483,"7dbace00f141e8bb303a1cce83fd003b8260cf2d56f2d827d0c027bd7e6eccd2"),
}
THREAD_ENV = ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS")

def need(ok, why):
    if not ok:
        raise ValueError(why)

def check():
    if time.process_time() >= WORK_CPU_ABSOLUTE:
        raise TimeoutError("total child CPU work deadline38s")
    if time.monotonic()-START_WALL >= WORK_WALL:
        raise TimeoutError("caller work wall deadline48s")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_private(root,name):
    check()
    size,digest = PINS[name]
    path = os.path.join(root,name)
    flags = os.O_RDONLY | getattr(os,"O_NOFOLLOW",0)
    fd = os.open(path,flags)
    try:
        info = os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and
             stat.S_IMODE(info.st_mode) == 0o600 and info.st_size == size,
             "whole owner0600 private regular input")
        with os.fdopen(fd,"rb",closefd=False) as handle:
            raw = handle.read(size+1)
        need(len(raw) == size and sha(raw) == digest,"whole private input pin")
    finally:
        os.close(fd)
    return raw

def resources():
    names = ("CPU","AS","FSIZE","NOFILE","CORE")
    return dict(limits={name:list(resource.getrlimit(getattr(resource,"RLIMIT_"+name)))
                        for name in names},
                affinity=sorted(os.sched_getaffinity(0)),
                nice=os.getpriority(os.PRIO_PROCESS,0),
                total_process_CPU_seconds=time.process_time(),
                caller_wall_seconds=time.monotonic()-START_WALL,
                maxrss_native_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

def admit_private_profile(snapshot):
    expected = dict(CPU=[45,46],AS=[1073741824,1073741824],
                    FSIZE=[4194304,4194304],NOFILE=[64,64],CORE=[0,0])
    need(snapshot["limits"] == expected and len(snapshot["affinity"]) == 1 and
         snapshot["nice"] >= 15,
         "actual v17 private CPU child limits required; public600 forbidden")

def module_from_whole(name,filename,raw):
    module = types.ModuleType(name)
    module.__file__ = filename
    exec(compile(raw,filename,"exec",dont_inherit=True),module.__dict__)
    return module

def write_new_private(path,raw):
    need(0 < len(raw) <= MAX_OUTPUT,"bounded private result")
    fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    try:
        os.fchmod(fd,0o600)
        with os.fdopen(fd,"wb",closefd=False) as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        need(stat.S_IMODE(os.fstat(fd).st_mode) == 0o600,"private output0600")
    finally:
        os.close(fd)
    with open(path,"rb") as handle:
        need(handle.read(MAX_OUTPUT+1) == raw,"whole private output readback")

def main():
    attestation = os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION","")
    need(os.path.isabs(attestation) and
         os.path.basename(attestation) == "hepta-input-attestation.json",
         "actual private protocol absolute attestation path")
    output_dir = os.path.dirname(attestation)
    need(os.path.isdir(output_dir) and
         stat.S_ISREG(os.stat(attestation,follow_symlinks=False).st_mode),
         "existing private work and original regular attestation")
    report = dict(schema="N12.private-v17-caller-result.v1",status="failed",success=False,
        model_calls=0,solver_calls=0,actual_F32_actor_calls=0,raw_encoder_forwards=0,
        automatic_adoption=False,global_optimum_or_infeasibility_claimed=False,
        private_inputs=True,provider_flag="--colab-private-inputs-v1",
        provider_limits_modified=False,dependency_installations=0,
        work_total_child_CPU_deadline_seconds=WORK_CPU_ABSOLUTE,
        outer_protocol_attestation_and_process_resources_required=True,
        original_N8_RESULT_MANIFEST_binding_owned_by_ROOT=True,
        preserved_N10_actual_result_attestation_admission_owned_by_ROOT=True,
        continuation_is_new_algorithm_not_old_optimizer_rerun=True)
    phase = "resource_admission"
    try:
        entry = resources()
        report["resource_entry"] = entry
        admit_private_profile(entry)
        check()
        root = os.environ.get("HEPTA_PRIVATE_INPUT_ROOT","")
        need(os.path.isabs(root) and os.path.isdir(root),"actual private input root")
        phase = "whole_private_inputs"
        data = {name:read_private(root,name) for name in PINS}
        report["verified_whole_input_pins"] = {
            name:dict(bytes=PINS[name][0],sha256=PINS[name][1]) for name in PINS}
        phase = "whole_source_compile"
        geometry = module_from_whole("n12_exact_geometry",
            os.path.join(root,"original_exact_geometry.py"),data["original_exact_geometry.py"])
        solver = module_from_whole("n12_minimax_union",
            os.path.join(root,"minimax_count_union.py"),data["minimax_count_union.py"])
        material = solver.load_json(data["private_policy_material.json"])
        need(material["native_input_bundle_checked"] is True and
             material["actual_N8_native_evidence_bound"] is False,
             "actual extractor material, ROOT retains separate evidence admission")
        phase = "existing_numpy_qualification"
        need("numpy" not in sys.modules,"qualify NumPy before numerical import")
        for name in THREAD_ENV:
            os.environ[name] = "1"
        sys.dont_write_bytecode = True
        check()
        import numpy as np
        check()
        need(np.dtype(np.float64).itemsize == 8 and np.finfo(np.float64).eps == 2.0**-52,
             "existing NumPy binary64 qualification")
        probe = np.asarray([[1.0,2.0],[3.0,4.0]],dtype=np.float64)
        need(bool(np.array_equal(probe @ np.eye(2,dtype=np.float64),probe)) and
             bool(np.isfinite(np.exp(np.asarray([0.0,1.0],dtype=np.float64))).all()),
             "existing analytic matrix/exp APIs")
        eig_values,eig_vectors=np.linalg.eigh(np.asarray([[2.0,1.0],[1.0,2.0]]))
        need(bool(np.allclose(eig_values,np.asarray([1.0,3.0]),rtol=0,atol=2e-14)) and
             bool(np.allclose((eig_vectors*eig_values[None,:])@eig_vectors.T,
                np.asarray([[2.0,1.0],[1.0,2.0]]),rtol=0,atol=2e-14)),
             "existing symmetric eigensystem API; no dependency installation")
        report["numpy_qualification"] = dict(version=np.__version__,
            module_file=np.__file__,dtype_float64_bytes=8,
            thread_environment={name:os.environ[name] for name in THREAD_ENV},
            affinity=sorted(os.sched_getaffinity(0)),installation_performed=False,
            full_environment_binary_pin_claimed=False)
        admit_private_profile(resources())
        phase = "one_preconditioned_minimax_continuation"
        check()
        report["solver_calls"] = 1
        report["numerical_result"] = solver.solve_count_union_minimax(
            np,geometry,material,data["guarded_count_union_target.json"],
            data["N10_actual_private_result.json"],check)
        check()
        numerical = report["numerical_result"]
        report["success"] = bool(numerical["success"])
        report["status"] = numerical["status"]
        report["native_F32_and_original96_still_required"] = True
        phase = "numerical_returned"
    except Exception as error:
        report.update(status="caller_failed_or_budget_limited",success=False,
            error=dict(type=type(error).__name__,message=str(error)[:2048]))
    report["final_phase"] = phase
    report["prepublication_resources"] = resources()
    report["timing_scope"] = "process CPU is total child CPU; this snapshot precedes result publication"
    report["actual_F32_model_acceptance_claimed"] = False
    report["all_blockers_closed"] = False
    raw = (json.dumps(report,sort_keys=True,separators=(",",":"),
                       allow_nan=False,ensure_ascii=True)+"\n").encode("ascii")
    path = os.path.join(output_dir,"N12_RESULT.json")
    write_new_private(path,raw)
    summary = dict(schema="N12.private-v17-caller-terminal.v1",
        status=report["status"],numerical_proposal_success=report["success"],
        result=dict(path=path,bytes=len(raw),sha256=sha(raw)),
        postpublication_total_process_CPU_seconds=time.process_time(),
        postpublication_caller_wall_seconds=time.monotonic()-START_WALL,
        actual_F32_model_acceptance_claimed=False,
        outer_protocol_attestation_and_process_resources_required=True)
    print(json.dumps(summary,sort_keys=True,separators=(",",":"),allow_nan=False))

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(json.dumps(dict(schema="N12.private-v17-caller-terminal.v1",
            status="caller_publication_or_setup_failure",
            error=dict(type=type(error).__name__,message=str(error)[:2048]),
            actual_F32_model_acceptance_claimed=False),
            sort_keys=True,separators=(",",":"),allow_nan=False))
        sys.exit(1)
