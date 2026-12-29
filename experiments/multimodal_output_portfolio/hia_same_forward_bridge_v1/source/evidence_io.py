"""Bounded source/receipt IO shared by one private qualification."""
import os, stat, time, json, hashlib, traceback
from pathlib import Path

def decimal_metadata(s):
    return [str(x) for x in (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,
                            s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)]

class Evidence:
    def __init__(self, root, begin):
        self.root=Path(root)
        self.begin=begin
        self.deadline=begin+500
        self.final_deadline=None
        self.read_bytes=0
        self.write_bytes=0
        self.outputs=[]
        self.read_records=[]
        self.first_error=None
        self.late_errors=[]
        self.error_objects=[]
        self.journal=os.open(self.root/"JOURNAL.jsonl",
                            os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC,0o600)
        self.events=0
    def check(self):
        if time.monotonic()>=self.deadline:
            raise TimeoutError("absolute qualification deadline")
        if self.read_bytes>512*1024*1024 or self.write_bytes>16*1024*1024:
            raise ValueError("qualification IO cap")
    def fail(self,where,error):
        if any(error is old for old in self.error_objects):return
        self.error_objects.append(error)
        row={"where":where,"type":type(error).__name__,"message":str(error)}
        chain=[];seen={id(error)};current=error.__cause__ or error.__context__
        while current is not None and id(current) not in seen and len(chain)<16:
            seen.add(id(current))
            chain.append({"type":type(current).__name__,"message":str(current)})
            current=current.__cause__ or current.__context__
        if chain:row["original_exception_chain"]=chain
        if self.first_error is None:self.first_error=row
        else:self.late_errors.append(row)
    def cleanup(self,where,operation):
        try:operation()
        except BaseException as error:self.fail(where,error)
    def write_fd(self,fd,data):
        self.check()
        if self.write_bytes+len(data)>16*1024*1024:
            raise ValueError("output cap before write")
        at=0
        while at<len(data):
            self.check()
            count=os.write(fd,data[at:])
            if count<=0:raise OSError("short output write")
            at+=count;self.write_bytes+=count
        os.fsync(fd)
    def event(self,kind,body):
        self.events+=1
        if self.events>4096:raise ValueError("journal event cap")
        wire=(json.dumps({"event":self.events,"kind":kind,"body":body},
                         sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        self.write_fd(self.journal,wire)
    def put(self,name,data):
        self.check()
        path=self.root/name
        if path.parent!=self.root or not name or name.startswith("."):
            raise ValueError("closed output basename")
        if isinstance(data,str):data=data.encode()
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
        primary=None
        try:self.write_fd(fd,data)
        except BaseException as error:
            self.fail("output-write:"+name,error);primary=error
        finally:
            try:os.close(fd)
            except BaseException as error:
                self.fail("output-close:"+name,error)
                if primary is None:primary=error
        if primary is not None:raise primary
        raw,row=self.read(path)
        if raw!=data:raise ValueError("output readback mismatch")
        self.outputs.append(row)
        return row
    def json(self,name,value):
        return self.put(name,json.dumps(value,sort_keys=True,separators=(",",":"),
                                        allow_nan=False)+"\n")
    def read(self,path,expected=None,maximum=96*1024*1024):
        self.check();path=Path(path)
        before=path.stat(follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or before.st_size>maximum:
            raise ValueError("bounded regular file required")
        if self.read_bytes+before.st_size>512*1024*1024:
            raise ValueError("read cap before file")
        fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
        primary=None;chunks=[];size=0
        try:
            if decimal_metadata(os.fstat(fd))!=decimal_metadata(before):
                raise ValueError("file changed on open")
            while size<before.st_size:
                self.check();chunk=os.read(fd,min(65536,before.st_size-size))
                if not chunk:raise ValueError("short file read")
                size+=len(chunk);self.read_bytes+=len(chunk);chunks.append(chunk)
            if os.read(fd,1) or decimal_metadata(os.fstat(fd))!=decimal_metadata(before):
                raise ValueError("file changed while read")
        except BaseException as error:
            self.fail("input-read:"+str(path),error);primary=error
        finally:
            try:os.close(fd)
            except BaseException as error:
                self.fail("input-close:"+str(path),error)
                if primary is None:primary=error
        if primary is not None:raise primary
        raw=b"".join(chunks)
        if decimal_metadata(path.stat(follow_symlinks=False))!=decimal_metadata(before):
            raise ValueError("file path changed after read")
        row={"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
             "metadata_decimal":decimal_metadata(before)}
        self.read_records.append(row)
        if expected is not None:
            for field in ("bytes","sha256","metadata_decimal"):
                if field in expected and row[field]!=expected[field]:
                    raise ValueError("input identity mismatch:"+str(path)+":"+field)
        return raw,row
    def finalization(self):
        if self.final_deadline is None:
            self.final_deadline=min(self.begin+550,time.monotonic()+45)
        self.deadline=self.final_deadline
    def finish(self,result):
        self.finalization()
        self.cleanup("journal-final-fsync",lambda:os.fsync(self.journal))
        self.cleanup("journal-close",lambda:os.close(self.journal))
        result["first_error"]=self.first_error
        result["late_errors"]=self.late_errors
        result["read_bytes"]=self.read_bytes
        result["write_bytes_before_result"]=self.write_bytes
        result["journal_events"]=self.events
        result["elapsed_seconds"]=time.monotonic()-self.begin
        result["complete"]=bool(result.get("complete") and self.first_error is None)
        try:
            _,row=self.read(self.root/"JOURNAL.jsonl",maximum=8*1024*1024)
            self.outputs.append(row)
        except BaseException as error:
            self.fail("final-journal-read",error);result["complete"]=False
        result["first_error"]=self.first_error
        result["late_errors"]=self.late_errors
        result["outputs_before_result"]=list(self.outputs)
        result["read_records_before_result"]=list(self.read_records)
        record=self.json("RESULT.json",result)
        print(json.dumps({"complete":result["complete"],"result":record,
                          "first_error":self.first_error,"counts":result.get("counts")},
                         sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
        return 0 if result["complete"] else 1
