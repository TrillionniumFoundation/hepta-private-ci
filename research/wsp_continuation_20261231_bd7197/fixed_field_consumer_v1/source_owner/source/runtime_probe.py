"""Current byte-only check of the exact saved runtime; no numerical import."""
import sys
STARTUP_SYS_PATH=tuple(sys.path)
import time
START=time.monotonic()
import argparse,ast,importlib.metadata,importlib.machinery,io,os,resource,signal,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from once_common import need,wire,create,describe,read_json,read_bound,check_inventory,MIB,KEY,loads
import pred_runtime_helpers as P
PYTHON="/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"
OLD_ARCHIVE={"bytes":2618199,"sha256":"2ca2d20286aec256cd675d6f01577b477de5d5dfe03f850033d267adf83236dc"}
OLD_ADMISSION={"bytes":776497,"sha256":"6a11e63a76b5708f1f110ce9ae0077b0ca4664046a2c7b6c40e00b8349b88e10"}

def verify_runtime(admission,startup_paths):
    actual=P.interpreter_identity(startup_paths)
    need(actual==admission['runtime']['interpreter'],'exact nominal/base interpreter and import route')
    need(sys.executable==PYTHON,'original ROG venv spelling')
    checked=P.runtime_check(admission['runtime']['runtime_files'])
    for name in ('numpy','scipy'):
        dist=importlib.metadata.distribution(name)
        need(dist.version==admission['runtime']['distribution_versions'][name],'frozen distribution version')
        spec=importlib.machinery.PathFinder.find_spec(name,list(startup_paths))
        origin=Path(dist.locate_file(name+'/__init__.py')).resolve(strict=True)
        need(spec is not None and Path(spec.origin).resolve(strict=True)==origin
             and str(origin)==admission['runtime']['distribution_origins'][name],'frozen module origin')
    need(admission['runtime']['distribution_versions']['numpy']=='2.3.5','original NumPy gate')
    return dict(interpreter=actual,runtime_file_check=checked,
        scipy_version_metadata=admission['runtime']['distribution_versions']['scipy'],
        numerical_libraries_imported_by_this_check=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",required=True);p.add_argument("--source-freeze-sha256",required=True)
    p.add_argument("--input-freeze-sha256",required=True);p.add_argument("--output",required=True)
    args=p.parse_args()
    def stop(*unused):raise TimeoutError("metadata wall or CPU deadline")
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+45-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(30,31));resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    root=Path(args.root).resolve(strict=True);out=Path(args.output)
    need(out.is_absolute() and out.resolve()==out and not out.exists() and not out.is_relative_to(root),"NEW_METADATA_OUTPUT")
    out.mkdir(mode=0o700)
    try:
        sf,sd=read_json(root/"SOURCE_FREEZE.json");inf,ind=read_json(root/"INPUT_FREEZE.json")
        need(sf["schema"]=="hepta.fixed-field-consumer.source-freeze.v1"
             and inf["schema"]=="hepta.fixed-field-consumer.input-freeze.v1"
             and sf["execution_id"]==inf["execution_id"]==KEY
             and sd["sha256"]==args.source_freeze_sha256 and ind["sha256"]==args.input_freeze_sha256,
             "ROOT_BOUND_SOURCES_AND_INPUTS")
        check_inventory(root,sf);check_inventory(root,inf)
        by_path={d["path"]:d for d in inf["files"]}
        d=by_path[inf["roles"]["exposed64"]]
        need({k:d[k] for k in ("bytes","sha256")}==OLD_ARCHIVE,"EXACT_OLD_RUNTIME_CUSTODY")
        raw=read_bound(root,d)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            r=z.read("package/RUNTIME_ADMISSION.json")
        need(dict(bytes=len(r),sha256=P.sha(r))==OLD_ADMISSION,"OLD_ACTUAL_RUNTIME_ADMISSION_BYTES")
        old=loads(r);need(old["qualified"] is True,"OLD_RUNTIME_SCOPE_NOT_NEW_AUTHORITY")
        actual=verify_runtime(old,STARTUP_SYS_PATH)
        parsed=[]
        for d in sf["files"]:
            if d["path"].endswith(".py"):
                ast.parse(read_bound(root,d),filename=d["path"]);parsed.append(d["path"])
        need(not any(x in sys.modules for x in ("numpy","scipy","torch")),"METADATA_NO_NUMERICAL_IMPORT")
        check_inventory(root,sf);check_inventory(root,inf)
        need(P.interpreter_identity(STARTUP_SYS_PATH)==old["runtime"]["interpreter"],"INTERPRETER_POSTCHECK")
        value=dict(schema="hepta.fixed-field-consumer.runtime-observation.v1",execution_id=KEY,
            qualified=False,source_freeze_sha256=sd["sha256"],input_freeze_sha256=ind["sha256"],
            runtime=old["runtime"],runtime_file_check=actual["runtime_file_check"],
            original_runtime_admission=OLD_ADMISSION,current_observation_does_not_reissue_old_science=True,
            python_sources_parsed=parsed,task_model_calls=0,task_scientific_calls=0,
            task_arrays_loaded=0,task_labels_decoded=0,numerical_module_imports=0,
            scientific_execution_admitted=False,full_OS_or_late_library_closure_claimed=False,
            elapsed_before_publication=time.monotonic()-START)
        need(time.monotonic()<START+45,"METADATA_PUBLICATION_TIME")
        d=create(out/"ENVIRONMENT.json",wire(value))
        need(time.monotonic()<START+45,"METADATA_COMPLETE_TIME")
        print(wire(dict(status="metadata_completed",environment=d,scientific_execution_admitted=False)).decode(),flush=True)
        return 0
    except BaseException as exc:
        create(out/"FAILURE.json",wire(dict(status="metadata_failed",error=repr(exc),
             task_scientific_calls=0,automatic_retry=False)))
        raise

if __name__=="__main__":raise SystemExit(main())
