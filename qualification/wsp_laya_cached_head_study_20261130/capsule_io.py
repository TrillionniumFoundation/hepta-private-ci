"""Create-only private artifacts and bounded original-input reads."""
import hashlib,json,os,pathlib,stat,struct
from safetensors.torch import save
from original.integrity import canonical

MAX_OUTPUT_BYTES=64<<20
MAX_OUTPUT_FILES=256

def pin(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def read_original(path,expected,maximum):
    path=pathlib.Path(path)
    if not path.is_absolute() or path.resolve()!=path or path.is_symlink():
        raise ValueError("original canonical regular path")
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>maximum:
            raise ValueError("original regular file and bounded size")
        with os.fdopen(fd,"rb",closefd=False) as f:data=f.read(maximum+1)
        after=os.fstat(fd)
        if (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ValueError("original file changed during read")
    finally:os.close(fd)
    if pin(data)!=expected:raise ValueError("whole original file commitment mismatch")
    return data

class Store:
    def __init__(self,path):
        self.root=pathlib.Path(path)
        if not self.root.is_absolute() or self.root.parent.resolve()!=self.root.parent:
            raise ValueError("owned canonical output parent")
        self.root.mkdir(mode=0o700,parents=False,exist_ok=False)
        parent_fd=os.open(self.root.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(parent_fd)
        finally:os.close(parent_fd)
        self.total=0;self.entries={};self.files=0
        self.journal_file=self._open("JOURNAL.jsonl")
        self.failure_file=self._open("FAILED_ADAPTER_STATES.frames")
        self.sync_dir()
    def _open(self,name):
        if name in self.entries or "/" in name or name in ("",".",".."):
            raise ValueError("create-only flat output name")
        if self.files>=MAX_OUTPUT_FILES:raise ValueError("file count cap")
        f=(self.root/name).open("xb")
        self.files+=1;self.entries[name]=None
        return f
    def _append(self,f,data):
        if self.total+len(data)>MAX_OUTPUT_BYTES:raise ValueError("output byte cap")
        if f.write(data)!=len(data):raise OSError("short artifact write")
        f.flush();os.fsync(f.fileno());self.total+=len(data)
    def bytes(self,name,data):
        with self._open(name) as f:self._append(f,data)
        result=pin(data);self.entries[name]=result;self.sync_dir()
        return result
    def json(self,name,value):
        return self.bytes(name,canonical(value)+b"\n")
    def adapter(self,name,state):
        return self.bytes(name,save({k:v.detach().cpu().contiguous() for k,v in sorted(state.items())}))
    def journal(self,value):
        self._append(self.journal_file,canonical(value)+b"\n")
    def failed_state(self,state,reason):
        raw=save({k:v.detach().cpu().contiguous() for k,v in sorted(state.items())})
        header=canonical({"schema":"hepta-laya-failed-weight-state-v1","reason":reason,"state":pin(raw)})
        frame=struct.pack("<QQ",len(header),len(raw))+header+raw
        self._append(self.failure_file,frame)
    def sync_dir(self):
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    def seal_streams(self):
        for name,f in (("JOURNAL.jsonl",self.journal_file),("FAILED_ADAPTER_STATES.frames",self.failure_file)):
            f.flush();os.fsync(f.fileno());f.close()
            with (self.root/name).open("rb") as reader:
                self.entries[name]={"bytes":os.fstat(reader.fileno()).st_size,
                    "sha256":hashlib.file_digest(reader,"sha256").hexdigest()}
        self.sync_dir()
    def manifest(self):
        if any(v is None for v in self.entries.values()):raise ValueError("unsealed streams")
        return {"schema":"hepta-laya-private-artifact-manifest-v1",
                "files":dict(self.entries),"total_artifact_bytes_before_manifest":self.total,
                "contains_private_original_features_and_weights":True,
                "public_upload_allowed":False}
