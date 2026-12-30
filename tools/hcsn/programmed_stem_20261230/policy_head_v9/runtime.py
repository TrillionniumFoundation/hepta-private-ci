"""Native compilation and a serialized, version-checked two-lane HIA weight store."""
from encode import BASE,OLD,digest,generate,INPUT,OUTPUT,NEW,PREV,WORDS,ALLOW
import os,sys,tempfile,ctypes as ct,json,struct,platform,threading
from pathlib import Path
from dataclasses import dataclass
assert digest((OLD/'native.py').read_bytes())=='67dfc147cd52c197fb0b4c7092e1fccf843af70fd4ae78851883e12db9f09bde'
from native import compiler,ensure
WORDS16=(65535,)*128
EMPTY=(0,)*128
def build(deps,folder):
    ensure(__debug__ and platform.system()=='Linux' and platform.machine()=='x86_64' and sys.byteorder=='little')
    check=json.loads((OLD/'MANIFEST.json').read_bytes())
    for name,sha in check.items():ensure(digest((OLD/name).read_bytes())==sha)
    os.environ['TMPDIR']=tempfile.tempdir=str(folder)
    p,n,assembler=compiler(Path(deps).resolve())
    source=(BASE/'head.hepta').read_bytes()
    ensure(source==generate())
    core=assembler.assemble_program(source.decode('ascii'))
    obj=n.emit_program_machine(core,foreign_buffer_exports=(('head',1<<20),))
    ensure(obj.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    file=folder/'head.so'
    second=folder/'again.so'
    for item in (file,second):n.compile_program_machine(obj,program=core,output=item,linker='ld')
    ensure(file.read_bytes()==second.read_bytes())
    receipt=dict(source=digest(source),compiler=obj.implementation_sha256,object=obj.sha256,core=core.sha256,
       linked=digest(file.read_bytes()),machine_bytes=len(obj.text_bytes),file_bytes=file.stat().st_size)
    if (BASE/'BUILD.json').exists():ensure(json.loads((BASE/'BUILD.json').read_bytes())==receipt)
    return file,receipt

@dataclass(frozen=True)
class Bank:
    lane:int
    serial:int
    raw:bytes

@dataclass(frozen=True)
class Edit:
    current:Bank
    previous:Bank
    price:int
    columns:int
    words:tuple

def values(xs):
    x=tuple(xs)
    if len(x)!=128 or any(type(i)!=int or not 0<=i<=65535 for i in x):raise ValueError('word domain')
    return x
def message(active,expected,permissions,changes,budget,edit):
    for b in (active,expected):
        if type(b)!=Bank or type(b.raw)!=bytes or len(b.raw)!=8192:raise ValueError('wrong bank')
    fields=active.lane,active.serial,expected.lane,expected.serial,budget,edit
    if any(type(v)!=int or v<0 or v>=1<<64 for v in fields):raise ValueError('header domain')
    return struct.pack('<6Q',*fields)+active.raw+expected.raw+struct.pack('<256Q',*values(permissions),*values(changes))
class Native:
    def __init__(self,deps,work):
        lib,self.receipt=build(deps,Path(work).resolve())
        self.native=ct.CDLL(str(lib))
        self.f=self.native.head
        self.f.argtypes=[ct.c_void_p,ct.c_size_t,ct.c_void_p,ct.c_size_t]
        self.f.restype=ct.c_uint64
    def call(self,data,length=8*OUTPUT):
        if type(data)!=bytes or not 0<len(data)<=1<<20 or not 0<length<=1<<20:raise ValueError('extent')
        src=ct.create_string_buffer(data,len(data))
        dst=ct.create_string_buffer(length)
        status=self.f(src,len(data),dst,length)
        return status,None if status else dst.raw
    def apply(self,active,expected,permissions,changes,budget,edit=1):
        q=message(active,expected,permissions,changes,budget,edit)
        status,data=self.call(q)
        if status:raise ValueError('scope, bytes or version' if status==1 else 'fee or no-op')
        lane,serial,price,count=struct.unpack_from('<4Q',data)
        raw=data[NEW*8:PREV*8]
        undo=data[PREV*8:WORDS*8]
        ensure(undo==active.raw and serial==active.serial+edit and lane==active.lane)
        return Edit(Bank(lane,serial,raw),Bank(lane,active.serial,undo),price,count,
                    struct.unpack_from('<128Q',data,WORDS*8))
    def read(self,bank):
        answer=self.apply(bank,bank,EMPTY,EMPTY,0,0)
        ensure(answer.current==bank)
        return answer.words
class Store:
    """Private, single-process state with independent task versions. Authorization masks supplied by caller."""
    def __init__(self,kernel,left,right,scope=(WORDS16,WORDS16)):
        self._lock=threading.RLock()
        self._k=kernel
        self._banks=[Bank(0,0,left),Bank(1,0,right)]
        self._stacks=[[],[]]
        self._scope=[values(item) for item in scope]
        ensure(len(self._scope)==2)
        for b in self._banks:kernel.read(b)
    def snapshot(self,lane):
        if type(lane)!=int or lane not in (0,1):raise ValueError('unbound lane')
        with self._lock:return self._banks[lane]
    def edit(self,lane,expected,delta,budget):
        with self._lock:
            active=self.snapshot(lane)
            patch=values(delta)
            result=self._k.apply(active,expected,self._scope[lane],patch,budget)
            self._stacks[lane].append((result,patch))
            self._banks[lane]=result.current
            return result
    def undo(self,lane,expected,receipt):
        with self._lock:
            active=self.snapshot(lane)
            stack=self._stacks[lane]
            if not stack or stack[-1][0] is not receipt:raise ValueError('latest live receipt required')
            ticket,mask=stack[-1]
            if active.raw!=ticket.current.raw:raise ValueError('wrong child')
            out=self._k.apply(active,expected,self._scope[lane],mask,ticket.price)
            ensure(out.current.raw==ticket.previous.raw and out.price==ticket.price)
            stack.pop()
            self._banks[lane]=out.current
            return out
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=BASE) as work:
        k=Native(sys.argv[1],work)
        print(k.receipt)
