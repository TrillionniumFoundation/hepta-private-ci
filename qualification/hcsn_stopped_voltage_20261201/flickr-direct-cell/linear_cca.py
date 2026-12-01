"""Fixed regularized multi-view CCA on the exact authenticated Flickr8k input panel."""
import argparse
import ast
import base64
import hashlib
import io
import json
import lzma
import platform
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.linalg import eigh
from scipy.special import logsumexp

SEEDS=(1543,1559,1571)
PAIRS=(('it',0,2),('ti',2,0),('ia',0,1),('ai',1,0),('at',1,2),('ta',2,1))
SOURCE='1a3e7b76585206637fb3137ab241acb218bd2edac90a32a9f0f0f72ae78f0b32'
PANEL='612f98bcaf3a61ade11e2504cd0da1620e254e5ad7006d791cd153c37944a65d'
H=lambda b:hashlib.sha256(b).hexdigest()

def inputs(path):
    raw=path.read_bytes()
    if H(raw)!=SOURCE: raise ValueError("Panel carrier hash mismatch")
    encoded=[n.value for n in ast.walk(ast.parse(raw)) if isinstance(n,ast.Constant)
             and isinstance(n.value,(bytes,str)) and len(n.value)>50000]
    if len(encoded)!=1:raise ValueError("Ambiguous panel")
    with np.load(io.BytesIO(lzma.decompress(base64.b85decode(encoded[0]))),allow_pickle=False) as d:
        lengths=d['text_active_pairs']
        mask=np.arange(8)[None,:]<lengths[:,None]
        symbols=np.zeros((40000,8,7),dtype='u1')
        symbols[mask]=d['valid_text_symbols']
        bits=(symbols[...,None]>>np.arange(3,dtype='u1')&1).reshape(-1)
        fields=dict(image_codes=d['image_by_time'].T.copy(),image_centers=d['image_centers'],
                    speech_codes=d['speech_codes'],speech_centers=d['speech_centers'],
                    text_3bit=np.packbits(bits,bitorder='little'),text_active_pairs=lengths)
    buffer=io.BytesIO()
    np.savez_compressed(buffer,**fields)
    if H(buffer.getvalue())!=PANEL:raise ValueError('Decoded panel mismatch')
    views=[]
    for mod in ['image','speech']:
        v=fields[mod+'_centers'][fields[mod+'_codes']].astype(np.float32).reshape(-1,8,2,48).mean(2)
        views.append(v.reshape(len(v),-1).astype(np.float64))
    text=(symbols.astype(np.float32)*5/7-2.5)*mask[:,:,None]
    views.append(text.reshape(len(text),-1).astype(np.float64))
    return views

def fit(views,ids):
    st=perf_counter()
    centered=[]; whiten=[]; means=[]; scales=[]
    widths=[]
    for view,ii in zip(views,ids):
        v=view[ii]
        m=v.mean(0)
        scale=v.std(0).clip(1e-4)
        v=(v-m)/scale
        D,U=eigh(v.T@v/len(v))
        W=(U*(np.maximum(D,0)+max(1e-8,.1*D.mean()))**-.5)@U.T
        centered.append(v@W);whiten.append(W);means.append(m);scales.append(scale);widths.append(v.shape[1])
    z=np.concatenate(centered,axis=1)
    G=z.T@z/len(z)
    vals,cur=eigh(G,subset_by_index=(len(G)-16,len(G)-1))
    coef=[w@seg/s[:,None] for w,seg,s in zip(whiten,np.split(cur,np.cumsum(widths)[:-1],axis=0),scales)]
    return means,coef,perf_counter()-st

def rank(q,g,role,n):
    mult=max(len(q),len(g))//n
    # Rank of the best positive equals all strictly larger scores plus preceding ties.
    order=np.random.default_rng(93214+len(g)).permutation(len(g))
    gg=np.arange(len(g))[order][None,:]
    out=[]
    for start in range(0,len(q),128):
        ids=np.arange(start,min(start+128,len(q)))[:,None]
        scr=(q[start:start+len(ids)]@g.T)[:,order]
        target=ids==gg//mult if role in ('it','ia') else ids//mult==gg if role in ('ti','ai') else ids==gg
        best=np.max(np.where(target,scr,-np.inf),axis=1,keepdims=True)
        first=np.argmax(target&(scr==best),axis=1)
        ranks=1+(scr>best).sum(1)+((scr==best)&(np.arange(len(g))[None,:]<first[:,None])).sum(1)
        logits=scr/np.float32(.15)
        nll=logsumexp(logits,axis=1)-logsumexp(np.where(target,logits,-np.inf),axis=1)
        out.append(np.column_stack([ranks==1,ranks<=10,1./ranks,nll]))
    return np.concatenate(out).reshape(n,-1,4).mean(axis=1)

def score(views,means,coef):
    pics=np.arange(7000,8000)
    clips=np.arange(35000,40000)
    held=[]
    for v,m,U,i in zip(views,means,coef,[pics,clips,clips]):
        a=(v[i]-m)@U
        a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1e-12)
        held.append(a.astype(np.float32))
    return {r:rank(held[i],held[j],r,1000) for r,i,j in PAIRS}

def run(src,output):
    start=perf_counter(); views=inputs(src); decode=perf_counter()-start
    results=dict(source=SOURCE,panel=PANEL,numpy=np.__version__,platform=platform.platform(),
                 decode_s=decode,runs={},coef=sum(x.shape[1]*16 for x in views))
    for seed in (*SEEDS,'all'):
        if seed=='all':
            pic=np.repeat(np.arange(6000),5);clip=np.arange(30000)
        else:
            rng=np.random.default_rng(seed+10211);pic=rng.choice(6000,2048,replace=False);clip=5*pic+rng.integers(0,5,len(pic))
        m,w,seconds=fit(views,[pic,clip,clip]);tick=perf_counter();held=score(views,m,w)
        means={r:a.mean(0).tolist() for r,a in held.items()}
        path=output/f'held-{seed}.npz'; np.savez_compressed(path,**held)
        results['runs'][str(seed)]=dict(pairs=len(clip),ids_sha256=H(np.stack([pic,clip,clip]).tobytes()),
            fit_s=seconds,score_s=perf_counter()-tick,directions=means,
            aggregate=np.mean(list(means.values()),axis=0).tolist(),array_sha256=H(path.read_bytes()))
        print(seed,results['runs'][str(seed)]['aggregate'],flush=True)
    (output/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args();run(args.source,args.output)
