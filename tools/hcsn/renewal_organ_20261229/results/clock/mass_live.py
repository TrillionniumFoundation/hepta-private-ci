"""Exact unannounced-horizon HIA v9 integer mass circuit. Pure Python host, no data I/O."""
from pathlib import Path
import sys,hashlib,json
from mass_asm import source,BASE

HERE=Path(__file__).resolve().parent
COMMIT='632c7a928a762b2de842fed56f4d658ad07ff675'
PROGRAM='abaa0fd1da4be08c3f5f8c2c1c5b4445737a2a586663a2788732e4b5fde08a56'
TEXT='1a74200f6491da21154ec643a88ca5acf053b56ed7b1b5eaad8366b7d177466c'
LIMIT=112
SIZE=1+24*LIMIT
MASK=BASE-1

def check(ok,msg='range'):
    if not ok:raise ValueError(msg)

class Engine:
    """Cache a verified, bounded interpreter. Do not share across simultaneous threads."""
    def __init__(self,deps):
        root=Path(deps).resolve(strict=True)
        data=(HERE/'compiler.json').read_bytes()
        check(hashlib.sha256(data).hexdigest()=='71174089ce4283d112b10fb003731d53a002ee6311a1b4a884063d18683bb13f','compiler manifest')
        d=json.loads(data)
        check(d['commit']==COMMIT and len(d['files'])==32,'compiler version')
        for n,oid in d['files'].items():
            raw=(root/n).read_bytes()
            check(hashlib.sha1(('blob %d'%len(raw)).encode()+b'\0'+raw).hexdigest()==oid,n)
        sys.path.insert(0,str(root))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine,execute_program
        text=source()
        check(hashlib.sha256(text.encode()).hexdigest()==TEXT,'assembly text')
        self.program=assemble_program(text)
        check(self.program.sha256==PROGRAM,'assembled program')
        for name,mod in sys.modules.copy().items():
            if name=='hepta'or name.startswith('hepta.'):
                check(Path(mod.__file__).resolve().is_relative_to(root),'foreign module')
        self.machine=_Machine
        self.execute=execute_program
        self.vm=None
        self.calls=self.steps=self.rotations=0
    def call(self,name,*args):
        if self.vm is None or self.vm.steps>999900:
            self.vm=self.machine(self.program,1000000,4096,None,256)
            self.rotations+=1
        old=self.vm.steps
        out=self.vm.invoke(self.vm.functions[name],args)
        self.calls+=1
        self.steps+=self.vm.steps-old
        return out
    def public(self,name,*args):
        return self.execute(self.program,name,list(args))['result']
    def evolve(self,name,x,y):
        active=x|y
        if not active:return 0,0
        # Unused lower limbs have both inputs and both incoming carries zero.
        low=((active&-active).bit_length()-1)//48
        high=(active.bit_length()+47)//48
        a=b=cp=cm=0
        for j in range(low,high):
            s=48*j
            lo,mi,cp,cm=self.call(name,(x>>s)&MASK,(y>>s)&MASK,cp,cm)
            a|=lo<<s
            b|=mi<<s
        return a|(cp<<(48*high)),b|(cm<<(48*high))
    def gather(self,values):
        carry=out=0
        n=(max(values).bit_length()+47)//48
        for i in range(n):
            shift=48*i
            digits=[(x>>shift)&MASK for x in values]
            limb,carry=self.call('gather',*digits,carry)
            out|=limb<<shift
        return out|(carry<<(48*n))
    def score(self,x,y,x0,y0,d,l,h):
        # Lexicographic sign with the most significant unequal digit overriding the rest.
        ca=cb=a=b=0
        order=1
        n=(max(x,y,x0,y0).bit_length()+47)//48
        for i in range(n+1):
            if i==n and not (ca or cb):break
            shift=i*48
            u,v,ca,cb,order=self.call('utility',(x>>shift)&MASK,(y>>shift)&MASK,
                (x0>>shift)&MASK,(y0>>shift)&MASK,d,d+l,h,ca,cb,order)
            a|=u<<shift
            b|=v<<shift
        check(not(ca or cb),'unflushed carry')
        return order-1,a,b

def side(parent):
    check(type(parent)is int and parent in (-1,1),'parent sign')
    return parent

class MassLive:
    def __init__(self,engine):
        check(isinstance(engine,Engine),'engine')
        self.h=engine
        self.t=0
        self._p=(1,)*9+(0,)*3
        self._m=self._p
        self.closed=False
        self._totals=None
    def feed(self,s):
        check(not self.closed and self.t<96 and type(s)is int and s in (-1,1),'sign or cursor')
        t=self.t
        p=list(self._p);m=list(self._m)
        if t==32:
            for i in (9,10,11):p[i]=m[i]=0
        if t in (16,48):
            p[10],m[10]=p[3],m[3]
            p[11],m[11]=p[7],m[7]
        if t in (24,72):
            p[9],m[9]=p[3],m[3]
        bit=int(s>0)
        for i in range(12):
            if not (p[i]or m[i]):continue
            code=3 if i==9 and t not in (24,72)else i
            p[i],m[i]=self.h.evolve(f'mix{code}s{bit}',p[i],m[i])
        self._p,self._m=tuple(p),tuple(m)
        self._totals=None
        self.t+=1
    def weights(self):
        return self._p,self._m
    def _ready(self):
        check(self.t in (32,96),'not an endpoint')
    def totals(self):
        self._ready()
        if self._totals is None:
            self._totals=(self.h.gather(self._p),self.h.gather(self._m))
        return self._totals
    def terminal(self):
        check(not self.closed,'terminal seen')
        p,m=self.totals()
        out=p,self.h.gather((p,m)+(0,)*10)
        self.closed=True
        return out
    def score(self,parent,lam=0,eta=0,den=1):
        """Return sign, L, R for (L-R)/den. A sign of +1 favors the opposite action."""
        check(all(type(i)is int for i in (lam,eta,den))and min(lam,eta)>=0
              and den>0 and den+lam+eta<=65536,'utility coefficients')
        parent=side(parent)
        p,m=self.totals()
        x0,y0=self._p[0],self._m[0]
        if parent==1:p,m,x0,y0=m,p,y0,x0
        return self.h.score(p,m,x0,y0,den,lam,eta)
    def compare(self,parent,lam=0,eta=0,den=1):
        return self.score(parent,lam,eta,den)[0]
    def aggregate(self,parent):
        return self.compare(parent)
    def direction(self,index=None):
        self._ready()
        if index is None:p,m=self.totals()
        else:
            check(type(index)is int and 0<=index<12,'slot')
            p,m=self._p[index],self._m[index]
        return self.h.score(p,m,0,0,1,0,0)[0]
    def component0(self,parent):
        return -side(parent)*self.direction(0)
    def box(self,parent,lam_lo,lam_hi,eta_lo,eta_hi,den=1):
        """Return min and max signs over a full independent rectangle of numerator weights."""
        check(lam_lo<=lam_hi and eta_lo<=eta_hi and den+lam_hi+eta_hi<=65536,'box')
        if self.component0(parent)<0:eta_lo,eta_hi=eta_hi,eta_lo
        return self.compare(parent,lam_hi,eta_lo,den),self.compare(parent,lam_lo,eta_hi,den)
    def pack(self):
        check(not self.closed,'terminal seen')
        return bytes([self.t])+b''.join(x.to_bytes(LIMIT,'little')for x in self._p+self._m)
    @classmethod
    def restore_trusted(cls,raw,engine):
        check(type(raw)is bytes and len(raw)==SIZE and raw[0]<=96,'shape')
        t=raw[0]
        a=tuple(int.from_bytes(raw[i:i+LIMIT],'little')for i in range(1,SIZE,LIMIT))
        cap=640**t
        for k in range(12):
            on=(k<9 or (k==9 and (25<=t<=32 or t>=73))or (k>=10 and (17<=t<=32 or t>=49)))
            check(all(1<=a[i]<=cap if on else a[i]==0 for i in (k,k+12)),'inactive or out of range')
        o=cls(engine)
        o._p,o._m=a[:12],a[12:]
        o.t=t
        return o
