"""Causal joint positive and negative masses for a hand-set bank of switching probabilities."""
from pathlib import Path
import sys,json,base64
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_belief')]
from inputs import read,problem,sha,np,check
ARMS=('D','M','DM','DMR','manual')
def field():
    return np.array([(p,h) for p in (.6,.75,.9) for h in (0.,.02,.1,.3)],'<f8')

def observations(x):
    check(x.ndim==2 and np.isin(x,[-1,1]).all() and x.shape[1]>0)
    p,h=field().T
    plus=minus=np.full((len(x),12),1/24)
    for t in x.T:
        pr=(1-h)*plus+h*minus
        mr=(1-h)*minus+h*plus
        hi=np.where(t[:,None]>0,p,1-p)
        lo=np.where(t[:,None]>0,1-p,p)
        u=hi*pr
        v=lo*mr
        total=(u+v).sum(axis=1,keepdims=True)
        plus=u/total
        minus=v/total
    return plus+minus,plus-minus

def design(orig,belief,arm):
    a,d=belief
    check(np.isfinite(d).all() and np.min(a)>0 and np.max(abs(a.sum(axis=1)-1))<1e-12)
    m=d/a
    if arm=='D':extra=d
    elif arm=='M':extra=m
    elif arm=='DM':extra=np.column_stack([d,m])
    elif arm=='DMR':extra=np.column_stack([d,m,a*orig[:,0:1]])
    elif arm=='manual':
        extra=np.column_stack([orig[:,0]*a[:,::4].sum(axis=1),d[:,::4].sum(axis=1)])
    else:raise ValueError(arm)
    return np.column_stack((orig,extra))
def training(folder):
    rows,old,plans=read(folder)
    x=np.array([[{'+':1,'-':-1}[c] for c in r['observations']] for r in rows],dtype='i1')
    bank=observations(x)
    saved=np.array([r['scores']['unknown_bayes'] for r in rows])
    err=float(np.max(abs(bank[1].sum(axis=1)-saved)))
    check(err<=1e-10)
    tasks={}
    for name,v in old.items():
        p=problem(rows,v,plans[name],name)
        for arm in ARMS:
            h=design(p['H'][:,:24],bank,arm)
            rms=np.r_[p['rms'][:24],np.sqrt(np.maximum(np.mean(h[:,24:]**2,axis=0),1e-12))]
            before=np.pad(v,((0,0),(0,h.shape[1]-24)))
            tasks[name+'_'+arm]=dict(p,H=h,rms=rms,prior=before)
    return rows,plans,tasks,err

def data(x):
    b=x.tobytes()
    return dict(sha=sha(b),b64=base64.b64encode(b).decode('ascii'))
def get(record,dtype):
    b=base64.b64decode(record['b64'],validate=True)
    check(sha(b)==record['sha'])
    return np.frombuffer(b,dtype)
def prediction(h,field):
    z=h@field.astype(float).T
    return z[:,1]-z[:,0]
