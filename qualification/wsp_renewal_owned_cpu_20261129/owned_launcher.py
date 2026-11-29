"""Hash-bound local research launcher; its JSON is not a host signature."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import traceback
import zipfile

CAP=32<<20


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, limit=CAP):
    if Path(path).is_symlink():raise ValueError("regular bounded input required")
    with Path(path).open("rb") as stream:raw=stream.read(limit+1)
    if len(raw)>limit:raise ValueError("complete input cap")
    return raw


def checked(spec):
    raw=read(spec["path"])
    if sha(raw)!=spec["sha256"]:raise ValueError("source or receipt bytes differ")
    return raw


def interpreter(path, expected_sha=None):
    resolved=str(Path(path).resolve(strict=True))
    if expected_sha is not None and sha(read(resolved))!=expected_sha:
        raise ValueError("observed interpreter differs before scientific input")
    return resolved


def delivery(work, job_index, protocol_sha):
    work=Path(work)
    raw={"RESULTS.zip":read(work/"RESULTS.zip"),
        "SUMMARY.json":read(work/"SUMMARY.json",65536),
        "JOB_RECEIPT.json":read(work/"attempt/JOB_RECEIPT.json"),
        "ATTEMPT_LEDGER.json":read(work/"attempt/ATTEMPT_LEDGER.json")}
    pins={name:dict(bytes=len(value),sha256=sha(value)) for name,value in raw.items()}
    summary,receipt,ledger=(json.loads(raw[n]) for n in
        ("SUMMARY.json","JOB_RECEIPT.json","ATTEMPT_LEDGER.json"))
    study=sha(b"hepta-fixed-b-cell-study-v1\0"+bytes.fromhex(protocol_sha))
    if any(obj.get("job_index")!=job_index or obj.get("study_identity")!=study for obj in (summary,receipt,ledger)):
        raise ValueError("actual scientific identity differs")
    if (summary.get("scientific_completion")!="NORMAL_COMPLETION"
            or summary.get("qualified_before_summary_write") is not True
            or summary.get("cleanup_qualified") is not True or summary.get("packaging_error") is not None
            or receipt.get("completion")!="NORMAL_COMPLETION"
            or receipt.get("protocol_sha256")!=protocol_sha):
        raise ValueError("scientific close not qualified")
    for key,name in (("complete_results_zip","RESULTS.zip"),("job_receipt","JOB_RECEIPT.json"),
                     ("attempt_ledger","ATTEMPT_LEDGER.json")):
        if summary[key]!=pins[name]:raise ValueError("summary artifact pin differs")
    if receipt["attempt_ledger_sha256"]!=pins["ATTEMPT_LEDGER.json"]["sha256"]:
        raise ValueError("scientific receipt ledger differs")
    with zipfile.ZipFile(io.BytesIO(raw["RESULTS.zip"])) as archive:
        names=archive.namelist()
        if len(names)!=len(set(names)):raise ValueError("duplicate archive members")
        for name in ("JOB_RECEIPT.json","ATTEMPT_LEDGER.json"):
            with archive.open(name) as stream:actual=stream.read(CAP+1)
            if actual!=raw[name]:raise ValueError("complete collected member differs")
    return pins


def main(request_path, request_sha):
    request_raw=read(request_path,65536)
    if sha(request_raw)!=request_sha:raise ValueError("original request differs")
    request=json.loads(request_raw)
    if request["schema"]!="hepta-fixed-b-owned-request-v1" or request["mode"] not in ("scientific","profile_control"):
        raise ValueError("fixed owned request")
    if Path(request["launcher"]["path"]).resolve()!=Path(__file__).resolve():
        raise ValueError("actual launcher path differs")
    for key in ("launcher","process","entry"):checked(request[key])
    if Path(request["process"]["path"]).resolve()!=Path(__file__).parent/"owned_process.py":
        raise ValueError("fixed owner process module")
    if "owned_process" in sys.modules:raise ValueError("fresh launcher required")
    spec=importlib.util.spec_from_file_location("owned_process",request["process"]["path"])
    owner=importlib.util.module_from_spec(spec);sys.modules["owned_process"]=owner;spec.loader.exec_module(owner)
    profile_sha=None
    if request["mode"]=="scientific":
        profile=json.loads(checked(request["profile"]));profile_sha=request["profile"]["sha256"]
        if (profile.get("schema")!="hepta-fixed-b-owned-profile-v1"
                or profile.get("kind")!="rog_owned_cpu" or profile.get("limits")!=owner.LIMITS
                or profile.get("launcher_source_sha256")!=request["launcher"]["sha256"]
                or profile.get("entry_source_sha256")!=request["entry"]["sha256"]
                or profile.get("process_source_sha256")!=request["process"]["sha256"]):
            raise ValueError("profile/source/limits differs")
        interpreter(sys.executable,profile["numeric_capsule"]["python_executable_sha256"])
        driver_raw=checked(request["driver"])
        protocol=json.loads(read(Path(request["driver"]["path"]).parent/"DRIVER_PROTOCOL.json"))
        if sha(read(Path(request["driver"]["path"]).parent/"DRIVER_PROTOCOL.json"))!=request["study_protocol_sha256"]:
            raise ValueError("actual study protocol differs")
        if (protocol.get("status")!="FROZEN_FOR_ONE_STUDY" or type(request["job_index"]) is not int
                or request["job_index"] not in (1,2)
                or protocol["execution_profile"]["profile_sha256"]!=profile_sha
                or protocol["local_sources"]["_entry"]["sha256"]!=sha(driver_raw)):
            raise ValueError("study not executable under the pinned profile")
    elif request.get("job_index")!=0:
        raise ValueError("profile control is not a scientific job")
    provenance=dict(request_sha256=request_sha,study_protocol_sha256=request.get("study_protocol_sha256"),
        profile_sha256=profile_sha,launcher_source_sha256=request["launcher"]["sha256"],
        entry_source_sha256=request["entry"]["sha256"],job_index=request["job_index"])
    root=Path(request["owned_root"])
    launch,result=owner.supervise([interpreter(sys.executable),"-B",request["entry"]["path"],request_path,request_sha],
        root,provenance,run_wall=540 if request["mode"]=="scientific" else 20)
    pins,error={},None
    terminal=result["terminal"]
    if terminal=="SUCCEEDED":
        try:
            if request["mode"]=="scientific":
                pins=delivery(root/"work",request["job_index"],request["study_protocol_sha256"])
            else:
                raw=read(root/"PROFILE.json",65536);pins={"PROFILE.json":dict(bytes=len(raw),sha256=sha(raw))}
                profile=json.loads(raw)
                if profile["probe_source_sha256"]!=request["entry"]["sha256"] or profile["launcher_source_sha256"]!=request["launcher"]["sha256"]:
                    raise ValueError("actual profile identity differs")
        except BaseException:
            terminal="FAILED";error=traceback.format_exc()
    final=dict(result,**provenance,terminal=terminal,scientific_artifacts=pins,artifact_error=error,
        schema="hepta-fixed-b-owned-final-v1" if request["mode"]=="scientific" else
        "hepta-fixed-b-owned-profile-control-final-v1")
    owner.write(root/"OWNED_FINAL.json",final)
    return 0 if terminal=="SUCCEEDED" else 1


if __name__=="__main__":
    raise SystemExit(main(*sys.argv[1:]))
