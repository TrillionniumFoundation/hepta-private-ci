"""Independent replay of the half-unit control at c=1 with a stronger abstention benchmark."""
from reserve import *

def compare():
    gain=np.zeros((8,4,87))
    totals=np.zeros((8,4))
    for f,te,a,buckets,_ in streams():
        s=f//5
        link,aa,tags=calibrate(f)
        prior=fit(link,aa,tags,1)
        owners=np.unique(d.owner[te])
        bucket=buckets['split']
        for seed in range(8):
            q=prior.copy()
            funds=F(1,2)
            for user in owners[np.random.default_rng(8335+seed).permutation(len(owners))]:
                pos=np.flatnonzero(d.owner[te]==user)
                n=len(pos)
                options=[]
                ans=a[pos,5].copy()
                for i,r in enumerate(pos):
                    row=q[bucket[r]]
                    pick=int(row.argmax())
                    edge=row[pick]-row[5]
                    if edge>=1e-10 and a[r,pick]!=ans[i]:
                        options.append((-edge,i,a[r,pick]))
                rem=funds
                for _,i,choice in sorted(options):
                    risk=F(1+int(ans[i]==0),n)
                    if risk<=rem:
                        rem-=risk
                        ans[i]=choice
                truth=y[te[pos]]
                yes=(a[pos,1:4]==a[pos,5,None]).sum(1)
                benchmark=np.where(yes>=2,a[pos,5],0)
                wins=profit(ans,truth,1).sum()
                gain[seed,s,user]=(wins-profit(benchmark,truth,1).sum())/n
                funds+=F(int(wins-profit(a[pos,5],truth,1).sum()),n)
                assert funds>=rem>=0
                totals[seed]+=[(ans==truth).sum(),((ans!=0)&(truth==0)).sum(),
                    (benchmark==truth).sum(),((benchmark!=0)&(truth==0)).sum()]
                for r in pos:
                    q[bucket[r]]+=profit(a[r],y[te[r]],1)/n
    assert totals.mean(0).tolist()==[10248.5,581,10407,782]
    avg=gain.mean((0,1))
    samples=np.random.default_rng(1341).integers(0,87,(20000,87))
    return dict(delta=avg.mean(),by_order=gain.mean((1,2)).tolist(),by_source=gain.mean((0,2)).tolist(),
        conditional_interval=np.quantile(avg[samples].mean(1),[.025,.975]).tolist())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(compare(),sort_keys=True,indent=2))
