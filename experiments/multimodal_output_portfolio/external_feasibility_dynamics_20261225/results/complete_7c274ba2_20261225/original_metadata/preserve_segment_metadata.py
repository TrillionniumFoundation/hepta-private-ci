"""File-only preservation and next-plan construction; never imports model code."""
import hashlib,json,os,sys,zipfile
from pathlib import Path
ROOT=Path("/tmp/hepta_theory_29c21622cfa1/external_feasibility_continuation_7c274ba2_20261225")
def identity(path):
    raw=Path(path).read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path):return json.loads(Path(path).read_bytes())
def write(path,value):
    path=Path(path)
    if path.exists():raise ValueError("A preserved metadata or plan file already exists")
    path.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n")
def next_plan(index):
    previous=ROOT/f"segment{index-1:02d}_attempt1"
    preservation=read(ROOT/f"segment{index-1:02d}_PRESERVATION.json")
    seal=read(previous/"results/SEGMENT_SEAL.json")
    if not preservation["xattrs_verified"]:raise ValueError("Previous original is not preserved")
    if preservation["phase_manifest_sha256"]!=identity(previous/"results/FILE_MANIFEST.json")["sha256"]:
        raise ValueError("Previous phase identity changed")
    if seal["status"]!="segment_completed":
        return {"finished":True,"seal":seal}
    if seal["segment_index"]!=index-1 or index>16:raise ValueError("Segment order differs")
    plan=read(ROOT/"segment01_plan.json")
    plan.update(segment_index=index,previous=str(previous/"results"),
                previous_sha256=preservation["phase_manifest_sha256"],
                output=str(ROOT/f"segment{index:02d}_attempt1"))
    path=ROOT/f"segment{index:02d}_plan.json";write(path,plan)
    return {"finished":False,"plan":str(path),"output":plan["output"],
            "executor":str(ROOT/f"segment{index:02d}_executor_attempt1")}
def preserve(index):
    label=f"segment{index:02d}";root=ROOT/(label+"_attempt1")
    archive=root/"external_feasibility.original.zip"
    saved=read(ROOT/(label+"_LIBRARY_RECEIPT.json"))["structuredContent"]
    if saved["status"]!="succeeded" or saved["file_size_bytes"]!=archive.stat().st_size:
        raise ValueError("The original Library save is not confirmed")
    for item in [*saved["xattrs"],{"name":"user.library-file-id","value":saved["library_file_id"]}]:
        key=item["name"];value=item["value"].encode()
        if key in os.listxattr(archive) and os.getxattr(archive,key)!=value:
            raise ValueError("Library identity conflict")
        os.setxattr(archive,key,value)
        if os.getxattr(archive,key)!=value:raise ValueError("Library metadata did not persist")
    with zipfile.ZipFile(archive) as z:
        rows=json.loads(z.read("OUTER_FILE_MANIFEST.json"))["files"]
        if set(z.namelist())!=set(rows)|{"OUTER_FILE_MANIFEST.json"}:
            raise ValueError("Original ZIP file set differs")
        for name,row in rows.items():
            raw=z.read(name)
            if len(raw)!=row["bytes"] or hashlib.sha256(raw).hexdigest()!=row["sha256"]:
                raise ValueError("Original ZIP payload changed")
    phase=read(root/"results/PHASE_RECEIPT.json")
    outer=read(root/"OUTER_RECEIPT.json")
    executor=read(ROOT/(label+"_executor_attempt1")/"EXECUTION_RECEIPT.json")
    if phase["status"]!="passed" or outer["status"]!="passed" or executor["exit_code"]!=0:
        raise ValueError("A failed phase cannot advance")
    seal=read(root/"results/SEGMENT_SEAL.json")
    record={"archive_sha256":identity(archive)["sha256"],"archive_bytes":archive.stat().st_size,
        "library_file_id":saved["library_file_id"],"all_original_payloads_verified":len(rows),
        "xattrs_verified":True,"phase_manifest_sha256":identity(root/"results/FILE_MANIFEST.json")["sha256"],
        "seal":seal,"phase_wall_seconds":phase["wall_seconds"],
        "process_group_wall_seconds":executor["process_group_wall_seconds"]}
    write(ROOT/(label+"_PRESERVATION.json"),record)
    return {"segment":index,"status":seal["status"],"completed_iterations":seal["completed_iterations"],
        "accepted_updates":seal["accepted_updates"],"learning_phase":seal["learning_phase"],
        "termination_reason":seal["termination_reason"],"archive":identity(archive),
        "library_file_id":saved["library_file_id"],"phase_manifest_sha256":record["phase_manifest_sha256"]}
if __name__=="__main__":
    if len(sys.argv)!=3 or sys.argv[1] not in ("next","preserve"):raise SystemExit("next|preserve INDEX")
    index=int(sys.argv[2])
    if not 2<=index<=16:raise ValueError("Only remaining original segment indices2..16")
    print(json.dumps(next_plan(index) if sys.argv[1]=="next" else preserve(index),sort_keys=True))

