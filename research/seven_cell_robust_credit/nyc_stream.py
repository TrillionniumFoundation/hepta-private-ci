"""Linear working space, exact full-center decisions, pinned HIA loss and ratio kernels."""
import ctypes
from hashlib import sha256

from lineage_rule import BASE,GRID,PARENT,S,distance
from lineage_source import check,digest

N=len(GRID)
START=GRID.index(BASE)
P=GRID.index(PARENT)
IN=210
OUT=5*N+4
U=ctypes.c_uint64
PTR=ctypes.POINTER(U)
LOSS=ctypes.CFUNCTYPE(U,U,U,U)
R=[sum((x-1)**2 for x in w)*S*S for w in GRID]


def bind(lib,library_hash,kernel):
    check(lib.is_file() and not lib.is_symlink())
    with lib.open("rb") as f:
        h=sha256()
        while chunk:=f.read(131072):
            h.update(chunk)
    check(h.hexdigest()==library_hash)
    driver=ctypes.CDLL(str(lib.resolve()),mode=ctypes.RTLD_LOCAL)
    fn=driver.nyc_grid
    fn.argtypes=[PTR,ctypes.c_size_t,PTR,ctypes.c_size_t,LOSS,U]
    fn.restype=U
    f=ctypes.cast(kernel,LOSS)
    def execute(raw,reset=False):
        check(len(raw)==IN and all(type(v) is int and 0<=v<2**64 for v in raw))
        out=(U*OUT)()
        check(fn((U*IN)(*raw),IN,out,OUT,f,int(reset))==1)
        return out
    return execute,fn,f


def ask(groups):
    records=[]
    data=[]
    for i,group in enumerate(groups):
        for j in range(6):
            v=sum((p[j]-S*y)**2 for p,y in group)
            records.append([i,j,v])
            data.append(v)
        data.extend(distance([p for p,_ in group]))
    return records,data


def panel(groups,execute,reset=False):
    check(len(groups)==10)
    if not all(groups):
        return dict(empty=True,trace=[],train=[0]*N,inner=[0]*N,used=[P]*N,
                    pure=P,folds=[],sizes=[])
    trace,raw=ask(groups)
    out=execute(raw,reset)
    if reset:
        return dict(empty=False,trace=trace,selected=out[START],sizes=[out[5*N+3]])
    return dict(empty=False,trace=trace,train=out[2*N:3*N],inner=out[N:2*N],
                used=out[:N],pure=out[5*N],
                folds=[digest(out[3*N:4*N]),digest(out[4*N:5*N])],sizes=out[5*N+1:])


class Learner:
    def __init__(self):
        self.paid=R.copy()
        self.allowed=[True]*N
        self.v=self.prev=START
        self.online=self.stability=0
        self.hist=[]

    def seal(self):
        return digest([self.prev,self.v,self.allowed,self.paid])

    def step(self,item):
        check(len(self.hist)<4)
        now=self.v
        start=self.seal()
        w=item["used"]
        selected=w[now]
        adjusted=item["inner"]
        self.allowed=[ok and v==selected for ok,v in zip(self.allowed,w,strict=True)]
        self.paid=[a+b for a,b in zip(self.paid,adjusted,strict=True)]
        valid=[i for i,k in enumerate(self.allowed) if k]
        check(self.allowed[now])
        nxt=min(valid,key=self.paid.__getitem__)
        self.online+=adjusted[now]
        self.stability+=adjusted[now]-adjusted[nxt]
        slack=self.paid[nxt]+self.stability-self.online
        check(slack>=0 and (not item["empty"] or nxt==now))
        self.hist.append((w,selected))
        old=[row[nxt]==r for row,r in self.hist]
        check(all(old))
        data=dict(previous=self.prev,center=now,next=nxt,selected=selected,
                  allowed=len(valid),mask=sum(1<<j for j in valid).to_bytes((N+7)//8,"little").hex(),
                  old=old,online=self.online,stability=self.stability,low=slack,enter=start)
        self.prev,self.v=now,nxt
        data["exit"]=self.seal()
        return data
