"""A token-only pre-RMS Transformer on the shared 32-dimensional pair."""
from pathlib import Path
import hashlib,math,sys
import numpy as np

HERE=Path(__file__).resolve().parent
UP=HERE.parent/'story_attention'
def sha(x):return hashlib.sha256(x).hexdigest()
if not __debug__:raise RuntimeError("checks required")
assert sha((UP/'model.py').read_bytes())=='6d8044c07649bc681654b6636e149f12ba94f1fce0294f8313d74ba876562a77'
sys.path.insert(0,str(UP))
from model import DT,EPS,rms,softmax,need

L,N,Q,C=24,8,128,28
R=L*N*Q
FULL=32*N*Q
D=48
S=np.arange(N)
B=np.arange(7)
T=np.arange(5)
J=np.arange(R)
ACTIVE=np.r_[12:17,20:27]
SCALE=math.sqrt((12+1+C/64)/D+float(EPS))
HEAD=dict(embed=(32,D),query=(D,1),q_bias=(1,),key=(D,1),value=(D,N),out=(N,D),gain=(C,))
DENSE=dict(**HEAD,ff=(D,R+1),bias=(R+1,),ffout=(R+1,D))
TIED=dict(**HEAD,src=(8,8),tag=(5,24),slot=(7,128),invalid=(5,1),bias=(2,),ffout=(R+1,C))
ABLATE=('Q','K','Q_content','constant_logits','V','source','rms1','rms2','residual1',
        'residual2','ffn','illegal_gate','tag','address','tag_source')


def bipolar(i,n):
    return (2*((np.asarray(i)[...,None]>>np.arange(n))&1)-1).astype(DT)


def events(ids):
    ix=np.asarray(ids)
    need(ix.ndim==1 and ix.dtype.kind in 'iu' and len(ix)>0 and ix.min()>=0 and ix.max()<FULL)
    x=np.zeros((len(ix),2,32),DT)
    x[np.arange(len(ix)),0,(ix//Q)%N]=1
    x[:,1,12:17]=bipolar(ix//1024,5)
    x[:,1,20:27]=bipolar(ix%128,7)
    return x


def contract(x):
    # A syntactically valid tag in [24,31] still goes into the network.
    need(isinstance(x,np.ndarray) and x.ndim==3 and x.dtype==DT and x.shape[1:]==(2,32) and len(x))
    a,b=x[:,0],x[:,1]
    need(((a[:,:8]==0)|(a[:,:8]==1)).all() and (a.sum(1)==1).all() and not a[:,8:].any())
    need((abs(b[:,ACTIVE])==1).all() and not b[:,:12].any() and not b[:,17:20].any() and not b[:,27:].any())


def ids(x):
    return ((x[:,1,12:17]>0).astype('i8')@(1<<T),x[:,0,:N].argmax(1),
            (x[:,1,20:27]>0).astype('i8')@(1<<B))


def address(x):
    i,r,q=ids(x)
    return (8*i+r)*128+q


def arrays(content):
    # One fixed query axis, one key axis, eight value coordinates, 28 default negative outputs.
    need(content.shape==(R,C) and np.isfinite(content).all())
    a={k:np.zeros(v,dtype=DT) for k,v in DENSE.items()}
    ns=math.sqrt(1/D+float(EPS));nq=math.sqrt(12/D+float(EPS))
    a['embed'][S,S]=1
    a['embed'][ACTIVE,np.arange(8,20)]=1
    a['query'][13,0]=nq/4
    a['q_bias'][0]=4
    a['key'][S,0]=ns*(4+S/8)
    a['value'][S,S]=ns
    a['out'][S,S]=1
    a['out'][:,20:]=-1/8
    a['gain'][:]=8
    a['ff'][(J//128)%8,J]=2*SCALE
    a['ff'][8:13,:R]=SCALE*bipolar(J//1024,5).T
    a['ff'][13:20,:R]=SCALE*bipolar(J%128,7).T
    a['ff'][11:13,R]=SCALE
    a['bias'][:R]=-13
    a['bias'][R]=-1
    a['ffout'][:R,20:]=(content+1)/8
    a['ffout'][R,20:]=1/8
    return a


class Transformer:
    def __init__(self,w):
        self.tied='src' in w
        self.layout=TIED if self.tied else DENSE
        need(w.keys()==self.layout.keys())
        self.w={}
        for k,shape in self.layout.items():
            v=w[k]
            need(v.shape==shape and v.dtype==DT and np.isfinite(v).all())
            self.w[k]=np.frombuffer(v.tobytes(),DT).reshape(shape)
    def bytecode(self):
        return b''.join(self.w[k].tobytes() for k in self.layout)
    @classmethod
    def load(cls,packet,digest,tied=False):
        layout=TIED if tied else DENSE
        need(type(packet) is bytes and sha(packet)==digest)
        need(len(packet)==sum(math.prod(v) for v in layout.values())*4)
        arrays={};offset=0
        for k,shape in layout.items():
            n=math.prod(shape)
            arrays[k]=np.frombuffer(packet,DT,n,offset).reshape(shape)
            offset+=4*n
        return cls(arrays)
    def share(self):
        # Exact coefficient sharing. Every ReLU and every output row still participates.
        need(not self.tied)
        a={k:self.w[k] for k in HEAD}
        ff=self.w['ff']
        a.update(src=ff[:8,128*S],tag=ff[8:13,1024*np.arange(L)],slot=ff[13:20,:128],
                 invalid=ff[8:13,-1:],bias=self.w['bias'][[0,-1]],ffout=self.w['ffout'][:,20:])
        need(np.array_equal(ff[:8,:R],a['src'][:,J//128%8]))
        need(np.array_equal(ff[8:13,:R],a['tag'][:,J//1024]))
        need(np.array_equal(ff[13:20,:R],a['slot'][:,J%128]))
        need(not ff[20:].any() and not ff[:8,-1].any() and not ff[13:,-1].any())
        need(not self.w['ffout'][:,:20].any() and np.all(self.w['bias'][:R]==a['bias'][0]))
        return Transformer(a)
    def stats(self):
        return dict(count=sum(v.size for v in self.w.values()),
            nonzero=sum(int(np.count_nonzero(v)) for v in self.w.values()),
            bytes=sum(v.nbytes for v in self.w.values()),digest=sha(self.bytecode()),
            layout={k:list(v.shape) for k,v in self.w.items()})
    def forward(self,x,*,last=False,remove='',inspect=False,age=False):
        # Internal numerical path. The public API validates shape and bipolarity.
        need(not remove or remove in ABLATE)
        w=self.w
        h=x@w['embed']
        if remove=='source':h[:,0]=0
        if remove=='tag':h[:,:,8:13]=0
        if remove=='address':h[:,:,13:20]=0
        if remove=='tag_source':h[:,:,:13]=0
        z=h if remove=='rms1' else rms(h)
        tail=slice(-1,None) if last else slice(None)
        q=z[:,tail]@w['query']+w['q_bias']
        k=z@w['key'];v=z@w['value']
        if remove=='Q':q[:]=0
        if remove=='K':k[:]=0
        if remove=='V':v[:]=0
        if remove=='Q_content':q[:]=w['q_bias']
        if remove=='constant_logits':
            q[:]=4
            k[:]=np.where(k==0,0,4)
        scores=q@k.swapaxes(-2,-1)
        if age:
            position=np.arange(x.shape[1])
            scores-=np.float32(24)*((position[tail,None]-position[None,:])>1)
        if not last:scores[:,np.triu(np.ones(scores.shape[-2:],bool),1)]=-np.inf
        att=softmax(scores)
        context=(att@v)@w['out']
        h=context if remove=='residual1' else h[:,tail]+context
        z=h if remove=='rms2' else rms(h)
        n=len(x)
        flat=z.reshape(-1,D)
        if self.tied:
            a=flat[:,:8]@w['src']
            b=flat[:,8:13]@w['tag']
            c=flat[:,13:20]@w['slot']
            invalid=flat[:,8:13]@w['invalid']
            act=np.empty((len(flat),R+1),DT)
            ab=b[:,:,None]+a[:,None,:]
            np.add(ab[:,:,:,None],c[:,None,None,:],out=act[:,:R].reshape(-1,L,N,Q))
            act[:,:R]+=w['bias'][0]
            act[:,R:]=invalid+w['bias'][1]
        else:
            act=flat@w['ff']
            act+=w['bias']
        np.maximum(act,0,out=act)
        if remove=='illegal_gate':act[:,-1]=0
        delta=act@w['ffout']
        if remove=='ffn':delta.fill(0)
        if self.tied:
            result=delta.reshape(n,-1,C)
            if remove!='residual2':result+=h[:,:,20:]
        else:
            delta=delta.reshape(n,-1,D)
            result=(delta if remove=='residual2' else h+delta)[:,:,20:]
        value=np.ascontiguousarray(result[:,-1]*w['gain'])
        if not inspect:return value
        act=act.reshape(n,-1,R+1)
        return value,dict(attention=att[:,-1,0],number=(act[:,-1]>0).sum(1),
            index=act[:,-1].argmax(1),amp=act[:,-1].max(1),first=act[:,0].max(1))
    def __call__(self,x):
        contract(x)
        return self.forward(x)
    def collapsed(self,x):
        # Two-event specialization only. Neither dense projections nor a causal softmax matrix remain.
        i,r,j=ids(x)
        k=4+r.astype(DT)/8
        q=4+x[:,1,20]/4
        alpha=1/(1+np.exp(-k*q))
        f=1+C/64
        eta=np.sqrt((12+f+D*EPS)/(12+f*alpha*alpha+D*EPS))
        valid=i<L
        amp=np.where(valid,(12+2*alpha)*eta-13,2*eta-1)
        row=np.where(valid,(i*8+r)*128+j,R)
        coeff=self.w['ffout'][row,-C:]
        return (amp[:,None]*coeff-alpha[:,None]/8)*self.w['gain']
