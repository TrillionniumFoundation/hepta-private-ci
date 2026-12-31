"""One causal pre-RMS attention block. Numeric inference receives only F32 event rows and the frozen arrays."""
import base64, hashlib, math, zlib
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
SOURCE,WORDS,HEADS=11,128,23
R=SOURCE*WORDS
DIM=41
EPS=np.float32(1e-6)
IN=np.arange(SOURCE)
BITS=np.arange(7)
SLOTS=np.arange(R)
SHAPES=dict(embed=(32,DIM),query=(DIM,1),q_bias=(1,),key=(DIM,1),value=(DIM,SOURCE),
            out=(SOURCE,DIM),ff=(DIM,R),bias=(R,),ffout=(R,DIM),gain=(23,))
DT=np.dtype('<f4')
def need(ok):
    if not ok:raise ValueError('outside two-event contract')
def sha(data):return hashlib.sha256(data).hexdigest()
def rms(x):
    return x/np.sqrt(np.mean(x*x,axis=-1,keepdims=True)+EPS)
def softmax(x):
    top=x.max(axis=-1,keepdims=True)
    a=np.exp(x-top)
    return a/a.sum(axis=-1,keepdims=True)
def pair(batch):
    need(isinstance(batch,np.ndarray) and batch.dtype==DT and batch.ndim==3
         and batch.shape[1:]==(2,32) and len(batch)>0)
    x,y=batch[:,0],batch[:,1]
    need(np.isin(x[:,:11],[0,1]).all() and (x.sum(axis=1)==1).all() and not x[:,11:].any())
    need(not y[:,:20].any() and not y[:,27:].any() and np.isin(y[:,20:27],[-1,1]).all())
def ids(batch):
    return batch[:,0,:11].argmax(axis=1), (batch[:,1,20:27]>0).astype(np.int32)@(1<<BITS)
def addr(batch):
    i,j=ids(batch)
    return i*WORDS+j

def compile_plane(labels):
    need(labels.shape==(11,128,23) and np.isin(labels,[-1,0,1]).all())
    need(((labels[:,:,:5]>0).sum(axis=-1)==1).all() and (labels[:,:,:5]!=0).all())
    a={k:np.zeros(s,dtype=DT) for k,s in SHAPES.items()}
    ns=math.sqrt(1/DIM+float(EPS))
    nq=math.sqrt(7/DIM+float(EPS))
    nf=math.sqrt((8+5/64)/DIM+float(EPS))
    a['embed'][IN,IN]=1
    a['embed'][20+BITS,11+BITS]=1
    a['query'][11,0]=nq/4
    a['q_bias'][0]=4
    a['key'][IN,0]=ns*(4+IN/8)
    a['value'][IN,IN]=ns
    a['out'][IN,IN]=1
    a['out'][:,18:23]=-1/8
    a['gain'][:5]=8
    a['gain'][5:]=1
    a['ff'][SLOTS//128,SLOTS]=2*nf
    a['ff'][11:18]=nf*(2*((SLOTS[None,:]>>BITS[:,None])&1)-1)
    a['bias'][:]=-8
    labels=labels.reshape(R,23)
    a['ffout'][:,18:23]=.25*(labels[:,:5]>0)
    a['ffout'][:,23:]=labels[:,5:]
    return Attention(a)

class Attention:
    def __init__(self,a):
        need(a.keys()==SHAPES.keys())
        self.w={}
        for key,shape in SHAPES.items():
            x=a[key]
            need(x.dtype==DT and x.shape==shape and np.isfinite(x).all())
            self.w[key]=np.frombuffer(x.tobytes(),dtype=DT).reshape(shape)
    def payload(self):
        return b''.join(self.w[k].tobytes() for k in SHAPES)
    def stats(self):
        return {k:dict(shape=list(x.shape),nonzero=int(np.count_nonzero(x)),count=x.size)
                for k,x in self.w.items()}
    def forward(self,x,*,last=False,remove='',inspect=False,age_bias=False):
        # The public two-token call validates once. Benchmarks and controlled counterfactuals
        # invoke this inner function on prevalidated, fully specified tensors.
        need(remove in ('','Q','K','V','Q_content','constant_logits','residual1','residual2',
                        'rms1','rms2','norms','ffn','source'))
        w=self.w
        h=x@w['embed']
        if remove=='source':h[:,0,:]=0
        z=h if remove in ('norms','rms1') else rms(h)
        tail=slice(-1,None) if last else slice(None)
        q=z[:,tail,:]@w['query']+w['q_bias']
        k=z@w['key']
        v=z@w['value']
        if remove=='Q':q[:]=0
        if remove=='Q_content':q[:]=w['q_bias']
        if remove=='K':k[:]=0
        if remove=='V':v[:]=0
        if remove=='constant_logits':
            q[:]=4
            k[:]=np.where(k==0,0,4)
        scores=q@k.swapaxes(-1,-2)  # d_k=1
        if age_bias:
            positions=np.arange(x.shape[1])
            scores-=np.float32(24)*((positions[tail,None]-positions[None,:])>1)
        if not last:
            scores[:,np.triu(np.ones(scores.shape[-2:],bool),k=1)]=-np.inf
        att=softmax(scores)
        ctx=(att@v)@w['out']
        # The operation defaults (-alpha/8 on five axes before gain) are present in this residual stream.
        h=ctx if remove=='residual1' else h[:,tail,:]+ctx
        z=h if remove in ('norms','rms2') else rms(h)
        ff=np.maximum(z@w['ff']+w['bias'],0)
        delta=ff@w['ffout']
        if remove=='ffn':delta[:]=0
        result=delta if remove=='residual2' else h+delta
        y=np.ascontiguousarray(result[:,-1,18:]*w['gain'])
        if inspect:
            return y,dict(source_attention=att[:,-1,0],active=(ff[:,-1]>0).sum(-1),
                      index=ff[:,-1].argmax(-1),amplitude=ff[:,-1].max(-1),
                      first=ff[:,0].max(-1),initial=y if last else result[:,0,18:]*w['gain'])
        return y
    def __call__(self,x):
        pair(x)
        return self.forward(x)
    def collapsed(self,x):
        # Algebraic specialization for exactly two clean tokens only. Not a dense Transformer run.
        i,j=ids(x)
        k=(4+i.astype(DT)/8)
        q=4+x[:,1,20]/4
        alpha=1/(1+np.exp(-k*q))
        amplitude=(2*alpha+7)*np.sqrt((8+5/64+DIM*EPS)/(7+(1+5/64)*alpha*alpha+DIM*EPS))-8
        y=self.w['ffout'][128*i+j,18:]*amplitude[:,None]
        y*=self.w['gain']
        y[:,:5]-=alpha[:,None]
        return y

def encode(obj):
    return base64.b64encode(zlib.compress(obj.payload(),9)).decode('ascii')+'\n'
def load(path=D/'ATTENTION.z.base64'):
    raw=zlib.decompress(base64.b64decode(path.read_text().strip(),validate=True))
    need(sha(raw)=='030acf53c38382b94981561211c3c1734b10beaa32b7e93b4324c29f81adf122')
    need(len(raw)==sum(math.prod(s)*4 for s in SHAPES.values()))
    pos=0
    a={}
    for k,s in SHAPES.items():
        n=math.prod(s)
        a[k]=np.frombuffer(raw,dtype=DT,count=n,offset=pos).reshape(s)
        pos+=4*n
    return Attention(a)
