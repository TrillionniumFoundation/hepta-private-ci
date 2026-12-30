"""Post-freeze settlement, including unsupported quotes and every UTC-day contribution."""
from game import *
def sealed():
    s=get('seal.json');hashes()
    assert all(sha(D/k)==v for k,v in s['compiler'].items())
    assert all(sha(O/k)==v for k,v in s['files'].items())
    return s
def mix_table(ids,p,a):
    sub=a[ids];return p@(sub==1),p@(sub==-1)
def replay(panels=ALL,read=read,payments=payments,prefix=''):
    s=sealed();dist=get('mixtures.json')
    docs=np.load(O/(prefix+'frozen.npz'),allow_pickle=False);family=np.load(O/(prefix+'family.npz'),allow_pickle=False)
    daily=[];cells=[];rows=[];roll=[]
    who=s['arms']+['mix_'+k for k in dist]
    for k in panels:
        x=read(k);y=payments(x);a=docs[k+'_acts']
        assert np.array_equal(a,execute(x,docs[k+'_table']))
        ids,ind=np.unique(np.concatenate([r['ids']for r in dist.values()]),return_inverse=True)
        support=family[k][ids];M=np.zeros((len(dist),len(ids)))
        for i,(n,r)in enumerate(dist.items()):M[i,np.searchsorted(ids,r['ids'])]=r['p']
        assert np.allclose(M.sum(1),1.) and np.all(M>=0)
        U=np.vstack([a,support]);P=np.zeros((len(who),len(U)))
        P[:len(a),:len(a)]=np.eye(len(a));P[len(a):,len(a):]=M
        draws=(P>0).astype(float);calls=P@(U==1);puts=P@(U==-1)
        active=calls+puts;trades=active.sum(1)
        daytrades=np.stack([active[:,x.time//DAY==d].sum(1)for d in x.days],1)
        totalpass=np.zeros(len(who),int);minfloor=np.full((len(who),2),np.inf)
        for fee in FEES:
            V=values(x,y,U,fee);v=np.einsum('ab,bdlg->adlg',P,V,optimize=True)
            floor,ok=drift(v,x)
            miss=draws@(V[:,:,:,3].sum(1)>0)
            assert np.array_equal(miss>0,v[:,:,:,3].sum(1)>0)
            minfloor=np.minimum(minfloor,floor.min(1));totalpass+=ok.sum(1)
            for i,n in enumerate(who):
                for l,lag in enumerate(LAGS):
                    cash,lo,hi,holes=v[i,:,l].sum(0)
                    cells.append(dict(panel=k,arm=n,lag=lag,fee=fee,known_cash=cash,lower=lo,upper=hi,holes=holes,
                                     hole_programs=int(miss[i,l]),floor_cash=floor[i,l,0],floor_ndu=floor[i,l,1],passed=int(ok[i,l])))
                    for m,d in enumerate(x.days):
                        cc,ll,hh,mm=v[i,m,l];hours=int((x.h==d).sum())
                        daily.append(dict(panel=k,arm=n,lag=lag,fee=fee,utc_day=int(d),hours=hours,trades=daytrades[i,m],
                                          known_cash=cc,lower=ll,upper=hh,holes=mm))
            if fee==.1:nominal=v[:,:,1].sum(1)
        union=~np.isfinite(y).all((1,2))
        for i,n in enumerate(who):
            c,l,h,m=nominal[i]
            rows.append(dict(panel=k,arm=n,trades=trades[i],calls=calls[i].sum(),puts=puts[i].sum(),active_days=int((daytrades[i]>0).sum()),
                             holes_union=active[i,union].sum(),holes=m,known_cash=c,ndu_sum_lo=l,ndu_sum_hi=h,ndu_mean_lo=l/x.hr,
                             floor_cash=minfloor[i,0],floor_ndu=minfloor[i,1],passes=int(totalpass[i])))
    for n in who if panels==ALL else ():
        stats={r['panel']:r for r in rows if r['arm']==n}
        add=lambda q:sum(stats[k][q]for k in TEST)
        roll.append(dict(arm=n,T_passes=stats['T']['passes'],T_floor=min(stats['T']['floor_cash'],stats['T']['floor_ndu']),
                         **{k:stats[k]['passes']for k in TEST},passes=add('passes'),trades=add('trades'),holes_union=add('holes_union'),
                         nominal_known_cash=add('known_cash'),nominal_ndu_lower=add('ndu_sum_lo'),nominal_ndu_upper=add('ndu_sum_hi')))
    save(prefix+'panel.csv',rows);save(prefix+'daily.csv',daily);save(prefix+'stress.csv',cells)
    if roll:save('totals.csv',roll)
    print(len(who),'arms',len(daily),'daily records',len(cells),'stress rows')
if __name__=='__main__':replay()
