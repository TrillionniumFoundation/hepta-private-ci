"""Can a fixed budget carry a coarse margin or a binary second-choice cue?"""
from learn import *

def votehead(scores):
    # In ties prefer the smaller index. Inference reads only two top logits.
    order=np.argsort(-scores,axis=2,kind='stable')[:,:,:2]
    z=np.take_along_axis(scores,order,axis=2)
    gap=z[:,:,0]-z[:,:,1]
    return order[:,:,0],order[:,:,1],gap

def encode(scores,flag):
    a,b,gap=votehead(scores)
    levels=4 if flag else 9
    q=np.minimum((gap*levels).astype(int),levels-1)
    word=a*levels+q
    if flag:word+=27*levels*(b==0)
    assert word.min()>=0 and word.max()<=255
    return word.astype('u1').tobytes()

def decode(msg,flag):
    x=np.frombuffer(msg,dtype='u1').astype(int).reshape(-1,3)
    levels=4 if flag else 9
    if x.max()>=(216 if flag else 243):
        raise ValueError
    second=x//(levels*27)
    a=(x//levels)%27
    m=(.5+x%levels)/levels
    return a,m,second

def tests():
    for flag in (False,True):
        limit=216 if flag else 243
        for w in range(256):
            try:
                a,m,s=decode(bytes([w]*3),flag)
            except ValueError:
                assert w>=limit
            else:
                assert w<limit
                k=4 if flag else 9
                assert (k*(a+27*s)+(m*k).astype(int)==w).all()

def score():
    tests()
    seen=np.zeros(len(y),int)
    pred={}
    for f,blocks,te in d.splits(True):
        outer=np.concatenate(blocks)
        split=(f%5+1)%5
        link=outer[d.fold[outer]==split]
        alias=np.unique(X,axis=0,return_inverse=True)[1]
        fit=outer[(d.fold[outer]!=split)&~np.isin(d.prefix[outer],d.prefix[link])&~np.isin(alias[outer],alias[link])]
        inputs=np.r_[link,te]
        k=len(link)
        sources=sorted(set(map(int,d.source[fit])))
        heads=np.stack([d.scores(d.rebuild(fit[d.source[fit]==s]),inputs) for s in sources],axis=1)
        seen[te]+=1
        def put(name,scores):
            pred.setdefault(name,np.zeros(len(y),'u1'))[te]=scores[k:].argmax(1)
        put('full',heads.mean(1))
        for flag in (False,True):
            tag='cue' if flag else 'gap'
            msg=encode(heads,flag)
            assert len(msg)==len(inputs)*3
            a,m,b=decode(msg,flag)
            primary=np.eye(27)[a]
            put('vote',primary.sum(1))
            weighted=primary*m[:,:,None]
            put(tag+'_sum',weighted.sum(axis=1))
            put(tag+'_plus',(primary+weighted).sum(axis=1))
            plain=design(a)
            flat=weighted.reshape(len(a),81)
            extra=flat if not flag else np.column_stack([flat,b,(primary*b[:,:,None]).reshape(len(a),81)])
            base=np.column_stack([plain,extra])
            def trained(name,z):
                put(name,z@ridge(z[:k],Y[link]))
            trained(tag+'_flat',base)
            pairs,_=select(plain[:k],a[:k],Y[link])
            same=expand(plain,pairs)
            trained('raw_graph',same)
            trained(tag+'_graph',np.column_stack([same,extra]))
            # Share readout parameters between sources. Slot order no longer matters.
            z=np.column_stack([np.ones(len(a)),primary.sum(1),weighted.sum(1)])
            if flag:z=np.column_stack([z,(primary*b[:,:,None]).sum(1)])
            trained(tag+'_shared',z)
            # An agreement feature is a sum of pairwise ANDs across all three sources.
            h=primary.sum(1)
            trained(tag+'_agree',np.column_stack([z,h*(h-1)/2]))
    assert (seen==1).all()
    original=json.loads((HERE/'results.json').read_text())['summary']
    for k,t in [('vote','vote'),('raw_graph','graph'),('full','scores')]:
        assert hashlib.sha256(pred[k].tobytes()).hexdigest()==original[t]['digest']
    _,idx=np.unique(d.owner,return_inverse=True)
    n=idx.max()+1
    boot=np.random.default_rng(12984).integers(0,n,size=(10000,n))
    denom=np.bincount(idx)[boot].sum(1)
    results={}
    for k,p in pred.items():
        v=(p==y)
        paired={}
        for ref in ('vote','raw_graph','full','gap_shared','cue_shared'):
            diff=v.astype(float)-(pred[ref]==y).astype(float)
            delta=np.bincount(idx,weights=diff)[boot].sum(1)/denom
            paired[ref]=[float(diff.mean()),*np.quantile(delta,[.025,.975]).tolist()]
        results[k]=dict(total=int(v.sum()),active=int((v&(y!=0)).sum()),extra=int(((p!=0)&(y==0)).sum()),
                        digest=hashlib.sha256(p.tobytes()).hexdigest(),paired=paired)
    return results

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(score(),sort_keys=True,indent=2))
