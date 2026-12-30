"""Read only the visible observation, use one persistent HIA port per episode.
The parent worker and its Python language and safety logic remain frozen.
"""
import os,sys,json,hashlib,ctypes as C
from collections import Counter
from pathlib import Path

ELF='077aa9a8ced60f29ce12edb38cfdae9785ea90c7fe9fd5700445103a6ee248ad'
BANK='73c35fb6a7ac1b566820e04e4a52e4b57f55552d1cf7d90b02e147e51d07c949'
HEADS=('B','A','P')
OFF={'B':84,'A':158,'P':232,'gate':312}
W=((1,0,0),(0,1,0),(0,0,1))
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def init(so,bank):
    global names,params,f
    path=Path(so).resolve()
    require(sha(path.read_bytes())==ELF,'native image')
    buf=Path(bank).read_bytes()
    require(sha(buf)==BANK,'frozen bank')
    params=json.loads(buf)
    names=tuple(params['scores'])+tuple('coord.'+str(i)for i in range(9))
    require(len(names)==35 and names[12:14]==('write.0','write.1')and names[23]=='process.selector','column order')
    f=C.CDLL(str(path)).streamframe
    f.argtypes=[C.c_void_p,C.c_size_t]*2
    f.restype=C.c_uint64

class Port:
    def __init__(self,head,d):
        require(d in (0,1,2,3) and head in OFF,'policy')
        self.off=OFF[head]
        self.input=[]
        for phase in range(5):
            x=(C.c_int64*489)()
            for i in range(40):
                delta=d if (i+3*phase)%5<2 else -d
                x[7+12*i:17+12*i]=[delta]*10
            self.input.append(x)
        self.y=(C.c_int64*386)()
        self.names=Counter()
        self.audit=Counter()
        self.reset()
    def reset(self):
        self.j=0
        self.w=W[0]
        self.ba=[48,253]*40
    def step(self,words):
        require(len(words)==4 and all(type(v)is int and 0<=v<=1023 for v in words),'words')
        x=self.input[self.j%5]
        y=self.y
        x[:4]=words
        x[4]=self.j&1
        x[5:485:12]=self.ba[::2]
        x[6:485:12]=self.ba[1::2]
        x[486:489]=self.w
        require(f(x,3912,y,3088)==0,'native status')
        self.ba=y[4:84]
        new=tuple(y[306:309])
        require(new in W and all(a+b==c for a,b,c in zip(self.w,y[309:312],new)),'transition')
        self.audit['version_'+str(self.j&1)]+=1
        self.audit['gate_'+HEADS[W.index(new)]]+=1
        if self.w!=new:self.audit['change_'+HEADS[W.index(self.w)]+HEADS[W.index(new)]]+=1
        self.w=new
        self.j+=1
        return y
    def emit(self,words,k):
        y=self.step(words)
        self.names[names[k]]+=1
        # Diagnostics never choose the output. Pair is an internal comparison.
        for tag,a in OFF.items():
            if y[a:a+4]!=words:self.audit['word_mismatch_'+tag]+=1
        n=y[self.off+4+k]
        p=y[236+k]
        if p!=n:
            self.audit['different_consumed_score']+=1
            if k<26 and (n>0)!=(p>0):self.audit['positive_changed']+=1
            if k>=26:self.audit['coord_changed']+=1
        return n

class Event:
    def __init__(self,port,k):self.port=port;self.k=k
    def __getitem__(self,m):
        require(type(m)is int and 0<=m<4096,'address')
        return self.port.emit([m%64,m//64,0,0],self.k)

def model_factory(worker,refine):
    class Native(worker.Model):
        def __init__(self,head,d):
            self.port=Port(head,d)
            self.reused=0
            def rows(prefix):
                return {n.split('.')[1]:Event(self.port,k)for k,n in enumerate(names)if n.startswith(prefix+'.')}
            self.base=rows('role_direct')
            self.bind=rows('bind_head')
            self.admit=[Event(self.port,k)for k in (12,13)]
        def project(self,cmd):
            i,op,z=cmd
            require(0<=op<9 and len(z)==3 and all(len(row)==4 and all(-512<=v<=511 for v in row)for row in z),'signed')
            self.cmd=cmd
            self.out=[i]+[self.port.emit([v%1024 for v in row],26+op)/256 for row in z]
            return self.out.copy()
        def duplicate(self,cmd):
            require(cmd==self.cmd,'projection identity')
            self.reused+=1
            return self.out.copy()
        def act(self,obs,requested):
            require(requested in ('initial','edited'),'one arm')
            # Scoped single-thread replacements cover the independent source lookup
            # in refine and all repeated evaluations of the same coordinate rows.
            g,d=refine.G,refine.direct
            try:
                refine.G=self.bind
                refine.direct=self.duplicate
                self.cmd=None
                return super().act(obs,requested)
            finally:
                refine.G,refine.direct=g,d
    return Native
