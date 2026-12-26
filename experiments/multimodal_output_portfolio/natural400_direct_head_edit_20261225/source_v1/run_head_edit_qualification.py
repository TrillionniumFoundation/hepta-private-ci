"""One fresh fixed qualification child; imports follow complete source admission."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

ENTERED,CPU_ENTERED=time.monotonic(),time.process_time()
parser=argparse.ArgumentParser()
parser.add_argument("--request",required=True)
args=parser.parse_args()
request=json.loads(Path(args.request).read_bytes())
source=Path(__file__).resolve().parent
output=Path(request["science_output"])
raw_manifest=(source/"SOURCE_MANIFEST.json").read_bytes()
if hashlib.sha256(raw_manifest).hexdigest()!=request["source_manifest_sha256"]:
    raise SystemExit("Science manifest differs before candidate imports")
for name,item in json.loads(raw_manifest)["files"].items():
    rel=Path(name);path=source/rel
    if (rel.is_absolute() or ".." in rel.parts or rel.as_posix()!=name
            or path.is_symlink() or not path.resolve(strict=True).is_relative_to(source)):
        raise SystemExit("Unsafe frozen member")
    raw=path.read_bytes()
    if len(raw)!=item["bytes"] or hashlib.sha256(raw).hexdigest()!=item["sha256"]:
        raise SystemExit("Frozen bytes differ before candidate imports")
sys.path.insert(0,str(source))
from head_edit_filesystem import encode,manifest,write,file_sha
from head_edit_environment import identity as environment_identity

identity={key:request[key] for key in
          ("role","source_manifest_sha256","executor_manifest_sha256","commit")}
captured_job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
errors,failure,result,store,budget=[],None,None,None,None
def retain(name,value):write(output/name,encode(value))
def attempt(name,operation):
    try:return operation()
    except BaseException as error:
        errors.append({"phase":name,"error":repr(error)})
        try:os.write(2,(name+": "+repr(error)+"\n").encode())
        except BaseException:pass

try:
    if identity["role"]!="qualify":raise ValueError("Only the frozen synthetic qualification is implemented")
    limits={resource.RLIMIT_CPU:(55,60),resource.RLIMIT_AS:(1<<30,1<<30),
            resource.RLIMIT_FSIZE:(16<<20,16<<20),resource.RLIMIT_NOFILE:(64,64)}
    for key,value in limits.items():resource.setrlimit(key,value)
    allowed=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(allowed)})
    environment=environment_identity()
    if {k:v for k,v in environment.items() if k!="runtime_job"}!=request["numerical_environment"]:
        raise ValueError("Child and outer environment identity differ")
    from head_edit_store import Store,plain
    store=Store(output,seconds=min(55,request["absolute_work_deadline"]-time.monotonic()))
    admission=dict(identity,runtime_job=captured_job,environment=environment,
        requested_limits={str(k):list(v) for k,v in limits.items()},
        actual_limits={str(k):list(resource.getrlimit(k)) for k in limits},
        affinity=sorted(os.sched_getaffinity(0)))
    if admission["requested_limits"]!=admission["actual_limits"]:
        raise ValueError("Requested native limits did not take effect")
    import numpy as np
    np_path=Path(np.__file__).resolve(strict=True)
    admission["numpy"]={"version":np.__version__,"module_path":str(np_path),
                        "module_sha256":file_sha(np_path)}
    retain("ADMISSION.json",admission)
    if np.__version__!="2.3.5":raise ValueError("Frozen observed NumPy version differs")
    sys.path.insert(0,str(source/"vendor"))
    from head_edit_certificates import Budget
    from head_edit_math_cases import run_math
    from head_edit_hard_cases import run_hard
    from head_edit_refusals import run_refusals
    from head_edit_success import CASE_NAMES
    for module_name,relative in (("natural400_heads","vendor/natural400_heads.py"),
        ("natural400_media","vendor/natural400_media.py"),("memory_codec","vendor/memory_codec.py"),
        ("neural_media_codecs","vendor/neural_media_codecs.py"),
        ("dyadic_intervals","vendor/dyadic_intervals.py")):
        actual=Path(sys.modules[module_name].__file__).resolve(strict=True)
        if actual!=(source/relative).resolve(strict=True):
            raise ValueError("A candidate dependency resolved outside the frozen closure")
    budget=Budget()
    bank,math_result=run_math(store,budget)
    hard_inputs,hard_result=run_hard(store,bank,budget)
    refusal_result=run_refusals(store,bank,hard_inputs)
    store.event("matrix_before_assert",{"cases":store.cases,"calls":store.calls,
                                       "arithmetic":budget.record()})
    if tuple(store.cases)!=CASE_NAMES:raise AssertionError("Fixed case sequence differs")
    result=dict(identity,passed=True,cases=list(store.cases),calls=dict(store.calls),
        math=math_result,hard=hard_result,refusals=refusal_result,
        final_explicit_arithmetic=budget.record(),full400_QVI_calls=0,
        real_data_reads=0,training_updates=0,full_C0_CE_deployment_acceptance=False)
    retain("RESULT.json",plain(result))
    store.event("role_passed",{"role":"qualify","passed":True})
except BaseException as error:
    failure={"error":repr(error),"traceback":traceback.format_exc()}
    attempt("failure_retention",lambda:retain("FAILURE.json",failure))
finally:
    if os.environ.get("HEPTA_RUNTIME_JOB_ID")!=captured_job:
        errors.append({"phase":"owner","error":"Normal runtime job identity changed"})
    if budget is not None:attempt("arithmetic_prefix",lambda:retain("ARITHMETIC_PREFIX.json",budget.record()))
    if store is not None:attempt("journal_close",store.close)
    process=dict(identity,status="PASSED" if result is not None and failure is None and not errors else "FAILED",
        error=failure,finalization_errors=list(errors),captured_runtime_job=captured_job,
        current_runtime_job=os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        wall_seconds=time.monotonic()-ENTERED,process_cpu_seconds=time.process_time()-CPU_ENTERED,
        rusage=list(resource.getrusage(resource.RUSAGE_SELF)))
    attempt("process_retention",lambda:retain("PROCESS.json",process))
    attempt("manifest_retention",lambda:retain("FILE_MANIFEST.json",
        {"files":manifest(output),"finalization_errors":list(errors)}))
raise SystemExit(0 if result is not None and failure is None and not errors else 1)
