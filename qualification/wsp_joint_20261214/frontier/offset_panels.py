"""Apply the Y choice to every other supplied historical panel. No refitting."""
import hashlib
from pathlib import Path
import sys
import json
import numpy as np
from scipy.special import softmax
from sweep import G, SCENARIOS, load, SCALE



def data(s,key):
    t=s[key+'_t'].reshape(-1,4)
    ids=s[key+'_ix']
    assert np.all(np.diff(t)==900000)
    assert np.all(np.ptp(t//86400000,axis=1)==0)
    assert np.all((s[key+'_age']>=0)&(s[key+'_age']<=5000))
    p=s['beta']+s['alpha']*softmax(s[key+'_z'].astype(float),axis=1)
    assert np.allclose(p.sum(1),1.,rtol=0,atol=1e-12)
    q=np.zeros((t.size,2,2))
    q[:]=-np.inf
    for r in range(2):
        wait=G*s['V'][ids%4,r+1]
        cont=G*s['V'][ids%4,r]
        for j,sign in enumerate((1,-1)):
            u=(sign*s['M']-(s[key+'_cost']+.1)[:,None]+cont[:,None]).clip(-4,4)
            q[ids,r,j]=(u*p).sum(1)-wait
    return t[:,0]//86400000,q.reshape(len(t),4,2,2),s[key+'_pay'].reshape(len(t),4,3,2)


def path(q,b,second=0.):
    # Make a fresh decision for every slot, preserving both WAIT and no-input.
    left=np.full((len(b),len(q)),2)
    actions=np.zeros((*left.shape,4),dtype='i1')
    for j in range(4):
        now=q[np.arange(len(q)),j,np.maximum(0,left-1)]
        score=now.max(2)+(left==2)*b[:,None]+(left==1)*second
        step=np.where((score>0)&(left>0),1-2*now.argmax(2),0)
        left-=abs(step)
        actions[:,:,j]=step
    return actions


def evaluate(x,y):
    a=x[:,:,None,:]
    pay=y.transpose(0,2,1,3)
    r=np.where(a==0,0.,a*pay[None,:,:,:,0]-pay[None,:,:,:,1])
    cash=r[:,:,:,None,:]-np.array([0.,.1,.25,.5])[None,None,None,:,None]*(a[:,:,:,None,:]!=0)
    lower=upper=0.
    for s in reversed(range(4)):
        lower=np.nan_to_num((cash[...,s]+G*lower).clip(-4,4),nan=-4.)
        upper=np.nan_to_num((cash[...,s]+G*upper).clip(-4,4),nan=4.)
    v=np.stack([np.nansum(cash,axis=-1),lower,upper,np.isnan(cash).sum(-1)],-1)
    return v.reshape(len(x),len(y),len(SCENARIOS),4).transpose(0,2,1,3)


def panel(d,q,y,menu):
    picks=path(q,np.array(list(menu.values())))
    values=evaluate(picks,y)
    daily=np.stack([values[:,:,d==t].sum(2) for t in np.unique(d)],2)
    out=dict(hours=len(q),dates=len(np.unique(d)),observed=int(np.isfinite(q[:,:,0,0]).sum()))
    for name,x,z in zip(menu,picks,daily):
        full=z.sum(1)
        v=dict(calls=int((x==1).sum()),puts=int((x==-1).sum()),nominal=full[5].tolist(),
            positive_and_complete=int(((full[:,0]>0)&(full[:,1]>0)&(full[:,3]==0)).sum()),
            max_holes=int(full[:,3].max()),minimum_known_cash=float(full[:,0].min()),
            minimum_lower=float(full[:,1].min()),minimum_upper=float(full[:,2].min()))
        if v['max_holes']==0:
            v['remove_one_minima']=(full[:,:2]-z[:,:,:2].max(1)).min(0).tolist()
        out[name]=v
    return out


def main(root):
    path_in=root/'control/sample.npz'
    assert hashlib.sha256(path_in.read_bytes()).hexdigest()=='d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a'
    s=dict(np.load(path_in,allow_pickle=False))
    m=load(root)
    # Y thresholds are defined on reconstructed readout, other panels retain archived logits.
    np.testing.assert_allclose(s['Y_z'],m['logits'],atol=1e-6,rtol=0)
    s['Y_z']=m['logits']
    s['Y_cost']=m['cost']-.1
    record=json.loads(Path(__file__).with_name('offset_check.json').read_text())['trials']
    menu={k:record[k]['weights'][0] for k in ('origin','selected','C_midpoint')}
    assert all(record[k]['weights'][1]==0 for k in menu)
    Y=np.unique(s['Y_t']//86400000)
    summaries={}
    rooms={}
    for name in ('Y_fit','Y_C','Y_F','T','A_before_Y','A_with_Y_date','W','X','Z'):
        key=name[0]
        d,q,y=data(s,key)
        mask=np.ones(len(d),bool)
        if key=='Y': mask=np.isin(d,dict(Y_fit=Y[:3],Y_C=Y[3:6],Y_F=Y[6:])[name])
        if key=='A': mask=(d<Y[0]) if name=='A_before_Y' else np.isin(d,Y)
        block=d[mask],q[mask],y[mask]
        rooms[name]=block
        summaries[name]=panel(*block,menu)
    assert len(rooms['A_before_Y'][0])+len(rooms['A_with_Y_date'][0])==len(s['A_t'])//4
    for k in menu:
        for h in ('C','F'):
            v=summaries['Y_'+h][k]
            ref=record[k]['unrounded'][h]
            assert (v['calls'],v['puts'],v['positive_and_complete'])==(ref['calls'],ref['puts'],ref['passes'])
            np.testing.assert_allclose(v['nominal'],ref['nominal'],rtol=0,atol=1e-10)
    # Intersect all one-intercept paths with unchanged C/F action strings.
    # Include exact boundaries and one point strictly inside each interval.
    cuts=[]
    for k,(d,q,y) in rooms.items():
        c=-q[:,:,1].max(2)
        cuts.extend(c[np.isfinite(c)])
    limits=[record['selected']['unrounded'][k]['intervals'][0] for k in ('C','F')]
    lo=max(v[0] for v in limits)
    hi=min(v[1] for v in limits)
    # Match the scalar thresholds to this implementation's summation order.
    same=[]
    for k in ('Y_C','Y_F'):
        p=-rooms[k][1][:,:,1].max(2)
        same.extend(p[np.isfinite(p)])
    lo2=min(same,key=lambda x:abs(x-lo))
    hi2=min(same,key=lambda x:abs(x-hi))
    assert max(abs(lo-lo2),abs(hi-hi2))<1e-12
    lo,hi=lo2,hi2
    cuts=np.unique([lo,hi]+[x for x in cuts if lo<x<hi])
    grid=np.r_[cuts[1:],(cuts[:-1]+cuts[1:])/2]
    assert (grid>lo).all() and (grid<=hi).all()
    eligible=np.ones(len(grid),bool)
    for k,(d,q,y) in rooms.items():
        x=path(q,grid)
        z=evaluate(x,y).sum(2)
        unique=len(set(v.tobytes() for v in x))
        if k in ('Y_C','Y_F'): assert unique==1
        good=((z[:,:,0]>0)&(z[:,:,1]>0)&(z[:,:,3]==0)).all(1)
        eligible&=good
        summaries[k]['stable_interval']=dict(paths=unique,any_pass=bool(good.any()),
              complete_any=bool((z[:,:,3]==0).all(1).any()),best_min_upper=float(z[:,:,2].min(1).max()))
    # The sole pair of positive C/F paths under rounded decision values
    # imposes separate necessary intervals on two offsets. Exhaust both.
    check=json.loads(Path(__file__).with_name('offsets.json').read_text())
    assert check['arms']['affine']['same_parameters_both_positive']==1
    boxes=[record['selected']['rounded'][k]['intervals'] for k in ('C','F')]
    def ends(i,j):
        return [round(box[i][j]*SCALE) for box in boxes if box[i][j] is not None]
    assert not ends(1,0)
    lower,upper=max(ends(0,0)),min(ends(0,1))
    cap=min(ends(1,1))
    restricted={}
    for k,(d,q,y) in rooms.items():
        rounded=np.rint(q*SCALE)
        a,b=[-rounded[:,:,r].max(2) for r in (1,0)]
        ix=np.unique(np.r_[upper,a[(a>lower)&(a<=upper)]])
        jx=np.unique(np.r_[cap,b[b<=cap]])
        # A cut belongs to the WAIT side. Each right-closed interval
        # is represented by its right endpoint, including the unbounded tail.
        ii,jj=np.meshgrid(ix,jx)
        x=path(rounded,ii.ravel(),jj.reshape(-1,1))
        plans=np.unique(x,axis=0)
        z=evaluate(plans,y).sum(2)
        passed=((z[:,:,3]==0)&(z[:,:,0]>0)&(z[:,:,1]>0)).all(1)
        if k in ('Y_C','Y_F'): assert len(plans)==1 and passed.all()
        restricted[k]=dict(paths=len(plans),positive=int(passed.sum()),most_favorable_min_ndu_upper=float(z[:,:,2].min(1).max()))
    return dict(menu=menu,panels=summaries,limits=[lo,hi],probes=len(grid),all_pass=bool(eligible.any()),
         rounded_intervals=dict(two_open_closed=[lower,upper],one_upper_inclusive=cap,scale=SCALE),
         rounded_other_panels=restricted)


if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(main(Path(sys.argv[1])),indent=2,allow_nan=False))
