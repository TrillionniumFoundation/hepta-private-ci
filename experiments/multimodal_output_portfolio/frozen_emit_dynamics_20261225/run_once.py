"""Source-only admission before a single child; unconditional original retention."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
import zipfile


def identity(path):
    raw=Path(path).read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def write(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n")


def copy_checked(source,destination,expected):
    if source.is_symlink() or identity(source)!=expected:
        raise ValueError("A frozen original differs before scientific Python: "+str(source))
    destination.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,destination)
    if identity(destination)!=expected:
        raise ValueError("A staged original differs")


def source_closure(plan,staged):
    own=Path(plan["source"]).resolve()
    manifest=own/"SOURCE_MANIFEST.json"
    if identity(manifest)["sha256"]!=plan["source_manifest_sha256"]:
        raise ValueError("Complete own manifest failed outer admission")
    rows=json.loads(manifest.read_bytes())["files"]
    for name,expected in rows.items():
        relative=Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Unsafe own source path")
        copy_checked(own/name,staged/"study"/name,expected)
    copy_checked(manifest,staged/"study/SOURCE_MANIFEST.json",identity(manifest))
    protocol=json.loads((own/"PROTOCOL.json").read_bytes())
    reference=Path(plan["reference"]).resolve()
    rm=reference/"SOURCE_MANIFEST.json"
    if identity(rm)["sha256"]!=protocol["reference"]["manifest_sha256"]:
        raise ValueError("Complete original reference manifest differs")
    original=json.loads(rm.read_bytes())
    target=staged/"reference/weighted_root_control_20261225"
    for name,row in original["execution_files"].items():
        copy_checked(reference/name,target/name,
                     {"bytes":(reference/name).stat().st_size,"sha256":row["sha256"]})
    for name,sha in original["reference_files"].items():
        source=(reference/name).resolve()
        destination=(target/name).resolve()
        if not source.is_relative_to(reference.parent) or not destination.is_relative_to(staged/"reference"):
            raise ValueError("Original source closure escaped the declared parent")
        copy_checked(source,destination,{"bytes":source.stat().st_size,"sha256":sha})
    copy_checked(rm,target/"SOURCE_MANIFEST.json",identity(rm))
    anchor=Path(plan["anchor"]).resolve()
    copy_checked(anchor,staged/"ANCHOR.original.npz",
                 {"bytes":protocol["reference"]["anchor_npz_bytes"],"sha256":protocol["reference"]["anchor_npz_sha256"]})
    return protocol


def phase_input(source,destination,expected_manifest):
    source=Path(source).resolve()
    manifest=source/"FILE_MANIFEST.json"
    if identity(manifest)["sha256"]!=expected_manifest:
        raise ValueError("A prior phase manifest differs before child launch")
    rows=json.loads(manifest.read_bytes())["files"]
    actual={str(p.relative_to(source)) for p in source.rglob("*") if p.is_file()}
    if actual!=set(rows)|{"FILE_MANIFEST.json"}:
        raise ValueError("A prior phase has missing or undeclared originals")
    for name,expected in rows.items():
        member=source/name
        if Path(name).is_absolute() or ".." in Path(name).parts or not member.resolve().is_relative_to(source):
            raise ValueError("Unsafe prior-phase member")
        copy_checked(member,destination/name,expected)
    copy_checked(manifest,destination/"FILE_MANIFEST.json",identity(manifest))


def main(plan):
    root=Path(plan["output"]).resolve()
    root.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    write(root/"ORIGINAL_PLAN.json",plan)
    receipt={"schema":"hepta.frozen-emit.outer-receipt.v1","status":"admitting","child_launched":False,
             "automatic_retries":0,"source_commit":plan["source_commit"],"mode":plan["mode"]}
    archive=root/"frozen_emit_phase.original.zip"
    stdout=stderr=b""
    try:
        if plan["mode"] not in ("qualification","train","selection","evaluation"):
            raise ValueError("Unknown explicitly requested phase")
        staged=root/"staged"
        source_closure(plan,staged)
        argv=[sys.executable,str(staged/"study/bootstrap.py"),"--mode",plan["mode"],
              "--source-manifest-sha256",plan["source_manifest_sha256"],
              "--source-commit",plan["source_commit"],"--reference",
              str(staged/"reference/weighted_root_control_20261225"),"--anchor",str(staged/"ANCHOR.original.npz"),
              "--output",str(root/"results")]
        for label in ("qualification","training","selection"):
            if label in plan:
                expected=plan[label+"_sha256"]
                phase_input(plan[label],staged/label,expected)
                argv.extend(["--"+label,str(staged/label),"--"+label+"-sha256",expected])
        write(root/"PREIMPORT_ADMISSION.json",{"status":"passed","own_manifest":plan["source_manifest_sha256"],
                                              "full_reference_and_anchor_checked":True,"argv":argv})
        env=os.environ.copy()
        for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
            env[key]="1"
        env["PYTHONDONTWRITEBYTECODE"]="1"
        child_limit=110 if plan["mode"]=="qualification" else 570
        receipt.update(child_launched=True,child_timeout_seconds=child_limit)
        child_started=time.perf_counter()
        try:
            process=subprocess.run(argv,cwd=staged/"study",env=env,capture_output=True,timeout=child_limit,check=False)
            stdout,stderr=process.stdout,process.stderr
            receipt.update(status="passed" if process.returncode==0 else "child_failed",
                           exit_code=process.returncode,timeout=False)
        except subprocess.TimeoutExpired as error:
            stdout,stderr=error.stdout or b"",error.stderr or b""
            receipt.update(status="child_timeout",exit_code=None,timeout=True)
        receipt["child_wall_seconds"]=time.perf_counter()-child_started
    except Exception as error:
        receipt.update(status="admission_failed" if not receipt["child_launched"] else "outer_failed",
                       error=repr(error),traceback=traceback.format_exc())
    finally:
        (root/"stdout.original.txt").write_bytes(stdout)
        (root/"stderr.original.txt").write_bytes(stderr)
        receipt["wall_seconds_before_archive"]=time.perf_counter()-started
        write(root/"OUTER_RECEIPT.json",receipt)
        members={str(path.relative_to(root)):identity(path) for path in sorted(root.rglob("*"))
                 if path.is_file() and path!=archive and path.name!="OUTER_FILE_MANIFEST.json"}
        write(root/"OUTER_FILE_MANIFEST.json",{"files":members})
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as bundle:
            for name in [*members,"OUTER_FILE_MANIFEST.json"]:
                bundle.write(root/name,name)
        archive_id=identity(archive)
        transport={"archive":archive_id,"under_32_mib":archive_id["bytes"]<=32*1024*1024,
                   "science_receipt_status":receipt["status"],"no_files_removed_for_transport":True,
                   "total_outer_seconds":time.perf_counter()-started}
        write(root/"ARCHIVE_RECEIPT.json",transport)
    print(json.dumps({"status":receipt["status"],"archive":transport}))
    if receipt["status"]!="passed" or not transport["under_32_mib"]:
        raise SystemExit(1)


if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("One immutable plan JSON path is required")
    main(json.loads(Path(sys.argv[1]).read_bytes()))
