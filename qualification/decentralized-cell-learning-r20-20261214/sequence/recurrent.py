"""Free running continuation after a shared first prediction. No tool feedback."""
from train import *
from scipy.sparse import hstack

def history(step,prev,prev2,repeat,level):
    n=len(prev)
    ids=[step-1]
    size=L
    if level:
        ids.append(size+prev)
        size+=K
    if level>1:
        ids.extend((size+prev*K+prev2,size+K*K+prev*8+np.minimum(repeat-1,7)))
        size+=K*K+K*8
    return csr_matrix((np.ones(n*len(ids)),(np.tile(np.arange(n),len(ids)),np.concatenate(ids))),
                      shape=(n,size))

def continuations(seq,x,level):
    local,slot=np.where(seq>0)
    step=slot+1
    prev=seq[local,slot].astype(int)
    prev2=np.where(slot>0,seq[local,slot-1],0).astype(int)
    start=np.maximum.accumulate(np.where(prev!=prev2,np.arange(len(slot)),0))
    repeat=np.arange(len(slot))-start+1
    aux=history(step,prev,prev2,repeat,level)
    examples=hstack((csr_matrix(x[local]),aux),format='csr')
    y=np.pad(seq,((0,0),(0,1)))[local,step]
    return invmul(reg((examples.T@examples).toarray()),examples.T@np.eye(K)[y])

def decode(first,test,w,level,swap=False):
    n,m=test.shape
    fixed=test@w[:m]
    out=np.zeros((n,L),dtype='u1')
    out[:,0]=first
    runs=np.ones(n,dtype=int)
    for i in range(1,L):
        rows=np.flatnonzero(out[:,i-1])
        if not len(rows):break
        prev=out[rows,i-1].astype(int)
        prev2=out[rows,i-2].astype(int) if i>1 else np.zeros_like(prev)
        move=lambda a:np.where(a,1+a%(K-1),0) if swap else a
        aux=history(np.full(len(rows),i),move(prev),move(prev2),runs[rows],level)
        nxt=(fixed[rows]+aux@w[m:]).argmax(1)
        out[rows,i]=nxt
        runs[rows]=np.where(nxt==prev,runs[rows]+1,1)
    return out

def paired(delta):
    _,ids=np.unique(d.owner,return_inverse=True)
    n=np.bincount(ids)
    totals=np.bincount(ids,weights=delta)
    draw=np.random.default_rng(20261214).integers(len(n),size=(10000,len(n)))
    pp=100*totals[draw].sum(1)/n[draw].sum(1)
    return dict(gained=int(sum(delta>0)),lost=int(sum(delta<0)),accounts=len(n),
                interval=np.quantile(pp,[.025,.975]).round(5).tolist())

def experiment(tau):
    starts=endpoints(tau)
    corpus=Corpus(tau)
    truth=labels()
    code=pad(truth)
    fresh=np.zeros(N,dtype=bool)
    bank={}
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr,trail,b=converge(corpus,starts,isolate(corpus,starts,tr,te),te)
        assert trail==json.loads((D.parent/'views/words.json').read_bytes())['sizes'][f]
        known={truth[i] for i in tr}
        fresh[te]=[truth[i] not in known for i in te]
        for bit in (0,1):
            pick=tr[d.X[tr,47]==bit]
            r=te[d.X[te,47]==bit]
            _,feat,test=list(features(pick,r,b))[-1]
            first=(test@invmul(reg(feat.T@feat),feat.T@d.Y[pick])).argmax(1)
            for level in range(3):
                w=continuations(code[pick],feat,level)
                for swap in ([False,True] if level else [False]):
                    key=['context','previous','pair'][level]+('_swap' if swap else '')
                    pred=decode(first,test,w,level,swap)
                    result=bank.setdefault(key,np.full_like(code,255))
                    assert np.all(result[r]==255)
                    result[r]=pred
        print(f,file=sys.stderr,flush=True)
    size=(code>0).sum(1)
    metrics={}
    hits={k:np.all(v==code,axis=1).astype(int) for k,v in bank.items()}
    for key,v in bank.items():
        assert (v<K).all() and (v[:,0]==d.y).sum()==11298 and np.all(np.diff((v>0).astype(int),axis=1)<=0)
        sent=(v>0).sum(1)
        hit=hits[key]
        metrics[key]=dict(exact=int(hit.sum()),multiple=int(hit[size>1].sum()),
             nonempty=int(hit[size>0].sum()),unseen=int(hit[fresh].sum()),
             unseen_multi=int(hit[fresh&(size>1)].sum()),cap=int(sum(sent==L)),
             prefix=int((np.cumprod(v==code,axis=1)*(code!=0)).sum()),
             tools=int(sent.sum()),vs_context=paired(hit-hits['context']),
             sha256=hashlib.sha256(v.tobytes()).hexdigest())
        if key+'_swap' in hits:metrics[key]['vs_swap']=paired(hit-hits[key+'_swap'])
    return metrics

if __name__=='__main__':
    print(json.dumps(experiment(Path(sys.argv[1])),sort_keys=True,indent=1))
