"""One authorized durable recovery attempt; archive before the OS call returns."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import resource
import shutil
import subprocess
import time
import traceback
import zipfile

ROOT=Path(__file__).resolve().parent
DURABLE=ROOT.parent
ARCHIVE=ROOT/"Q224_DataOnly_Recovery_R1_20261231.private.zip"
REQUEST="pft-q224-data-v3-debb7f791085-20261231-cpu600"
EXPECTED={
 "configured_parent.full_projected.private.npz":(425771,"fea2272ef056384b50fa9de16ed6675064c1af2cb759abf249e582c81187f21d"),
 "latest_retained.full_projected.private.npz":(425766,"798200855ac60ddedccc5d50edb194a07a29a4ac1d5441190c31d02a61e7083f")}
PHYSICAL={
 "configured_parent.physical_reference.private.npz":(3843112,"d690ef69caf34b02d7e4be66d29905a19ab8ddfa2e5a3205905653af0e2ae572"),
 "latest_retained.physical_reference.private.npz":(3843112,"3f8c5f51905e99e3446d901968bb24efafd9fc356aac399f38a1552912064566")}


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})


def child(argv,env,label,report):
    before=time.monotonic()
    result=subprocess.run(argv,env=env,preexec_fn=child_limits,capture_output=True,text=True,timeout=60)
    entry={"label":label,"exit_code":result.returncode,"wall_seconds":time.monotonic()-before,
           "stdout":result.stdout,"stderr":result.stderr}
    report["children"].append(entry)
    if result.returncode:
        raise RuntimeError(label+" failed: "+result.stderr[-1000:])
    return entry


def main():
    w0,c0=time.monotonic(),time.process_time()
    report={"schema":"pft.q224-independent-storage-recovery.r1","status":"STARTED",
        "original_preparation_reexecuted_as_new_attempt":True,
        "original_model_loads":2,"original_model_forwards":98,
        "new_model_loads":0,"new_model_forwards":0,"all_840_records_executed":False,
        "original_protocol_bytes_not_recovered":True,
        "new_receipt_new_protocol_new_source_identity_required":True,
        "children":[]}
    try:
        if ARCHIVE.exists():
            raise RuntimeError("Recovery archive already exists; no implicit replay")
        env=dict(os.environ)
        env.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
        task=ROOT/"reference_task"
        paths=[ROOT,task/"decentral_bridge/references/typed",task/"decentral_bridge/source_gram_v2",
               task/"decentral_bridge/block_l2_v1",DURABLE/"dyadic_gram_v3"]
        env["PYTHONPATH"]=os.pathsep.join(map(str,paths))
        manifest={"schema":"pft.q224-recovery-qualification-source.v1",
                  "scope":"New qualification run after reset, not original qualification manifest",
                  "files":[]}
        for directory in paths:
            for path in sorted(directory.glob("*.py")):
                manifest["files"].append({"path":str(path),**ident(path.read_bytes())})
        (ROOT/"QUALIFICATION_SOURCE_MANIFEST.private.json").write_bytes(canonical(manifest))
        q=ROOT/"QUALIFICATION_RESULT.json"
        if q.exists():
            os.replace(q,ROOT/"QUALIFICATION_RESULT.restored_alias.json")
        child(["python",str(ROOT/"qualify_small.py"),"--output",str(q)],env,
              "new_small_qualification_same_science",report)
        # Only two projected files are written raw. Physical NPZ bytes are
        # compressed in RAM and published directly as archive members.
        prepared=ROOT/"prepared_recovery_v1"
        child(["python",str(ROOT/"prepare_sources_recovery.py"),"--task-root",str(task),
            "--durable-root",str(DURABLE),"--output",str(prepared),
            "--physical-archive",str(ARCHIVE)],env,"new_bounded_projection_recovery",report)
        identities={}
        for name,(size,digest) in EXPECTED.items():
            got=ident((prepared/name).read_bytes())
            if got!={"bytes":size,"sha256":digest}:
                raise RuntimeError("Recovered projected NPZ differs from original observation: "+name)
            identities[name]=got
        with zipfile.ZipFile(ARCHIVE) as z:
            for name,(size,digest) in PHYSICAL.items():
                raw=z.read("physical_reference/"+name)
                if ident(raw)!={"bytes":size,"sha256":digest}:
                    raise RuntimeError("Recovered physical NPZ differs: "+name)
        report["original_projected_npz_bytes_recovered_exactly"]=identities
        report["original_physical_npz_members_recovered_exactly"]=True
        frozen=ROOT/"cloud_frozen_recovery_v1"
        child(["python",str(ROOT/"freeze_batch_recovery.py"),"--prepared",str(prepared),
            "--source-root",str(ROOT),"--task-root",str(task),"--durable-root",str(DURABLE),
            "--output",str(frozen),"--request-id",REQUEST,"--remote-input-directory",
            "/tmp/hepta-pft-r3-debb7f791085-20261231/q224-data-v3/inputs"],env,
            "new_recovery_freeze",report)
        report["new_freeze"]=json.loads((frozen/"FREEZE_SUMMARY.private.json").read_text())
        report["status"]="COMPLETED_NEW_RECOVERY_EXACT_NPZ_NEW_FREEZE"
    except BaseException as error:
        report.update(status="FAILED",error_type=type(error).__name__,error=str(error),
                      traceback=traceback.format_exc())
    finally:
        report["driver_cost_before_archive"]={"wall_seconds":time.monotonic()-w0,
            "parent_cpu_seconds":time.process_time()-c0}
        (ROOT/"RECOVERY_ATTEMPT.private.json").write_bytes(canonical(report))
        files=[p for p in sorted(ROOT.rglob("*")) if p.is_file()
               and p!=ARCHIVE and "__pycache__" not in p.parts
               and not p.name.endswith(".partial") and p.name!="ARCHIVE_RECEIPT.private.json"]
        estimated=sum(p.stat().st_size for p in files)+sum(200+len(str(p.relative_to(ROOT))) for p in files)
        if shutil.disk_usage(ROOT).free < estimated+1024*1024:
            raise RuntimeError("Actual unarchived bytes plus 1MiB do not fit; partial science is preserved")
        member_ids={}
        with zipfile.ZipFile(ARCHIVE,"a" if ARCHIVE.exists() else "x",
                             compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            existing=set(z.namelist())
            for p in files:
                name="workdir/"+str(p.relative_to(ROOT))
                if name in existing:
                    raise RuntimeError("Duplicate recovery archive member")
                raw=p.read_bytes();member_ids[name]=ident(raw);z.writestr(name,raw)
            for name in z.namelist():
                if name.startswith("physical_reference/"):
                    member_ids[name]=ident(z.read(name))
            z.writestr("ARCHIVE_MANIFEST.private.json",canonical({
                "schema":"pft.q224-recovery-archive.v1","status":report["status"],"members":member_ids,
                "new_model_forwards":0,"original_protocol_bytes_recovered":False}))
        os.chmod(ARCHIVE,0o600)
        with zipfile.ZipFile(ARCHIVE) as z:
            for name,expected in member_ids.items():
                if ident(z.read(name))!=expected:
                    raise RuntimeError("Archive readback differs: "+name)
        raw=ARCHIVE.read_bytes()
        receipt={"archive":ARCHIVE.name,**ident(raw),"members":len(member_ids)+1,
                 "status":report["status"],"all_member_bytes_verified":True,
                 "full_driver_wall_seconds":time.monotonic()-w0,
                 "parent_cpu_seconds":time.process_time()-c0}
        (ROOT/"ARCHIVE_RECEIPT.private.json").write_bytes(canonical(receipt))
        print(json.dumps(receipt))
        if report.get("new_freeze"):
            print(json.dumps({k:report["new_freeze"][k] for k in
                ("source","protocol","manifest","private_input_count","private_total_bytes")}))
    return 0 if report["status"]=="COMPLETED_NEW_RECOVERY_EXACT_NPZ_NEW_FREEZE" else 1


if __name__=="__main__":
    raise SystemExit(main())

