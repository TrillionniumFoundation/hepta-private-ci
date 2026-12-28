"""Small create-only evidence writer; declaration only until the frozen entry runs."""
from pathlib import Path
import hashlib,json,os,time
class Evidence:
    def __init__(self,root,count,byte_cap=4194304,file_cap=64):
        self.root=Path(root);self.root.mkdir(mode=0o700)
        self.count=count;self.cap=byte_cap;self.file_cap=file_cap
        self.files={};self.bytes=0;self.poison=False;self.events=0;self.start=time.monotonic()
        self.stream=open(self.root/"EVENTS.jsonl","xb")
    def path(self,name):
        p=self.root/name
        if not name or Path(name).is_absolute() or ".." in Path(name).parts:raise ValueError("relative output")
        if p.parent!=self.root:raise ValueError("flat evidence namespace")
        return p
    def put(self,name,raw):
        if self.poison:raise RuntimeError("poisoned evidence")
        if name in self.files or len(raw)>1048576 or self.bytes+len(raw)>self.cap or len(self.files)>=self.file_cap:
            raise ValueError("unique bounded evidence")
        p=self.path(name)
        try:
            with open(p,"xb") as f:
                n=f.write(raw)
                if n!=len(raw):raise OSError("short evidence write")
                f.flush();os.fsync(f.fileno())
        except BaseException:
            self.poison=True;raise
        self.files[name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        self.bytes+=len(raw);self.count["evidence_files_written"]=len(self.files)
        return p
    def json(self,name,obj):
        return self.put(name,(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
    def event(self,stage,**fields):
        if self.poison or self.events>=96:raise RuntimeError("bounded event stream")
        raw=(json.dumps({"seq":self.events,"stage":stage,"elapsed_wall":time.monotonic()-self.start,**fields},
                       sort_keys=True,allow_nan=False)+"\n").encode()
        if self.stream.tell()+len(raw)>131072:raise RuntimeError("event byte cap")
        try:
            if self.stream.write(raw)!=len(raw):raise OSError("short event write")
            self.stream.flush();os.fsync(self.stream.fileno())
        except BaseException:self.poison=True;raise
        self.events+=1
    def adopt(self,name):
        p=self.path(name)
        if self.poison or p.is_symlink() or not p.is_file():raise RuntimeError("ordinary evidence")
        raw=p.read_bytes()
        if name in self.files or len(raw)>1048576 or self.bytes+len(raw)>self.cap or len(self.files)>=self.file_cap:
            raise RuntimeError("bounded adopted output")
        with open(p,"rb") as f:os.fsync(f.fileno())
        self.files[name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        self.bytes+=len(raw);self.count["evidence_files_written"]=len(self.files)
    def finish(self):
        if self.poison:raise RuntimeError("poisoned evidence")
        self.stream.flush();os.fsync(self.stream.fileno());self.stream.close()
        self.adopt("EVENTS.jsonl")
        actual=sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*") if p.is_file())
        extra=sorted(set(actual)-set(self.files));missing=sorted(set(self.files)-set(actual))
        # Store the actual difference before refusing; never erase transient files to pass.
        self.json("FILE_SET_CHECK.json",{"extra_files":extra,"missing_files":missing,
                                       "equal":not extra and not missing})
        if extra or missing:raise RuntimeError("unindexed output: see FILE_SET_CHECK")
        self.json("OUTPUT_INDEX.json",{"files":dict(self.files),"total_bytes":self.bytes,
                  "event_count":self.events,"self_excluded":True})

