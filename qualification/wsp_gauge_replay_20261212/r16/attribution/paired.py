"""Paired time-block sensitivity. No iid treatment of paths, lags, or overlapping states."""
from core import *
from slots import slots,bounds
from surface import surface
SEED=6121309;DRAWS=30000
def bootstrap(d,b,seed):
    # Sample contiguous runs from the circular sequence of scored UTC dates.
    rng=np.random.default_rng(seed)
    n=(d+b-1)//b
    index=(rng.integers(d,size=(DRAWS,n,1))+np.arange(b)[None,None,:]).reshape(DRAWS,-1)[:,:d]%d
    counts=np.zeros((DRAWS,d),dtype='i2')
    for i in range(d):counts[:,i]=(index==i).sum(1)
    assert np.all(counts.sum(1)==d)
    return counts
def blockflip(x,k):
    # Dates remain in (non-circular) time order. Odd trailing block can be shorter.
    g=np.arange(len(x))//k
    h=np.eye(g.max()+1)[g].T@x
    v=np.array(list(product((-1.,1.),repeat=len(h))))
    den=np.maximum(np.linalg.norm(h,axis=0),1e-15)
    z=abs(v@h)/den;test=abs(h.sum(0))/den
    return (z>=test-1e-12).mean(0),(z.max(1)[:,None]>=test-1e-12).mean(0)
def timeblocks(f,Q,M,V):
    days=np.unique(f.day[f.after]);d=len(days);assert d==15
    endpoints=[];counts=[];totals=[];daily=[]
    def record(label,t,u,v,mask):
        use=mask&np.isfinite(u)&np.isfinite(v)
        assert np.all(np.isin(t[use],days))
        n=np.array([np.sum(use&(t==day))for day in days])
        z=np.array([np.sum((u-v)[use&(t==day)])for day in days])
        assert n.sum()==use.sum() and n.min()>=1,label
        counts.append(n);totals.append(z)
        endpoints.append(dict(name=label,n=use.sum(),left=u[use].mean(),right=v[use].mean(),contrast=z.sum()/n.sum(),
                              date_mean=np.mean(z/n),negative_dates=int((z<0).sum())))
        for day,nn,s in zip(days,n,z):
            daily.append(dict(name=label,utc=int(day),date=str(day.astype('datetime64[D]')),n=nn,total=s,mean=s/nn))
    def pair(db,a,b,k,stage='after_T'):
        record(a+'-'+b+'/'+k+'/'+stage,f.day,db[a][k],db[b][k],strata(f)[stage])
    for a,b in [('direct_full','constant'),('no_trend','constant'),('bp_104729','constant'),
                ('direct_full','bp_104729'),('direct_full','adam_head'),('T_full','T_constant')]:
        for k in ('available','trend_250','wrong_250'):pair(M,a,b,k)
    for k in ('size','spread','sign','gross','level','slope','amplitude','fit_sign_fit_size',
              'truth_sign_fit_size','fit_sign_truth_size'):
        pair(M,'T_full','T_constant',k,'complete')
    for a,b in [('direct_full','constant'),('no_trend','constant'),('bp_104729','constant'),
                ('direct_full','bp_104729'),('direct_full','bp_17'),('direct_full','bp_71'),
                ('direct_full','adam_head'),('T_direct','T_constant'),('T_gate','T_constant'),('T_gate_both','T_gate')]:
        for k in ('mse','level','odd_now','odd_future','cross','paid_piece','hole_piece',
                  'paid_mse','all3_mse','live_all3_mse'):
            pair(Q,a,b,k)
        for stage in ('complete','suffix','hour','four'):
            pair(Q,a,b,'mse',stage)
    for a,b in [('T_paid','T_paid_constant'),('T_paid_constant','T_constant'),('T_paid','T_direct')]:
        for k in ('mse','level','odd_now','odd_future','cross'):
            pair(Q,a,b,k,'suffix')
        for k in ('immediate_even','immediate_odd','immediate_mse','live_all3_mse'):
            pair(Q,a,b,k,'complete')
    # The closed Nov 26 UTC session has three zero-return scheduled hours.
    # Keep their denominator and cluster them with the preceding observed day.
    closed=f.hours&~np.isin(f.h,days)
    assert closed.sum()==3 and np.unique(f.h[closed]).size==1
    assert not f.valid.reshape(-1,4)[closed].any()
    control_day=f.h.copy();control_day[closed]-=1
    assert ((control_day[closed]+3)//7==(f.h[closed]+3)//7).all()
    for a in ('direct_full','no_trend','bp_104729','T_full'):
        for k in ('actual','filtered'):
            record(a+'-WAIT/'+k+'/strict',control_day,V[a][k],np.zeros(f.hr),f.hours)
    A=np.column_stack(totals);N=np.column_stack(counts)
    assert len(set(v['name'] for v in endpoints))==len(endpoints)
    np.divide(A,N);m=A.sum(0)/N.sum(0)
    subsets=np.array([~np.isin(np.arange(d),q)for length in range(3)for q in combinations(range(d),length)])
    remove=(subsets@A)/(subsets@N)
    for row,lo,hi in zip(endpoints,remove.min(0),remove.max(0)):
        row.update(drop2_lo=lo,drop2_hi=hi)
    for k in (1,2,3):
        W=bootstrap(d,k,SEED+k)
        lo,hi=np.quantile((W@A)/(W@N),[.025,.975],axis=0)
        p,maxp=blockflip(A,k)
        # Conditional sensitivity under joint symmetry, not valid testing of an adaptive family.
        for i,row in enumerate(endpoints):
            row.update({f'block{k}_lo':lo[i],f'block{k}_hi':hi[i],f'flip{k}':p[i],f'max_flip{k}':maxp[i]})
    # Calendar-week clusters respect weekends, trading holidays, and changing observations.
    week=(days+3)//7;groups=np.unique(week)
    assert len(groups)==4
    W=np.equal.outer(groups,week)
    p,maxp=blockflip(W@A,1)
    ex=(~W@A)/(~W@N)
    for i,row in enumerate(endpoints):
        row.update(week_flip=p[i],week_max=maxp[i],week_drop_lo=ex[:,i].min(),week_drop_hi=ex[:,i].max())
        assert abs(row['contrast']-m[i])<1e-12 and abs(row['left']-row['right']-m[i])<1e-12
    save('pairs',endpoints);save('daily',daily)
    return dict(days=d,endpoints=len(endpoints),bootstraps=DRAWS,seed=SEED,dates=days,week=week)
def main():
    t,f=inputs();bank=archive();res=surface(t,f,bank);M,p=slots(t,f,bank);V=bounds(f,bank,p)
    info=timeblocks(f,res,M,V)
    info.update(exploratory=True,train=dict(states=t.n,complete=t.complete.sum(),first=t.t.min(),last=t.t.max(),
                unique_hours=np.unique(t.t//3600000).size,scheduled=t.hr,offsets=np.unique(t.t%900000)),
                test=dict(states=f.n,hours=f.hr,first=f.t.min(),last=f.t.max(),offsets=np.unique(f.t%900000),
                          strict=f.after.sum(),strict_hours=f.hours.sum(),strict_complete=(f.after&f.complete).sum()))
    info['files']={p.name:h for p,h in PINS.items()}
    js('run',info);print('Contrasts:',info['endpoints'])
if __name__=='__main__':main()
