"""Immediate outcomes and retrospective information bounds. All diagnostics use the same F panels."""
from core import *
def paid_targets(x):
    g=x.pay[x.ix,:,0];c=x.pay[x.ix,:,1]
    plus=(g-c-FEE).clip(-4,4);minus=(-g-c-FEE).clip(-4,4)
    return {'gross':g,'size':abs(g),'spread':c,'sign':np.sign(g),
            'level':.5*(plus+minus),'slope':.5*(plus-minus),'amplitude':.5*abs(plus-minus)}
ODD={'gross','sign','slope'}
def direct(t,f,kind):
    X=matrix(t,f) if kind=='constant'else matrix(t,f,kind)
    select=np.arange(f.n);r=np.flatnonzero(t.complete)
    def fit(idx,v,parity):
        y=v[idx];rev=parity*y
        if kind=='constant':return np.repeat((.5*(y+rev)).mean(0,keepdims=True),f.n,axis=0)
        a,b=solve(X,idx,select,y,rev)
        return .5*(a+parity*b)
    p=fit(np.arange(t.n),t.complete[:,None].astype(float),1)
    v={k:fit(r,h,-1 if k in ODD else 1)for k,h in paid_targets(t).items()}
    for k in ('size','spread','amplitude'):v[k]=np.maximum(v[k],0)
    v['sign']=np.clip(v['sign'],-1,1);v['available']=p[:,0].clip(0,1)
    return v
def auc(p,y):
    b=p[y>0];c=p[y<0]
    if not len(b) or not len(c):return None
    return (b[:,None]>c).mean()+.5*(b[:,None]==c).mean()
def slots(t,f,bank):
    y=paid_targets(f);metrics={};values={};info=[];details=[]
    predictions={'T_'+k:direct(t,f,k)for k in ('constant','clock','liquid','no_z','full')}
    def append(n,p,trend,m):
        a=p-f.complete;m['available']=a*a
        m['paid_error']=m['available']*f.complete;m['hole_error']=m['available']*~f.complete
        valid=f.complete&(y['sign'][:,1]!=0)
        m['trend_250']=np.where(valid,((trend-y['sign'][:,1])*.5)**2,np.nan)
        m['wrong_250']=np.where(valid,(1.-np.sign(trend)*y['sign'][:,1])*.5,np.nan)
        metrics[n]=m
        for stage,mask in strata(f).items():
            if stage not in ('all_F','after_T','complete','suffix','complete_nov','complete_dec'):continue
            u=mask&valid
            info.append(dict(arm=n,stage=stage,observed=mask.sum(),paid=(mask&f.complete).sum(),direction_n=u.sum(),
                             mean_p=p[mask].mean(),prevalence=f.complete[mask].mean(),
                             available=avg(m['available'][mask]),available_auc=auc(p[mask],2*f.complete[mask]-1),
                             trend_250=avg(m['trend_250'][mask]),wrong_250=avg(m['wrong_250'][mask]),
                             sign_auc=auc(trend[u],y['sign'][u,1])))
    for n,z in bank.items():
        append(n,z['liquidity'][:,0],z['trend'][:,2]-z['trend'][:,0],{})
    for n,z in predictions.items():
        m={}
        for k in y:
            err=(z[k]-y[k])**2
            if k=='sign':err=err/4.
            m[k]=np.where(f.complete,err.mean(1),np.nan)
            for i,lag in enumerate(LAGS):m[k+'_'+str(lag)]=np.where(f.complete,err[:,i],np.nan)
        ob=np.sign(y['gross']);amp=abs(y['slope'])
        assert np.nanmax(abs(ob*amp-y['slope']))<1e-11
        # Moment-product diagnostic deliberately does not assume sign and magnitude independent.
        for si,s in [('fit',z['sign']),('truth',ob)]:
            for ai,a in [('fit',z['amplitude']),('truth',amp)]:
                m[si+'_sign_'+ai+'_size']=np.where(f.complete,((s*a-y['slope'])**2).mean(1),np.nan)
        append(n,z['available'],z['sign'][:,1],m)
        for stage,mask in strata(f).items():
            details.append(dict(arm=n,stage=stage,states=mask.sum(),paid=(mask&f.complete).sum(),
                            **{k:avg(q[mask])for k,q in m.items()}))
        values.update({n+'__'+k:h for k,h in z.items()})
    save('slots',info);save('moments',details);np.savez_compressed(DST/'moments.npz',**values)
    return metrics,predictions
def reward(f,acts):
    # Inputs: number of candidate paths by episode by slot. Includes scheduled no-input hours.
    g,c=f.pay.reshape(f.hr,4,3,2).transpose(3,0,1,2)
    r=np.where(acts[:,:,:,None]!=0,acts[:,:,:,None]*g-c-FEE,0.)
    z=0.
    for j in reversed(range(4)):z=np.nan_to_num(np.clip(r[:,:,j]+G*z,-4.,4.),nan=-4.)
    return z,np.nansum(r,axis=2)
def bounds(f,bank,predictions):
    # O_{s,t} are information bounds; no attempt to use them in a causal action.
    mask=f.paid.reshape(f.hr,4);paths=np.array(ordered(0),'i1')
    target=np.broadcast_to(paths[:,None,:],(len(paths),f.hr,4)).copy()
    allowed=((target==0)|mask).all(2)
    z,c=reward(f,np.where(allowed[:,:,None],target,0))
    score=np.where(allowed,z.min(2),-np.inf)
    full=score.max(0);best_cash=np.where(allowed,c.min(2),-np.inf).max(0)
    assert np.all(full>=0) and np.all(best_cash>=0)
    by_arm={};rows=[];hourly=[]
    for arm in ('constant','direct_full','no_trend','bp_104729','T_full'):
        actions=np.zeros(len(f.t),'i1');guide=np.zeros(len(f.t),'i1')
        if arm in bank:
            actions=bank[arm]['actions'].copy();p=bank[arm]
            for j in range(4):
                ids=f.ix[f.j==j];seq=ordered(j)
                # Signs are inferred for both traded and non-traded slots by comparing immediate plans.
                a,b=[seq.index((u,)+(0,)*(3-j))for u in (1,-1)]
                q=p['q'+str(j)].reshape(len(ids),-1,3)
                guide[ids]=np.where(q[:,a].min(1)>=q[:,b].min(1),1,-1)
        else:
            v=predictions[arm]
            plus=(v['level']+v['slope']).min(1);minus=(v['level']-v['slope']).min(1)
            guide[f.ix]=np.where(plus>=minus,1,-1)
            trigger=(v['available']>=.90)&(v['available']*np.maximum(plus,minus)-4*(1-v['available'])>.05)
            actions[f.ix]=np.where(trigger,guide[f.ix],0)
            for h in range(f.hr):
                seq=actions[4*h:4*h+4];seq[np.flatnonzero(seq)[2:]]=0
        A=actions.reshape(f.hr,4);P=np.where(mask,A,0);assert abs(A).sum(1).max()<=2
        z0,c0=reward(f,np.stack([A,P]))
        # Keep filled orders exactly fixed. Sign oracle may only choose their directions.
        keep_mask=((target!=0)==(P!=0)).all(2)
        keep_side=((target==0)|(target==guide.reshape(f.hr,4))).all(2)
        sign=np.where(keep_mask,score,-np.inf).max(0)
        timing=np.where(keep_side,score,-np.inf).max(0)
        sign_cash=np.where(keep_mask&allowed,c.min(2),-np.inf).max(0)
        timing_cash=np.where(keep_side&allowed,c.min(2),-np.inf).max(0)
        assert (sign>=z0[1].min(1)-1e-12).all()and(timing>=0).all()and(full>=np.maximum(sign,timing)).all()
        v={'trades':abs(A).sum(1),'holes':(abs(A)*~mask).sum(1),'actual':z0[0].min(1),'filtered':z0[1].min(1),
           'sign_oracle':sign,'guide_time_oracle':timing,'full_oracle':full,
           'cash_filtered':c0[1].min(1),'cash_sign_oracle':sign_cash,
           'cash_guide_time_oracle':timing_cash,'cash_full_oracle':best_cash}
        by_arm[arm]=v
        for stage,m in [('strict',f.hours),('active_hour',f.hours&f.allobs&f.valid.reshape(-1,4).any(1)),
                        ('four',f.hours&f.four),('nov',f.hours&(f.h<DEC)),('dec',f.hours&(f.h>=DEC))]:
            rows.append(dict(arm=arm,stage=stage,hours=m.sum(),**{k:a[m].sum()for k,a in v.items()}))
        for i in np.flatnonzero(f.hours):
            hourly.append(dict(arm=arm,hour=i,day=f.h[i],**{k:a[i]for k,a in v.items()}))
    save('bounds',rows);save('hours',hourly)
    return by_arm
if __name__=='__main__':
    t,f=inputs();bank=archive();m,p=slots(t,f,bank);bounds(f,bank,p)
