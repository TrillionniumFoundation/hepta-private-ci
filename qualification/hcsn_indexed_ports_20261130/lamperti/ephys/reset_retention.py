"""Exact per-reset persistence likelihood via contiguous Gamma blocks and Bernstein root isolation."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from scipy.special import gammaln,logsumexp
from post_spike import PERIOD,REF,arrays,chart,combine,cycle_times,diff,family,geom_data,hitlog,logtails,module


def blocks(d0,dr,m,b,k,events):
    """Log likelihood of every contiguous segment that shares one precision."""
    u,h=cycle_times(events,PERIOD,REF);n=len(u);M=n+int(h>0)
    d=np.r_[d0,np.full(n-1,dr)];table=np.full((M,M),-np.inf)
    for i in range(M):
        a=k;c=b;value=0.
        for j in range(i,M):
            if j==n:value+=float(logtails(dr,m,c,a,h)[0])
            else:
                value+=hitlog(d[j],m,c,a,u[j]);c+=(d[j]+m*u[j])**2/(2*u[j]);a+=.5
            table[i,j]=value
    return table


def polynomial(table,first):
    """Normalized Bernstein basis coefficients for the conditional path likelihood."""
    M=table.shape[0];dp=np.full((M+1,M+1),-np.inf);dp[0,0]=0.
    for end in range(1,M+1):
        for start in range(end):
            length=start+1
            dp[end,1:length+1]=np.logaddexp(dp[end,1:length+1],dp[start,:length]+table[start,end-1])
    degree=M-1
    # Number retained equals M minus number of separately redrawn blocks.
    loga=np.array([dp[M,M-j]-math.log(math.comb(degree,j))-first for j in range(degree+1)])
    high=loga.max()
    return np.exp(loga-high),float(high)


def evaluate(a,x):
    z=np.array(a,copy=True)
    while len(z)>1:z=(1-x)*z[:-1]+x*z[1:]
    return float(z[0])


def product(a,b):
    n=len(a)-1;m=len(b)-1
    x=np.array([math.comb(n,j)*a[j] for j in range(n+1)])
    y=np.array([math.comb(m,j)*b[j] for j in range(m+1)])
    raw=np.convolve(x,y)
    return raw/np.array([math.comb(n+m,j) for j in range(n+m+1)],dtype=float)


def half(a):
    rows=[a]
    while len(rows[-1])>1:rows.append((rows[-1][:-1]+rows[-1][1:])/2)
    return np.array([r[0] for r in rows]),np.array([r[-1] for r in rows[::-1]])


def roots(a):
    if np.all(a==0):return []
    todo=[(0.,1.,a)];rr=[]
    while todo:
        lo,hi,t=todo.pop()
        q=np.sign(t);q=q[q!=0];v=sum(q[:-1]!=q[1:])
        if not v:continue
        if v==1 and t[0]*t[-1]<0:
            x=brentq(lambda s:evaluate(t,s),0.,1.,xtol=1e-13);rr.append(lo+(hi-lo)*x);continue
        if hi-lo<1e-11:rr.append((hi+lo)/2);continue
        left,right=half(t);mid=(lo+hi)/2
        if left[-1]==0:rr.append(mid)
        todo.extend([(lo,mid,left),(mid,hi,right)])
    return sorted(set(rr))


def solve(rows):
    # Positive row normalizers cancel from the log-gradient. Differentiating
    # sum_i w_i log L_i gives a common positive denominator times N(c).
    groups=[(v,1/len(rows)/len(rs)) for rs in rows.values() for v in rs]
    D=np.ones(1);N=None
    for row,w in groups:
        q=row['basis'];deg=len(q)-1
        if not deg:continue
        term=w*product(D,deg*np.diff(q))
        N=term if N is None else product(N,q)+term
        D=product(D,q)
        scale=D.max();D/=scale;N/=scale
    critical=roots(N) if N is not None else []
    def objective(x):
        return -sum(w*(np.log(evaluate(r['basis'],x))+r['scale']) for r,w in groups)
    candidates=[0.,*critical,1.];best=min(candidates,key=objective)
    grid=np.linspace(0.,1.,1001);vals=[objective(x) for x in grid]
    if objective(best)>min(vals)+1e-9:raise ValueError('stationary isolation disagrees with grid')
    return dict(c=float(best),nll=float(objective(best)),critical=critical,
        endpoints=[float(objective(0)),float(objective(1))],derivative_degree=0 if N is None else len(N)-1,
        grid_best=float(grid[np.argmin(vals)]),nll_grid=[float(v) for v in vals[::50]])


def loadrows(raw,pp,pr,arm,par,xr):
    dd={d:arrays(v) for d,v in raw.items()};g=combine(dd);ch=chart(family(pp),pr,arm,max(2.25,max(g['x'])))
    out={}
    for d,v in dd.items():
        p=geom_data(v,ch,arm,par,'gamma');dr=p['z'](xr)/p['root'];one=[]
        for j,r in enumerate(raw[d]['rows']):
            ev=r[5]
            if not ev:continue
            ini=p['d'][j];D=dr[j];m=p['m'][j];b=p['beta'][j];k=p['k'];t=ev[0]
            tab=blocks(ini,D,m,b,k,ev);a,l=polynomial(tab,tab[0,0])
            H=max(0.,PERIOD-t-REF);newb=b+(ini+m*t)**2/(2*t)
            f1=np.exp(logtails(D,m,newb,k+.5,H)[1]) if H else 0.
            f0=np.exp(logtails(D,m,b,k,H)[1]) if H else 0.
            one.append(dict(basis=a,scale=l,f0=f0,f1=f1,n=len(ev)))
        if one:out[d]=one
    return out


def main():
    a=argparse.ArgumentParser()
    for name in ('data','debt','gamma','reset','pricing','pde-component','output'):a.add_argument('--'+name,type=Path,required=True)
    a.add_argument('--frozen',type=Path);z=a.parse_args();read=lambda p:json.loads(p.read_text())
    pp=module('retention_price',z.pde_component);pr=pp.reference(z.pricing);arm=read(z.debt)['arms']['full']
    gamma=read(z.gamma)['fits']['bond'];par=gamma['starts'][gamma['best']];xr=read(z.reset)['fits']['gamma_bond']['reset_margin']
    rr=loadrows(read(z.data),pp,pr,arm,par,xr)
    if z.frozen:fit=read(z.frozen)['fitted']
    else:
        fit=solve(rr);fit['leave_donor']={d:solve({k:v for k,v in rr.items() if k!=d}) for d in rr}
    by={};summary={}
    for name,x in [('refreshed',0.),('persistent',1.),('trained',fit['c']),('half',.5)]:
        by[name]={}
        for d,rows in rr.items():
            loss=[-np.log(evaluate(r['basis'],x))-r['scale'] for r in rows]
            p=np.array([x*r['f1']+(1-x)*r['f0'] for r in rows]);yes=np.array([r['n']>=2 for r in rows])
            by[name][d]=dict(loss=float(np.mean(loss)),brier=float(np.mean((p-yes)**2)),
                    predicted=float(p.sum()),observed=int(yes.sum()),windows=len(rows))
        summary[name]={k:(float(np.mean([v[k] for v in by[name].values()])) if k in ('loss','brier') else sum(v[k] for v in by[name].values())) for k in next(iter(by[name].values()))}
    gaps={k:diff([v['loss'] for v in by['trained'].values()],[v['loss'] for v in by[k].values()]) for k in by}
    z.output.write_text(json.dumps(dict(fitted=fit,summary=summary,trained_minus=gaps,by=by),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
