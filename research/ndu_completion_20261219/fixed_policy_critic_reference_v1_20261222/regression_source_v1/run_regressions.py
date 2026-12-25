"""Separately authorized finite API regressions; imports old helpers but never old main/tests."""
import time
START_NS, CPU_START = time.monotonic_ns(), time.process_time_ns()
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

ROOT=Path("/home/qian-qi/.cache/ndu-fixed-policy-critic-reference-282018167c22-v1")
BASE,CORE=ROOT/"regression_source_v1",ROOT/"core_source_v1"
OLD=Path("/home/qian-qi/.cache/ndu-native-finite-bellman-reference-282018167c22-v1/source")
AUTH=ROOT/"regression_authorization_v1"/"AUTHORIZATION.json"
CORE_SHA="0ab0484754a1fc8ea128b12cda31e0bb58ddcf5a9fbf0621c551f4b5e7ff53e8"

def need(ok,code):
    if not ok:raise ValueError(code)

def check():
    need(time.monotonic_ns()-START_NS<45*10**9,"GLOBAL_REGRESSION_DEADLINE")

def identity(path):
    check();path=Path(path);st=path.lstat()
    need(path.resolve(strict=True)==path and path.is_file() and not path.is_symlink()
         and st.st_nlink==1 and st.st_size<=33554432,"PINNED_ORDINARY_FILE")
    digest=hashlib.sha256();size=0
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):
            check();digest.update(block);size+=len(block)
            need(size<=33554432,"FILE_BYTE_CAP")
    need(size==st.st_size,"COMPLETE_FILE_IDENTITY")
    return dict(bytes=size,sha256=digest.hexdigest())

def document(path,pin=None):
    observed=identity(path)
    need(observed["bytes"]<=1048576 and (pin is None or observed==pin),"BOUNDED_DOCUMENT_IDENTITY")
    raw=Path(path).read_bytes()
    need(len(raw)==observed["bytes"] and hashlib.sha256(raw).hexdigest()==observed["sha256"],
         "COMPLETE_DOCUMENT_BYTES")
    return json.loads(raw),observed

def inventory(base,sha,schema):
    manifest,pin=document(base/"SOURCE_MANIFEST.json")
    need(pin["sha256"]==sha and manifest["schema"]==schema,"FROZEN_MANIFEST_IDENTITY")
    entries=manifest["files"]
    need(type(entries) is dict and 1<=len(entries)<32
         and all(Path(n).name==n and n not in (".","..") for n in entries),"FLAT_SOURCE_ENTRIES")
    seen={name:identity(base/name) for name in entries}
    need(seen==entries and {p.name for p in base.iterdir()}==set(entries)|{"SOURCE_MANIFEST.json"},
         "COMPLETE_CLOSED_SOURCE_IDENTITY")
    return dict(manifest=pin,files=seen)

def authorise():
    need(__debug__ and sys.flags.optimize==0 and sys.flags.isolated==sys.flags.no_site==1
         and sys.flags.dont_write_bytecode==1 and len(sys.argv)==1,"FIXED_ISOLATED_ENTRY")
    need(Path(__file__).resolve()==BASE/"run_regressions.py"
         and not any(os.environ.get(k) for k in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH")),
         "PINNED_ENTRY_AND_LOADER_ENVIRONMENT")
    auth,auth_pin=document(AUTH)
    need(set(auth)=={"schema","source_manifest_sha256","core_manifest_sha256",
                    "core_publication_commits","regression_publication_commits",
                    "parent_authorized_unique_run","run_id"}
         and auth["schema"]=="hepta.fixed-policy.regression-authorization.v1"
         and auth["parent_authorized_unique_run"] is True
         and auth["run_id"]=="fixed-policy-critic-reference-v1"
         and auth["core_manifest_sha256"]==CORE_SHA,"ROOT_UNIQUE_RUN_AUTHORIZATION")
    for name in ("core_publication_commits","regression_publication_commits"):
        value=auth[name]
        need(type(value) is list and value and all(type(s) is str and len(s)==40
             and all(c in "0123456789abcdef" for c in s) for s in value),"ACTUAL_PUBLICATION_IDENTITIES")
    own=inventory(BASE,auth["source_manifest_sha256"],"hepta.fixed-policy.regression-source-manifest.v1")
    core=inventory(CORE,CORE_SHA,"hepta.fixed-policy.core-source-manifest.v1")
    bindings,_=document(BASE/"SOURCE_BINDINGS.json",own["files"]["SOURCE_BINDINGS.json"])
    external={path:identity(path) for path in bindings["files"]}
    need(external==bindings["files"],"ALL_OLD_SOURCE_BINDINGS")
    runtime_doc,_=document(BASE/"RUNTIME_BINDINGS.json",own["files"]["RUNTIME_BINDINGS.json"])
    runtime={path:identity(path) for path in runtime_doc["files"]}
    need(runtime==runtime_doc["files"] and str(Path(sys.executable).resolve())==runtime_doc["interpreter"],
         "PINNED_PYTHON_AND_STDLIB")
    plan,_=document(BASE/"PLAN.json",own["files"]["PLAN.json"])
    need(plan["schema"]=="hepta.fixed-policy.finite-regression-plan.v1","FIXED_PLAN")
    return auth,auth_pin,own,core,external,runtime,plan

def main():
    auth,auth_pin,own,core,external,runtime,plan=authorise()
    folder=ROOT/"regression_run_v1";folder.mkdir(exist_ok=False)
    sys.path[:0]=[str(BASE),str(CORE),str(OLD)]
    import entropic_solver,finite_fixtures,fixed_policy,interval_math,mp1_graph
    import policy_alignment,policy_bounds,regression_cases,run_reference
    modules={str(Path(m.__file__).resolve()):m for m in
             (entropic_solver,finite_fixtures,fixed_policy,interval_math,mp1_graph,
              policy_alignment,policy_bounds,regression_cases,run_reference)}
    allowed=set(external)|{str(CORE/name) for name in core["files"]}|{str(BASE/name) for name in own["files"]}
    need(set(modules)<=allowed,"ONLY_BOUND_ALGEBRA_MODULES")
    need(plan["case_names"]==list(regression_cases.CASE_NAMES)
         and plan["negative_controls"]==list(regression_cases.NEGATIVE_CONTROLS)
         and len(regression_cases.CASE_FUNCTIONS)==len(plan["case_names"])==16,"FROZEN_CASE_SCHEDULE")
    budget=entropic_solver.Budget(plan["limits"])
    budget.wall_start,budget.cpu_start=START_NS,CPU_START
    writer=run_reference.Writer(folder,plan["limits"]["output_bytes"])
    records=[];failure=None
    def publish(name,value):
        check();result=writer.write(name,regression_cases.wire(value));check();return result
    try:
        publish("ADMISSION.json",dict(authorization=auth,source=own,core=core,
            external=external,runtime=runtime,plan=plan,old_main_called=False,actual_backend_calls=0))
        for name,function in zip(regression_cases.CASE_NAMES,regression_cases.CASE_FUNCTIONS,strict=True):
            if failure is not None:
                records.append(dict(name=name,status="not_run_due_prior_failure"));continue
            check();regression_cases.start_case(name);before=budget.snapshot()
            before_steps=getattr(budget,"fixed_policy_steps",0)
            before_counts=dict(getattr(budget,"fixed_policy_counts",{}))
            try:
                value=function(budget);check()
                row=dict(name=name,status="passed",details=value)
            except Exception as error:
                failure=dict(case=name,type=type(error).__name__,code=getattr(error,"code",str(error)),
                             traceback=traceback.format_exc())
                row=dict(name=name,status="unexpected_failure",failure=failure,
                         partial_evidence=regression_cases.CURRENT)
            row["usage"]=entropic_solver.usage(before,budget.snapshot())
            row["fixed_policy_registered_steps"]=getattr(budget,"fixed_policy_steps",0)-before_steps
            row["fixed_policy_registered_counts"]={key:value-before_counts.get(key,0)
                for key,value in getattr(budget,"fixed_policy_counts",{}).items()}
            artifact=publish(name+"/RESULT.json",row)
            records.append(dict(name=name,status=row["status"],artifact=artifact))
        need(inventory(BASE,auth["source_manifest_sha256"],"hepta.fixed-policy.regression-source-manifest.v1")==own
             and inventory(CORE,CORE_SHA,"hepta.fixed-policy.core-source-manifest.v1")==core
             and {path:identity(path) for path in external}==external
             and {path:identity(path) for path in runtime}==runtime
             and identity(AUTH)==auth_pin,"FINAL_SOURCE_RUNTIME_AUTH_UNCHANGED")
        check()
        result=dict(schema="hepta.fixed-policy.finite-regression-result.v1",
            passed=failure is None and len(records)==16,records=records,failure=failure,
            usage=budget.snapshot(),fixed_policy_steps=getattr(budget,"fixed_policy_steps",0),
            fixed_policy_counts=getattr(budget,"fixed_policy_counts",{}),artifacts=list(writer.records),
            source_runtime_unchanged=True,actual_backend_calls=0,model_calls=0,gradient_calls=0,
            LP_solves=0,Native_tests_run=0,old_11_example_main_called=False,
            shared_parameter_realization_verified=False,actual_five_endpoint_gates_verified=False,
            global_original_goal_closed=False)
        final=publish("RESULT.json",result);check()
        print(json.dumps(dict(result=final,passed=result["passed"],failure=failure,
              total_artifact_bytes=writer.used),sort_keys=True),flush=True)
        check()
        return 0 if result["passed"] else 1
    except Exception as error:
        print(json.dumps(dict(status="incomplete_failure",type=type(error).__name__,error=str(error),
            traceback=traceback.format_exc(),completed_artifacts=writer.records),sort_keys=True),flush=True)
        return 1
    finally:
        budget.restore_tick()

if __name__=="__main__":
    try:raise SystemExit(main())
    except Exception as error:
        print(json.dumps(dict(status="blocked_or_failed",type=type(error).__name__,error=str(error),
                              traceback=traceback.format_exc()),sort_keys=True),flush=True)
        raise SystemExit(2)
