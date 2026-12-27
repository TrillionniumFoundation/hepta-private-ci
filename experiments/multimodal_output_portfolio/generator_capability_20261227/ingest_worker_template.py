"""Bounded input curation; never train a model or evaluate sealed data."""
import concurrent.futures
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

CONFIG = None

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def identity(path):
    path = Path(path)
    return {"bytes": path.stat().st_size, "sha256": digest(path.read_bytes())}

def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")

def safe(name):
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or ".." in path.parts or "\\" in name:
        raise ValueError("Unsafe fixed member name")
    return path

def fetch(contract):
    request = urllib.request.Request(contract["url"], headers={"User-Agent":"hepta-capability-ingest"})
    with urllib.request.urlopen(request, timeout=30) as response:
        blob = response.read(contract["bytes"] + 1)
    if len(blob) != contract["bytes"] or digest(blob) != contract["sha256"]:
        raise ValueError("Immutable source identity mismatch: " + contract["url"])
    return blob

def materialize(work):
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {n:pool.submit(fetch,c) for n,c in CONFIG["files"].items()}
        for name,future in futures.items():
            path = work / safe(name)
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(future.result())
    old = CONFIG["old_archive"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        blob = b"".join(pool.map(fetch,old["restored_parts"]))
    if len(blob) != 1666288 or digest(blob) != old["restored_sha256"]:
        raise ValueError("Retained historical archive identity mismatch")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError("Duplicate archive member names")
        for name,contract in CONFIG["old_members"].items():
            if archive.getinfo(name).file_size != contract["bytes"]:
                raise ValueError("Historical member declared size mismatch")
            value = archive.read(name)
            if digest(value) != contract["sha256"]:
                raise ValueError("Historical member digest mismatch")
            target = work / "old_inputs" / safe(name)
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(value)

ROLE_FILES={"training":("TRAINING_INPUTS.zip","TRAINING_IDENTITY.json",("old_fit.npz","new_fit.npz","development.npz")),
            "sealed":("SEALED_INPUTS.zip","SEALED_IDENTITY.json",("sealed_inputs.npz","sealed_targets.npz"))}

def npz_readability(path):
    """Check full ZIP/NPY framing and headers without loading pixel/label values."""
    import numpy as np
    schemas={"old_fit.npz":({"id":(1,"<i8"),"target":(64,"<f4"),"label":(1,"<i8")},1078,1078),
      "new_fit.npz":({"id":(1,"<i8"),"target":(64,"<f4"),"label":(1,"<i8")},45000,50000),
      "development.npz":({"id":(1,"<i8"),"target":(64,"<f4"),"label":(1,"<i8"),"x":(128,"<f4"),"noise_sigma":(1,"<f4")},4500,5000),
      "sealed_inputs.npz":({"id":(1,"<i8"),"x":(128,"<f4"),"noise_sigma":(1,"<f4")},4500,5000),
      "sealed_targets.npz":({"id":(1,"<i8"),"target":(64,"<f4"),"label":(1,"<i8")},4500,5000)}
    expected,minimum,maximum=schemas[path.name]
    headers={}
    with zipfile.ZipFile(path) as archive:
        if (set(archive.namelist())!={n+".npy" for n in expected}
                or len(archive.namelist())!=len(expected) or archive.testzip() is not None):
            raise ValueError("NPZ is incomplete or fails CRC")
        rows=None
        for name,(width,dtype) in expected.items():
            with archive.open(name+".npy") as member:
                version=np.lib.format.read_magic(member)
                if version==(1,0):
                    shape,fortran,actual=np.lib.format.read_array_header_1_0(member)
                elif version==(2,0):
                    shape,fortran,actual=np.lib.format.read_array_header_2_0(member)
                else:
                    raise ValueError("Unregistered NPY framing")
                header_bytes=member.tell()
            if not shape or not minimum<=shape[0]<=maximum:
                raise ValueError("NPY row count violates frozen role")
            wanted=(shape[0],) if width==1 else (shape[0],width)
            if (tuple(shape)!=wanted or actual.str!=dtype or fortran
                    or rows is not None and rows!=shape[0]
                    or archive.getinfo(name+".npy").file_size!=header_bytes+int(np.prod(shape))*actual.itemsize):
                raise ValueError("NPY schema or exact length differs")
            rows=shape[0]
            headers[name]={"shape":list(shape),"dtype":actual.str}
    return {"complete_readable_scientific_member":True,"arrays":headers,"rows":rows}

def recoverable_science(work):
    """Select one representation per role; salvage original members if ZIP fails."""
    selected,inventory=[],{"schema":"hepta.ndu.capability-scientific-recovery.v2","roles":{}}
    artifacts=work/"preparation/artifacts"
    if artifacts.exists():
        selected.extend(p for p in artifacts.iterdir() if p.is_file() and p.name not in {v[0] for v in ROLE_FILES.values()})
    for role,(zip_name,manifest_name,data_names) in ROLE_FILES.items():
        archive_path=artifacts/zip_name
        original_dir=work/"preparation"/role
        info={"role":role,"selected_representation":None,"complete_role":False,"members":[],"missing_members":[]}
        if archive_path.exists():
            info["serialization_archive"]={"path":str(archive_path.relative_to(work)),**identity(archive_path)}
            try:
                validate_role_archive(archive_path,manifest_name,(manifest_name,*data_names))
            except Exception as error:
                info["serialization_archive"].update(collected=False,complete_readable=False,
                  error=type(error).__name__+": "+str(error),
                  reason="Incomplete or invalid serialization scratch; original scientific members are collected instead")
            else:
                info["serialization_archive"].update(collected=True,complete_readable=True)
                info.update(selected_representation="validated_role_zip",complete_role=True)
                selected.append(archive_path)
        if not info["complete_role"]:
            info["selected_representation"]="original_scientific_members"
            complete={}
            for name in (*data_names,manifest_name):
                path=original_dir/name
                if not path.exists():
                    info["missing_members"].append(name)
                    continue
                selected.append(path)
                member={"path":str(path.relative_to(work)),**identity(path),"collected_original_bytes":True}
                try:
                    if name.endswith(".npz"):
                        member.update(npz_readability(path))
                    else:
                        document=json.loads(path.read_text())
                        if set(document["files"])!=set(data_names):
                            raise ValueError("Role identity manifest is incomplete")
                        for data_name,pin in document["files"].items():
                            if identity(original_dir/data_name)!={k:pin[k] for k in ("bytes","sha256")}:
                                raise ValueError("Original member differs from role manifest")
                        member["complete_readable_scientific_member"]=True
                except Exception as error:
                    member.update(complete_readable_scientific_member=False,
                                  error=type(error).__name__+": "+str(error))
                complete[name]=member["complete_readable_scientific_member"]
                info["members"].append(member)
            info["complete_role"]=not info["missing_members"] and all(complete.values())
        inventory["roles"][role]=info
    return selected,inventory

def snapshot(work,state,started,cpu_started):
    artifact = Path(CONFIG["artifact_name"])
    temporary = artifact.with_suffix(".pending.zip")
    files,inventory=recoverable_science(work)
    sequence=len(list((work/"evidence").glob("RECOVERY_*.json")))
    dump(work/"evidence"/("RECOVERY_"+str(sequence).zfill(3)+".json"),inventory)
    state["scientific_recovery"]=inventory
    for prefix in ("evidence","logs"):
        directory = work / prefix
        if directory.exists():
            files.extend(p for p in directory.rglob("*") if p.is_file())
    estimate = sum(p.stat().st_size + 1024 for p in files) + 65536
    if estimate > 33554432 - 65536:
        raise RuntimeError("Artifact contract exceeded; retain work until original recovery")
    with zipfile.ZipFile(temporary,"w",compression=zipfile.ZIP_STORED) as archive:
        for p in sorted(files):
            archive.write(p,str(p.relative_to(work)))
    temporary.replace(artifact)
    state.update(wall_seconds=time.monotonic()-started,worker_cpu_seconds=time.process_time()-cpu_started)
    try:
        import resource
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        state["resource"]={"child_cpu_seconds":child.ru_utime+child.ru_stime,
          "child_peak_rss_platform_units":child.ru_maxrss,"rss_platform":sys.platform,
          "worker_peak_rss_platform_units":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          "work_file_limit_is_not_RAM_limit":True}
    except ImportError:
        state["resource"]={"resource_module_available":False}
    state["artifact"]={"name":artifact.name,**identity(artifact)}
    receipt = Path(CONFIG["receipt_name"])
    pending = receipt.with_suffix(".pending.json")
    pending.write_text(json.dumps(state,indent=2,sort_keys=True,allow_nan=False)+"\n")
    if pending.stat().st_size > 65536:
        raise RuntimeError("Receipt reservation exceeded")
    pending.replace(receipt)
    print(json.dumps({"status":state["status"],"phase":state["phase"],"artifact_bytes":artifact.stat().st_size}),flush=True)

def validate_role_archive(path,manifest_name,members):
    with zipfile.ZipFile(path) as archive:
        if (set(archive.namelist()) != set(members) or len(archive.namelist()) != len(members)
                or archive.testzip() is not None):
            raise ValueError("Role-isolated archive membership/CRC mismatch")
        manifest_blob = archive.read(manifest_name)
        manifest = json.loads(manifest_blob)
        if set(manifest["files"]) != set(members)-{manifest_name}:
            raise ValueError("Role manifest does not cover every allowed data file")
        for name,pin in manifest["files"].items():
            blob = archive.read(name)
            if len(blob) != pin["bytes"] or digest(blob) != pin["sha256"]:
                raise ValueError("Scientific data member identity mismatch")
    return manifest,{"bytes":len(manifest_blob),"sha256":digest(manifest_blob)}

def validate_result(work):
    root = work / "preparation/artifacts"
    expected={"TRAINING_INPUTS.zip","SEALED_INPUTS.zip","QUARANTINE.json","PREPARATION_RECEIPT.json"}
    if {p.name for p in root.iterdir()} != expected:
        raise ValueError("Unexpected or incomplete scientific artifacts")
    receipt=json.loads((root/"PREPARATION_RECEIPT.json").read_text())
    if (receipt.get("status") != "complete" or receipt.get("training_executed") is not False
            or receipt.get("sealed_evaluation_executed") is not False
            or receipt.get("source_gate_sha256") != CONFIG["files"]["INGEST_GATE.json"]["sha256"]):
        raise ValueError("Preparation did not complete under the published gate")
    for name,pin in receipt["packages"].items():
        if identity(root/name) != pin:
            raise ValueError("Scientific package identity mismatch")
    if identity(root/"QUARANTINE.json") != receipt["quarantine"]:
        raise ValueError("Quarantine identity mismatch")
    quarantine=json.loads((root/"QUARANTINE.json").read_text())
    if (quarantine.get("passed_retention") is not True or quarantine.get("no_refill") is not True
            or quarantine.get("labels_supplied_to_deduplication") is not False
            or quarantine.get("counts") != receipt["retained_counts"]):
        raise ValueError("Label-blind retention contract did not pass")
    for role,nominal in (("fit",50000),("development",5000),("sealed",5000)):
        count=receipt["retained_counts"][role]
        if (count["nominal"]!=nominal or type(count["retained"]) is not int
                or not 9*nominal//10<=count["retained"]<=nominal):
            raise ValueError("Retained population violates frozen split bounds")
    training,training_pin=validate_role_archive(root/"TRAINING_INPUTS.zip","TRAINING_IDENTITY.json",
      ("TRAINING_IDENTITY.json","old_fit.npz","new_fit.npz","development.npz"))
    sealed,sealed_pin=validate_role_archive(root/"SEALED_INPUTS.zip","SEALED_IDENTITY.json",
      ("SEALED_IDENTITY.json","sealed_inputs.npz","sealed_targets.npz"))
    if (training_pin != receipt["training_manifest"] or sealed_pin != receipt["sealed_manifest"]
            or training.get("contains_sealed_or_source_data") is not False
            or sealed.get("evaluation_authorized") is not False
            or sealed["rows"] != receipt["retained_counts"]["sealed"]["retained"]):
        raise ValueError("Role boundary or retained population changed")
    return receipt

def main():
    if CONFIG is None:
        raise ValueError("Unbound template; first publish the source and ingest gate")
    if CONFIG["internal_wall_seconds"] != 540 or CONFIG["max_artifact_bytes"] != 33554432:
        raise ValueError("Unregistered runtime contract")
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
        os.environ[name]="1"
    started,cpu_started=time.monotonic(),time.process_time()
    work=Path(CONFIG["work_name"])
    work.mkdir(exist_ok=False)
    state={"schema":"hepta.ndu.capability-ingest-worker.v1","status":"running",
      "phase":"before_materialization","exit_code":None,
      "worker_sha256":digest(Path(__file__).read_bytes()),
      "configuration_sha256":digest(json.dumps(CONFIG,sort_keys=True).encode()),
      "gate_sha256":CONFIG["files"]["INGEST_GATE.json"]["sha256"],
      "new_data_download_attempted":False,"sealed_evaluation_executed":False,
      "model_training_executed":False,"scientific_sources_modified":False,
      "environment":{"python":platform.python_version(),"platform":platform.platform()}}
    dump(work/"evidence/RUN_CONFIG.json",CONFIG)
    snapshot(work,state,started,cpu_started)
    failed=False
    try:
        materialize(work)
        sys.path.insert(0,str(work/"source"))
        import prepare_inputs
        prepare_inputs.verify_ingest_gate(work/"INGEST_GATE.json",state["gate_sha256"])
        dump(work/"evidence/PRE_DATA_GATE.json",{"passed":True,"gate_sha256":state["gate_sha256"],
          "new_data_download_attempted":False,"sealed_evaluation_allowed":False})
        state["phase"]="scientific_preparation"
        snapshot(work,state,started,cpu_started)
        remaining=540-(time.monotonic()-started)
        if remaining < 30:
            raise TimeoutError("Insufficient registered time before scientific launch")
        logs=work/"logs"
        logs.mkdir()
        command=[sys.executable,str(work/"source/prepare_inputs.py"),"--old-root",str(work/"old_inputs"),
          "--output",str(work/"preparation"),"--publication-gate",str(work/"INGEST_GATE.json"),
          "--expected-gate-sha256",state["gate_sha256"]]
        state["new_data_download_attempted"]=True
        child_start=time.monotonic()
        with (logs/"prepare.stdout.log").open("xb") as stdout,(logs/"prepare.stderr.log").open("xb") as stderr:
            try:
                status=subprocess.run(command,stdout=stdout,stderr=stderr,timeout=remaining,check=False).returncode
            except subprocess.TimeoutExpired:
                status=124
        state["child"]={"exit_code":status,"wall_seconds":time.monotonic()-child_start}
        if status != 0:
            raise RuntimeError("Scientific preparation exit code "+str(status))
        scientific=validate_result(work)
        state["scientific_receipt"]=identity(work/"preparation/artifacts/PREPARATION_RECEIPT.json")
        for name in ("training_manifest","sealed_manifest","packages","retained_counts"):
            state[name]=scientific[name]
        state.update(status="complete",phase="complete",exit_code=0)
    except BaseException as error:
        failed=True
        state.update(status="failed",exit_code=1)
        state["exception"]={"type":type(error).__name__,"message":str(error)}
        dump(work/"evidence/FAILED_WORKER.json",{"phase":state["phase"],"exception":state["exception"],
          "traceback":traceback.format_exc(),"partial_originals_preserved":True,"partial_is_not_success":True})
    finally:
        snapshot(work,state,started,cpu_started)
    if failed:
        raise SystemExit(1)

if __name__=="__main__":
    main()
