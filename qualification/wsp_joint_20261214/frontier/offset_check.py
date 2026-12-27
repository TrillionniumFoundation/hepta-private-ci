"""Independent replay of selected intercepts before and after quantization."""
from fractions import Fraction as F
from itertools import combinations
import json
from pathlib import Path
import sys
import numpy as np
from scipy.special import softmax
from sweep import load, G, SCALE, SCENARIOS, advantage
from joint import score_scalar
from offsets import pack,scalar


def replay(m,p,b,w,rounded):
    mask=m['ids']//120==b
    ids=m['ids'][mask]%120
    # Compute action values by scalar summation, with an independent tie rule.
    signs=(1,-1)
    dd={}
    for i,loc in enumerate(np.flatnonzero(mask)):
        t=int(ids[i])
        data=[]
        for r in (1,2):
            u=G*m['V'][t%4,r-1]
            wait=G*m['V'][t%4,r]
            s=[]
            for sign in signs:
                val=sum(float(p[loc,j])*min(4,max(-4,sign*float(v)-m['cost'][loc]+u)) for j,v in enumerate(m['M']))-wait
                s.append(round(val*SCALE)/SCALE if rounded else val)
            data.append(s)
        dd[t]=data
    # For each reachable decision the first trigger imposes a strict lower
    # bound and a WAIT imposes a weak upper bound on its own intercept.
    limits=[[None,None],[None,None]]
    x=[]
    for j in range(120):
        if j%4==0: r=2
        act=0
        if r and j in dd:
            A=dd[j][r-1]
            which=2-r
            cut=-max(A)
            lo,hi=limits[which]
            if w[which]>cut:
                act=1 if A[0]>=A[1] else -1
                if lo is None or cut>lo: limits[which][0]=float(cut)
            elif hi is None or cut<hi: limits[which][1]=float(cut)
        x.append(act)
        r-=abs(act)
    if rounded:
        np.testing.assert_equal(scalar(pack(m,p,b),np.rint(np.array(w)*SCALE).astype(int)),x)
    pay=m['pay'][120*b:120*(b+1)]
    z=np.asarray(score_scalar(x,pay))
    return x,z,limits


def summary(x,z):
    total=z.sum(1)
    daily=np.array(x).reshape(-1,40)
    out=dict(calls=int((daily==1).sum()),puts=int((daily==-1).sum()),
        trades_by_day=abs(daily).sum(1).tolist(),nominal=total[5].tolist(),
        missing_max=int(total[:,3].max()),worst_known_cash=float(total[:,0].min()),
        worst_lower=float(total[:,1].min()),
        passes=int(((total[:,0]>0)&(total[:,1]>0)&(total[:,3]==0)).sum()))
    if out['missing_max']==0:
        for d in (1,2):
            v=np.array([z[:,keep,:2].sum(1) for keep in combinations(range(len(daily)),len(daily)-d)])
            out['remove_'+str(d)]=v.min((0,1)).tolist()
    return out


def main(path):
    m=load(path)
    p=m['beta']+m['alpha']*softmax(m['logits'],axis=1)
    w=json.loads(Path(__file__).with_name('offsets.json').read_text())['arms']['affine']['C_pick']
    w=[w['two']/SCALE,w['one']/SCALE]
    # Also use the center of the affected C interval, computed solely from C.
    lo,hi=replay(m,p,1,w,True)[2][0]
    assert lo<w[0]<=hi
    choices={'origin':[0.,0.],'selected':w,'C_midpoint':[(lo+hi)/2.,0.],
             'C_midpoint_grid':[round((lo+hi)/2.*SCALE)/SCALE,0.]}
    distances=[1e-7,1e-6,1e-5,1e-4,.001,.01]
    out={}
    for name,bias in choices.items():
        # Copy and restore the two binary64 values of this research readout.
        arr=np.zeros(2,dtype='<f8')
        original=arr.tobytes()
        try:
            arr[:]=bias
            y=np.frombuffer(arr.tobytes(),'<f8').tolist()
            assert y==bias
            base={}
            for rounded in [True,False]:
                key='rounded' if rounded else 'unrounded'
                parts=[replay(m,p,b,y,rounded) for b in (1,2)]
                item={k:dict(summary(x,z),intervals=c) for k,(x,z,c) in zip(('C','F'),parts)}
                item['CF']=summary(parts[0][0]+parts[1][0],np.concatenate([v[1] for v in parts],axis=1))
                base[key]=item
                if rounded: ref=parts
                else: base['changes_by_removing_rounding']=[sum(j!=k for j,k in zip(x[0],z[0])) for x,z in zip(ref,parts)]
            out[name]=dict(weights=bias,**base)
        finally:
            arr[:]=np.frombuffer(original,'<f8')
            assert arr.tobytes()==original
    checks={}
    for name in ('selected','C_midpoint'):
        x0=choices[name][0]
        checks[name]=[]
        for d in distances:
            trials=[]
            for dx in [-d,d]:
                for b in (1,2):
                    x,z,_=replay(m,p,b,[x0+dx,0],False)
                    trials.append(summary(x,z)['passes'])
            checks[name].append(dict(absolute=d,minus_C_F=trials[:2],plus_C_F=trials[2:]))
    return dict(trials=out,sensitivity=checks,restored=4)


if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(main(Path(sys.argv[1])),indent=2,allow_nan=False))
