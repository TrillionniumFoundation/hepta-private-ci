from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
P=D.parent/"joint_persist"
sys.path[:0]=[str(D),str(P)]

"""Authored PST2 branch. One fixed gate, no hypothesis or dataset selection."""
from contract import np,need,load,model,equilibrium,sha
from fields import read,REP,evidence
from scipy.special import logsumexp

PST1="59049c8004d330933a790def3b68a188de9b2aa3085abead02234b9ccb9258ca"
def verify_previous():
    b=(P/"REVIEW.sha256").read_bytes()
    need(sha(b)==PST1)
    for line in b.decode().splitlines():
        pin,name=line.split()
        need(sha((P/name).read_bytes())==pin)
def design():
    # New reduction weights for the four likelihood components. Agreement
    # summaries below are secondary approximations, never fallback winners.
    return np.array([1,-3,-3,-3,.25,.25,1/256],dtype="<f4").tobytes()
def consume(cells):
    verify_previous()
    fields=read(cells,(P/"FIELDS.json").read_bytes())
    data=bytes.fromhex((D/"REDUCTION.hex").read_text().strip())
    need(data==design())
    fields["reduction"]=np.frombuffer(data,"<f4")
    return fields

class Small:
    def __init__(self,n):
        self.s=np.zeros(n,dtype='i2')
        self.d=np.zeros(n,dtype='i2')
        self.last=np.zeros(n,dtype='i1')
        self.age=0
    def push(self,y):
        need(self.age<128 and np.isin(y,[-1,1]).all())
        t=np.asarray(y,dtype="i1")
        self.s+=t;self.d+=self.last*t
        self.last[:]=t;self.age+=1
    def ratio(self):
        n=self.age
        z=.25
        u=self.s.astype("f8")*np.arctanh(z)
        stable=.5*n*np.log1p(-z*z)+np.logaddexp(u,-u)-np.log(2)
        c=(.625**2)*(1-2*np.array([1,9,18],dtype="f8")/64)
        approx=.5*(n-1)*np.log1p(-c*c)+self.d[:,None]*np.arctanh(c)
        return stable-logsumexp(approx,axis=1)

class Log16:
    def __init__(self,fields,n):
        self.q=np.zeros((n,4,2),dtype="<u2")
        self.delta=float(fields["reduction"][-1])
        self.mat=fields["observe"]
        self.age=0
    def push(self,y):
        need(self.age<128 and np.isin(y,[-1,1]).all())
        lin=np.exp(-self.q.astype("f8")*self.delta)
        w=self.mat[(y>0).astype("u1")]
        f=w[:,:,:,0]*lin[:,:,None,0]+w[:,:,:,1]*lin[:,:,None,1]
        distance=np.log(f.max(axis=(1,2),keepdims=True))-np.log(f)
        code=np.rint(distance/self.delta)
        need(np.isfinite(code).all() and code.min()>=0 and code.max()<=65535,"saturation")
        self.q=code.astype("<u2")
        self.age+=1
    def ratio(self):
        raw=-self.q.astype("f8")*self.delta
        return logsumexp(raw[:,0,:],axis=1)-logsumexp(raw[:,1:,:],axis=(1,2))
    def error(self):
        return self.age*(self.delta+2e-11)

def read_stream(fields,tokens):
    n=len(tokens)
    need(tokens.ndim==2 and 0<tokens.shape[1]<=128)
    # These three methods process each sample independently, with common
    # horizon in each batch strictly an execution optimization.
    log=Log16(fields,n);small=Small(n)
    for y in tokens.T:log.push(y);small.push(y)
    belief=evidence(fields,tokens)
    # Pure 128-bit replay of the observation sign, no distractors needed.
    packed=np.packbits(tokens>0,axis=1,bitorder="little")
    again=2*np.unpackbits(packed,axis=1,count=tokens.shape[1],bitorder="little").astype("i1")-1
    replay=evidence(fields,again)
    need(np.array_equal(replay,belief),"packed replay")
    masses=belief.sum(axis=2)
    exact=np.log(masses[:,0])-np.log(masses[:,1:].sum(axis=1))
    q=log.ratio();direct=small.ratio();err=abs(q-exact)
    need(err.max()<=log.error(),"log quantization")
    odds=fields["reduction"][:4].astype("f8")
    cut=np.log(-odds[1])
    gate=masses@odds>=0
    secure=q>cut+log.error()
    need(not (secure&~gate).any(),"support inclusion")
    return dict(masses=masses,exact=gate,log16=q>=cut,guard=secure,count=direct>=cut,
          previous=masses[:,0]>2*masses[:,1:].max(axis=1),ratio=exact,
          log_error=err,log_bound=log.error(),qmax=int(log.q.max()))

def decide(fields,rep,design,info):
    prior=model.score(fields[rep+"_prior"],design)
    switch=fields[rep+"_switch"]
    limit=fields["reduction"][4]
    weak=abs(prior)<=limit
    saturated=abs(design[:,3]*2*float(switch[1,25]))>=fields["reduction"][5]
    mask={k:info[k]&weak for k in ("exact","log16","guard","count","previous")}
    mask["zero"]=weak&saturated
    out={}
    for k,g in mask.items():
        expanded=np.column_stack((design,design[:,[0,3]]*g[:,None]))
        out[k]=model.score(switch,expanded)
        need(np.array_equal(out[k][~g],prior[~g]),"outside support")
    out["prior"]=prior
    out["fixed"]=model.score(fields[rep+"_c12"],design)
    return out,mask
