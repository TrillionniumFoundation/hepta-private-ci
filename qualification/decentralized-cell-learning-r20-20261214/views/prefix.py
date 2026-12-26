"""Pinned public simulations. No dialogue, vocabulary or individual vector leaves memory."""
import os,sys,hashlib,gzip,json,re,argparse
from pathlib import Path
for v in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[v]='1'
sys.dont_write_bytecode=True
import numpy as np
from collections import Counter
from functools import lru_cache
from scipy.sparse import csr_matrix

HERE=Path(__file__).resolve().parent
R13=HERE.parents[1]/'decentralized-cell-learning-r13-20261212'
if not R13.exists():R13=HERE.parent/'r13'
ORG=R13/'organic'
def sha(v):return hashlib.sha256(v).hexdigest()
for f,h in {
    R13/'wsp/dynamic.py':'3530e84feaee20515beb952f07db5944ecb7a29fb5d661821e238b9ebef780f8',
    ORG/'archive.json':'a9671b744c966945f7257b745ebe2150a68ef5413f4da034996a0c12c172db3a',
    ORG/'gold.json.gz':'02319e95ceb75323a9723b1cc15cab3cbaa33883255fd4d4f7f647c337e79828',
    ORG/'split.json.gz':'f5b262b35052ff4433d4b75863e1a54d0d67acb1b6743a77ed305ece504d9283',
    HERE/'design.md':'32483a9621d69c8058a320e8b79e3845b66b675ab85e45d15852f37ce3e029bd',
}.items():
    assert sha(f.read_bytes())==h,f.name
sys.path.insert(0,str(R13/'wsp'))
import dynamic as d
N=len(d.y)
meta=json.loads((ORG/'archive.json').read_bytes())
TEACHERS=sorted(meta['sources'])
DOMAINS=meta['domains']
TOOLS=['']+sorted(meta['tools'])
assert len(TOOLS)==27
SOURCE_FOLD=d.source*5+d.fold
alias=np.unique(d.X,axis=0,return_inverse=True)[1].ravel()
DOMAIN=np.full(N,-1,dtype=int)

def tokenize(text):
    """Conservative normalization for matching. This is not a privacy transform."""
    text=re.sub(r'[\w.+-]+@[\w.-]+',' _email_ ',text.lower())
    text=re.sub(r'[\w-]*\d[\w-]*',' _number_ ',text)
    return tuple(re.findall(r"[a-z_]+(?:'[a-z]+)?|[?!]",text)) or ('_empty_',)

def counts(tokens):
    v=Counter(tokens)
    v.update(a+' '+b for a,b in zip(tokens,tokens[1:]))
    return v

def observe(messages):
    """Emit a frozen feature view at each user event before consuming the next event."""
    tokens=[]
    old=Counter()
    for m in messages:
        if m['role']=='user':
            curr=tokenize(m['content'])
            bag=counts(curr)
            yield curr,tuple(tokens),bag,old.copy()
            old.update(bag)
            tokens.append(curr)

def expected(messages):
    """Offline audit only. A user message with no assistant turn is outside R13."""
    turns=[]
    for m in messages:
        if m['role']=='user':
            turns.append([])
        if m['role']=='assistant' and turns:
            turns[-1].append([c['name'] for c in m.get('tool_calls') or []])
    return [sum(turns_after_user,[]) if turns_after_user else None for turns_after_user in turns]

def ids(values):
    index={}
    return np.asarray([index.setdefault(v,len(index))for v in values],dtype=np.int32)

@lru_cache(maxsize=131072)
def code(word):
    n=int.from_bytes(hashlib.sha256(word.encode()).digest()[:2],'little')
    return (n%512,1 if n&512 else -1)

def sign_count(bag):
    x=np.zeros(512,np.int32)
    for t,n in bag.items():
        j,s=code(t);x[j]+=s*n
    return x

def norm(x,a):
    return x*(a/np.maximum(1,np.linalg.norm(x,axis=1)))[:,None]

def canonical(x):
    den=np.maximum(1,np.gcd.reduce(abs(x),axis=1))
    return ids(row.tobytes() for row in x//den[:,None])

class Corpus:
    def __init__(self,tau):
        with gzip.open(ORG/'gold.json.gz')as f:gold=json.load(f)
        with gzip.open(ORG/'split.json.gz')as f:split=json.load(f)
        current=[];history=[];now=[];past=[]
        h=0;excluded=0;calls=0
        task={};inv={};episode=set()
        for key,info in sorted(meta['archives'].items()):
            name,teacher=key.split('_')
            raw=(tau/info['path']).read_bytes()
            assert sha(raw)==info['sha256'],key
            sims=json.loads(raw)['simulations']
            assert len(sims)==info['counts']['episodes']
            for sim in sims:
                dom,src,acct,tid,uid,start,n,k=split[h];h+=1
                assert (dom,src)==(name,teacher) and n>0 and start==len(current)
                t=(dom,sim['task_id'])
                assert task.setdefault(t,tid)==tid and inv.setdefault(tid,t)==t and uid not in episode
                episode.add(uid)
                block=slice(start,start+n)
                DOMAIN[block]=DOMAINS.index(dom)
                assert (d.source[block]==TEACHERS.index(src)).all() and (d.fold[block]==k).all()
                messages=sim['messages']
                for view,ans in zip(observe(messages),expected(messages),strict=True):
                    if ans is None:
                        excluded+=1;continue
                    j=len(now)
                    assert [a[0]for a in gold[j]]==ans
                    assert TOOLS[d.y[j]]==(ans[0]if ans else '')
                    calls+=len(ans)
                    a,b,c,e=view
                    current.append(a);history.append(b);now.append(c);past.append(e)
                assert start+n==len(now)
        assert len(current)==N==15607 and h==len(split)==2624 and calls==19699
        assert len(task)==164 and np.bincount(DOMAIN).tolist()==[4358,11249]
        assert not np.intersect1d(d.owner[DOMAIN==0],d.owner[DOMAIN==1]).size
        self.now=now;self.past=past
        x=np.stack([sign_count(b)for b in now]);z=np.stack([sign_count(b)for b in past])
        self.masks=[(ids(current),np.ones(N,bool)),(ids(history),np.array(list(map(bool,history)))),
                    (canonical(x),np.ones(N,bool)),(canonical(z),np.any(z,axis=1))]
        assert np.all(self.masks[1][1]==self.masks[3][1])
        self.B=np.column_stack((norm(x,2.),norm(z,1.3)))
        self.audit=dict(archives=8,episodes=h,rows=N,excluded_no_reply=excluded,
                        tasks=len(task),calls=calls,owners=len(set(d.owner)),unique_61=len(np.unique(alias)),
                        distinct_nonempty_keys=[len(np.unique(v[use]))for v,use in self.masks])
        self.lexical_setup()

    def lexical_setup(self):
        # Temporary term ids carry no corpus weights. Only the outer training fold ranks terms.
        tokens=sorted(set().union(*(b.keys()for b in self.now+self.past)))
        index={w:i for i,w in enumerate(tokens)}
        self.unigram=np.array([' ' not in w for w in tokens])
        def matrix(bags):
            ptr=[0];columns=[];data=[]
            for b in bags:
                for w,n in b.items():
                    columns.append(index[w]);data.append(n)
                ptr.append(len(data))
            return csr_matrix((data,columns,ptr),shape=(N,len(tokens)),dtype=float)
        self.by_word=[matrix(bags) for bags in (self.now,self.past)]

    def lexical(self,tr):
        freq=np.asarray(((self.by_word[0][tr]+self.by_word[1][tr])>0).sum(axis=0)).ravel()
        chosen=[]
        for mask,k in ((self.unigram,384),(~self.unigram,128)):
            ids=np.flatnonzero(mask&(freq>0))
            assert len(ids)>=k
            chosen.extend(ids[np.argsort(-freq[ids],kind='stable')[:k]])
        return np.column_stack([norm(x[:,chosen].toarray(),a)for x,a in zip(self.by_word,(2,1.3))])

    def splits(self):
        for f,blocks,te in d.splits(True):
            tr=np.sort(np.concatenate(blocks))
            assert np.array_equal(te,np.flatnonzero(SOURCE_FOLD==f))
            for mode in ('reference','purge'):
                if mode=='purge':
                    for values,valid in self.masks:
                        tr=tr[~valid[tr]|~np.isin(values[tr],values[te[valid[te]]])]
                        assert not np.intersect1d(values[tr[valid[tr]]],values[te[valid[te]]]).size
                for v in d.owner,d.source,d.prefix,alias:
                    assert not np.intersect1d(v[tr],v[te]).size
                yield mode,f,tr,te

if __name__=='__main__':
    c=Corpus(Path(sys.argv[1]))
    print(c.audit)
    per={k:[]for k in ('reference','purge')}
    for k,f,tr,te in c.splits():
        per[k].append(len(tr))
    print(per)
