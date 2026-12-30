"""Frozen CF gate for a single observation, one continuous flow and no evaluation data."""
import hashlib
import numpy as np
if __package__:
    from . import head as H
else:
    import head as H

RELEASE='7ab5e0f7e525162afa7e7aabbfc4ddd4dae9501338be8d158f800704cbac5255'

def snapshot(n=10,path=None):
    model=H.load(path)
    if hashlib.sha256(model.binary()).hexdigest()!=RELEASE:
        raise ValueError('wrong release')
    return model.prefix(n)

def score(item,model):
    """Return signed Q40, or None if upstream has no candidate."""
    if item is None:return None
    if model.mode!='continuous':raise ValueError('wrong sensor')
    a,h,t,s,g=H.observation(item)
    x=model.coarse(h,t)
    logit=model.origin(a,x)
    rows=[w for addr,w in model.patches if addr==a]
    if not rows:return logit
    b,u,z,_=H.visible(H.run(s,tuple(H.T*d for d in g)))
    cue=H.quant(np.concatenate([4*(b-.375),2*(.75-u),4*(z-.375)]))
    if np.max(np.abs(cue))>2.5*H.Q:raise ValueError('sensor range')
    key=np.concatenate([x,cue])
    for w in rows:
        raw=int(w@key)
        logit+=max(raw-H.DEAD,0)-max(-raw-H.DEAD,0)
    return logit

def allow(item,model):
    s=score(item,model)
    return bool(s is not None and (s>0 or (s==0 and ((model.signs>>item[0])&1))))
