"""Before-label support check. Produces descriptive summaries only."""
from source import *
from renewal import beta,spectral
from evaluate import slices
from models import inputs,features,SEED,RIDGE
def main():
    units=plan();x=units['B'];(pos,neg),norm=inputs(x,'',True)
    z=np.r_[pos,neg];mu=norm[0];sigma=norm[1]
    rng=np.random.default_rng(SEED);P=rng.normal(size=(z.shape[1],32));bias=rng.normal(scale=.25,size=32)
    F=features(z,P,bias);center=F.mean(0);F-=center;cov=np.linalg.inv(F.T@F+RIDGE*len(z)*np.eye(F.shape[1]))
    leverage=lambda h:np.sum((h@cov)*h,1)
    upper=np.quantile(leverage(F),.95);limit=np.quantile(x.cost,.95)
    hourset=np.unique(x.mark//3600000%24);base=(x.mark//3600000)%24
    dist=np.bincount(base,minlength=24)/len(base);rows=[]
    for k,u in units.items():
        p=beta(u);law,_=spectral(p);(v,_),_=inputs(u,'',True,norm)
        levy=leverage(features(v,P,bias)-center)
        X,_=design(u);clipped=(abs((X-mu)/sigma)>4).sum(1)
        for n,m in slices(u):
            if not m.any():continue
            sel=m[u.ix//4]
            if not sel.any():continue
            clock=(u.mark[sel]//3600000)%24;TV=.5*abs(np.bincount(clock,minlength=24)/len(clock)-dist).sum()
            cost=u.cost[sel];f=law[sel]
            rows.append(dict(panel=k,group=n,hours=int(m.sum()),dates=int(len(np.unique(u.h[m]))),
                inputs=int(sel.sum()),active_dates=int(len(np.unique(u.day[sel]))),fresh_hours=int((m&u.fresh[::4]).sum()),
                max_spread=cost.max(),median_spread=np.median(cost),spread_over_B95=int((cost>limit).sum()),
                spread_over_Bmax=int((cost>x.cost.max()).sum()),age_median=np.median(u.age[sel]),
                posterior_mean_300var=np.mean(p[sel]/12.5),model_hit=1-f[:,0].mean(),model_reset=f[:,2].mean(),
                elapsed_median=-np.median(u.raw[sel,0,0])/1e3,clock_total_variation=TV,
                absent_hour_input_count=int((~np.isin(clock,hourset)).sum()),
                outlier_rows=int((clipped[sel]>0).sum()),high_leverage=int((levy[sel]>upper).sum())))
    save('covariate.csv',rows)
if __name__=='__main__':main()
