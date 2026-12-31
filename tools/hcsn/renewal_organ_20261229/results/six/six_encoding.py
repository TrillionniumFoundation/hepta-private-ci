"""Whole utterance extraction. Observation ports contain only the current clip."""
import numpy as np
from grid_stem import run,front
from six_wave import encoded
# Physical feature scales in log-power and frequency units, independent of identities and labels.
CENTER=np.array([0.]*24+[-2.,2.,1.5,-2.,0.,0.,0.])
SCALE=np.array([4.]*24+[5.,3.,2.,2.,4.,4.,4.])
MODES=('ordinary','context','level','motion','reset')
def matrix(core,f,lens,modes):
    if not set(modes)<=set(MODES) or f.ndim!=3 or f.shape[-1]!=31 or f.dtype!=np.dtype('<i2'):
        raise ValueError('Q9 speech features')
    n,t,_=f.shape
    if len(lens)!=n or min(lens)<1 or max(lens)>t:raise ValueError('bad lengths')
    raw=encoded(f)
    port=front(raw,CENTER,SCALE)
    y=port[:,:,1:]
    u=np.arange(t)[None,:]
    def shift(x,lag):return x[np.arange(n)[:,None],np.clip(u+lag,0,lens[:,None]-1)]
    def lag(i):return shift(y,i)
    # Local symmetric derivatives. Endpoints extended only from this same clip.
    d=2*(lag(2)-lag(-2))+(lag(1)-lag(-1))
    acc=shift(d,2)-shift(d,-2)
    features=[raw,y,d,acc]
    def finish(*extra):return np.concatenate([*features,*extra],axis=2).astype('<f4')
    if 'ordinary' in modes:yield 'ordinary',finish(lag(-6))
    if 'context' in modes:yield 'context',finish(lag(-6)+lag(6))
    for clear in (False,True):
        sub=set(modes)&({'reset'} if clear else {'level','motion'})
        if not sub:continue
        h=run(core,port,np.full((n,t),.01),clear=clear)
        # Exclude the exact linear skip from the extra hidden channels.
        r=h[:,:,:27]-(port@core['input_projection.weight'][:27].T+core['input_projection.bias'][:27])
        for m in sorted(sub):
            yield m,finish(r-shift(r,-1)if m=='motion'else r,h[:,:,64:])

def batches(frames,offset,choose=None,limit=192):
    if offset[0]!=0 or offset[-1]!=len(frames) or np.any(np.diff(offset)<0):raise ValueError('offset')
    lengths=np.diff(offset)
    ok=lengths>0
    if choose is not None:ok=ok&choose
    order=np.flatnonzero(ok)
    order=order[np.argsort(lengths[order],kind='stable')]
    for k in range(0,len(order),limit):
        ids=order[k:k+limit]
        lens=lengths[ids]
        pos=np.arange(lens.max())[None,:]
        ix=offset[ids,None]+np.minimum(pos,lens[:,None]-1)
        yield ids,lens,ix,pos<lens[:,None]
def bank(core,frames,offset,modes):
    tables={name:np.empty((len(frames),155),dtype='<f4')for name in modes}
    for ids,lens,ix,keep in batches(frames,offset):
        for key,x in matrix(core,frames[ix],lens,modes):tables[key][ix[keep]]=x[keep]
    return tables
