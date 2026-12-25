"""Retain returned arrays before assertions, with bounded work and honest prefixes."""
import array,hashlib,json,math,os,sys,time
from pathlib import Path
from config import LIMITS,RAW_LIMIT
from contracts import ResourceError
def plain(value):
    if isinstance(value,complex):return {"real":value.real,"imag":value.imag}
    if isinstance(value,dict):return {str(k):plain(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [plain(v) for v in value]
    return value
def write_all(handle,data,on_progress=None):
    """Write the complete byte buffer or fail with its actual prefix preserved."""
    view=memoryview(data);offset=0
    while offset<len(view):
        written=handle.write(view[offset:])
        if (isinstance(written,bool) or not isinstance(written,int) or
                written<=0 or written>len(view)-offset):
            raise OSError("write made no valid positive progress")
        offset+=written
        if on_progress is not None:on_progress(written)
    return offset
class Store:
    def __init__(self,root,seconds,raw_limit=RAW_LIMIT):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=False)
        self.deadline=time.monotonic()+seconds
        self.raw_limit=raw_limit;self.bytes=0;self.sequence=0
        self.journal=(self.root/"journal.jsonl").open("xb",buffering=0)
        self.event("created",work_seconds=seconds,clock="monotonic")
    def check_time(self):
        if time.monotonic()>=self.deadline:raise ResourceError("cooperative deadline")
    def _accepted_write(self,n):self.bytes+=n
    def reserve(self,n):
        if not isinstance(n,int) or n<0 or self.bytes+n>self.raw_limit:
            raise ResourceError("raw evidence quota")
    def path(self,name):
        p=Path(name)
        if p.is_absolute() or ".." in p.parts:raise ValueError("unsafe relative path")
        out=self.root/p;out.parent.mkdir(parents=True,exist_ok=True);return out
    def write(self,name,data):
        self.reserve(len(data));path=self.path(name)
        with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        self.bytes+=len(data)
        if path.read_bytes()!=data:raise OSError("write readback mismatch")
        return {"path":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    def json(self,name,obj):
        return self.write(name,(json.dumps(plain(obj),ensure_ascii=False,sort_keys=True,
            indent=2,allow_nan=False)+"\n").encode())
    def event(self,event,**fields):
        data=(json.dumps({"sequence":self.sequence,"event":event,**plain(fields)},
            sort_keys=True,allow_nan=False)+"\n").encode()
        self.reserve(len(data));write_all(self.journal,data,self._accepted_write)
        os.fsync(self.journal.fileno());self.sequence+=1
    def close(self):
        if not self.journal.closed:os.fsync(self.journal.fileno());self.journal.close()
class Ledger:
    def __init__(self,store,limits=None):
        self.store=store;self.limits=dict(LIMITS if limits is None else limits)
        self.counts={k:0 for k in self.limits};self.completed=dict(self.counts)
        self.math_counts={};self.last_attempt=None
    def add(self,key,amount=1):
        self.store.check_time()
        if key not in self.counts or amount<0:raise ResourceError("unknown/negative work")
        self.last_attempt={"kind":key,"amount":amount}
        new=self.counts[key]+amount
        if new>self.limits[key]:raise ResourceError("work quota: "+key)
        self.counts[key]=new
    def done(self,key,amount=1):
        if self.completed[key]+amount>self.counts[key]:
            raise RuntimeError("completion without entry")
        self.completed[key]+=amount
    def math(self,name,x):
        self.add("math_calls");self.math_counts[name]=self.math_counts.get(name,0)+1
        self.last_attempt={"kind":"math","function":name,"input":x}
        result=getattr(math,name)(x)
        if not math.isfinite(result):raise FloatingPointError("nonfinite "+name)
        self.done("math_calls");return result
    def sum(self,values):
        self.add("math_calls");values=list(values)
        self.math_counts["fsum"]=self.math_counts.get("fsum",0)+1
        self.last_attempt={"kind":"math","function":"fsum","operands":len(values)}
        result=math.fsum(values);self.done("math_calls");return result
    def power(self,value,exponent):
        self.add("math_calls")
        key="complex_integer_power";self.math_counts[key]=self.math_counts.get(key,0)+1
        self.last_attempt={"kind":"math","function":key,"real":value.real,
                           "imag":value.imag,"exponent":exponent}
        result=value**exponent;self.done("math_calls");return result
    def snapshot(self):
        return {"counts":dict(self.counts),"completed":dict(self.completed),
                "math_counts":dict(self.math_counts),"last_attempt":self.last_attempt}
class Tape:
    def __init__(self,store,label,m,n,tangent):
        self.store,self.label=store,label
        self.m,self.n,self.tangent=m,n,tangent
        self.completed_layers=0;self.closed=False
        self.names=[label+"/u.f64le"]
        if tangent:self.names.append(label+"/du.f64le")
        store.reserve((n+1)*m*8*(7 if tangent else 1)+16384)
        self.handles=[store.path(name).open("xb",buffering=0) for name in self.names]
        store.json(label+"/LAYOUT.json",{"dtype":"little-endian float64",
          "state_shape":[n+1,m],"tangent_shape":[n+1,6,m] if tangent else None,
          "partial_prefix":"Only complete rows actually present may be read."})
    def _append(self,handle,values):
        a=array.array("d",values)
        if sys.byteorder!="little":a.byteswap()
        data=a.tobytes();self.store.reserve(len(data))
        write_all(handle,data,self.store._accepted_write)
    def layer(self,u,du=None):
        self._append(self.handles[0],u)
        if self.tangent:self._append(self.handles[1],[v for row in du for v in row])
        self.completed_layers+=1
    def close(self):
        if self.closed:return
        for handle in self.handles:os.fsync(handle.fileno());handle.close()
        self.closed=True
        self.store.json(self.label+"/TAPE_STATUS.json",{
          "completed_layers_written":self.completed_layers,"expected_layers":self.n+1,
          "files":[{"path":name,"bytes":self.store.path(name).stat().st_size,
             "sha256":hashlib.sha256(self.store.path(name).read_bytes()).hexdigest()}
            for name in self.names],
          "durability":"fsync completed; future OS failures are not ruled out"})
def retain_vector(store,name,values):
    a=array.array("d",values)
    if sys.byteorder!="little":a.byteswap()
    return store.write(name,a.tobytes())
