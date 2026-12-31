"""Single bounded subprocess for synthetic binding controls; no actual NPZ files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

SOURCE_NAMES = ('joint_convex_adapter.py', 'joint_convex_runtime.py', 'kappa_fixture.py', 'peer_review/AGGREGATE_KAPPA_GAIN_BOUND_V1_ZH.md', 'peer_review/CONVEX_JOINT_INDEPENDENT_REVIEW_V1_ZH.md', 'peer_review/CONVEX_JOINT_REVIEW_IDENTITIES_V1.json', 'qualify_binding.py', 'run_joint_convex_audit.py', 'run_joint_convex_operator.py', 'solver_source/FROZEN_SCALAR_SOURCE_IDENTITY.json', 'solver_source/QUALIFICATION_FREEZE_V1.json', 'solver_source/QUALIFICATION_PROTOCOL_ZH.md', 'solver_source/THEORY_ZH.md', 'solver_source/convex_joint.py', 'solver_source/frozen_scalar.py', 'solver_source/qualification_v1/OPERATOR.json', 'solver_source/qualification_v1/RESULTS.json', 'solver_source/run_qualification.py', 'solver_source/test_convex_joint.py', 'test_joint_convex_binding.py', 'uniform_evidence.py', 'uniform_exact.py', 'uniform_io.py')
PROFILE = {"cpus":1,"threads":1,"address_space_bytes":536870912,
           "cpu_seconds":60,"wall_seconds":60,"file_bytes":8388608}


def identity(path):
    raw = path.read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze",required=True)
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--out",required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    freeze_path, out = Path(args.freeze), Path(args.out)
    freeze_identity = identity(freeze_path)
    if freeze_identity["sha256"] != args.freeze_sha256:
        raise ValueError("execution freeze identity mismatch")
    freeze = json.loads(freeze_path.read_text())
    if freeze.get("profile") != PROFILE or set(freeze.get("files",{})) != set(SOURCE_NAMES):
        raise ValueError("execution freeze schema or profile mismatch")
    before = {name:identity(root/name) for name in SOURCE_NAMES}
    if before != freeze["files"]:
        raise ValueError("source identities differ from execution freeze")
    out.mkdir(parents=True,exist_ok=False)
    cpu = min(os.sched_getaffinity(0))
    env = dict(os.environ)
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
        env[name] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    def setup():
        os.sched_setaffinity(0,{cpu})
        resource.setrlimit(resource.RLIMIT_AS,(PROFILE["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_CPU,(PROFILE["cpu_seconds"],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE,(PROFILE["file_bytes"],)*2)
    started = time.perf_counter()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    stdout = stderr = ""
    code, error = None, None
    try:
        child = subprocess.run([sys.executable,"-I","-B",str(root/"test_joint_convex_binding.py"),
            "--out",str(out/"BINDING_CONTROL_RESULTS_V1.json")],cwd=root,env=env,
            preexec_fn=setup,capture_output=True,text=True,timeout=PROFILE["wall_seconds"])
        code, stdout, stderr = child.returncode, child.stdout, child.stderr
    except BaseException as exc:
        error = {"type":type(exc).__name__,"message":str(exc)}
    wall = time.perf_counter()-started
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = {name:identity(root/name) for name in SOURCE_NAMES}
    result_path = out/"BINDING_CONTROL_RESULTS_V1.json"
    report = json.loads(result_path.read_text()) if result_path.exists() else None
    receipt = {"schema":"hepta.joint-convex-readonly.binding-operator.v1",
        "freeze":freeze_identity,"source_before":before,"source_after":after,
        "sources_unchanged":before==after,"profile":PROFILE,"selected_cpu":cpu,
        "python":sys.version,"exit_code":code,"error":error,
        "completed":code==0 and error is None and before==after and bool(report and report["passed"]),
        "wall_seconds":wall,"user_cpu_seconds":usage_after.ru_utime-usage_before.ru_utime,
        "system_cpu_seconds":usage_after.ru_stime-usage_before.ru_stime,
        "cpu_seconds":usage_after.ru_utime+usage_after.ru_stime-usage_before.ru_utime-usage_before.ru_stime,
        "child_peak_rss_kib":usage_after.ru_maxrss,"stdout":stdout,"stderr":stderr,
        "result":identity(result_path) if result_path.exists() else None,
        "actual_npz_loads":0,"actual_candidate_constructions":0,"optimizer_calls":0,"model_forwards":0,
        "total_logical_io_bytes":None,"total_physical_io_bytes":None}
    (out/"BINDING_OPERATOR_RECEIPT_V1.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"completed":receipt["completed"],"tests":report["tests_run"] if report else None,
        "failures":report["failures"] if report else None,"errors":report["errors"] if report else None,
        "adapter_calls":report["adapter_calls"] if report else None,"wall_seconds":wall,
        "cpu_seconds":receipt["cpu_seconds"],"rss_kib":receipt["child_peak_rss_kib"]}))
    return 0 if receipt["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
