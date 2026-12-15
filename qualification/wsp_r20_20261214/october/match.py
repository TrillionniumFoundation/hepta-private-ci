"""Frozen 8/4/8 control comparison. Uses no model weights or inputs dated after October."""
from pathlib import Path
import hashlib,json,sys,os,datetime
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'utility'))
import checked,replay
import numpy as np

DATES=[j for j in range(5,31) if datetime.date(2026,10,j).weekday()<5]
ARMS=('direct','bp','reverse','wait','first','neg_first','call','put','no_first','no_reset',
      'no_belief','no_interaction','table','gross')
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(folder,day,key):
    path=folder/f'{day:02}.npz'
    with np.load(path,allow_pickle=False) as archive:
        p={n:archive[key+'_'+n] for n in ('t','ix','code','post','cost','pay','age')}
    t,idx=p['t'],p['ix']
    assert np.all(np.diff(t)==900000) and len(t)==dict(Y=40,W=8,X=8,Z=28,A=40)[key]
    assert np.all(np.asarray(t,dtype='datetime64[ms]').astype('datetime64[D]')==np.datetime64(f'2026-10-{day:02}'))
    assert len(idx)>0 and np.all(np.diff(idx)>0) and idx[0]>=0 and idx[-1]<len(t)
    assert np.isin(p['code'],np.arange(4)).all() and ((p['age']>=0)&(p['age']<=5000)).all()
    assert np.isfinite(p['post']).all() and np.isfinite(p['cost']).all() and min(p['cost'])>=0
    return p
def features(p,name):
    f=(2.*(p['code']%2)-1.)
    z=p['code']//2
    b=(p['post'][:,0]>.5).astype(float)
    if name=='table':
        return np.eye(8)[p['code'].astype(int)+4*b.astype(int)]
    if name=='no_first':f=np.ones_like(f)
    if name=='no_reset':z=np.zeros_like(f)
    if name=='no_belief':b=np.zeros_like(f)
    if name=='no_interaction':return np.c_[f,f*z,f*b]
    return np.c_[f,f*z,f*b,f*z*b]

def target(p,arm):
    gross,c=p['pay'][p['ix'],1,:].T
    assert np.array_equal(np.isnan(gross),np.isnan(c)) and not np.isinf(gross).any()
    if arm=='gross':return np.nan_to_num(gross,nan=0.)
    return np.nan_to_num(((gross-c-.1).clip(-4,4)-(-gross-c-.1).clip(-4,4))/2,nan=0.)

def fit(early,arm):
    if arm in ('wait','first','neg_first','call','put'):return None
    x=np.vstack([features(p,arm) for p in early])
    y=np.concatenate([target(p,arm) for p in early])
    h=x.T@x+16*np.eye(x.shape[1])
    if arm=='bp':
        # Full-batch gradient on the same squared residual, strong convexity >= 16.
        lr=1/np.linalg.eigvalsh(h)[-1]
        w=np.zeros(h.shape[0])
        for j in range(10000):
            grad=x.T@(x@w-y)+16*w
            if np.linalg.norm(grad,np.inf)<1.e-11:break
            w-=lr*grad
        else:raise ValueError('unconverged training')
        print('full_batch_steps',j,file=sys.stderr)
    else:w=np.linalg.solve(h,x.T@y)
    assert np.linalg.norm(h@w-x.T@y,np.inf)<1.e-10
    return -w if arm=='reverse' else w

def proposals(p,name,w):
    u=p['ix']
    signs={'wait':0.,'call':1.,'put':-1.}
    if name in signs:raw=np.full(len(u),signs[name])
    elif name in ('first','neg_first'):raw=(2.*(p['code']%2)-1.)*(1 if name=='first' else -1)
    else:raw=features(p,name)@w
    return np.sign(raw).astype(int),abs(raw)-p['cost']-.1

def apply(p,proposal,threshold):
    side,m=proposal
    act=np.zeros(len(p['t']),int)
    idx=p['ix']
    for i in range(len(idx)):
        j=idx[i]
        if m[i]>threshold and np.count_nonzero(act[j//4*4:j])<2:act[j]=side[i]
    return act

def evaluate(p,a):
    return np.array([checked.settle(a,p['pay'],lag,fee) for lag,fee in replay.SC])

def select(dev,name,w):
    prop=[proposals(p,name,w) for p in dev]
    values=np.unique(np.concatenate([u for _,u in prop]))
    thresholds=np.r_[np.nextafter(values[0],-np.inf),values]
    winner=None
    n_complete=0
    cache={}
    for t in thresholds:
        actions=[apply(p,r,t) for p,r in zip(dev,prop)]
        key=np.concatenate(actions).astype('i1').tobytes()
        if key not in cache:cache[key]=sum(evaluate(p,a) for p,a in zip(dev,actions))
        s=cache[key]
        if s[:,4].max()>0:continue
        n_complete+=1
        rank=(float(s[:,1].min()),float(s[:,0].min()),-int(s[5,5]+s[5,6]),float(t))
        if winner is None or rank>winner:winner=rank
    assert winner is not None and winner[0]>=0
    return dict(cuts=len(thresholds),paths=len(cache),complete=n_complete,threshold=winner[-1],
                worst_day=winner[0],worst_cash=winner[1],fills=-winner[2])

def lock(folder):
    for line in (HERE/'lock.sha256').read_text().splitlines():
        h,name=line.split()
        assert digest(HERE.parent/name)==h
    assert len(DATES)==20
    early=[read(folder,i,'Y') for i in DATES[:8]]
    weights={m:fit(early,m) for m in ARMS}
    error=float(abs(weights['direct']-weights['bp']).max())
    assert error<1.e-10
    dev=[read(folder,i,'Y') for i in DATES[8:12]]
    rules={m:select(dev,m,w) for m,w in weights.items()}
    record=dict(protocol=digest(HERE/'LOCK.md'),code=digest(HERE/'match.py'),
        fit=DATES[:8],select=DATES[8:12],evaluate=DATES[12:],
        data=[digest(folder/f'{j:02}.npz') for j in DATES[:12]],
        n=sum(len(p['ix']) for p in early),fit_max_difference=error,arms=rules,
        weights={m:hashlib.sha256(v.astype('<f8').tobytes()).hexdigest()
                 for m,v in weights.items() if v is not None})
    return record,weights

def summarize(days):
    t=days.sum(0)
    omit=t[None,:,:]-days
    def passed(y,col):
        return (y[...,4]==0)&(y[...,0]>0)&(y[...,col]>0)
    return dict(cash=float(t[5,0]),day=float(t[5,1]),hour=float(t[5,3]),gaps=int(t[:,4].max()),
         calls=int(t[5,5]),puts=int(t[5,6]),active=int(np.count_nonzero(days[:,5,5:].sum(1))),
         min_cash=float(t[:,0].min()),min_day=float(t[:,1].min()),pass_day=int(passed(t,1).sum()),
         pass_hour=int(passed(t,3).sum()),delete_day=int((passed(t,1)&passed(omit,1).all(0)).sum()),
         delete_hour=int((passed(t,3)&passed(omit,3).all(0)).sum()))
def trial(folder,document):
    pin=json.loads(document.read_bytes())
    current,w=lock(folder)
    assert pin==current
    metrics={}
    total=0
    maximum=0
    for k in 'YWXZA':
        held=[read(folder,i,k) for i in DATES[12:]]
        controls={}
        hours=[]
        for name,v in w.items():
            a=[apply(p,proposals(p,name,v),pin['arms'][name]['threshold']) for p in held]
            if name=='direct':base=a
            days=np.array([evaluate(p,q) for p,q in zip(held,a)])
            mismatch=int(sum(np.sum(r!=q) for r,q in zip(base,a)))
            controls[name]=dict(changes=mismatch,**summarize(days))
            if name=='bp':
                total+=sum(len(x) for x in a)
                maximum+=mismatch
        metrics[k]=dict(valid=sum(len(p['ix']) for p in held),arms=controls)
    return dict(lock=digest(document),dates=DATES[12:],bp_compared=total,bp_changes=maximum,
                hashes=[digest(folder/f'{i:02}.npz') for i in DATES[12:]],clocks=metrics)
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    mode,folder=sys.argv[1],Path(sys.argv[2])
    if mode=='lock':result=lock(folder)[0]
    elif mode=='test':result=trial(folder,HERE/'choice.json')
    else:raise ValueError('select lock or test')
    print(json.dumps(result,indent=1,allow_nan=False))
