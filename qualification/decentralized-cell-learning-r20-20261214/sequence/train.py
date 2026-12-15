"""Direct whole-sequence fitting and marginal composition, simulated tool IDs only."""
if not __debug__:raise RuntimeError('assertions required')
from pathlib import Path
import sys, hashlib, gzip, json
from collections import Counter, defaultdict
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'views'))
from words import d,TOOLS,ALL,N,ORG,np,isolate,endpoints,Corpus,converge,reg,invmul,selector
from scipy.sparse import csr_matrix

L=47
K=len(TOOLS)
def labels():
    with gzip.open(ORG/'gold.json.gz') as f:
        gold=json.load(f)
    return [tuple(TOOLS.index(a) for a,v in t) for t in gold]

def pad(v):
    assert all(len(row)<=L for row in v)
    return np.array([list(row)+[0]*(L-len(row)) for row in v],dtype='u1')

def features(train,test,lang):
    ids=d.choose(selector(train),256)
    a=d.feat(d.X[train],ids)
    x=d.feat(d.X[test],ids)
    b=lang[train,:512]
    z=lang[test,:512]
    yield 'state',a,x
    yield 'text',np.column_stack([np.ones(len(b)),b]),np.column_stack([np.ones(len(z)),z])
    yield 'joint',np.column_stack([a,b]),np.column_stack([x,z])

def suffix(t,first):
    out=np.zeros((K,L),dtype='u1')
    by_class=defaultdict(Counter)
    for y in t:
        if y:by_class[y[0]][y]+=1
    for k in range(1,K):
        c=by_class[k]
        seq=min(c,key=lambda s:(-c[s],s)) if c else (k,)
        out[k,:len(seq)]=seq
    return out[first]

def transition(seq):
    freq=np.zeros((K,K))
    for t in seq:
        for a,b in zip(t,t[1:]+(0,)):freq[a,b]+=1
    total=freq.sum(1,keepdims=True)
    return freq/np.maximum(1,total)

def generate(u,q,c,wrong=False):
    out=np.zeros((len(u),L),dtype='u1')
    out[:,0]=u[:,0].argmax(1)
    for h in range(1,L):
        idx=np.flatnonzero(out[:,h-1]>0)
        if not len(idx):break
        prev=out[idx,h-1]
        if wrong:prev=1+prev%(K-1)
        out[idx,h]=(u[idx,h]+c*q[prev]).argmax(1)
    return out

def run(tau):
    starts=endpoints(tau)
    corpus=Corpus(tau)
    truth=labels()
    code=pad(truth)
    assert K==27 and np.array_equal(code[:,0],d.y)
    bank={}
    observed=np.zeros(N,dtype=bool)
    fresh=np.zeros(N,dtype=bool)
    checks=0
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=isolate(corpus,starts,tr,te)
        tr,history,b=converge(corpus,starts,tr,te)
        assert history==json.loads((D.parent/'views/words.json').read_bytes())['sizes'][f]
        train=[truth[i] for i in tr]
        alphabet=sorted(set(train))
        ids={q:i for i,q in enumerate(alphabet)}
        seq=pad(alphabet)
        types=np.asarray([ids[v] for v in train])
        labels_coo=csr_matrix((np.ones(len(tr)),(np.arange(len(tr)),types)),shape=(len(tr),len(seq)))
        positions=np.arange(L)[None,:]*K+seq
        mapping=csr_matrix((np.ones(positions.size),(np.arange(len(seq)).repeat(L),positions.ravel())),
                           shape=(len(seq),L*K))
        q=transition(train)
        assert not observed[te].any()
        observed[te]=True
        fresh[te]=[truth[i] not in ids for i in te]
        def record(key,rows,p):
            if key not in bank:bank[key]=np.full(code.shape,255,dtype='u1')
            assert np.all(bank[key][rows]==255)
            bank[key][rows]=p
        for tag in (0,1):
            pick=np.flatnonzero(d.X[tr,47]==tag)
            r=te[d.X[te,47]==tag]
            preds={}
            for label,feat,test in features(tr[pick],r,b):
                A=reg(feat.T@feat)
                T=labels_coo[pick].T@feat
                w=invmul(A,T.T)
                preds[label]=test@w
                ref=test@invmul(A,feat.T@d.Y[tr[pick]])
                assert np.max(abs(preds[label]@mapping[:,:K]-ref))<1e-8
                checks+=len(r)
            preds['average']=(preds['state']+preds['text'])/2
            for key,score in preds.items():
                u=(score@mapping).reshape(len(r),L,K)
                top=u[:,0].argmax(1)
                single=np.zeros((len(r),L),dtype='u1');single[:,0]=top
                record(key+'/first',r,single)
                record(key+'/suffix',r,suffix(train,top))
                record(key+'/atomic',r,seq[score.argmax(1)])
                record(key+'/position',r,generate(u,q,0))
                for c in (.35,1.):
                    for wrong in (False,True):
                        name=('swap' if wrong else 'next')+str(c)
                        record(key+'/'+name,r,generate(u,q,c,wrong))
        print(f,flush=True,file=sys.stderr)
    assert observed.all() and all((v<K).all() for v in bank.values())
    masks=(code>0).sum(1)
    result={}
    for method,v in bank.items():
        hit=np.all(v==code,axis=1)
        sent=(v>0).sum(1)
        common=np.cumprod(v==code,axis=1)*(code!=0)
        result[method]=dict(exact=int(hit.sum()),nonempty=int(hit[masks>0].sum()),
            multiple=int(hit[masks>1].sum()),unseen=int(hit[fresh].sum()),unseen_multiple=int(hit[fresh&(masks>1)].sum()),
            exact_first=int(sum(v[:,0]==d.y)),false_calls=int(sum((sent>0)&(masks==0))),
            tools=int(sent.sum()),prefix=int(common.sum()),sha=hashlib.sha256(v.tobytes()).hexdigest())
        if method.endswith('atomic'):assert not hit[fresh].any()
    ref=json.loads((D.parent/'views/words.json').read_bytes())['metrics']['all']
    for key,m in [('joint','joint_now'),('state','wsp'),('text','words_now'),('average','average_now')]:
        assert result[key+'/first']['exact_first']==ref[m]['hit']
    return dict(rows=len(code),tools=int(masks.sum()),multiple=int(sum(masks>1)),nonempty=int(sum(masks>0)),
        unseen=int(sum(fresh)),unseen_multiple=int(sum(fresh&(masks>1))),checks=checks,methods=result)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
