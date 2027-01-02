"""Independent sorted-edge oracle. No source text or token identifiers are saved."""
from pathlib import Path
import hashlib, json, string
import numpy as np

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent/'language_flow'
NAMES=['Add8_2','Add8_3','Add8_4','WB_3','WB_4']
PINS={
    'train':'9e9fa1ad55b1c2c95b08e37dd8e653f638fac2c6de904b79e813611eefbc985f',
    'valid':'f0737ed31fc1329026e95cb8b98e19c2a182c39c240ab909dc31abf2f8af58e8',
    'test':'d790b833ef8cf03a90db7bf1271b7520b83c45ce07ba3c1a9699df81e239eca0',
}

def read(directory):
    meta=json.loads((STUDY/'INPUTS.json').read_bytes())
    data={}
    for name,pin in PINS.items():
        v=(directory/(name+'.txt')).read_bytes()
        git=hashlib.sha1(b'blob '+str(len(v)).encode()+b'\0'+v).hexdigest()
        assert git==meta[name]['git_blob'] and len(v)==meta[name]['bytes']
        assert hashlib.sha256(v).hexdigest()==pin==meta[name]['sha256']
        data[name]=np.frombuffer(v,'u1')
    split=len(data['train'])*9//10
    return data['train'][:split],{'cal':data['train'][split:],'valid':data['valid'],'test':data['test']}

def lookup(K,V,x):
    idx=np.minimum(np.searchsorted(K,x),len(K)-1)
    return np.where(K[idx]==x,V[idx],0)

def query_update(v,w,key,edges,count,ctx,total,arity,mask=True):
    # Unknown contexts give exactly the previous probability for either expert.
    h=key>>8
    i=np.minimum(np.searchsorted(ctx,h),len(ctx)-1)
    known=(ctx[i]==h)&mask
    n=np.where(known,total[i],0)
    m=np.where(known,arity[i],0)
    c=np.where(known,lookup(edges,count,key),0)
    assert np.all((c<=n)&(m<=n))
    v[:]=(c+8*v)/(n+8)
    w[:]=(c+np.maximum(m,1)*w)/(n+np.maximum(m,1))
    return n,m,c

def byte_bin(i):
    b=bytes([i])
    return 0 if i==32 else 1 if i in (10,13) else 2 if b.isalpha() else 3 if b.isdigit() else 4 if chr(i) in string.punctuation else 5

def build(train,pieces,layers=None):
    obs=[]; target=[]; parts={}; start=0; sample=[]
    for k,d in pieces.items():
        n=(len(d)-1)//64
        parts[k]=slice(start,start+n)
        chunk=np.array_split(start+np.arange(n),40)
        # All 64 positions of the first block in every contiguous region.
        sample.append((64*np.array([a[0] for a in chunk])[:,None]+np.arange(64)).ravel())
        start+=n
        obs.append(d[:64*n].reshape(n,64))
        target.append(d[1:64*n+1].reshape(n,64))
    O=np.concatenate(obs); T=np.concatenate(target); sample=np.concatenate(sample)
    assert np.array_equal(O[:,1:],T[:,:-1])
    bucket=np.array([byte_bin(i) for i in range(256)],'u1')[O]
    E=np.empty(O.shape+(5,))
    full=np.empty((len(sample),256,5))
    un=np.bincount(train,minlength=256)
    U=(un+.5)/(len(train)+128)
    v=U[T]; w=v.copy()
    if layers is not None:
        layers['base']={name:v[sl].ravel().copy() for name,sl in parts.items()}
        layers['levels']={name:[] for name in parts}
    F=np.tile(U,(len(sample),1)); W=F.copy()
    src=train.astype(np.int64); q=T.astype(np.int64)
    confidence=np.full_like(bucket,255)
    audit={'pins':PINS,'train_bytes':len(train),'train_byte_types':int(np.count_nonzero(un)),
      'unseen_in_prefix':{k:int((un[T[s]]==0).sum()) for k,s in parts.items()},
      'windows':{k:s.stop-s.start for k,s in parts.items()},
      'bytes_ignored':{k:(len(d)-1)%64 for k,d in pieces.items()},'orders':{}}
    for k in range(1,5):
        # One partition per history length. Symbol occupies the low eight bits.
        src[k:] |= train[:-k].astype(np.int64)<<(8*k)
        edges,count=np.unique(src[k:],return_counts=True)
        h=edges>>8
        start=np.r_[0,np.flatnonzero(np.diff(h))+1]
        ctx=h[start]; total=np.add.reduceat(count,start)
        arity=np.diff(np.r_[start,len(edges)])
        assert int(total.sum())==len(train)-k and 1<=min(arity)<=max(arity)<=256
        audit['orders'][k]={'contexts':len(ctx),'edges':len(edges),'observations':int(total.sum())}
        ix=np.s_[:,k-1:]
        q[ix]|=O[:,:65-k].astype(np.int64)<<(8*k)
        n,m,c=query_update(v[ix],w[ix],q[ix],edges,count,ctx,total,arity)
        if layers is not None:
            # Integer binning is exact at dyadic thresholds, including N=T=1.
            empirical=np.zeros(O.shape)
            empirical[ix]=c/np.maximum(n,1)
            factor=np.zeros(O.shape)
            factor[ix]=2*m/np.maximum(n+m,1)
            label=np.zeros(O.shape,dtype='u1')
            label[ix]=np.searchsorted(2**np.arange(1,8),n//np.maximum(m,1),side='right')+8*(m==1)
            assert (factor<=1).all() and label.max()<16
            for name,sl in parts.items():
                layers['levels'][name].append((empirical[sl].ravel(),factor[sl].ravel(),label[sl].ravel()))
        # Secondary context-frequency partition, using the longest available suffix.
        hbin=np.select([n<=1,n<=4,n<=16,n<=64,m==1],[0,1,2,3,4],default=5)
        confidence[ix]=hbin
        allkeys=(q.ravel()[sample,None]&~255)|np.arange(256)
        query_update(F,W,allkeys,edges,count,ctx,total,arity,sample[:,None]%64>=k-1)
        if k>=2: E[:,:,k-2]=v; full[:,:,k-2]=F
        if k>=3: E[:,:,k]=w; full[:,:,k]=W
        print('order',k,audit['orders'][k],flush=True)
    assert np.all((E>0)&(E<=1)) and np.all((full>0)&(full<=1))
    assert np.max(confidence)<=5
    err=np.max(abs(full.sum(axis=1)-1))
    z=full[np.arange(len(sample)),T.ravel()[sample]]
    assert np.array_equal(z,E.reshape(-1,5)[sample]) and err<1e-13
    audit.update(alphabet=256,sampled_histories=len(sample),max_distribution_mass_error=float(err),
                 min_target_probability=float(E.min()),max_target_probability=float(E.max()))
    return {k:(E[s],bucket[s],confidence[s]) for k,s in parts.items()},audit

