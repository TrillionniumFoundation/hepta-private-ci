"""One complete bounded private artifact, with actual close costs and no retry."""
import hashlib
import json
import os
from pathlib import Path
import time
import traceback
import zipfile

FILE_CAP = 32 << 20
SUMMARY_CAP = 65536


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sync(path):
    with Path(path).open("rb") as stream:
        os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def write(path, value, limit=FILE_CAP):
    raw = json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    if len(raw)>limit:raise ValueError("bounded artifact record overflow")
    with Path(path).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    sync(path)
    return dict(bytes=len(raw),sha256=digest(raw))


def read(path):
    if Path(path).is_symlink():raise ValueError("artifact symlink refused")
    with Path(path).open("rb") as stream:raw=stream.read(FILE_CAP+1)
    if len(raw)>FILE_CAP:raise ValueError("artifact member exceeds fixed file cap")
    return raw


def package(result, artifact_root, origin, cpu_total):
    """Called once in the same scientific process after the final parent receipt."""
    output, artifact_root = Path(result["output"]), Path(artifact_root)
    artifact_root.resolve().relative_to(output.parent.resolve())
    if artifact_root.resolve()==output.resolve() or output.resolve() in artifact_root.resolve().parents:
        raise ValueError("artifact output must be outside the mutable attempt tree")
    actual=output.stat()
    if list((actual.st_dev,actual.st_ino))!=list(result["output_identity"]):
        raise ValueError("owned output identity changed before packaging")
    work, pin, failure, cleanup_qualified = {}, None, None, False

    def costs():
        return dict(cpu_seconds=cpu_total(),wall_seconds=time.monotonic()-origin["monotonic"])
    def budget():
        now=costs()
        if now["cpu_seconds"]>480 or now["wall_seconds"]>540:
            raise TimeoutError("whole-job closing budget")
        return now
    def inc(name, n=1):work[name]=work.get(name,0)+n

    try:
        budget()
        raw_receipt,raw_ledger=read(output/"JOB_RECEIPT.json"),read(output/"ATTEMPT_LEDGER.json")
        if digest(raw_receipt)!=result["receipt"]["sha256"] or digest(raw_ledger)!=result["ledger"]["sha256"]:
            raise ValueError("final source receipt/ledger bytes changed")
        receipt,ledger=json.loads(raw_receipt),json.loads(raw_ledger)
        if receipt["completion"]!=result["completion"]:
            raise ValueError("source completion differs from its actual receipt")
        cleanup_qualified=all(not row.get("attempt_started") or
            (row.get("child_reaped") is True and row.get("cleanup_certain") is True)
            for row in ledger["parents"])
        safe={str(row["fit"]) for row in ledger["parents"]
            if row.get("child_reaped") is True and row.get("cleanup_certain") is True}
        files, skipped = [], []
        for path in sorted(output.iterdir()):
            if path.is_symlink():raise ValueError("owned output symlink refused")
            if path.is_dir():
                if path.name not in safe:
                    skipped.append(path.name);continue
                files.extend(sorted(p for p in path.rglob("*") if p.is_file() or p.is_symlink()))
            elif path.is_file():
                files.append(path)
        members=[]
        archive_path=artifact_root/"RESULTS.zip"
        with zipfile.ZipFile(archive_path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for path in files:
                budget();inc("member_reads_attempted")
                raw=read(path);inc("member_reads_completed");inc("member_bytes_read",len(raw))
                name=path.relative_to(output).as_posix()
                archive.writestr(name,raw);inc("members_written")
                members.append(dict(path=name,bytes=len(raw),sha256=digest(raw)))
                budget()
            manifest=json.dumps(dict(members=members,unconfirmed_directories_excluded=skipped),
                sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
            if len(manifest)>FILE_CAP:raise ValueError("artifact manifest cap")
            archive.writestr("ARTIFACT_MEMBERS.json",manifest)
        sync(archive_path)
        raw_archive=read(archive_path)
        pin=dict(bytes=len(raw_archive),sha256=digest(raw_archive))
        with zipfile.ZipFile(archive_path) as archive:
            expected=members+[dict(path="ARTIFACT_MEMBERS.json",bytes=len(manifest),sha256=digest(manifest))]
            if archive.namelist()!=[row["path"] for row in expected]:
                raise ValueError("complete artifact membership differs")
            for spec in expected:
                budget();inc("roundtrip_reads_attempted")
                with archive.open(spec["path"]) as stream:raw=stream.read(FILE_CAP+1)
                if len(raw)!=spec["bytes"] or digest(raw)!=spec["sha256"]:
                    raise ValueError("artifact member roundtrip differs")
                inc("roundtrip_reads_completed");inc("roundtrip_bytes_verified",len(raw))
        budget()
    except BaseException as error:
        failure=type(error).__name__
        try:write(output/"PACKAGING_FAILURE.json",dict(error=traceback.format_exc(),work=work,cost=costs()))
        except BaseException:pass
    qualified=failure is None and cleanup_qualified and result["completion"]=="NORMAL_COMPLETION"
    summary=dict(schema="hepta-fixed-b-cell-delivery-v1",study_identity=result["study_identity"],
        job_index=result["job_index"],scientific_completion=result["completion"],
        complete_results_zip=pin,job_receipt=result["receipt"],attempt_ledger=result["ledger"],
        packaging_work=work,packaging_error=failure,cleanup_qualified=cleanup_qualified,
        qualified_before_summary_write=qualified,
        closing_cost_snapshot=costs(),
        qualification_requires="Original official success after same-process post-summary-fsync budget check",
        continuation_requires="Original job1 normal receipt, safe cleanup, exact NOT_RUN budget suffix and authenticated official status/collect",
        production_promotions=0)
    write(artifact_root/"SUMMARY.json",summary,SUMMARY_CAP)
    final_cost=budget()
    if not qualified:raise RuntimeError("scientific job or bounded artifact qualification failed; no automatic retry")
    return dict(summary=summary,post_summary_fsync_cost=final_cost)
