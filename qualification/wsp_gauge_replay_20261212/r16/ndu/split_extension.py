"""UTC cut and availability strata. All decisions are sliced after complete-hour execution."""
from reference import *
from strata import strata
from game import values
def score_strata(x,y,a,f,arms,dist):
    ids=np.unique(np.concatenate([r['ids']for r in dist.values()])) if dist else np.array([],int)
    n=len(a);P=np.zeros((n+len(dist),n+len(ids)));P[:n,:n]=np.eye(n)
    for i,r in enumerate(dist.values()):P[n+i,n+np.searchsorted(ids,r['ids'])]=r['p']
    who=arms+['mix_'+k for k in dist]
    A=np.vstack([a,f[ids]]);rows=[];daily=[];cells=[]
    for tag,m in strata(x):
        if not np.any(m):continue
        z=B(h=x.h[m],days=np.unique(x.h[m]),hr=int(m.sum()))
        slots=np.repeat(m,4);r=A[:,slots];pay=y[slots];live=P@abs(r);calls=P@(r==1)
        miss=~np.isfinite(pay).all((1,2));enough=len(z.days)>=3
        total=np.zeros(len(who),int);wc=np.full((len(who),2),np.inf)
        for fee in FEES:
            full=literal(z,pay,r,fee);fast=values(z,pay,r,fee)
            assert np.allclose(full,fast,atol=1.e-9,rtol=0)
            v=np.einsum('ij,jdlm->idlm',P,full)
            for l,lag in enumerate(LAGS):
                q=v[:,:,l];s=q.sum(1)
                if fee==.10 and lag==250:nom=s.copy()
                lower=np.full((len(who),2),np.inf)
                for size in range(3 if enough else 1):
                    for omit in combinations(z.days,size):
                        keep=~np.isin(z.days,omit)
                        lower=np.minimum(lower,q[:,keep,:2].sum(1)/(~np.isin(z.h,omit)).sum())
                ok=(lower>1.e-12).all(1)&(s[:,3]==0)
                if enough:total+=ok;wc=np.minimum(wc,lower)
                for i,n in enumerate(who):
                    cells.append(dict(panel=x.key,stratum=tag,arm=n,lag=lag,fee=fee,known_cash=s[i,0],lower=s[i,1],upper=s[i,2],
                                      holes=s[i,3],floor_cash=lower[i,0]if enough else '',floor_ndu=lower[i,1]if enough else '',
                                      passed=int(ok[i])if enough else ''))
                    for j,d in enumerate(z.days):
                        cc,lo,hi,holes=q[i,j]
                        daily.append(dict(panel=x.key,stratum=tag,arm=n,lag=lag,fee=fee,utc_day=int(d),hours=(z.h==d).sum(),
                                          known_cash=cc,lower=lo,upper=hi,holes=holes))
        for i,n in enumerate(who):
            rows.append(dict(panel=x.key,stratum=tag,arm=n,hours=z.hr,dates=len(z.days),trades=live[i].sum(),calls=calls[i].sum(),
                             puts=live[i].sum()-calls[i].sum(),holes_union=live[i,miss].sum(),holes_nom=nom[i,3],
                             known_cash=nom[i,0],nom_ndu_lower=nom[i,1],nom_ndu_upper=nom[i,2],floor_cash=wc[i,0]if enough else '',
                             floor_ndu=wc[i,1]if enough else '',passed=int(total[i])if enough else ''))
    return rows,cells,daily
