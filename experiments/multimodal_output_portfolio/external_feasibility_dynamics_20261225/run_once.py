"""Local one-shot transport wrapper; preserve every original and failure prefix."""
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
from feasible_identity import admit_source,identity,continuation
from feasible_config import PARENT_MANIFEST,CONTINUATION_MANIFEST,FIT_FILE_SHA256,QUALIFICATION_INPUT_SHA256

ARCHIVE_LIMIT=128*1024*1024

def write(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")

def copy_file(source,destination,row):
    source=Path(source)
    if source.is_symlink() or identity(source)!=row:raise ValueError("Original input differs before launch")
    destination.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,destination)
    if identity(destination)!=row:raise ValueError("Staged original differs")

def stage(plan,root):
    if os.environ.get("PYTHONDONTWRITEBYTECODE")!="1":raise ValueError("No-bytecode execution is required")
    source=Path(plan["source"]).resolve();parent=Path(plan["parent_source"]).resolve()
    cont=Path(plan["continuation_source"]).resolve()
    for location,expected,label in ((source,plan["source_manifest_sha256"],"feasibility"),
            (cont,CONTINUATION_MANIFEST,"continuation")):
        rows=admit_source(location,expected)
        for name,row in rows.items():copy_file(location/name,root/label/name,row)
        copy_file(location/"SOURCE_MANIFEST.json",root/label/"SOURCE_MANIFEST.json",
                  identity(location/"SOURCE_MANIFEST.json"))
    admit_source(parent,PARENT_MANIFEST);old=continuation(cont);old.check_environment()
    reuse=None
    if plan["mode"]=="qualification_continuation":
        from qualification_reuse import admit
        reuse=admit(plan["first_failed_phase"],plan["first_failed_source"],
                    source,plan["source_manifest_sha256"],old)
    spec=importlib.util.spec_from_file_location("qualified_parent_outer",parent/"run_once.py")
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    helper.source_closure(dict(plan,source=str(parent),source_manifest_sha256=PARENT_MANIFEST),root)
    child=dict(plan,source=str(root/"feasibility"),parent_source=str(root/"study"),
        continuation_source=str(root/"continuation"),
        reference=str(root/"reference/weighted_root_control_20261225"),anchor=str(root/"ANCHOR.original.npz"))
    helper.phase_input(plan["parent_qualification"],root/"parent_qualification",old.PARENT_QUALIFICATION)
    child["parent_qualification"]=str(root/"parent_qualification")
    if reuse is not None:
        original_source=Path(plan["first_failed_source"])
        previous=admit_source(original_source,reuse["original_source_manifest_sha256"])
        destination=root/"first_failed_source"
        for name,row in previous.items():copy_file(original_source/name,destination/name,row)
        copy_file(original_source/"SOURCE_MANIFEST.json",destination/"SOURCE_MANIFEST.json",
                  identity(original_source/"SOURCE_MANIFEST.json"))
        helper.phase_input(plan["first_failed_phase"],root/"first_failed_phase",
                           reuse["original_phase_manifest_sha256"])
        child.update(first_failed_source=str(destination),first_failed_phase=str(root/"first_failed_phase"))
        write(root/"PREIMPORT_REUSE_ADMISSION.json",reuse)
    for label in ("qualification","previous","training","selection"):
        if label in plan:
            helper.phase_input(plan[label],root/label,plan[label+"_sha256"]);child[label]=str(root/label)
    for label,expected in (("fit_file",FIT_FILE_SHA256),("qualification_input",QUALIFICATION_INPUT_SHA256)):
        if label in plan:
            row=identity(plan[label])
            if row["sha256"]!=expected:raise ValueError("The exact input NPY differs: "+label)
            destination=root/(label+".original.npy")
            copy_file(plan[label],destination,row);child[label]=str(destination)
    if "segments" in plan:
        child["segments"]=[]
        for i,item in enumerate(plan["segments"],1):
            destination=root/"segments"/f"segment{i:02d}"
            helper.phase_input(item["path"],destination,item["sha256"])
            child["segments"].append({"path":str(destination),"sha256":item["sha256"]})
    return child

def main(plan):
    root=Path(plan["output"]).resolve();root.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();write(root/"ORIGINAL_PLAN.json",plan)
    receipt={"schema":"hepta.external-feasibility.local-outer.v1","status":"admitting",
        "mode":plan["mode"],"child_launched":False,"automatic_retries":0,"source_commit":plan["source_commit"],
        "execution_profile":"independent local CPU; not public Colab 32MiB contract"}
    archive=root/"external_feasibility.original.zip";stdout=stderr=b""
    try:
        if plan["mode"] not in ("qualification_continuation","segment","assemble","selection","evaluation"):
            raise ValueError("Unknown explicitly requested phase")
        staged=root/"staged";child=stage(plan,staged);child["output"]=str(root/"results")
        write(root/"CHILD_PLAN.json",child)
        argv=[sys.executable,str(staged/"feasibility/feasible_entry.py"),str(root/"CHILD_PLAN.json")]
        old=continuation(plan["continuation_source"])
        write(root/"PREIMPORT_ADMISSION.json",{"status":"passed","source_manifest":plan["source_manifest_sha256"],
            "complete_parent_continuation_reference_anchor_and_inputs_checked":True,
            "environment":old.check_environment(),"argv":argv})
        env=os.environ.copy()
        for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","PYTHONDONTWRITEBYTECODE"):
            env[k]="1"
        limit=110 if plan["mode"]=="qualification_continuation" else 570
        receipt.update(child_launched=True,child_timeout_seconds=limit);tick=time.perf_counter()
        try:
            process=subprocess.run(argv,cwd=staged/"feasibility",env=env,capture_output=True,timeout=limit,check=False)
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
        (root/"stdout.original.txt").write_bytes(stdout);(root/"stderr.original.txt").write_bytes(stderr)
        receipt["wall_seconds_before_archive"]=time.perf_counter()-started
        write(root/"OUTER_RECEIPT.json",receipt)
        rows={str(p.relative_to(root)):identity(p) for p in sorted(root.rglob("*"))
              if p.is_file() and p!=archive and p!=root/"OUTER_FILE_MANIFEST.json"}
        write(root/"OUTER_FILE_MANIFEST.json",{"files":rows})
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for name in [*rows,"OUTER_FILE_MANIFEST.json"]:z.write(root/name,name)
        metadata=identity(archive)
        transport={"archive":metadata,"archive_limit_bytes":ARCHIVE_LIMIT,
            "under_declared_local_archive_limit":metadata["bytes"]<=ARCHIVE_LIMIT,
            "no_files_removed_for_transport":True,"science_status":receipt["status"],
            "total_outer_seconds":time.perf_counter()-started,
            "limit_scope":"post-archive check only; earlier 32MiB failure remains unchanged"}
        write(root/"ARCHIVE_RECEIPT.json",transport)
    print(json.dumps({"status":receipt["status"],"archive":transport}))
    if receipt["status"]!="passed" or not transport["under_declared_local_archive_limit"]:raise SystemExit(1)

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("One immutable original plan JSON is required")
    main(json.loads(Path(sys.argv[1]).read_bytes()))

