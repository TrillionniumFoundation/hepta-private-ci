"""Stop vs continue and conditional sequence assignment. Never look at later calls at inference."""
from recurrent import *
from scipy.linalg import cho_factor,cho_solve

def solve_group(feat,test,tails):
    options=[()]+sorted(set(tails)-{()})
    idx={v:i for i,v in enumerate(options)}
    y=csr_matrix((np.ones(len(feat)),(np.arange(len(feat)),[idx[k] for k in tails])),
                 shape=(len(feat),len(options)))
    if len(feat)<feat.shape[1]:
        fac=cho_factor(reg(feat@feat.T))
        score=(cho_solve(fac,feat@test.T).T@y)
    else:
        score=test@invmul(reg(feat.T@feat),(y.T@feat).T)
    stop=score[:,0]
    live=score[:,1:].sum(1)
    n=len(test)
    seq=pad(options)[:,:L-1]
    exact=seq[1+score[:,1:].argmax(1)] if len(options)>1 else seq[np.zeros(n,int)]
    peak=score[:,1:].max(1) if len(options)>1 else np.zeros(n)
    loc=seq+K*np.arange(L-1)[None,:]
    m=csr_matrix((np.ones(loc.size),(np.arange(len(seq)).repeat(L-1),loc.ravel())),
                 shape=(len(seq),(L-1)*K))
    # Conditional on continuing, prevent a second stop decision in slot one.
    u=(score[:,1:]@m[1:]).reshape(n,L-1,K)
    pos=u.argmax(2)
    pos[:,0]=u[:,0,1:].argmax(1)+1
    pos*=np.cumprod(pos>0,axis=1)
    outputs={'specific':(peak>stop,exact),'total':(live>stop,exact),
             'mix':(.75*peak+.25*live>stop,exact),'position':(live>stop,pos),
             'permuted':(peak>np.roll(stop,1),exact)}
    return {k:np.where(gate[:,None],z,0) if len(options)>1 else exact for k,(gate,z) in outputs.items()}

def count_ceiling(x,rows,truth):
    counts=defaultdict(Counter)
    for z,i in zip(x,rows):
        counts[z.tobytes()][truth[i]]+=1
    return np.array([len(counts),sum(max(y.values()) for y in counts.values()),
                     sum(len(y)>1 for y in counts.values())])

def fit(tau):
    starts=endpoints(tau)
    corpus=Corpus(tau)
    truth=labels()
    code=pad(truth)
    fresh=np.zeros(N,dtype=bool)
    done=np.zeros(N,dtype=bool)
    bank={k:np.zeros_like(code) for k in ['single','specific','total','mix','position','permuted']}
    ceilings=np.zeros(3,int)
    conditional=np.zeros((3,3),int)
    missing=0
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr,trail,b=converge(corpus,starts,isolate(corpus,starts,tr,te),te)
        assert trail==json.loads((D.parent/'views/words.json').read_bytes())['sizes'][f]
        known={truth[i] for i in tr}
        fresh[te]=[truth[i] not in known for i in te]
        assert not done[te].any()
        done[te]=True
        for bit in (0,1):
            pick=tr[d.X[tr,47]==bit]
            r=te[d.X[te,47]==bit]
            _,feat,test=list(features(pick,r,b))[-1]
            ceilings+=count_ceiling(test,r,truth)
            first=(test@invmul(reg(feat.T@feat),feat.T@d.Y[pick])).argmax(1)
            right=first==code[r,0]
            for k,ok in enumerate((right,right&(code[r,1]>0),right&fresh[r])):
                conditional[k]+=count_ceiling(test[ok],r[ok],truth)
            for z in bank.values():z[r,0]=first
            for j in range(1,K):
                use=np.flatnonzero(d.y[pick]==j)
                target=np.flatnonzero(first==j)
                if not len(target):continue
                if not len(use):
                    missing+=len(target)
                    continue
                results=solve_group(feat[use],test[target],[truth[i][1:] for i in pick[use]])
                for k,z in results.items():bank[k][r[target],1:]=z
        print(f,file=sys.stderr,flush=True)
    assert done.all()
    size=(code>0).sum(1)
    valid=bank['single'][:,0]==code[:,0]
    assert valid.sum()==11298
    hits={k:np.all(z==code,axis=1).astype(int) for k,z in bank.items()}
    assert sum(hits['single'])==8700
    methods={}
    for k,v in bank.items():
        assert (v<K).all() and np.all(np.diff((v>0).astype(int),axis=1)<=0)
        h=hits[k]
        methods[k]=dict(exact=int(h.sum()),multi=int(h[size>1].sum()),single=int(h[size==1].sum()),
              tools=int((v!=0).sum()),unseen=int(sum(h[fresh])),contrast=paired(h-hits['single']),
              prefix=int((np.cumprod(v==code,axis=1)*(code!=0)).sum()),sha=hashlib.sha256(v.tobytes()).hexdigest())
    return dict(conditional_bounds=conditional.tolist(),methods=methods,units=int(ceilings[0]),oracle=int(ceilings[1]),conflicts=int(ceilings[2]),
                multiple_first_right=int(sum(valid&(size>1))),unseen_first_right=int(sum(fresh&valid)),missing=missing,
                vs_permuted=paired(hits['specific']-hits['permuted']))

if __name__=='__main__':
    print(json.dumps(fit(Path(sys.argv[1])),sort_keys=True,indent=1))
