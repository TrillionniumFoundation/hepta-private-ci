"""Within-window n-gram sufficient statistics, strict unequal-context corrections and scoring."""
from pathlib import Path
import json
import hashlib
import math
import numpy as np
from codec import ROOT, select_rows, encoded_table
from study import BATCH, T, SEED
TAUS=(8,32,128,512)
BUDGETS=(256*BATCH*T,1024*BATCH*T,8388608)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def partition(data,name):
    ref=read(ROOT.parent/'manifest.json')['partitions'][name]
    packed=(data/(name+'.bytes')).read_bytes()
    assert hashlib.sha256(packed).hexdigest()==ref['stream_sha256']
    arr=np.frombuffer(packed,dtype=np.uint8)
    return np.lib.stride_tricks.sliding_window_view(arr,T+1)[::T]


def addresses(block):
    cur=block[:,:-1].astype(np.int32);nxt=block[:,1:].astype(np.int32)
    prev=np.column_stack((np.full(len(cur),256,dtype=np.int32),cur[:,:-1]))
    return prev,cur,nxt


def collect(alltrain,targets):
    rng=np.random.default_rng(SEED);counts=np.zeros((257,256,256),np.uint32);h=hashlib.sha256()
    used=0;steps=0
    while used<targets:
        ix=rng.integers(0,len(alltrain),size=BATCH);h.update(ix.astype('<i8').tobytes());steps+=1
        p,c,y=addresses(alltrain[ix]);n=min(targets-used,BATCH*T)
        q=((p*256+c)*256+y).ravel()[:n]
        np.add.at(counts.reshape(-1),q,1);used+=n
    assert counts.sum(dtype=np.uint64)==targets
    return counts,h.hexdigest(),steps


def panel(stream):
    import torch
    ids=torch.linspace(0,len(stream)-1,512).round().long().numpy()
    return stream[ids]


def summaries(counts):
    pair_counts=counts.sum(2,dtype=np.int64)
    big=counts.sum(0,dtype=np.int64)
    cur=np.lexsort((np.arange(256),-big.sum(1)))[:96]
    prev=np.lexsort((np.arange(256),-pair_counts[:256].sum(1)))[:32]
    cmap=np.full(256,96,np.int16);cmap[cur]=np.arange(96)
    base=np.zeros((97,256),np.int64)
    np.add.at(base,cmap,big)
    base=(base+.5)/(base.sum(1,keepdims=True)+128.)
    big=(big+.5)/(big.sum(1,keepdims=True)+128.)
    return dict(cur=cur,prev=prev,base=base,big=big,pair_counts=pair_counts)


def fit_candidate(counts,archive,selector,tau):
    cur=archive['cur'];prev=archive['prev']
    subset=counts[prev[:,None],cur[None,:]].reshape(-1,256).astype(np.float64)
    ids=(prev[:,None]*256+cur[None,:]).ravel()
    base=np.tile(archive['base'][:96],(32,1))
    freq=subset.sum(1)
    q=(subset+tau*base)/(freq[:,None]+tau)
    relevance=freq if selector=='frequency' else freq*np.sum(q*np.log(q/base),axis=1)
    take=np.lexsort((ids,-relevance))[:128]
    return dict(cur=cur,prev=prev,base_logp=np.log(archive['base']),pair_ids=ids[take],pair_logp=np.log(q[take]))


def per_block(windows,ref=None,archive=None,counts=None,tau=None,kind='compiled'):
    all_loss=[]
    for start in range(0,len(windows),8192):
        p,c,y=addresses(windows[start:start+8192])
        if kind=='compiled':
            lp=encoded_table(ref)[select_rows(ref,p,c),y]
        elif kind=='pooled':
            keys=np.full(256,96,np.int16);keys[archive['cur']]=np.arange(96)
            lp=np.log(archive['base'][keys[c],y])
        elif kind=='bigram':lp=np.log(archive['big'][c,y])
        elif kind=='trigram':
            base=archive['big'][c,y]
            observed=counts[p,c,y];n=archive['pair_counts'][p,c]
            q=np.where(p==256,base,(observed+tau*base)/(n+tau))
            lp=np.log(q)
        else:raise ValueError(kind)
        all_loss.append(-lp.mean(1)/math.log(2))
    return np.concatenate(all_loss)
