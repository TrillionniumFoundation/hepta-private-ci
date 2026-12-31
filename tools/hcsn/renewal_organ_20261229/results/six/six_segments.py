"""Development alignments for six-word estimation. Not imported by the waveform-only recognizer."""
from pathlib import Path
import numpy as np,json,collections
from grid_catalog import Catalog
TOKENS=('blps','bgrw','abiw','abcdefghijklmnopqrstuvxyz','123456789z','anps')
def grammar(s):
    return len(s)==6 and all(u in alphabet for u,alphabet in zip(s,TOKENS))
def positions(phones):
    t=0.;words=[];start=None
    for p in phones:
        u=p['phone'];a=p['offset'];b=a+p['duration']
        if not 0<=a<=b<=15 or a<t-.001:raise ValueError('duration')
        t=b
        if u in ('SIL_S','SIL'):continue
        q=u.split('_')[-1]
        if q in ('B','S'):
            if start is not None:raise ValueError('invalid start')
            start=a
        elif q not in ('I','E')or start is None:raise ValueError('missing start')
        if q in ('S','E'):
            words.append((start,b));start=None
    if start is not None or len(words)!=6:raise ValueError('segments')
    return np.array(words)
def clips(src,rejects):
    tab=Catalog(src,'dev',False)
    try:
        for (who,p,y),flag,info in tab.cases():
            if info is None:rejects[flag]+=1;continue
            k=info[0]
            if 'WRONG'in k:rejects['irregular_training']+=1;continue
            code=k.split('_')[2]
            if not grammar(code):rejects['grammar']+=1;continue
            data=tab.read(info)
            if data is None:rejects['waveform']+=1;continue
            words=positions(json.loads(tab.data('alignment',k))[k])
            if words[-1,1]>len(data[0])/16000+.001:rejects['tail']+=1;continue
            yield who,int(p=='l'),code,data[0],words
    finally:tab.close()
def inventory(src):
    rejects=collections.Counter();W=[];K=[];C=[];seconds=[]
    for k,p,c,x,w in clips(src,rejects):
        W.append(w);K.append(k);C.append(c);seconds.append(len(x)/16000.)
    a=np.asarray(W);s=np.asarray(seconds);r=np.array(K)%5
    def quant(x):return np.round(np.quantile(x,[0,.01,.05,.5,.95,.99,1],axis=0),5).tolist()
    p=np.array([[l.index(t)for l,t in zip(TOKENS,q)]for q in C])
    return dict(n=len(K),seconds=float(s.sum()),phrases=len(set(C)),failed=dict(rejects),
        starts=quant(a[:,:,0]),durations=quant(a[:,:,1]-a[:,:,0]),ends=quant(s-a[:,-1,1]),
        gaps=quant(a[:,1:,0]-a[:,:-1,1]),audio=quant(s),
        rarest=[[int(np.bincount(p[r!=j,i],minlength=len(l)).min())for i,l in enumerate(TOKENS)]for j in range(2,5)])
