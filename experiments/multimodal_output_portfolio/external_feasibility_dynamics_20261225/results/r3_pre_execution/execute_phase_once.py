"""External process-group deadline; stdlib only, no retries."""
import hashlib, json, os, re, signal, subprocess, sys, time, traceback, zipfile
from pathlib import Path
PYTHON="/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python"
MANIFEST="7c274ba20cd2455569b4d0bed76605b77d7bc35d9a792555872e27520f90abd6"
def identity(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""): h.update(block)
    return {"bytes":Path(path).stat().st_size,"sha256":h.hexdigest()}
def write(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")
def admit(plan):
    if sys.executable!=PYTHON: raise ValueError("Exact qualified Python is required")
    if plan["source_manifest_sha256"]!=MANIFEST: raise ValueError("Unexpected source identity")
    if not re.fullmatch("[0-9a-f]{40}",plan["source_commit"]):
        raise ValueError("Full source publication pin is required")
    source=Path(plan["source"]).resolve(); manifest=source/"SOURCE_MANIFEST.json"
    if identity(manifest)["sha256"]!=MANIFEST: raise ValueError("Manifest differs")
    rows=json.loads(manifest.read_bytes())["files"]
    if {p.name for p in source.iterdir() if p.is_file()}!=set(rows)|{"SOURCE_MANIFEST.json"}:
        raise ValueError("Source file set differs")
    for name,row in rows.items():
        p=source/name
        if Path(name).name!=name or p.is_symlink() or identity(p)!=row:
            raise ValueError("Source differs before any scientific import")
    return source
def main(plan_path,execution_directory):
    root=Path(execution_directory).resolve(); root.mkdir(parents=True,exist_ok=False)
    raw=Path(plan_path).read_bytes(); (root/"ORIGINAL_PLAN.json").write_bytes(raw)
    plan=json.loads(raw); phase=Path(plan["output"]).resolve(); process=None
    receipt={"schema":"hepta.external-feasibility.local-executor.v1","child_launched":False,
             "automatic_retries":0,"status":"admitting","scientific_phase":plan.get("mode"),
             "executor_source":identity(__file__),"plan_identity":identity(root/"ORIGINAL_PLAN.json")}
    started=time.perf_counter()
    try:
        if plan["mode"] not in ("qualification_continuation","segment","assemble","selection","evaluation"):
            raise ValueError("Unknown phase")
        if phase.exists(): raise ValueError("Phase output must not already exist")
        source=admit(plan); limit=120 if plan["mode"]=="qualification_continuation" else 600
        env=os.environ.copy()
        for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS","PYTHONDONTWRITEBYTECODE"): env[key]="1"
        argv=["/usr/bin/nice","-n","15",PYTHON,str(source/"run_once.py"),str(Path(plan_path).resolve())]
        write(root/"PREIMPORT_EXECUTION_ADMISSION.json",
              {"argv":argv,"source_commit":plan["source_commit"],"source_manifest_sha256":MANIFEST,
               "process_group_limit_seconds":limit,"child_internal_seconds":110 if limit==120 else 570})
        with (root/"executor_stdout.original.txt").open("wb") as stdout, \
                (root/"executor_stderr.original.txt").open("wb") as stderr:
            tick=time.perf_counter()
            process=subprocess.Popen(argv,cwd=source,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
            receipt.update(child_launched=True,pid=process.pid,process_group_limit_seconds=limit)
            try:
                code=process.wait(timeout=limit)
                receipt.update(status="passed" if code==0 else "failed",exit_code=code,timeout=False)
            except subprocess.TimeoutExpired:
                try: os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                code=process.wait()
                receipt.update(status="outer_timeout",exit_code=code,timeout=True,signal="SIGKILL")
            receipt["process_group_wall_seconds"]=time.perf_counter()-tick
    except BaseException as error:
        if process is not None and process.poll() is None:
            try: os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            process.wait()
        receipt.update(status="admission_failed" if not receipt["child_launched"] else "executor_failed",
                       error=repr(error),traceback=traceback.format_exc())
    finally:
        rows={str(p.relative_to(phase)):identity(p) for p in sorted(phase.rglob("*"))
              if p.is_file()} if phase.exists() else {}
        write(root/"PHASE_PREFIX_MANIFEST.json",
              {"files":rows,"preserved_in_place":str(phase),"no_files_removed":True})
        if receipt["status"]!="passed":
            archive=root/"FAILED_PREFIX.original.zip"
            with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as z:
                for name in rows: z.write(phase/name,"phase/"+name)
                for name in ("ORIGINAL_PLAN.json","executor_stdout.original.txt",
                             "executor_stderr.original.txt","PHASE_PREFIX_MANIFEST.json"):
                    if (root/name).exists(): z.write(root/name,"executor/"+name)
            receipt["failed_prefix_archive"]=identity(archive)
        receipt["wall_seconds_including_preservation"]=time.perf_counter()-started
        receipt["post_deadline_work"]="filesystem preservation only; no scientific restart"
        write(root/"EXECUTION_RECEIPT.json",receipt)
        files={p.name:identity(p) for p in sorted(root.iterdir())
               if p.is_file() and p.name!="EXECUTOR_FILE_MANIFEST.json"}
        write(root/"EXECUTOR_FILE_MANIFEST.json",{"files":files})
    print(json.dumps(receipt,sort_keys=True))
    if receipt["status"]!="passed": raise SystemExit(1)
if __name__=="__main__":
    if len(sys.argv)!=3: raise SystemExit("Immutable plan and new executor directory required")
    main(sys.argv[1],sys.argv[2])
