"""Integer anytime tests on independent mirror pairs. No third-party dependencies."""
from pathlib import Path
import json,hashlib,sys,operator
HERE=Path(__file__).resolve().parent
COMMIT='632c7a928a762b2de842fed56f4d658ad07ff675'
PROG='aabb95da825c7f2593c2e9162c32b5371f2c809992cab0c8d105849dd52d242c'
def check(ok,msg='range'):
    if not ok:raise ValueError(msg)
class Hia:
    def __init__(self,deps):
        root=Path(deps).resolve(strict=True)
        data=(HERE/'compiler.json').read_bytes()
        check(hashlib.sha256(data).hexdigest()=='71174089ce4283d112b10fb003731d53a002ee6311a1b4a884063d18683bb13f','compiler manifest')
        d=json.loads(data)
        check(d['commit']==COMMIT and len(d['files'])==32,'compiler version')
        for n,oid in d['files'].items():
            src=(root/n).read_bytes()
            check(hashlib.sha1(('blob %d'%len(src)).encode()+b'\0'+src).hexdigest()==oid,n)
        sys.path.insert(0,str(root))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine,execute_program
        self.program=assemble_program((HERE/'seq.hepta').read_text())
        check(self.program.sha256==PROG,'program identity')
        for name,mod in sys.modules.copy().items():
            if name=='hepta'or name.startswith('hepta.'):
                check(Path(mod.__file__).resolve().is_relative_to(root),'foreign module')
        self.machine=_Machine;self.execute=execute_program
        self.count=0;self.steps=0;self.rotations=0
        self.vm=None
        self.table={}
        for x in range(5):
            self.table[0,x-2]=tuple(self.call('gain',x,1<<k)for k in reversed(range(8)))
        for x in range(3):
            self.table[1,x]=tuple(self.call('retain',x,1<<k)for k in reversed(range(8)))
    def call(self,name,*args):
        if self.vm is None or self.vm.steps>999900:
            self.vm=self.machine(self.program,1000000,4096,None,256)
            self.rotations+=1
        self.count+=1
        start=self.vm.steps
        result=self.vm.invoke(self.vm.functions[name],args)
        self.steps+=self.vm.steps-start
        return result[0]
    def public(self,name,*args):
        return self.execute(self.program,name,list(args))['result']

Q=1<<60
ERR=1<<58
MAX_N=1<<20
P=tuple(1<<k for k in reversed(range(8)))
TABLE={(i,z):tuple(131072+((256*z-1)if i==0 else(16-256*z))*p for p in P)
        for i,domain in enumerate((range(-2,3),range(3)))for z in domain}
def integer(x):
    # Reject booleans and objects which only coerce by truncation.
    if isinstance(x,bool) or type(x).__name__ in ('bool','bool_'):raise ValueError('boolean')
    try:return operator.index(x)
    except TypeError:raise ValueError('integer')from None
def threshold(j):
    t=320*j*(j+1)
    b=t.bit_length()-1
    lo,rem=divmod(t<<57,1<<b)
    return b,lo,lo+int(bool(rem))
def step(current,factors,b,t,h=None):
    new=[];digits=[]
    for (m,e),p in zip(current,factors,strict=True):
        y=m*p>>17
        if h:
            z=h.call('earn',m,p)
            check(z==y,'HIA product');y=z
        de=y.bit_length()-61
        m=(y>>de)if de>=0 else(y<<(-de))
        e+=de
        new.append((m,e))
        s=0 if e>b else min(63,3+b-e)
        a=ERR if s==0 else m>>s
        if h:
            z=h.call('align',m,s)
            check(z==a,'HIA alignment');a=z
        digits.append(a)
    total=sum(digits)
    hit=total>=t
    if h:
        flag=h.call('meets',*digits,t)
        check(flag==int(hit),'HIA threshold')
        hit=bool(flag)
    return tuple(new),total,hit

class Gate:
    """Process each mirror pair once. Use a separate Gate for each frozen candidate."""
    def __init__(self,j,engine=None,mode=None,paired=True):
        self.j=integer(j)
        check(self.j>=1 and type(paired)is bool,'candidate')
        self.paired=paired
        self.b,self.tf,self.t=threshold(self.j)
        if mode is None:mode='edge' if engine is not None else 'python'
        check(mode in ('edge','full','python'),'mode')
        check(mode=='python'or isinstance(engine,Hia),'HIA engine required')
        self.h=engine if mode!='python'else None
        if self.h:check(self.h.table==TABLE,'HIA factors')
        self.table=self.h.table if self.h else TABLE
        self.mode=mode
        self.reset()
    def reset(self):
        self.n=0;self.tg=0;self.tr=0;self.updates=0;self.probes=0;self.calls=0;self.cycles=0
        self.hits=[None,None];self.possible=[None,None]
        self.ambiguity=[0,0];self.previous=[None,None]
        self.data=[((Q,0),)*8]*2
        self.digit=[None,None];self.min_exp=0
    def vm(self,values,factors):
        h=self.h
        calls=h.count;steps=h.steps
        new=step(values,factors,self.b,self.t,h)
        self.probes+=1
        self.calls+=h.count-calls;self.cycles+=h.steps-steps
        return new
    def feed(self,g,r):
        g=integer(g);r=integer(r)
        check(-2<=g<=2 and 0<=r<=2,'out of range')
        if self.paired:check(0<=g+r<=2-r,'impossible mirror pair')
        check(not all(self.hits)and self.n<MAX_N,'gate closed')
        n=self.n+1
        todo=[]
        for i,z in enumerate((g,r)):
            if self.hits[i] is not None:continue
            f=self.table[i,z];prior=self.data[i]
            ref=step(prior,f,self.b,self.t)
            new,total,hit=ref
            # If this prefix is inconclusive, the earliest crossing may precede a later proof.
            uncertain=not hit and (total+8)*ERR>self.tf*(ERR-n)
            audit=self.h is not None and (self.mode=='full'or n==1 or n%4096==0 or hit or uncertain)
            if audit:
                if (hit or uncertain)and self.previous[i]is not None:
                    x,m,want=self.previous[i]
                    check(self.vm(x,m)==want,'preceding step')
                actual=self.vm(prior,f)
                check(actual==ref,'step')
                new,total,hit=actual
            todo.append((i,new,total,hit,uncertain,None if audit else(prior,f,ref)))
        # Both metrics have been checked before either state is installed.
        self.n=n;self.tg+=g;self.tr+=r
        self.updates+=len(todo)
        for i,new,total,hit,uncertain,previous in todo:
            self.data[i]=new;self.digit[i]=total;self.previous[i]=previous
            self.min_exp=min(self.min_exp,min(e for m,e in new))
            if (uncertain or hit)and self.possible[i]is None:self.possible[i]=n
            if uncertain:self.ambiguity[i]+=1
            if hit:self.hits[i]=n
        return all(self.hits)
    def report(self):
        accepted=all(self.hits)
        prefix=max(self.hits)if accepted else None
        return dict(j=self.j,gain=self.hits[0],retain=self.hits[1],prefix=prefix,approved=accepted,
            processed=self.n,rejected_prefixes=self.n-int(accepted),raw_gain=self.tg,raw_loss=self.tr,
            earliest_possible=list(self.possible),ambiguous=list(self.ambiguity),
            threshold=40*self.j*(self.j+1),scale_exponent=self.b-57,
            threshold_aligned=self.t,integer_sums=list(self.digit),minimum_exponent=self.min_exp,
            cost=dict(mode=self.mode,metric_steps=self.updates,products=8*self.updates,
                hia_metric_steps=self.probes,hia_calls=self.calls,hia_instructions=self.cycles))
def first_pass(pairs,j,engine=None,mode=None,paired=True):
    gate=Gate(j,engine,mode,paired)
    for g,r in pairs:
        if gate.feed(g,r):break
    return gate.report()
