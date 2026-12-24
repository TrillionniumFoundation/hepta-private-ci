"""Bounded acquisition of the fixed runtime wheel archives. No installation."""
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

SOURCE = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/acquisition_review_v1")
PARENT = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/source_review_v1")
ROOT = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1")
OUTPUT = ROOT / "archives_v1"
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
    if time.monotonic() - BEGAN >= (580 if final else 540):
        raise TimeoutError("archive_final_deadline" if final else "archive_work_deadline")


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


def hash_file(path, pin, target=None, combined=None, final=False):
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
        need(size == pin["bytes"] and digest.hexdigest() == pin["sha256"]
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
    need(OBS["HTTP_attempted"] <= 21, "fixed_21_GETs")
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
            urllib.request.Request(url,headers=headers),timeout=30)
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
            target.write(block)
            OBS["write_returned_bytes"] += len(block)
            digest.update(block)
            if combined is not None:
                combined.update(block)
            need(event["returned_bytes"] <= pin["bytes"]
                 and OBS["HTTP_returned_bytes"] <= 126006128, "returned_HTTP_body_with_one_sentinel")
        checkpoint()
        target.flush()
        os.fsync(target.fileno())
        event["sha256"] = digest.hexdigest()
        need(event["returned_bytes"] == pin["bytes"] and event["sha256"] == pin["sha256"],
             "exact_HTTP_body_SHA")
        event["completed"] = True
        OBS["HTTP_completed"] += 1
    except BaseException as exc:
        primary = exc
        event["failure"] = dict(type=type(exc).__name__,message=str(exc))
    primary = close_all((response,), primary)
    if primary is not None:
        event["completed"] = False
        raise primary


def create_archive(filename, action):
    need(Path(filename).name == filename and filename.endswith(".whl"), "fixed_wheel_basename")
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


def exact_H(h):
    need(type(h) is dict and set(h) == {"job_id","request_digest","exit_code","complete","durable",
         "terminal_confirmed","stdout_eof","stderr_eof"}, "actual_H_eight_keys")
    need(type(h["job_id"]) is str and h["job_id"] and re.fullmatch("[0-9a-f]{64}",h["request_digest"])
         and type(h["exit_code"]) is int and h["exit_code"] == 0
         and all(h[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")),
         "actual_H_success_not_future")


def main():
    result = dict(schema="hepta.e96.runtime-fixed-archive-acquisition.v1",passed=False,
                  first_error=None,cleanup_errors=[],archives={},models=0,AD=0,LP=0,installs=0)
    made, originals = False, []
    try:
        need(len(sys.argv)==3 and all(re.fullmatch("[0-9a-f]{64}",v) for v in sys.argv[1:]),
             "source_and_actual_authorization_SHA")
        need(__debug__ and sys.executable=="/usr/bin/python3.14" and sys.flags.isolated
             and sys.flags.no_site and sys.flags.dont_write_bytecode, "fixed_stdlib_interpreter")
        need(ROOT.resolve(strict=True)==ROOT and SOURCE.resolve(strict=True)==SOURCE, "fixed_canonical_roots")
        OUTPUT.mkdir(exist_ok=False)
        made=True
        manifest_path=SOURCE/"SOURCE_MANIFEST.json"
        manifest_pin=dict(bytes=manifest_path.lstat().st_size,sha256=sys.argv[1])
        manifest_raw=read_small(manifest_path,manifest_pin,65536)
        originals.append((manifest_path,manifest_pin))
        source_manifest=json.loads(manifest_raw)
        need(source_manifest["schema"]=="hepta.e96.runtime-archive-acquisition-source.v1"
             and len(source_manifest["files"])<=16
             and sum(v["bytes"] for v in source_manifest["files"].values())<=1<<19, "source_size_set")
        for name,pin in source_manifest["files"].items():
            need(Path(name).name==name,"fixed_source_leaf")
            read_small(SOURCE/name,pin)
            originals.append((SOURCE/name,pin))
        auth_path=ROOT/"ARCHIVE_AUTHORIZATION.json"
        auth_pin=dict(bytes=auth_path.lstat().st_size,sha256=sys.argv[2])
        auth_raw=read_small(auth_path,auth_pin,65536)
        originals.append((auth_path,auth_pin))
        auth=json.loads(auth_raw)
        need(auth["schema"]=="hepta.e96.runtime-archives-authorization.v1"
             and auth["source_manifest_sha256"]==sys.argv[1]
             and auth["owned_root"]==str(ROOT) and auth["authorization_is_actual"] is True,
             "fixed_archive_authorization")
        exact_H(auth["metadata_H"])
        need(auth["metadata_H"]==METADATA_H and auth["metadata_files"]==METADATA_FILES,
             "same_completed_nine_metadata_stage")
        result.update(source_manifest=manifest_pin,authorization=dict(path=str(auth_path),**auth_pin),
                      metadata_H=auth["metadata_H"],metadata_files=auth["metadata_files"])
        plan=json.loads(read_small(PARENT/"ARTIFACT_PLAN.json",PLAN_PIN))
        originals.append((PARENT/"ARTIFACT_PLAN.json",PLAN_PIN))
        hash_file(Path(plan["interpreter"]["path"]),plan["interpreter"])
        originals.append((Path(plan["interpreter"]["path"]),plan["interpreter"]))
        metadata={}
        for name in ("RESULT.json","MANIFEST.json","DEPENDENCY_LOCK.json"):
            pin=auth["metadata_files"][name]
            path=ROOT/"metadata_v1"/name
            metadata[name]=json.loads(read_small(path,pin))
            originals.append((path,pin))
        prior, lock, inventory=metadata["RESULT.json"],metadata["DEPENDENCY_LOCK.json"],metadata["MANIFEST.json"]
        need(set(inventory)=={"RESULT.json","DEPENDENCY_LOCK.json",*("P"+str(i)+".json" for i in range(9))}
             and inventory["RESULT.json"]==auth["metadata_files"]["RESULT.json"]
             and inventory["DEPENDENCY_LOCK.json"]==auth["metadata_files"]["DEPENDENCY_LOCK.json"],
             "complete_metadata_manifest_join")
        need(prior["passed"] is True and prior["first_error"] is None and not prior["cleanup_errors"]
             and not prior["observed"]["cleanup_errors"]
             and prior["observed"]["http_completed"]==prior["observed"]["http_attempted"]==9
             and prior["source_before"]==prior["source_after"]
             and prior["source_before"]["manifest"]==dict(bytes=1332,
                 sha256="2af826959fcbbb19f34066545f5671cca8c5d0646816ee883507bc1ba384c32d")
             and prior["resolved"]==lock["wheels"] and lock["install_authorized"] is False,
             "closed_actual_metadata_stage")
        need(lock["schema"]=="hepta.e96.runtime-fixed-wheel-lock.v1"
             and len(lock["wheels"])==len(plan["dependencies"])==9
             and all(type(w["bytes"]) is int and 0<w["bytes"]<=16<<20 for w in lock["wheels"])
             and sum(w["bytes"] for w in lock["wheels"])<=32<<20,"exact_nine_wheels")
        for i,(wanted,actual) in enumerate(zip(plan["dependencies"],lock["wheels"])):
            need(all(actual[k]==wanted[k] for k in ("name","version","filename")),"original_fixed_versions")
            rawpin=actual["metadata"]
            rawpath=ROOT/"metadata_v1"/rawpin["file"]
            need(rawpin["file"]=="P"+str(i)+".json"
                 and {k:rawpin[k] for k in ("bytes","sha256")}==inventory[rawpin["file"]],
                 "complete_original_metadata_member")
            read_small(rawpath,{k:rawpin[k] for k in ("bytes","sha256")})
            originals.append((rawpath,{k:rawpin[k] for k in ("bytes","sha256")}))
        torch=plan["torch"]
        def torch_body(stream):
            total=hashlib.sha256()
            hash_file(Path(torch["prefix"]["path"]),torch["prefix"],stream,total)
            for section in torch["ranges"]:
                fetch_into(torch["url"],section,stream,[section["first"],section["last"]],total)
            need(total.hexdigest()==torch["sha256"],"complete_original_Torch_wheel_SHA")
        create_archive(torch["filename"],torch_body)
        originals.append((Path(torch["prefix"]["path"]),torch["prefix"]))
        wheels=[dict(filename=torch["filename"],bytes=torch["bytes"],sha256=torch["sha256"])]
        for key in ("numpy","installer"):
            item=plan[key]
            filename=Path(item["path"]).name
            create_archive(filename,lambda stream,item=item:hash_file(Path(item["path"]),item,stream))
            originals.append((Path(item["path"]),item))
            wheels.append(dict(filename=filename,bytes=item["bytes"],sha256=item["sha256"]))
        for item in lock["wheels"]:
            parsed=urllib.parse.urlsplit(item["url"])
            need(parsed.scheme=="https" and parsed.netloc=="files.pythonhosted.org" and not parsed.query
                 and not parsed.fragment and urllib.parse.unquote(parsed.path.rsplit("/",1)[-1])==item["filename"],
                 "frozen_dependency_download_origin")
            create_archive(item["filename"],lambda stream,item=item:fetch_into(item["url"],item,stream))
            wheels.append({k:item[k] for k in ("filename","bytes","sha256")})
        need(len(wheels)==12 and sum(v["bytes"] for v in wheels)<=256<<20,"all_twelve_archive_bound")
        for item in wheels:
            path=OUTPUT/item["filename"]
            pin=hash_file(path,item)
            result["archives"][item["filename"]]=dict(**pin,ZIP=zip_directory(path))
        need(2*OBS["ZIP_declared_uncompressed_bytes"]+sum(v["bytes"] for v in wheels)+(128<<20)<=4<<30,
             "explicit_installation_peak_headroom")
        checkpoint()
        result["passed"]=True
    except BaseException as exc:
        result["first_error"]=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    finally:
        if made:
            try:
                for path,pin in originals:
                    hash_file(path,pin,final=True)
                checkpoint(final=True)
            except BaseException as exc:
                problem=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
                if result["first_error"] is None:
                    result["first_error"]=problem
                else:
                    result["cleanup_errors"].append(problem)
                result["passed"]=False
            result.update(observed=OBS,wall_before_result_seconds=time.monotonic()-BEGAN,
                          IO_scope="Through RESULT creation; final inventory reads are additionally reported on stdout.")
            try:
                save("RESULT.json",result)
                manifest={}
                for name in sorted(WRITTEN):
                    path=OUTPUT/name
                    size=path.stat().st_size
                    stream,unused=open_input(path)
                    digest, primary=hashlib.sha256(),None
                    try:
                        while True:
                            checkpoint(final=True)
                            block=read_checked(stream,1048576)
                            if not block:break
                            digest.update(block)
                    except BaseException as exc:
                        primary=exc
                    primary=close_all((stream,),primary)
                    if primary is not None:raise primary
                    manifest[name]=dict(bytes=size,sha256=digest.hexdigest())
                    if result["passed"] and name.endswith(".whl"):
                        need(manifest[name]=={k:result["archives"][name][k] for k in ("bytes","sha256")},
                             "all_archive_bytes_unchanged_at_final_inventory")
                save("MANIFEST.json",manifest)
                names={p.name for p in OUTPUT.iterdir()}
                need(names==WRITTEN and len(names)<=32
                     and all(not p.is_symlink() and p.is_file() for p in OUTPUT.iterdir())
                     and sum(p.lstat().st_size for p in OUTPUT.iterdir())<=512<<20,
                     "complete_archive_inventory_32files_512MiB")
                checkpoint(final=True)
            except BaseException as exc:
                problem=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
                if result["first_error"] is None:
                    result["first_error"]=problem
                else:
                    result["cleanup_errors"].append(problem)
                result["passed"]=False
                try:save("FINALIZATION_FAILED.json",dict(first_error=result["first_error"],
                         cleanup_errors=result["cleanup_errors"],observed=OBS))
                except BaseException:pass
        print(json.dumps(dict(passed=result["passed"],first_error=result["first_error"],
              complete_archives=len(result["archives"]),HTTP_completed=OBS["HTTP_completed"],
              final_read_bytes=OBS["read_returned_bytes"],output=str(OUTPUT))),flush=True)
        checkpoint(final=True)
    return 0 if result["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
