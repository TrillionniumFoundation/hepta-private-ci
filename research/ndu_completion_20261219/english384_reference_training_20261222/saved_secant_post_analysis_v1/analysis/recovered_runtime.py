"""Explicit new physical epoch: actual qualification plus current fixed runtime identities."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from bootstrap import need

RECOVERY=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1")
VENV=RECOVERY/"venv"
SITE=VENV/"lib/python3.14/site-packages"
EPOCH=RECOVERY/"epoch_v3"
EPOCH_SOURCE=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/epoch_review_v3")
EPOCH_SOURCE_PIN=dict(bytes=987,sha256="4463d4d1b3f53ac05c7b71fb767b550d0c371b78cd1a0a5417ca96d9ae82bf1b")
VERIFICATION_SOURCE_PIN=dict(bytes=1532,sha256="1c2af379bf2f8c072080b5afac9d6afc8211b3730d523f629d0e34310cc5df03")
INSTALL_SOURCE_PIN=dict(bytes=1213,sha256="52d065a9d8daf74bf5ad8a8e4cda64f50ce1dc6e28051ffb9ca9f803ec446208")
CREATION_PIN=dict(bytes=1710,sha256="4a26c41d1d502ff682727574dadc5ef2792b3fb674843542576c06b7ead5939f")
BOOT_PATHS=["/usr/lib/python314.zip","/usr/lib/python3.14","/usr/lib/python3.14/lib-dynload"]


def same(a,b):
    return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)


def metadata(path=None,fd=None):
    s=os.fstat(fd) if fd is not None else path.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,"single_link_runtime_file")
    return dict(device=s.st_dev,inode=s.st_ino,bytes=s.st_size,mode=stat.S_IMODE(s.st_mode),
                nlink=s.st_nlink,uid=s.st_uid,gid=s.st_gid,mtime_ns=s.st_mtime_ns,ctime_ns=s.st_ctime_ns)


class Reader:
    def __init__(self):
        self.obs=dict(opens=0,read_calls=0,reserved_bytes=0,returned_bytes=0,cleanup_errors=[])
    def note(self,exc):
        exc.add_note("epoch_gate_IO="+json.dumps(self.obs,sort_keys=True,separators=(",",":")))
    def read(self,path,expected=None,cap=32<<20,keep=True):
        need(path.is_absolute() and path.parent.resolve(strict=True)==path.parent,"canonical_runtime_parent")
        stream=None; fd=None; primary=None; result=None
        try:
            self.obs["opens"]+=1
            need(self.obs["opens"]<=1024,"epoch_gate_open_cap")
            before=metadata(path)
            need(0<=before["bytes"]<=cap and (expected is None or before["bytes"]==expected["bytes"]),
                 "epoch_gate_file_byte_cap")
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
            stream=os.fdopen(fd,"rb"); fd=None
            need(same(before,metadata(path)) and same(before,metadata(fd=stream.fileno())),
                 "same_open_runtime_identity")
            digest=hashlib.sha256(); size=0; chunks=[]
            while True:
                count=min(1<<20,before["bytes"]-size+1)
                self.obs["read_calls"]+=1; self.obs["reserved_bytes"]+=count
                need(self.obs["read_calls"]<=8192 and self.obs["reserved_bytes"]<=2<<30,"epoch_gate_read_cap")
                raw=stream.read(count); self.obs["returned_bytes"]+=len(raw); size+=len(raw)
                need(size<=before["bytes"],"epoch_gate_return_cap")
                if not raw:
                    break
                digest.update(raw)
                if keep:
                    chunks.append(raw)
            observed=dict(bytes=size,sha256=digest.hexdigest())
            need(size==before["bytes"] and same(before,metadata(path)) and same(before,metadata(fd=stream.fileno()))
                 and (expected is None or same(expected,observed)),"exact_stable_runtime_file")
            result=b"".join(chunks) if keep else observed
        except BaseException as exc:
            primary=exc
        for close in ([lambda:os.close(fd)] if fd is not None else [])+([stream.close] if stream is not None else []):
            try:
                close()
            except BaseException as exc:
                self.obs["cleanup_errors"].append(dict(type=type(exc).__name__,message=str(exc)))
                if primary is None:
                    primary=exc
        if primary is not None:
            self.note(primary)
            raise primary
        return result
    def json(self,path,expected=None,cap=32<<20):
        return json.loads(self.read(path,expected,cap))


def links(path,rows):
    cursor=path
    need(type(rows) is list and len(rows)<=8,"bounded_explicit_runtime_links")
    for row in rows:
        need(set(row)=={"path","target"} and str(cursor)==row["path"]
             and cursor.parent.resolve(strict=True)==cursor.parent and cursor.is_symlink()
             and os.readlink(cursor)==row["target"],"same_runtime_link")
        target=Path(row["target"])
        cursor=target if target.is_absolute() else Path(os.path.abspath(cursor.parent/target))
    need(not cursor.is_symlink() and path.resolve(strict=True)==cursor,"complete_runtime_resolution")
    return cursor


def bound_row(reader,row):
    need(set(row)=={"path","resolved","links","bytes","sha256","natural"}
         and type(row["bytes"]) is int and 0<=row["bytes"]<=512<<20
         and re.fullmatch("[0-9a-f]{64}",row["sha256"]),"exact_runtime_row")
    path=Path(row["path"]); target=links(path,row["links"])
    need(str(target)==row["resolved"] and same(metadata(target),row["natural"])
         and row["natural"]["bytes"]==row["bytes"],"same_actual_epoch_stat")
    observed=reader.read(target,{k:row[k] for k in ("bytes","sha256")},512<<20,False)
    need(target==links(path,row["links"]) and same(metadata(target),row["natural"]),"runtime_stat_after_full_SHA")
    return observed

def current_installed_metadata():
    need(VENV.resolve(strict=True)==VENV,"new_runtime_root")
    files={}; aliases={}; count=0; total=0
    def error(exc):
        raise exc
    for directory,dirs,names in os.walk(VENV,followlinks=False,onerror=error):
        for name in sorted(dirs+names):
            path=Path(directory)/name; s=path.lstat(); rel=path.relative_to(VENV).as_posix()
            count+=1; need(count<=65536,"installed_metadata_entry_cap")
            if stat.S_ISLNK(s.st_mode):
                need(path==VENV/"lib64" and os.readlink(path)=="lib","only_created_venv_alias")
                aliases[rel]="lib"
                if name in dirs:
                    dirs.remove(name)
            elif stat.S_ISDIR(s.st_mode):
                pass
            else:
                need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,"ordinary_installed_runtime_file")
                total+=s.st_size; need(total<=4<<30,"installed_metadata_byte_cap")
                files[rel]=dict(bytes=s.st_size,device=s.st_dev,inode=s.st_ino,mode=stat.S_IMODE(s.st_mode),
                               nlink=s.st_nlink,mtime_ns=s.st_mtime_ns,ctime_ns=s.st_ctime_ns)
    return dict(files=files,links=aliases,entries=count,bytes=total)


def actual_H(h,code=0):
    need(type(h) is dict and set(h)=={"job_id","request_digest","exit_code","complete","durable",
         "terminal_confirmed","stdout_eof","stderr_eof"} and type(h["exit_code"]) is int and h["exit_code"]==code
         and type(h["job_id"]) is str and h["job_id"] and re.fullmatch("[0-9a-f]{64}",h["request_digest"])
         and all(h[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")),
         "actual_epoch_H_complete_preserving_exit")


def epoch_facts(reader):
    own=Path(__file__).resolve(strict=True).parent
    binding=reader.json(own/"EPOCH_BINDINGS.json",cap=65536)
    need(binding["schema"]=="hepta.e96.explicit-physical-epoch-binding.v1"
         and binding["actual"] is True and binding["epoch_root"]==str(EPOCH)
         and same(binding["epoch_source_manifest"],EPOCH_SOURCE_PIN)
         and same(binding["verification_source_manifest"],VERIFICATION_SOURCE_PIN)
         and same(binding["install_source_manifest"],INSTALL_SOURCE_PIN),"fixed_new_epoch_binding")
    actual_H(binding["epoch_H"])
    pins=binding["files"]
    need(set(pins)=={"RESULT.json","MANIFEST.json","RUNTIME_EPOCH.json","RUNTIME_EXTRA.json","LOADED_MODULES.json"},
         "five_closed_epoch_artifacts")
    reader.json(EPOCH_SOURCE/"SOURCE_MANIFEST.json",EPOCH_SOURCE_PIN,65536)
    saved={name:reader.json(EPOCH/name,value) for name,value in pins.items()}
    result=saved["RESULT.json"]; mf=saved["MANIFEST.json"]
    need(set(mf)==set(pins)-{"MANIFEST.json"} and all(same(mf[n],pins[n]) for n in mf),"epoch_manifest_join")
    need(result["schema"]=="hepta.e96.physical-runtime-qualification.v1" and result["passed"] is True
         and result["first_error"] is None and not result["cleanup_errors"]
         and not result["observed"]["cleanup_errors"] and same(result["source_manifest"],EPOCH_SOURCE_PIN)
         and same(result["creation_source_manifest"],CREATION_PIN)
         and all(type(result[n]) is int and result[n]==0 for n in ("models","AD","LP"))
         and result["synthetic_numeric_cases"]==9 and result["scientific_endpoint_completed"] is False,
         "actual_complete_finite_epoch_scope")
    actual_H(result["verification_H"]); actual_H(result["creation_H"]); actual_H(result["prior_install_H"],1)
    need(same(result["verification_source_manifest"],VERIFICATION_SOURCE_PIN)
         and same(result["prior_install_source_manifest"],INSTALL_SOURCE_PIN),"separate_C4_verification_and_C3_failed_install")
    need(same(result["critical_profile"],saved["RUNTIME_EPOCH.json"])
         and same(result["extra_profile"],saved["RUNTIME_EXTRA.json"])
         and all(same(result[k],pins[n]) for k,n in (("runtime_epoch","RUNTIME_EPOCH.json"),
             ("runtime_extra","RUNTIME_EXTRA.json"),("loaded_modules","LOADED_MODULES.json"))),"saved_epoch_profiles")
    counts={"numpy.frombuffer":8,"ndarray.copy":8,"torch.from_numpy":8,"tensor.clone":8,
            "tensor.numpy":9,"ndarray.tobytes":9,"torch.tensor":3,"functional.linear":1}
    need(same(result["finite_observed"]["operations"],{k:dict(attempted=v,returned=v) for k,v in counts.items()})
         and len(result["finite_cases"])==9 and all(v["passed"] is True for v in result["finite_cases"]),
         "actual_nine_cases_and_54_API")
    return binding,result,saved


def runtime_check(runtime):
    reader=Reader()
    try:
        need(__debug__ and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode,
             "isolated_new_epoch_no_site_no_bytecode")
        binding,result,saved=epoch_facts(reader)
        profile=saved["RUNTIME_EPOCH.json"]
        need(same(runtime,profile) and profile["schema"]=="hepta.e96.new-physical-runtime-epoch.v1"
             and profile["executable"]==sys.executable==str(VENV/"bin/python")
             and sys.prefix==sys.exec_prefix==str(VENV) and sys.version==profile["python_version"]
             and len(profile["files"])==14 and profile["original_hardlink_topology_recreated"] is False
             and profile["old_restoration_receipt_inherited"] is False
             and all(n==v["path"] for n,v in profile["files"].items()),"same_explicit_physical_epoch")
        actual={name:bound_row(reader,row) for name,row in profile["files"].items()}
        inventory=current_installed_metadata()
        need(same(inventory,result["installed_metadata"]),"full_installed_metadata_matches_actual_D_SHA_epoch")
        return dict(critical_files=actual,epoch_H=binding["epoch_H"],epoch_files=binding["files"],
                    epoch_source_manifest=EPOCH_SOURCE_PIN,installed_entries=inventory["entries"],
                    installed_bytes=inventory["bytes"],registered_gate_IO=reader.obs,
                    scope="Current full SHA of fourteen critical files; full installed metadata equals D's complete installed SHA epoch.703 files are checked separately.")
    except BaseException as exc:
        reader.note(exc)
        raise
