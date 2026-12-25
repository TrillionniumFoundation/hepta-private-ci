"""Bounded one-shot phase wrapper; preserve all original inputs and failures."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
import zipfile
from continuation_identity import admit_source,identity,PARENT_MANIFEST,check_environment

def write(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")

def copy_file(source,destination,row):
    source=Path(source)
    if source.is_symlink() or identity(source)!=row:
        raise ValueError("An original differs before child launch")
    destination.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,destination)
    if identity(destination)!=row:raise ValueError("A copied original differs")

def stage(plan,root):
    if os.environ.get("PYTHONDONTWRITEBYTECODE")!="1":
        raise ValueError("Outer source import must not create bytecode caches")
    source=Path(plan["source"]).resolve()
    rows=admit_source(source,plan["source_manifest_sha256"])
    parent=Path(plan["parent_source"]).resolve()
    admit_source(parent,PARENT_MANIFEST)
    check_environment()
    for name,row in rows.items():
        copy_file(source/name,root/"continuation"/name,row)
    copy_file(source/"SOURCE_MANIFEST.json",root/"continuation/SOURCE_MANIFEST.json",
              identity(source/"SOURCE_MANIFEST.json"))
    spec=importlib.util.spec_from_file_location("qualified_parent_outer",parent/"run_once.py")
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    inherited=dict(plan,source=str(parent),source_manifest_sha256=PARENT_MANIFEST)
    helper.source_closure(inherited,root)
    child=dict(plan,parent_source=str(root/"study"),
               reference=str(root/"reference/weighted_root_control_20261225"),
               anchor=str(root/"ANCHOR.original.npz"))
    from continuation_identity import PARENT_QUALIFICATION
    helper.phase_input(plan["parent_qualification"],root/"parent_qualification",PARENT_QUALIFICATION)
    child["parent_qualification"]=str(root/"parent_qualification")
    for label in ("qualification","previous","training","selection"):
        if label in plan:
            helper.phase_input(plan[label],root/label,plan[label+"_sha256"])
            child[label]=str(root/label)
    if "segments" in plan:
        child["segments"]=[]
        for i,item in enumerate(plan["segments"],1):
            destination=root/"segments"/f"segment{i:02d}"
            helper.phase_input(item["path"],destination,item["sha256"])
            child["segments"].append({"path":str(destination),"sha256":item["sha256"]})
    return child

def main(plan):
    root=Path(plan["output"]).resolve()
    root.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    write(root/"ORIGINAL_PLAN.json",plan)
    receipt={"schema":"hepta.frozen-emit.continuation-outer.v1","status":"admitting",
             "mode":plan["mode"],"child_launched":False,"automatic_retries":0,
             "source_commit":plan["source_commit"]}
    archive=root/"frozen_emit_continuation.original.zip"
    stdout=stderr=b""
    try:
        if plan["mode"] not in ("qualification","segment","assemble","selection","evaluation"):
            raise ValueError("Unknown explicit phase")
        staged=root/"staged"
        child=stage(plan,staged)
        child["output"]=str(root/"results")
        write(root/"CHILD_PLAN.json",child)
        argv=[sys.executable,str(staged/"continuation/continuation_entry.py"),str(root/"CHILD_PLAN.json")]
        write(root/"PREIMPORT_ADMISSION.json",{"status":"passed","source_manifest":plan["source_manifest_sha256"],
              "full_parent_source_reference_anchor_and_phase_inputs_checked":True,
              "environment":check_environment(),"argv":argv})
        env=os.environ.copy()
        for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            env[key]="1"
        env["PYTHONDONTWRITEBYTECODE"]="1"
        limit=110 if plan["mode"]=="qualification" else 570
        receipt.update(child_launched=True,child_timeout_seconds=limit)
        tick=time.perf_counter()
        try:
            process=subprocess.run(argv,cwd=staged/"continuation",env=env,capture_output=True,timeout=limit,check=False)
            stdout,stderr=process.stdout,process.stderr
            receipt.update(status="passed" if process.returncode==0 else "child_failed",
                           exit_code=process.returncode,timeout=False)
        except subprocess.TimeoutExpired as error:
            stdout,stderr=error.stdout or b"",error.stderr or b""
            receipt.update(status="child_timeout",exit_code=None,timeout=True)
        receipt["child_wall_seconds"]=time.perf_counter()-tick
    except Exception as error:
        receipt.update(status="admission_failed" if not receipt["child_launched"] else "outer_failed",
                       error=repr(error),traceback=traceback.format_exc())
    finally:
        (root/"stdout.original.txt").write_bytes(stdout)
        (root/"stderr.original.txt").write_bytes(stderr)
        receipt["wall_seconds_before_archive"]=time.perf_counter()-started
        write(root/"OUTER_RECEIPT.json",receipt)
        rows={str(p.relative_to(root)):identity(p) for p in sorted(root.rglob("*"))
              if p.is_file() and p!=archive and p!=root/"OUTER_FILE_MANIFEST.json"}
        write(root/"OUTER_FILE_MANIFEST.json",{"files":rows})
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for name in [*rows,"OUTER_FILE_MANIFEST.json"]:z.write(root/name,name)
        metadata=identity(archive)
        transport={"archive":metadata,"under_32_mib":metadata["bytes"]<=32*1024*1024,
                   "no_files_removed_for_transport":True,"science_status":receipt["status"],
                   "total_outer_seconds":time.perf_counter()-started}
        write(root/"ARCHIVE_RECEIPT.json",transport)
    print(json.dumps({"status":receipt["status"],"archive":transport}))
    if receipt["status"]!="passed" or not transport["under_32_mib"]:raise SystemExit(1)

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("One immutable original plan JSON is required")
    main(json.loads(Path(sys.argv[1]).read_bytes()))
