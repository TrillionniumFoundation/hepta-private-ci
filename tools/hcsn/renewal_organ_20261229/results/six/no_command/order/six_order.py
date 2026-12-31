"""Relative ordered speech evidence against fixed counterfactuals, per utterance."""
import sys,hashlib,json
from pathlib import Path
import numpy as np
import six_front as front
ROOT=Path(__file__).resolve().parent
PINS='11765e4eb06b18d2a2e50b14079264de2b3d8b4d89c6eb5795a43d7231710b18'


def digest(b):return hashlib.sha256(b).hexdigest()


def load(src):
    """src contains six32judge1, six32heads1 and the pinned stem. No recordings."""
    src=Path(src).resolve()
    pins=(ROOT/'six_sources.json').read_bytes()
    if digest(pins)!=PINS:raise ValueError('identity manifest')
    for rel,expected in json.loads(pins).items():
        if rel.startswith('six32duration1/') or rel.endswith(('ediff4.npz','hdiff0.npz')):continue
        if digest((src/rel).read_bytes())!=expected:raise ValueError('identity '+rel)
    if digest(Path(front.__file__).read_bytes())!='5da5a3332d7c9874dbe55176ca29d8a77f23ef2558b8a0d5ab1809b452ca2e39':
        raise ValueError('front identity')
    sys.path.insert(0,str(src/'six32judge1'))
    import grid_stem,six_child,six_writes
    parent=grid_stem.load_core(src/grid_stem.ARTIFACT)
    code=six_child.write(parent).encode()
    if digest(code)!=six_writes.STEM:raise ValueError('child identity')
    child=six_child.read(parent,code)
    p=src/'six32heads1'
    rec=json.loads((p/'readouts.json').read_bytes())
    w=six_writes.reopen(p/'hdiff4.npz',rec['heads']['hdiff4'])
    return child,w


def _path(e,lens,w,order=(0,1,2,3,4,5)):
    """Score-only copy of the original Viterbi, optionally permuting the six slots."""
    from six_states import BASE,SIZES
    n,t,W,h=e.shape
    s=np.repeat(np.argsort(order),SIZES)
    advance=np.log(w['leave'])[None,:,None]
    stay=np.log1p(-w['leave'])[None,:,None]
    yes,stop=np.log(w['gaps'])
    no,keep=np.log1p(-w['gaps'])
    F=np.full((n,W,h),-np.inf)
    gap=np.full((n,7),-np.inf)
    cut=gap.copy()
    cut[:,0]=0.
    end=np.full(n,-np.inf)
    left=np.empty_like(F)
    for j in range(t):
        ready=np.maximum(cut+no,gap+stop)
        gap=np.maximum(cut+yes,gap+keep)
        left[:,:,0]=ready[:,s]
        left[:,:,1:]=F[:,:,:-1]+advance
        F=np.maximum(F+stay,left)+e[:,j]
        cut[:,0]=-np.inf
        terminal=F[:,:,-1]+advance[:,:,0]
        cut[:,1:]=np.maximum.reduceat(terminal,BASE,axis=1)[:,order]
        finished=lens==j+1
        if finished.any():end[finished]=np.maximum(cut[:,-1]+no[-1],gap[:,-1]+stop[-1])[finished]
    return end


def _scores(w,z,lens):
    from six_curve import calc,project
    from six_viterbi import search
    from six_states import BASE,SIZES
    n,t,_=z.shape
    raw=calc(w['emit'],z)+calc(w['curve'],project(z,w))
    e=(.35*raw).reshape(n,t,51,9)
    _,f=search(e,lens,w['leave'],w['gaps'])
    forward=_path(e,lens,w)
    if not np.array_equal(f,forward):raise ValueError('path discrepancy')
    rows=np.arange(n)[:,None]
    k=np.arange(t)[None,:]
    live=k<lens[:,None]
    rev=e[rows,np.clip(lens[:,None]-1-k,0,None)]
    counter=z[rows,np.clip(lens[:,None]-1-k,0,None)].copy()
    counter[:,:,62:93]*=-1
    counter[:,:,155:186]*=-1
    e2=.35*(calc(w['emit'],counter)+calc(w['curve'],project(counter,w)))
    back_cap=np.maximum(lens,(np.maximum(0.,e2.max(2))*live).sum(1))
    back_score=_path(e2.reshape(n,t,51,9),lens,w)
    backwards=_path(rev,lens,w)
    crossed=_path(e,lens,w,(3,5,4,2,0,1))
    phase=(k+lens[:,None]//2)%lens[:,None]
    rotate=_path(e[rows,phase],lens,w)
    # Unrestricted best single state at each frame, with silence at score zero.
    logits=raw*.35
    strongest=np.maximum(0.,logits.max(2))
    cap=np.maximum(lens,(strongest*live).sum(1))
    # Independent time evidence. Local legal substate competes against other slots.
    slot=np.maximum.reduceat(e.max(3),BASE,axis=2)
    v=slot.argmax(2)
    cred=(strongest>.5)&live
    # Simple relative time priors, equal durations. Do not use alignment.
    centers=(np.arange(6)+.5)/6.
    t0=np.argmax(cred,axis=1)
    t1=t-1-np.argmax(cred[:,::-1],axis=1)
    tau=(k-t0[:,None])/np.maximum(1,t1-t0)[:,None]
    weight=cred.astype(float)/np.maximum(1,cred.sum(1))[:,None]
    drift=((2*centers[v]-1)*(2*tau-1)*weight).sum(1)
    # Remove overall energy and limit isolated large scores. Slot weights are maxima.
    u=np.exp(np.clip(slot-np.max(slot,axis=2,keepdims=True),-40.,0.))
    u=u/u.sum(2,keepdims=True)
    agree=(u*np.exp(-.5*((tau[:,:,None]-centers)/.14)**2)).sum(2)
    local=(agree*weight).sum(1)
    fill=((slot.argmax(2)[:,:,None]==np.arange(6)) & cred[:,:,None]).sum(1)
    support=np.sum(fill>=4,axis=1)
    return dict(score=f/lens,ratio=f/cap,reverse=(f-backwards)/cap,
        crossed=(f-crossed)/cap,rotate=(f-rotate)/cap,
        order=(f-np.maximum.reduce((backwards,crossed,rotate)))/cap,
        drift=drift,local=local,support=support.astype(float),arrow=f/cap-back_score/back_cap)


def score_batch(model,frames,offset):
    """Return NumPy columns for concatenated Q9 frames with N+1 offsets."""
    child,w=model
    from six_field import expand
    from six_encoding import batches
    x,o=np.asarray(frames),np.asarray(offset)
    if x.ndim!=2 or x.dtype!=np.dtype('<i2')or x.shape[1]!=31:raise ValueError('Q9')
    if o.ndim!=1 or not len(o)or o.dtype.kind not in 'iu' or o[0]!=0 or o[-1]!=len(x) or np.any(o[1:]<o[:-1]):
        raise ValueError('offset')
    o=o.astype(np.int64)
    n=len(o)-1
    r={key:np.zeros(n)for key in ('score','ratio','reverse','crossed','rotate','order','drift','local','support','arrow')}
    r['physical']=np.array([front.accept_frames(x[a:b])for a,b in zip(o,o[1:])],dtype=bool)
    r['valid']=(np.diff(o)>=54)&(np.diff(o)<=1001)
    for i in np.flatnonzero(r['valid']):
        q=x[o[i]:o[i+1],24:28]
        r['valid'][i]=not np.any((q[:,1]<0)|(q[:,1]>6144)|(q[:,2]<0)|(q[:,2]>4096)|(q[:,3]>1))
    if not r['valid'].any():return _decision(r)
    for ids,lens,ix,live in batches(x,o,r['valid'],limit=12):
        # Ensure bounded memory even if the caller supplies thousands of rows.
        flat=x[ix[live]]
        ends=np.cumsum(np.r_[0,lens])
        data=expand(child,flat,ends,('hdiff',))['hdiff']
        indexes=ends[:-1,None]+np.minimum(np.arange(ix.shape[1])[None,:],lens[:,None]-1)
        vals=_scores(w,data[indexes],lens)
        for k,v in vals.items():r[k][ids]=v
    return _decision(r)


def _decision(r):
    """Integer-weight gates on dimensionless evidence. No session history or external labels."""
    a=r['arrow']; o=r['order']; fit=r['ratio']; drift=r['drift']; rev=r['reverse']
    r['evidence']=2*(fit-.65)+4*o+2*a+drift+rev-.15
    support=r['valid']&(r['support']>=5)
    r['broad']=support&(a>0)&(o>0)&(r['evidence']>=.36)
    r['pass']=support&(fit>=.67)&(a>=.02)&(o>=.025)&(r['evidence']>=.64)
    r['physical_combo']=r['pass']&r['physical']
    r['no_arrow']=support&(fit>=.67)&(o>=.025)&(r['evidence']-2*a>=.64)
    r['no_order']=support&(fit>=.67)&(a>=.02)&(r['evidence']-4*o>=.64)
    return r


def score_frames(model,frames):
    """Single Q9 sequence. Returns scalar metrics, decision under key 'pass'."""
    f=np.asarray(frames)
    if f.ndim!=2:raise ValueError('Q9')
    return {k:v[0].item()for k,v in score_batch(model,f,np.array([0,len(f)])).items()}


def score_wave(model,x,hz=16000):
    """Single normalized float or PCM16 clip, including stronger amplitude-sensitive veto."""
    y=front.mono(x,hz)
    f=front._features(y)
    r=score_frames(model,f)
    r['raw_physical']=all(front.wave_report(y,f=f).values())
    r['raw_candidate']=r['pass']and r['raw_physical']
    return r


def accept_frames(model,frames):
    try:return score_frames(model,frames)['pass']
    except (ValueError,TypeError,OverflowError):return False


def accept_wave(model,x,hz=16000):
    try:return score_wave(model,x,hz)['raw_candidate']
    except (ValueError,TypeError,OverflowError):return False
