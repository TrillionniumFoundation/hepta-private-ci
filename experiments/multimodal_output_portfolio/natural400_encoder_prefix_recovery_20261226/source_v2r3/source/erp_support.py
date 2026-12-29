"""Small source/usage/archive support for one isolated encoder recovery."""
from hashlib import sha256
import os
from pathlib import Path
import re
import resource
import time
import zipfile
from fresh_io import canonical, parse, relative, stable, write
from erp_words import need, identity
from erp_prior import stream_identity

def source_originals(root,expected):
    root = Path(root)
    need(root.is_absolute() and root.resolve() == root
         and not any(p.is_symlink() for p in (root,*root.parents)), "Exact isolated source directory")
    raw = stable(root/"SOURCE_MANIFEST.json",1024**2)
    need(sha256(raw).hexdigest() == expected,"Published recovery source manifest")
    mf = parse(raw)
    need(mf.get("schema") == "natural400.encoder-prefix-recovery.source.v1"
         and type(mf.get("members")) is list, "New independent recovery source profile")
    originals = {"SOURCE_MANIFEST.json":raw}
    for row in mf["members"]:
        need(type(row) is dict and set(row) == {"path","bytes","sha256"}
             and type(row["path"]) is str
             and re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*",row["path"]) is not None
             and row["path"] not in originals, "Unique safe source member")
        path = relative(root,row["path"])
        body = stable(path,1024**2)
        need(identity(body) == {k:row[k] for k in ("bytes","sha256")},"Complete source bytes")
        originals[row["path"]] = body
    actual = set()
    for path in root.rglob("*"):
        need(not path.is_symlink(),"No source symlink")
        if path.is_file():actual.add(path.relative_to(root).as_posix())
    need(actual == set(originals) and sum(map(len,originals.values())) <= 2*1024**2,
         "Exact bounded complete recovery source closure")
    return originals

def usage():
    row = resource.getrusage(resource.RUSAGE_SELF)
    return {"self_user_cpu_seconds":row.ru_utime,"self_system_cpu_seconds":row.ru_stime,
        "max_rss_kib_linux":row.ru_maxrss,"max_rss_bytes_linux":row.ru_maxrss*1024,
        "process_cpu_seconds":time.process_time(),"wall_monotonic_seconds":time.monotonic()}

class Phases:
    def __init__(self):
        self.rows = {}
        self.start_usage = usage()
    def call(self,name,function,*args,**kwargs):
        need(name not in self.rows,"A fixed recovery phase is entered only once")
        row = {"attempted":1,"returned":0,"failed":0,"start":usage()}
        self.rows[name] = row
        try:value = function(*args,**kwargs)
        except BaseException:
            row["failed"] = 1
            raise
        else:
            row["returned"] = 1
            return value
        finally:
            row["finish"] = usage()
            row["wall_seconds"] = row["finish"]["wall_monotonic_seconds"]-row["start"]["wall_monotonic_seconds"]
            row["process_cpu_seconds"] = row["finish"]["process_cpu_seconds"]-row["start"]["process_cpu_seconds"]
    def report(self):
        return {"start":self.start_usage,"current":usage(),"phases":self.rows,
            "scope":"Actual phase intervals may include nested store work; overlapping timings must not be added.",
            "old_failed_process_cpu_or_rss_inferred":False}

def preserve(root,plan,primary,errors):
    """Independent best-effort manifest/archive steps retain all existing bytes."""
    root = Path(root);local=[];files={};paths=[];archive_record=None;member_count=None
    def failure(stage,error):
        local.append({"stage":stage,"type":type(error).__name__,"message":str(error)})
    try:
        for path in sorted(root.rglob("*")):
            need(not path.is_symlink(),"No symlink in recovery prefix")
            if path.is_file():paths.append(path)
    except BaseException as error:failure("inventory",error)
    for path in paths:
        try:files[path.relative_to(root).as_posix()] = stream_identity(path,plan["archive_bytes"],lambda:None)
        except BaseException as error:failure("member_identity:"+str(path.relative_to(root)),error)
    manifest = {"schema":"natural400.encoder-prefix-recovery.prefix.v1","members":files,
        "primary_error":primary,"finalization_errors":list(errors),"inventory_errors":list(local)}
    try:
        write(root/"FULL_PREFIX_MANIFEST.json",canonical(manifest))
        paths.append(root/"FULL_PREFIX_MANIFEST.json")
    except BaseException as error:failure("prefix_manifest",error)
    final = root.parent/(root.name+".original.zip")
    try:
        with final.open("xb") as target:
            with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as archive:
                for path in paths:
                    try:archive.write(path,path.relative_to(root).as_posix())
                    except BaseException as error:failure("archive_member:"+str(path.relative_to(root)),error)
            target.flush();os.fsync(target.fileno())
        fd=os.open(final.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    except BaseException as error:failure("archive_write_close",error)
    try:
        archive_record=stream_identity(final,plan["archive_bytes"],lambda:None)
        expected=dict(files)
        expected["FULL_PREFIX_MANIFEST.json"]=stream_identity(root/"FULL_PREFIX_MANIFEST.json",4*1024**2,lambda:None)
        with zipfile.ZipFile(final) as archive:
            names=archive.namelist();member_count=len(names)
            need(len(names)==len(set(names))==len(expected) and set(names)==set(expected),
                 "Complete recovery archive membership")
            for name,wanted in expected.items():
                h=sha256();n=0
                with archive.open(name) as handle:
                    for raw in iter(lambda:handle.read(1048576),b""):n+=len(raw);h.update(raw)
                need({"bytes":n,"sha256":h.hexdigest()}==wanted,"Full archive member SHA/CRC/EOF")
    except BaseException as error:failure("complete_archive_readback",error)
    return {"path":str(final),"record":archive_record,"members":member_count,
        "preservation_passed":not local,"errors":local,
        "all_member_SHA_CRC_EOF":not local,"private_target_payloads_in_archive":False,
        "partial_files_remain_originals":True,"archive_compression":"ZIP_STORED"}
