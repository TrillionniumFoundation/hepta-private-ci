"""Losses, coverage, paired control and date stress. Never used to fit weights."""
from models import *
def slices(x):
    yield 'all',np.ones(x.hr,bool)
    if x.k=='F':
        cut=int(np.datetime64('2026-12-01','D').astype(int))
        yield 'later_UTC',x.h>20776
        yield 'november',x.h<cut
        yield 'december',x.h>=cut
        yield 'fresh',x.fresh[::4]
        yield 'prior',~x.fresh[::4]
        yield 'december_fresh',(x.h>=cut)&x.fresh[::4]
def auc(y,p):
    a=p[y==1];b=p[y==0]
    if len(a)==0 or len(b)==0:return ''
    return ((a[:,None]>b).mean()+.5*(a[:,None]==b).mean())
def fields(x,y,p):
    loss=np.full((x.n,7),np.nan);diag={}
    for n,sl in [('outcome',0),('liquidity',3),('trend',6)]:
        ok=y.use[n];v=y.data[n];z=p[n][ok]
        brier=lambda h:np.sum((z[:,h]-v[:,h])**2,1)/2
        if n=='outcome':
            loss[ok,0]=brier(slice(0,7));loss[ok,1]=brier(slice(7,10));loss[ok,2]=(v[:,10]-z[:,10])**2
            for label,ss in [('seven',slice(0,7)),('first',slice(7,10))]:
                diag[label+'_hit']=np.full(x.n,np.nan);diag[label+'_hit'][ok]=z[:,ss].argmax(1)==v[:,ss].argmax(1)
                diag[label+'_logloss']=np.full(x.n,np.nan);diag[label+'_logloss'][ok]=-(v[:,ss]*np.log(z[:,ss].clip(1e-8))).sum(1)
        elif n=='liquidity':
            loss[ok,3]=(v[:,0]-z[:,0])**2;loss[ok,4]=brier(slice(1,None))/3
            diag['availability_bias']=z[:,0]-v[:,0]
        else:
            loss[ok,6]=brier(slice(None));diag['trend_hit']=np.full(x.n,np.nan)
            diag['trend_hit'][ok]=v.argmax(1)==z.argmax(1)
    for n in ('q_complete','q_error','q_regret','q_path_mae','q_worst_abs'):
        diag[n]=np.full(x.n,np.nan)
    for j in range(4):
        name='q'+str(j);sel=x.j==j;v=y.data[name].reshape(sel.sum(),-1,3)*4
        z=p[name].reshape(v.shape)*4;err=(z-v)[:,1:]
        loss[sel,5]=(err**2).mean((1,2))/64
        paid=y.support[j][:,1:];count=paid.sum((1,2))
        diag['q_complete'][sel]=np.divide(np.sum(err**2*paid,(1,2)),count,
                              out=np.full(count.shape,np.nan),where=count!=0)
        diag['q_error'][sel]=np.mean(err**2,(1,2))
        diag['q_path_mae'][sel]=np.mean(abs(err),(1,2));diag['q_worst_abs'][sel]=np.max(abs(err),(1,2))
        # Full-information comparator at the current slot only, same rights and lag convention.
        w=v.min(2);best=z.min(2).argmax(1)
        diag['q_regret'][sel]=w.max(1)-w[np.arange(len(w)),best]
    return loss,diag
NAMES=['class7','first','reset','available','reason','q_surface','trend']
def average(a):
    ok=np.isfinite(a)
    return float(a[ok].mean())if ok.any()else None
def forecast_scores(x,y,p,name,limit):
    loss,diag=fields(x,y,p)
    rows=[];days=[];arms=[]
    extra={'cost_inside':x.cost<=limit,'cost_above':x.cost>limit,'high_spread':x.cost>1.0}
    for group,mask in [(s,h[x.ix//4])for s,h in slices(x)]+list(extra.items()):
        if not mask.any():continue
        averages=[]
        for d in np.unique(x.day[mask]):
            use=mask&(x.day==d);m={key:average(loss[use,i])for i,key in enumerate(NAMES)}
            score=float(np.mean([v for v in m.values()if v is not None]));averages.append(score)
            days.append(dict(panel=x.k,arm=name,group=group,utc=int(d),n=int(use.sum()),loss=score,**m))
        m={key:average(loss[mask,i])for i,key in enumerate(NAMES)}
        a={key:average(q[mask])for key,q in diag.items()}
        core=y.use['outcome'];e=y.outcome[x.ix,4];r=mask&core
        av_auc=auc(y.data['liquidity'][mask,0],p['liquidity'][mask,0])
        reset_auc=auc(e[r],p['outcome'][r,10])
        rows.append(dict(panel=x.k,arm=name,group=group,n=int(mask.sum()),events=int(r.sum()),
                         quotes=int(y.data['liquidity'][mask,0].sum()),trend_rows=int((mask&y.use['trend']).sum()),
                         dates=len(averages),loss=np.mean(averages),available_auc=av_auc,reset_auc=reset_auc,**m,**a))
    return rows,days
def returns(x,y,a,lag,fee):
    gross,cost=y.pay[:,lag].T
    z=np.where(a==0,0.,a*gross-cost-fee).reshape(-1,4)
    lo=hi=0.
    for j in range(3,-1,-1):
        lo=np.nan_to_num((z[:,j]+G*lo).clip(-4,4),nan=-4.)
        hi=np.nan_to_num((z[:,j]+G*hi).clip(-4,4),nan=4.)
    return np.c_[np.nansum(z,1),lo,hi,np.isnan(z).sum(1)]
def policy_scores(x,y,a,name,limit):
    totals=[];rows=[];daily=[]
    a0=a.reshape(-1,4);assert abs(a0).sum(1).max()<=2
    other=np.ones(len(a),bool);other[x.ix]=False;assert not a[other].any()
    bad=~np.isfinite(y.pay).all((1,2));cost=np.zeros(len(a));cost[x.ix]=x.cost
    allpay={(l,f):returns(x,y,a,l,f)for l in range(3)for f in FEES}
    for group,mask in slices(x):
        if not mask.any():continue
        labels=np.unique(x.h[mask]);sufficient=len(labels)>=3
        keep=np.array([mask&~np.isin(x.h,omit) for n in range(3 if sufficient else 1)for omit in combinations(labels,n)])
        P=keep/keep.sum(1)[:,None];passes=0;margins=[]
        for (l,f),pay in allpay.items():
            c,lo,hi,m=pay[mask].sum(0)
            wc,wu=(P@pay[:,:2]).min(0);ok=int(wc>1e-12 and wu>1e-12 and m==0)
            passes+=ok;margins.append([wc,wu])
            rows.append(dict(panel=x.k,arm=name,group=group,lag=LAGS[l],fee=f,known_cash=c,lower=lo,upper=hi,
                        holes=m,cash_floor=wc if sufficient else None,ndu_floor=wu if sufficient else None,passed=ok if sufficient else None))
            for day in labels:
                idx=mask&(x.h==day);c0,l0,h0,m0=pay[idx].sum(0)
                daily.append(dict(panel=x.k,arm=name,group=group,utc=int(day),lag=LAGS[l],fee=f,hours=int(idx.sum()),
                            trades=abs(a0[idx]).sum(),known_cash=c0,lower=l0,upper=h0,holes=m0))
        slots=np.repeat(mask,4);act=a[slots];nom=allpay[1,.1][mask].sum(0)
        wc,wu=np.min(margins,0)
        unions=int((bad[slots]&(act!=0)).sum())
        totals.append(dict(panel=x.k,arm=name,group=group,hours=int(mask.sum()),dates=len(labels),trades=int(abs(act).sum()),
                    calls=int((act==1).sum()),puts=int((act==-1).sum()),active_dates=len(np.unique(x.t[slots][act!=0]//DAY)),
                    high_spread=int(((cost[slots]>limit)&(act!=0)).sum()),holes_union=unions,
                    cash_nominal=nom[0],lower_nominal=nom[1],upper_nominal=nom[2],holes_nominal=nom[3],
                    cash_floor=wc if sufficient else None,ndu_floor=wu if sufficient else None,
                    strict_margin=min(wc,wu)if sufficient and not unions else None,passed=passes if sufficient else None))
    return totals,rows,daily
def run(x,y,doc,limit):
    forecasts=[];dates=[];controls=[];stress=[];daily=[]
    for name in CONFIG:
        p={n:doc[x.k+'__'+name+'__'+n]for n in y.data}
        r,d=forecast_scores(x,y,p,name,limit)
        forecasts+=r;dates+=d
    for name in list(CONFIG)+CONTROL:
        a=doc[x.k+'__'+name+'__actions'];tab=doc[x.k+'__'+name+'__table']
        assert np.array_equal(a,execute(x,tab))
        r,s,d=policy_scores(x,y,a,name,limit);controls+=r;stress+=s;daily+=d
    for n,r in [('forecasts',forecasts),('dates',dates),('controls',controls),('stress',stress),('daily',daily)]:
        save(x.k+'_'+n+'.csv',r)
    return [r for r in forecasts if r['group']=='all'],[r for r in controls if r['group']=='all']
