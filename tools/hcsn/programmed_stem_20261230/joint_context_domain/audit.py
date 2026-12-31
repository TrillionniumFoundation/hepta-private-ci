"""Rescore all counterfactual decisions and pathwise budgets from observations."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from structure import ARMS

def inspect(x,scores,seq,np):
    u=x[:,53]
    active=u>0
    assert np.array_equal(active,np.isin(x[:,42],[2,3,4]))
    first=x[:,11];second=x[:,45]
    inside=x[:,44]==1
    gap=x[active,47]-x[active,48]
    assert (gap>=0).all()
    assert np.max(abs(x[active,46]-gap/(gap+x[active,48]/u[active])))<1.e-11
    assert np.array_equal(first,x[:,17])
    a=x[:,49];b=x[:,50]
    strong=b>=.5*a
    v=x[:,51]+x[:,52]+x[:,54]
    assert np.array_equal(v,x[:,43])
    small=x[:,46]<1./3.
    cell=8*v+4*strong+2*(x[:,57]==1)+small
    assert np.array_equal(cell[inside],x[inside,55])
    labels=np.frombuffer(seq,'u1')
    diff=(second==labels).astype(int)-(first==labels).astype(int)
    values=[]
    for z in range(32):
        ii=np.flatnonzero(inside&(cell==z))
        prior=np.r_[0,diff[ii].cumsum()]
        assert np.array_equal(prior[:-1],x[ii,56])
        values.append([len(ii),int(prior[-1])])
    original=inside&strong&(x[:,51]==1)&(x[:,52]==1)&(x[:,46]<.25)&(x[:,58]==second)
    maj=inside&(v>=2)&strong
    all3=inside&(v==3)&(4*b>=a)
    union=maj|all3
    online=union|(inside&(((v>=2)&(3*b>=a))|((v>=1)&strong))&(x[:,56]>=-2))
    checks=[original,union,maj,all3,union,union,inside&strong&(x[:,51]==1)&(x[:,52]==1),online]
    trace={}
    t=np.arange(len(x))
    accrued=1.+(t+1)/65536.
    for k,name in enumerate(ARMS[6:]):
        action,l,m,hits,lost,worst_l,worst_b=x[:,61+7*k:68+7*k].T
        why=checks[k]
        standard=original if name!='geometric' else np.zeros(len(x),bool)
        nl=np.r_[1.,l[:-1]]+1./65536
        nb=np.r_[1.,m[:-1]]+1./65536
        cap=np.maximum(0.,np.minimum(-np.expm1(-0.5*nl),nb/8.))
        assert np.max(worst_l-nl)<=1.e-9 and np.max(worst_b-nb)<=1.e-9
        affordable=(cap>=.25)&(standard|((x[:,59]<=nl)&(x[:,60]<=nb)))
        unlimited=name in ['group','uncapped']
        room=np.ones(len(x),bool) if unlimited else np.r_[0,lost[:-1]]<16+t//256
        hit=np.r_[16,hits[:-1]]>0
        take=why & room & hit & affordable
        expected=np.where(take,np.where(standard,1.,2.),0.)
        assert np.array_equal(expected,action)
        assert np.array_equal(x[:,3*(6+k)+2],np.where(take,second,first))
        offset=scores[:,6+k]-scores[:,3]
        delta=offset.cumsum(axis=0)
        assert np.max(offset[:,0]-worst_l)<1.e-10 and np.max(offset[:,1]-worst_b)<1.e-10
        assert np.array_equal(hits,16+delta[:,2]) and hits.min()>=0
        assert np.array_equal(lost,(offset[:,2]<0.).cumsum())
        if not unlimited:assert (lost<=16+(t+1)//256).all()
        residual=max(np.max(abs(accrued-delta[:,j]-bal)) for j,bal in enumerate((l,m)))
        assert residual<1.e-7 and min(l.min(),m.min())>=-1.e-7
        trace[name]=dict(eligible=int(why.sum()),taken=int(take.sum()),ratio_moves=int((action==1).sum()),
            projected=int((action==2).sum()),hit_blocks=int((why&~hit).sum()),gross_blocks=int((why&~room).sum()),
            cash_blocks=int((why&~affordable).sum()),min_prefix_delta_hits=int(delta[:,2].min()),
            max_prefix_delta_loss=delta[:,:2].max(axis=0).tolist(),max_residual=float(residual),
            min_wallet=[float(v.min()) for v in (l,m,hits)],totals=delta[-1].tolist(),lost=int(lost[-1]),
            worst_one_step=[float(worst_l.max()),float(worst_b.max())])
    return dict(ledger=trace,cells=values)
