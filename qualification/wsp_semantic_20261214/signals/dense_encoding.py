"""Dense causal path encodings over precisely the original observation window."""
import numpy as np
from math import erf
from state import state
from encoding import encodings,haar

def dense_features(raw):
    raw=np.asarray(raw,dtype=np.float64)
    assert raw.ndim==2 and raw.shape[1]==3 and len(raw)>=24
    assert np.all(np.diff(raw[:,0])>0)
    t=(raw[:,0]-raw[0,0])/1000
    duration=t[-1];dt=np.diff(t)
    mid=(raw[:,1]+raw[:,2])/2
    r=1.e4*np.log(mid/mid[-1]);dr=np.diff(r);net=r[-1]-r[0]
    spread=1.e4*(raw[:,2]-raw[:,1])/mid
    first=[];reset_e=[];reset_o=[];counts=[];reversals=[]
    for barrier in (.25,.5,1.,2.):
        hit=np.where(np.abs(r-r[0])>=barrier)[0]
        side=np.sign(r[hit[0]]-r[0]) if len(hit) else 0.
        first.extend([side,side*(1-t[hit[0]]/duration) if len(hit) else 0.])
        origin=r[0];last_t=0.;last_side=0.;count=0;reversal=0
        for j in range(1,len(raw)):
            change=r[j]-origin
            if abs(change)>=barrier:
                sign=np.sign(change)
                reversal+=int(last_side!=0 and sign!=last_side)
                count+=1;origin=r[j];last_t=t[j];last_side=sign
        reset_e.extend([np.log1p(count),np.log1p(reversal),(duration-last_t)/duration])
        reset_o.extend([last_side,(r[-1]-origin)/barrier])
        counts.append(count);reversals.append(reversal)
    residual=dr-net/duration*dt
    variance=max(float(np.sum(residual**2/dt)/max(1,len(dt)-1)),1.e-8)
    belief=[]
    for tau in (60.,600.):
        mean=300*net/(duration+tau)
        deviation=np.sqrt(variance*(300+90000/(duration+tau)))
        z=mean/deviation
        belief.extend([mean,z,erf(z/np.sqrt(2))])
    time=t/duration
    path=np.column_stack([time,r-r[0],spread-spread[0]])
    delta=np.diff(path,axis=0)
    one=delta.sum(0)
    two=path[:-1].T@delta+.5*(delta.T@delta)
    areas=np.array([two[i,j]-two[j,i]for i,j in [(0,1),(0,2),(1,2)]])
    signature=np.r_[one,areas,one**2,np.square(dr).sum(),np.ptp(r),np.log1p(reversals[:2])]
    wave=np.interp(np.linspace(0,1,32),time,r)@haar(32).T
    return {'first':np.asarray(first),'reset_even':np.asarray(reset_e),
            'reset_odd':np.asarray(reset_o),'belief_even':np.array([np.log1p(variance*300)]),
            'belief_odd':np.asarray(belief),'signature':signature,'haar':wave,
            'counts':np.array(counts),'reversals':np.array(reversals)}

def dense_encodings(raw,anchor,slots,train,histories):
    original,normal=encodings(raw,anchor,slots,train)
    groups=state(raw,anchor,slots)
    base=np.column_stack([groups['clock'][1],groups['liquidity'][1]])
    all_dense=[dense_features(p) for p in histories]
    values={key:np.stack([a[key]for a in all_dense])for key in all_dense[0]}
    table={k:original[k]for k in ['calendar_liquidity','native24','path65','haar44','signature25']}
    rawrep={}
    for tag,names in [('first',['first']),('reset',['reset_even','reset_odd']),
                      ('belief',['belief_even','belief_odd']),
                      ('event',['first','reset_even','reset_odd','belief_even','belief_odd'])]:
        rawrep['dense_'+tag+'65']=np.column_stack([values[k]if k in names else v[1]for k,v in groups.items()])
    rawrep['dense_haar44']=np.column_stack([base,values['haar']])
    rawrep['dense_signature25']=np.column_stack([base,values['signature']])
    for name,a in rawrep.items():
        mean=a[train].mean(0);sd=a[train].std(0).clip(.01)
        table[name]=((a-mean)/sd).clip(-4,4)
        normal[name]=dict(mean=mean,scale=sd)
    changes={}
    for key in ['first','reset_even','reset_odd','belief_even','belief_odd']:
        error=np.max(np.abs(values[key]-groups[key][1]),axis=1)
        changes[key]=error
    assert all(np.isfinite(x).all()for x in table.values())
    return table,normal,changes,values
