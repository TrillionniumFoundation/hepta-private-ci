"""Bounded file and finalization helpers for the isolated offline install."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1")
VENV = ROOT / "venv"
SITE = VENV / "lib/python3.14/site-packages"
ARCHIVES = ROOT / "archives_resume_v1/complete_v1"
SOURCE = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/materialization_review_v4")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def problem(exc):
    return dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def same_stat(st):
    return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_mode,st.st_nlink)


class Files:
    def __init__(self, checkpoint):
        self.checkpoint=checkpoint
        self.obs=dict(opens=0,read_calls=0,reserved_bytes=0,returned_bytes=0,cleanup_errors=[])
    def close(self, stream, primary):
        if stream is not None:
            try:
                stream.close()
            except BaseException as exc:
                self.obs["cleanup_errors"].append(problem(exc))
                if primary is None:
                    primary=exc
        return primary
    def read(self, stream, count):
        self.checkpoint()
        need(type(count) is int and 0<=count<=64<<20,"bounded_read_request")
        self.obs["read_calls"]+=1
        self.obs["reserved_bytes"]+=count
        need(self.obs["read_calls"]<=131072 and self.obs["reserved_bytes"]<=4<<30,
             "registered_read_pre_reservation")
        raw=stream.read(count)
        self.obs["returned_bytes"]+=len(raw)
        need(len(raw)<=count,"bounded_read_return")
        return raw
    def open(self, path):
        self.checkpoint()
        self.obs["opens"]+=1
        need(self.obs["opens"]<=65536,"registered_open_cap")
        need(path.is_absolute() and path.resolve(strict=True)==path and not path.is_symlink(),
             "canonical_input")
        stream=None; fd=None
        try:
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
            stream=os.fdopen(fd,"rb"); fd=None
            st=os.fstat(stream.fileno())
            need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,"single_link_regular")
            return stream,st
        except BaseException as exc:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as close_error:
                    self.obs["cleanup_errors"].append(problem(close_error))
            raise self.close(stream,exc)
    def content(self,path,expected=None,cap=8<<20):
        stream=None; primary=None; raw=None
        try:
            stream,before=self.open(path)
            need(0<=before.st_size<=cap,"small_file_cap")
            raw=self.read(stream,before.st_size+1)
            need(len(raw)==before.st_size and same_stat(before)==same_stat(os.fstat(stream.fileno())),
                 "stable_complete_small_file")
            if expected is not None:
                need(pin(raw)==expected,"complete_small_file_pin")
        except BaseException as exc:
            primary=exc
        primary=self.close(stream,primary)
        if primary is not None:
            raise primary
        return raw
    def hashed(self,path,expected=None,cap=512<<20):
        stream=None; primary=None; result=None
        try:
            stream,before=self.open(path)
            need(0<=before.st_size<=cap,"stream_size_cap")
            if expected is not None:
                need(before.st_size==expected["bytes"],"expected_stream_size")
            digest=hashlib.sha256(); size=0
            while True:
                raw=self.read(stream,min(1048576,before.st_size-size+1))
                size+=len(raw)
                need(size<=before.st_size,"stream_return_cap")
                if not raw:
                    break
                digest.update(raw)
            need(size==before.st_size and same_stat(before)==same_stat(os.fstat(stream.fileno())),
                 "stable_complete_stream")
            result=dict(bytes=size,sha256=digest.hexdigest())
            if expected is not None:
                need(result==expected,"complete_stream_pin")
        except BaseException as exc:
            primary=exc
        primary=self.close(stream,primary)
        if primary is not None:
            raise primary
        return result

def inventory(root,checkpoint):
    files={}; links={}; total=0; count=0
    def onerror(exc):
        raise exc
    for directory,dirs,names in os.walk(root,followlinks=False,onerror=onerror):
        for name in sorted(dirs+names):
            checkpoint()
            path=Path(directory)/name
            st=path.lstat()
            relative=str(path.relative_to(root))
            count+=1
            need(count<=65536,"owned_tree_entry_cap")
            if stat.S_ISLNK(st.st_mode):
                need(path==VENV/"lib64" and os.readlink(path)=="lib","only_venv_lib64_link")
                links[relative]="lib"
                if name in dirs:
                    dirs.remove(name)
            elif stat.S_ISDIR(st.st_mode):
                pass
            else:
                need(stat.S_ISREG(st.st_mode),"ordinary_owned_tree")
                total+=st.st_size
                need(total<=4<<30,"owned_tree_byte_cap")
                files[relative]=dict(bytes=st.st_size,device=st.st_dev,inode=st.st_ino,mode=stat.S_IMODE(st.st_mode),
                                     nlink=st.st_nlink,mtime_ns=st.st_mtime_ns,ctime_ns=st.st_ctime_ns)
    return dict(files=files,links=links,entries=count,bytes=total)


class Stage:
    def __init__(self,name,started):
        need(name=="verify_install","fixed_successor_verification_only")
        self.name=name; self.started=started; self.cpu_started=time.process_time_ns()
        self.work_limit=510
        self.final_limit=530
        self.finalizing=False
        self.output=ROOT/"verification_v4"
        self.output.mkdir(exist_ok=False)
        self.first_error=None; self.cleanup=[]; self.originals=[]; self.written=set(); self.expected_outputs={}
        self.files=Files(self.check)
        self.result=dict(schema="hepta.e96.post-install-verification-result.v1",stage=name,passed=False,
                         models=0,AD=0,LP=0,synthetic_numeric_cases=0)
    def check(self):
        if time.monotonic()-self.started>= (self.final_limit if self.finalizing else self.work_limit):
            raise TimeoutError("verification_final_deadline" if self.finalizing else "verification_work_deadline")
    def fail(self,exc):
        record=problem(exc)
        if self.first_error is None:
            self.first_error=record
        else:
            self.cleanup.append(record)
    def original(self,path,expected,cap=8<<20):
        raw=self.files.content(path,expected,cap)
        self.originals.append((path,expected))
        return raw
    def save(self,name,value):
        raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        return self.save_raw(name,raw)
    def save_raw(self,name,raw):
        need(Path(name).name==name and name not in self.written,"new_result_leaf")
        need(type(raw) is bytes and len(raw)<=32<<20,"document_byte_cap")
        stream=None; primary=None
        try:
            stream=(self.output/name).open("xb")
            self.written.add(name)
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        except BaseException as exc:
            primary=exc
        primary=self.files.close(stream,primary)
        if primary is not None:
            raise primary
        self.expected_outputs[name]=pin(raw)
        return self.expected_outputs[name]
    def finish(self):
        self.finalizing=True
        try:
            for path,expected in self.originals:
                self.files.hashed(path,expected)
            expected=self.result.get("installed_metadata",self.result.get("created_venv"))
            if expected is not None:
                need(inventory(VENV,self.check)==expected,"final_venv_metadata_unchanged")
            self.result["originals_verified_after"]=[dict(path=str(p),**v) for p,v in self.originals]
            self.result["owned_before_result"]=inventory(ROOT,self.check)
            self.check()
        except BaseException as exc:
            self.fail(exc)
        self.result.update(passed=self.first_error is None and not self.cleanup and not self.files.obs["cleanup_errors"],
                           first_error=self.first_error,cleanup_errors=self.cleanup,observed=self.files.obs,
                           wall_before_result_seconds=time.monotonic()-self.started,
                           CPU_before_result_ns=time.process_time_ns()-self.cpu_started,
                           registered_IO_scope="Own verification through RESULT; final reads on stdout; no installer or scientific package is imported.")
        try:
            self.save("RESULT.json",self.result)
            manifest={name:self.files.hashed(self.output/name) for name in sorted(self.written)}
            self.save("MANIFEST.json",manifest)
            if self.result["passed"]:
                expected={k:v for k,v in self.expected_outputs.items() if k!="MANIFEST.json"}
                need(manifest==expected,"final_saved_document_pins_equal")
            final=inventory(ROOT,self.check)
            output=inventory(self.output,self.check)
            need(set(output["files"])==self.written and output["entries"]==len(self.written)
                 and not output["links"],"closed_verification_output_set")
            need(output["entries"]<=16 and output["bytes"]<=64<<20,"metadata_final_inventory")
            self.check()
            print(json.dumps(dict(passed=self.result["passed"],stage=self.name,
                 output=str(self.output),final_owned_entries=final["entries"],final_owned_bytes=final["bytes"],
                 final_registered_IO=self.files.obs,wall_seconds=time.monotonic()-self.started),
                 sort_keys=True,separators=(",",":")),flush=True)
            self.check()
            return 0 if self.result["passed"] else 1
        except BaseException as exc:
            self.fail(exc)
            try:
                self.save("FINALIZATION_FAILED.json",dict(first_error=self.first_error,cleanup_errors=self.cleanup,
                     observed=self.files.obs,old_RESULT_is_not_a_terminal_success=True))
            except BaseException:
                pass
            return 1
