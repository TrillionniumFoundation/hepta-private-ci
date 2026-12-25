"""Fixed segment acquisition helpers derived from the original bounded downloader."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import time
import traceback
import urllib.parse
import urllib.request
import zipfile

SOURCE = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/segmented_acquisition_review_v2")
PARENT = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/source_review_v1")
ROOT = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1")
OUTPUT = ROOT / "archives_resume_v1/complete_v1"
WORK_LIMIT, FINAL_LIMIT = 540, 580
HTTP_LIMIT, HTTP_BYTES = 9, 10199857
OUTPUT_BYTES, OUTPUT_FILES = 512 << 20, 32
PLAN_PIN = {"bytes":6748,"sha256":"212dd4c3f4184e69dce7998c49420d0664ce9c506eeba2feecf55db1d7d49981"}
METADATA_H = json.loads("{\"job_id\":\"1a2a9ddbd4a-d253-20379\",\"request_digest\":\"7dc4e702e4f5f33915f8d164e04bb1a45a28ee3f964ea62fc1011acf93ae095a\",\"exit_code\":0,\"complete\":true,\"durable\":true,\"terminal_confirmed\":true,\"stdout_eof\":true,\"stderr_eof\":true}")
METADATA_FILES = {"RESULT.json":{"bytes":23077,"sha256":"a854baba04ddeb96ea631923e6dc4b5feac21eb9b34e267c0d2093fe9df8ddad"},"MANIFEST.json":{"bytes":1138,"sha256":"cad9297f82d563f983b1ce9c548a3885f5dee201be60954444f82b5d33297a6f"},"DEPENDENCY_LOCK.json":{"bytes":12209,"sha256":"d56cee42bcd026b9e51840ddbdf45a0292048facf9a5fb69a135418695b6fe53"}}
BEGAN = time.monotonic()
OBS = dict(read_attempts=0, read_calls=0, read_reserved_bytes=0, read_returned_bytes=0, write_returned_bytes=0,
           HTTP_attempted=0, HTTP_completed=0, HTTP_returned_bytes=0, HTTP_events=[],
           cleanup_errors=[], artifacts={}, ZIP_members=0, ZIP_declared_uncompressed_bytes=0)
WRITTEN = set()


def need(ok, name):
    if not ok:
        raise ValueError(name)


def checkpoint(final=False):
    if time.monotonic() - BEGAN >= (FINAL_LIMIT if final else WORK_LIMIT):
        raise TimeoutError("segment_final_deadline" if final else "segment_work_deadline")


def read_checked(stream, requested):
    need(type(requested) is int and 0 <= requested <= 64 << 20, "bounded_local_read_request")
    OBS["read_calls"] += 1
    OBS["read_reserved_bytes"] += requested
    need(OBS["read_calls"] <= 4096 and OBS["read_reserved_bytes"] <= 1 << 30,
         "local_read_pre_reservation_1GiB_4096calls")
    raw = stream.read(requested)
    OBS["read_returned_bytes"] += len(raw)
    need(len(raw) <= requested, "ordinary_bounded_local_read_return")
    return raw


def close_all(objects, primary):
    for obj in objects:
        if obj is not None:
            try:
                obj.close()
            except BaseException as exc:
                OBS["cleanup_errors"].append(dict(type=type(exc).__name__, message=str(exc)))
                if primary is None:
                    primary = exc
    return primary


def open_input(path):
    OBS["read_attempts"] += 1
    need(OBS["read_attempts"] <= 256, "input_open_cap")
    need(path.is_absolute() and path.resolve(strict=True) == path and not path.is_symlink(),
         "canonical_input_file")
    stream, primary, st = None, None, None
    try:
        stream = path.open("rb")
        st = os.fstat(stream.fileno())
        need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "single_link_regular_input")
    except BaseException as exc:
        primary = close_all((stream,),exc)
    if primary is not None:
        raise primary
    return stream, st


def read_small(path, pin, cap=2 << 20):
    stream, primary, raw = None, None, None
    try:
        stream, before = open_input(path)
        need(before.st_size == pin["bytes"] <= cap, "small_input_size")
        raw = read_checked(stream,before.st_size + 1)
        after = os.fstat(stream.fileno())
        need(len(raw) == before.st_size and hashlib.sha256(raw).hexdigest() == pin["sha256"]
             and (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)
             == (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
             "stable_small_input_SHA")
    except BaseException as exc:
        primary = exc
    primary = close_all((stream,), primary)
    if primary is not None:
        raise primary
    return raw


def hash_file(path, pin, target=None, combined=None, final=False, own_output=False):
    need(not own_output or (path.parent==OUTPUT and path.name in WRITTEN), "only_owned_output_unpinned_hash")
    stream, primary = None, None
    digest, size = hashlib.sha256(), 0
    try:
        stream, before = open_input(path)
        need(before.st_size == pin["bytes"], "stream_input_size")
        while True:
            checkpoint(final=final)
            block = read_checked(stream,min(1048576, pin["bytes"] - size + 1))
            if not block:
                break
            size += len(block)
            need(size <= pin["bytes"], "stream_input_bound")
            digest.update(block)
            if target is not None:
                target.write(block)
                OBS["write_returned_bytes"] += len(block)
            if combined is not None:
                combined.update(block)
        after = os.fstat(stream.fileno())
        need(size == pin["bytes"] and (own_output or digest.hexdigest() == pin["sha256"])
             and (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)
             == (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
             "complete_stable_stream_SHA")
    except BaseException as exc:
        primary = exc
    primary = close_all((stream,), primary)
    if primary is not None:
        raise primary
    return dict(bytes=size, sha256=digest.hexdigest())


def save(name, value):
    raw = (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(Path(name).name == name and len(raw) <= 4 << 20, "bounded_archive_document")
    with (OUTPUT/name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    WRITTEN.add(name)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_into(url, pin, target, bounds=None, combined=None):
    checkpoint()
    OBS["HTTP_attempted"] += 1
    need(OBS["HTTP_attempted"] <= HTTP_LIMIT, "fixed_HTTP_request_count")
    headers = {"Accept-Encoding":"identity"}
    if bounds is not None:
        headers["Range"] = "bytes="+str(bounds[0])+"-"+str(bounds[1])
    event = dict(url=url, range=bounds, requested_bytes=pin["bytes"], returned_bytes=0,
                 completed=False, failure=None)
    OBS["HTTP_events"].append(event)
    response, primary = None, None
    digest = hashlib.sha256()
    try:
        response = urllib.request.build_opener(NoRedirect).open(
            urllib.request.Request(url,headers=headers),timeout=max(0.001,min(15,WORK_LIMIT-(time.monotonic()-BEGAN))))
        event["status"] = response.status
        need(response.geturl() == url and response.status == (206 if bounds else 200),
             "exact_HTTP_response_without_fallback")
        need(response.headers.get("Content-Encoding","identity") == "identity", "identity_content_encoding")
        if bounds is not None:
            need(response.headers.get("Content-Range") ==
                 "bytes "+str(bounds[0])+"-"+str(bounds[1])+"/196260719", "fixed_Content_Range")
        size_header = response.headers.get("Content-Length")
        need(size_header is None or size_header == str(pin["bytes"]), "exact_Content_Length")
        while True:
            checkpoint()
            block = response.read(min(65536,pin["bytes"]-event["returned_bytes"]+1))
            if not block:
                break
            event["returned_bytes"] += len(block)
            OBS["HTTP_returned_bytes"] += len(block)
            checkpoint()
            target.write(block)
            OBS["write_returned_bytes"] += len(block)
            digest.update(block)
            if combined is not None:
                combined.update(block)
            need(event["returned_bytes"] <= pin["bytes"]
                 and OBS["HTTP_returned_bytes"] <= HTTP_BYTES, "returned_HTTP_body_with_one_sentinel")
        checkpoint()
        target.flush()
        os.fsync(target.fileno())
        event["sha256"] = digest.hexdigest()
        need(event["returned_bytes"] == pin["bytes"] and (pin.get("sha256") is None or event["sha256"] == pin["sha256"]),
             "exact_HTTP_body_SHA")
        event["expected_body_SHA"] = pin.get("sha256")
        event["completed"] = True
        OBS["HTTP_completed"] += 1
    except BaseException as exc:
        primary = exc
        event["failure"] = dict(type=type(exc).__name__,message=str(exc))
    primary = close_all((response,), primary)
    if primary is not None:
        event["completed"] = False
        raise primary


def create_artifact(filename, action):
    need(re.fullmatch("[A-Za-z0-9+_.-]{1,160}",filename) is not None, "fixed_wheel_basename")
    path = OUTPUT/filename
    stream, primary = None, None
    try:
        stream = path.open("xb")
        WRITTEN.add(filename)
        action(stream)
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as exc:
        primary = exc
    primary = close_all((stream,), primary)
    if primary is not None:
        raise primary


class CountedFile:
    def __init__(self, stream):
        self.stream = stream
    def read(self, n=-1):
        if n == -1:
            n = os.fstat(self.stream.fileno()).st_size - self.stream.tell()
        need(type(n) is int and 0 <= n <= 64 << 20, "bounded_ZIP_directory_read")
        return read_checked(self.stream,n)
    def seek(self, offset, whence=0):
        return self.stream.seek(offset,whence)
    def tell(self):
        return self.stream.tell()
    def seekable(self):
        return True


def zip_directory(path):
    stream, archive, primary, result = None, None, None, None
    try:
        stream, unused = open_input(path)
        archive = zipfile.ZipFile(CountedFile(stream))
        rows, names = [], set()
        for info in archive.infolist():
            checkpoint()
            parts = PurePosixPath(info.filename).parts
            need(info.filename not in names and len(info.filename.encode("utf-8")) <= 1024
                 and parts and info.filename == PurePosixPath(info.filename).as_posix() + ("/" if info.is_dir() else "")
                 and not info.filename.startswith("/") and "\\" not in info.filename
                 and "\x00" not in info.filename and all(p not in (".","..") for p in parts),
                 "safe_unique_ZIP_member")
            names.add(info.filename)
            mode = (info.external_attr >> 16) & 0o170000
            need(not (info.flag_bits & 1) and info.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                 and mode in (0,stat.S_IFREG,stat.S_IFDIR)
                 and (mode != stat.S_IFDIR or info.is_dir())
                 and 0 <= info.file_size <= 512 << 20, "ordinary_bounded_ZIP_member")
            OBS["ZIP_members"] += 1
            OBS["ZIP_declared_uncompressed_bytes"] += info.file_size
            need(OBS["ZIP_members"] <= 32768 and OBS["ZIP_declared_uncompressed_bytes"] <= 2 << 30,
                 "complete_fixed_ZIP_bounds")
            rows.append(dict(name=info.filename,bytes=info.file_size,compressed_bytes=info.compress_size))
        result = dict(members=len(rows),declared_uncompressed_bytes=sum(v["bytes"] for v in rows))
    except BaseException as exc:
        primary = exc
    primary = close_all((archive,stream),primary)
    if primary is not None:
        raise primary
    return result


def exact_H(h, expected_exit=0):
    need(type(h) is dict and set(h) == {"job_id","request_digest","exit_code","complete","durable",
         "terminal_confirmed","stdout_eof","stderr_eof"}, "actual_H_eight_keys")
    need(type(h["job_id"]) is str and h["job_id"] and re.fullmatch("[0-9a-f]{64}",h["request_digest"])
         and type(h["exit_code"]) is int and h["exit_code"] == expected_exit
         and all(h[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")),
         "actual_H_expected_terminal_exit")


CPU_BEGAN = time.process_time_ns()
FAILED_H = dict(job_id="1a2a9e338b1-d253-20435",
    request_digest="486913273b714a634786ae9fc96fa82e7923c45c2bc5f00ebbb04dad07ec31ff",
    exit_code=1,complete=True,durable=True,terminal_confirmed=True,stdout_eof=True,stderr_eof=True)
FAILED_FILES = {
    "RESULT.json":{"bytes":4519,"sha256":"0c1a784197dd0f3f8c2778a7c3d66fa7757fa731db17709f3e04e19f5b1dd613"},
    "MANIFEST.json":{"bytes":260,"sha256":"1d63e870d9c78a78cb1eb890bcdb14dd45ef597230c6197c06a904237b381188"}}
PARTIAL_PIN = dict(bytes=132710400,sha256="ac3ebd389720f25440e7e1492ea734ed25d9c0c8b8d0a21082550df75c2f015b")


def configure(index):
    global OUTPUT, WORK_LIMIT, FINAL_LIMIT, HTTP_LIMIT, HTTP_BYTES, OUTPUT_BYTES, OUTPUT_FILES
    if index is not None:
        need(type(index) is int and 3<=index<=11,"fixed_segment_index")
        OUTPUT=ROOT/"archives_resume_v1/segments"/("r"+format(index,"02d"))
        WORK_LIMIT,FINAL_LIMIT=210,230
        HTTP_LIMIT,HTTP_BYTES=1,(8<<20)+1
        OUTPUT_BYTES,OUTPUT_FILES=32<<20,8


def failure(result,exc):
    item=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    if result["first_error"] is None:
        result["first_error"]=item
    else:
        result["cleanup_errors"].append(item)
    result["passed"]=False


def finish(result,originals):
    try:
        for path,pin in originals:
            hash_file(path,pin,final=True)
        checkpoint(final=True)
    except BaseException as exc:
        failure(result,exc)
    if OBS["cleanup_errors"]:
        result["passed"]=False
    result.update(observed=OBS,wall_before_result_seconds=time.monotonic()-BEGAN,
                  CPU_before_result_ns=time.process_time_ns()-CPU_BEGAN,
                  IO_scope="Through RESULT; final output reads additionally reported on stdout.")
    try:
        save("RESULT.json",result)
        need({p.name for p in OUTPUT.iterdir()}==WRITTEN,"only_declared_stage_files")
        manifest={}
        for name in sorted(WRITTEN):
            path=OUTPUT/name
            manifest[name]=hash_file(path,dict(bytes=path.lstat().st_size),final=True,own_output=True)
        save("MANIFEST.json",manifest)
        if result["passed"]:
            if result["mode"]=="complete":
                expected={name:{k:value[k] for k in ("bytes","sha256")}
                          for name,value in result["archives"].items()}
            else:
                name="torch-range"+result["mode"][1:]+".bin"
                expected={name:{k:result["segment"][k] for k in ("bytes","sha256")}}
            need(set(manifest)=={"RESULT.json",*expected}
                 and all(manifest[name]==value for name,value in expected.items()),
                 "final_artifact_matches_admitted_original_SHA")
        need({p.name for p in OUTPUT.iterdir()}==WRITTEN
             and len(WRITTEN)<=OUTPUT_FILES
             and sum((OUTPUT/n).lstat().st_size for n in WRITTEN)<=OUTPUT_BYTES,"final_stage_inventory")
        checkpoint(final=True)
        print(json.dumps(dict(passed=result["passed"],output=str(OUTPUT),
              observed=OBS,wall_seconds=time.monotonic()-BEGAN),sort_keys=True,separators=(",",":")),flush=True)
        checkpoint(final=True)
        return 0 if result["passed"] else 1
    except BaseException as exc:
        failure(result,exc)
        try:
            save("FINALIZATION_FAILED.json",dict(first_error=result["first_error"],
                 cleanup_errors=result["cleanup_errors"],observed=OBS,provisional_RESULT_is_not_success=True))
        except BaseException:
            pass
        return 1
