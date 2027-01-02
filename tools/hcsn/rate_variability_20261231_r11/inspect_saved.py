"""Inspect immutable saved R11 bytes; no core import or numerical reevaluation."""
import argparse,hashlib,json,os,resource,time,uuid,zipfile
from pathlib import Path,PurePosixPath

REQUEST="hcsn-rate-variability-r11-20261231-v1"
SOURCE="e3dbd647dd360f94e43e20546a8a891bdef00724"
MANIFEST="d772fad8df7e9509a22dc7492d59057d549f84dfa3c5a38df2f21df76cae11f4"
MIB=1024**2
def require(value,message):
    if not value: raise ValueError(message)
def digest_stream(handle):
    h=hashlib.sha256()
    for block in iter(lambda:handle.read(65536),b""): h.update(block)
    return h.hexdigest()
def main():
    parser=argparse.ArgumentParser()
    for key in ("archive","expected-sha256","work","output"): parser.add_argument("--"+key,required=True)
    args=parser.parse_args()
    began=time.perf_counter()
    resource.setrlimit(resource.RLIMIT_AS,(256*MIB,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(30,35))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    path,out,work=Path(args.archive),Path(args.output),Path(args.work)
    require(not out.exists(),"Fresh inspection identity required")
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=32*MIB,"Original archive")
    with path.open("rb") as handle: actual=digest_stream(handle)
    require(actual==args.expected_sha256,"Archive byte identity differs")
    report={"execution_id":str(uuid.uuid4()),"scope":"saved archive identity only",
        "new_scientific_calls":0,"new_ODE_solves":0,"new_financial_calls":0,
        "archive_sha256":actual,"archive_bytes":path.stat().st_size,"checks":{}}
    with zipfile.ZipFile(path) as archive:
        entries=archive.infolist()
        names=[row.filename for row in entries]
        require(len(names)==len(set(names))<=2001,"Repeated or excessive entries")
        require(sum(row.file_size for row in entries)<=512*MIB,"Raw expansion ceiling")
        require(all(0<=row.file_size<=64*MIB and not row.is_dir()
            and not PurePosixPath(row.filename).is_absolute()
            and ".." not in PurePosixPath(row.filename).parts
            and (row.external_attr>>16)&0o170000!=0o120000 for row in entries),"Unsafe archive path/type")
        manifest=json.loads(archive.read("RAW_ARTIFACT_MANIFEST.json"))
        require(set(names)==set(manifest)|{"RAW_ARTIFACT_MANIFEST.json"},"Exact raw manifest set")
        for name,row in manifest.items():
            info=archive.getinfo(name)
            with archive.open(name) as handle: value=digest_stream(handle)
            require(info.file_size==row["bytes"] and value==row["sha256"],"Raw member differs: "+name)
        report["checks"]["all_raw_members_match"]=True
        require(manifest["EXECUTION_MANIFEST.json"]["sha256"]==MANIFEST,"Frozen source manifest")
        frozen=json.loads(archive.read("EXECUTION_MANIFEST.json"))
        for row in frozen["files"]:
            kept=manifest["snapshot/"+row["path"]]
            require(kept=={"bytes":row["bytes"],"sha256":row["sha256"]},"Frozen snapshot identity")
        report["checks"]["all_source_and_input_snapshots_match"]=True
        result=json.loads(archive.read("science/RESULTS.json"))
        summary=json.loads(archive.read("science/SUMMARY.json"))
        require(all(value==result.get(key) for key,value in summary.items()),"Summary/result identity")
        require(result["request_id"]==REQUEST and result["source_commit"]==SOURCE,"Original request identity")
        require(result["source_sha256_before"]==result["source_sha256_after"],"Original source maps differ")
        report["checks"]["summary_and_original_source_identity"]=True
        receipt=json.loads(archive.read("SCIENCE_ARTIFACT_RECEIPT.json"))
        for name,row in receipt["files"].items():
            require(manifest["science/"+name]==row,"Scientific saved-file receipt")
        require(receipt["execution_id"]==result["execution_id"],"Scientific execution mismatch")
        report["checks"]["science_receipt_matches_raw_files"]=True
        status=json.loads(archive.read("WRAPPER_STATUS.json"))
        terminal=json.loads((work/"FINAL_TRANSPORT_RECEIPT.json").read_text())
        require(terminal["archive"]["sha256"]==actual and terminal["archive"]["bytes"]==path.stat().st_size,
            "Outside final receipt archive binding")
        require(status["science_execution_id"]==terminal["science_execution_id"]==result["execution_id"],
            "Wrapper/science execution mismatch")
        report["checks"]["outside_terminal_binds_archive"]=True
        report.update(science_execution_id=result["execution_id"],science_accepted=result["accepted"],
            original_checks=result["checks"],original_counts=result.get("budget",{}).get("counts"),
            original_science_seconds=result.get("scientific_seconds_through_final_checks"),
            original_worker_seconds=result.get("worker_observed_seconds"),
            original_worker_rusage=result.get("worker_rusage"),
            original_wrapper_status=status,
            result_original=manifest["science/RESULTS.json"],
            summary_original=manifest["science/SUMMARY.json"],
            original_moment_binary64=(result.get("financial") or {}).get("query",{}).get("binary64"),
            original_observation_binary64=(result.get("financial") or {}).get("observation",{}).get("binary64"),
            original_J_interval=(result.get("financial") or {}).get("observation",{}).get("J_interval"))
    report.update(accepted=all(report["checks"].values()),seconds=time.perf_counter()-began,
        affinity=sorted(os.sched_getaffinity(0)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        maximum_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    with out.open("x",encoding="utf-8") as handle: handle.write(json.dumps(report,indent=2)+"\n")
    print(json.dumps({key:report[key] for key in ("execution_id","accepted","science_execution_id",
        "science_accepted","result_original","summary_original","seconds")}))
    return 0
if __name__=="__main__": raise SystemExit(main())
