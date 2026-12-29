"""Q24 two-threshold probability editor. No current outcome enters the native call."""
import ctypes as ct
from pathlib import Path
import hashlib,math,struct
Q=1<<24
D=Q*Q
INITIAL=D//32
HERE=Path(__file__).resolve().parent


def require(x,label):
    if not x:raise ValueError(label)


def clip(x,l,h):return max(l,min(h,x))


def cell(p):
    if p<Q//2:return 0,Q//2-1
    if 6*(Q-p)>=Q:return Q//2,5*Q//6
    return 5*Q//6+1,Q


def reference(p,r,w):
    low,high=cell(p)
    low=max(low,Q-math.isqrt((Q-p)**2+w))
    high=min(high,math.isqrt(p*p+w))
    q=clip(r,low,high)
    require(low<=p<=high and cell(q)==cell(p),'intersection')
    funds=tuple(min(D,w+(p-y*Q)**2-(q-y*Q)**2) for y in (0,1))
    require(min(funds)>=0,'negative reserve')
    return q,*funds


class Native:
    def __init__(self,tmp):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source=(HERE/'protect.hepta').read_bytes()
        dest=Path(tmp)/'protect.so'
        r=build_core(assemble_program(source),dest,kind='shared',backend='native',
                     foreign_buffer_exports=(('protect',1<<20),))
        require(r['ok'] and r['artifact_sha256']==hashlib.sha256(dest.read_bytes()).hexdigest(),'compile')
        self.info={k:r[k] for k in ('core_sha256','implementation_sha256','artifact_sha256','machine_text_bytes')}
        self.info.update(source=hashlib.sha256(source).hexdigest(),calls=0,negative=0)
        self.lib=ct.CDLL(str(dest))
        self.op=self.lib.protect
        self.op.restype=ct.c_uint64
        self.op.argtypes=(ct.c_void_p,ct.c_uint64)*2

    def invoke(self,raw,dst=24,invalid=False):
        buf=ct.create_string_buffer(dst)
        status=self.op(raw,len(raw),buf,dst)
        if invalid:
            require(status==1 and not any(buf.raw),'invalid request')
            self.info['negative']+=1
            return
        require(status==0,'native error')
        self.info['calls']+=1
        return struct.unpack('<QQQ',buf.raw)

    def __call__(self,p,r,w):
        res=self.invoke(struct.pack('<QQQ',p,r,w))
        require(res==reference(p,r,w),'native integer disagreement')
        return res


class Editor:
    def __init__(self,op,adaptive=True,initial=INITIAL):
        require(type(initial)==int and 0<=initial<=D and type(adaptive)==bool,'configuration')
        self.op=op
        self.adaptive=adaptive
        self.A=D
        self.B=0
        self.balance=initial
        self.pending=None

    def predict(self,p,e):
        require(self.pending is None and all(type(t)==int and 0<=t<=Q for t in (p,e)),'prediction order or range')
        d=clip(e,*cell(p))-p
        if self.adaptive:
            C=clip(self.B,0,self.A)
            r=p+(1 if d>=0 else -1)*((abs(d)*C+self.A//2)//self.A)
        else:r=p+(1 if d>=0 else -1)*((abs(d)+1)//2)
        q,w0,w1=self.op(p,r,self.balance)
        self.pending=(p,d,(w0,w1))
        return q,r

    def reveal(self,y):
        require(self.pending is not None and type(y)==int and y in (0,1),'reveal order or range')
        p,d,funds=self.pending
        self.A+=d*d
        self.B+=d*(Q*y-p)
        self.balance=funds[y]
        self.pending=None
