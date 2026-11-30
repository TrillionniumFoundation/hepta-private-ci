"""Check the ordinary-function port, drift domain, first derivatives, and scalar semigroup defect."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns
import numpy as np
import torch
from scipy.special import gammaln,kv
from gamma_closed_port import logtails,partials,torch_hit_probability
from gamma_precision import tails
from coarsened_fit import chart
from full_price_force import module
from true_debt import family
from voltage_history import hist_obs


def laplace(c,k,b):
    return np.exp(np.log(2)+.5*k*np.log(b*c)-gammaln(k))*kv(k,2*np.sqrt(b*c))


def main():
    ap=argparse.ArgumentParser()
    for f in ['pricing','pde-component','bond','fitted','prices','output']:ap.add_argument('--'+f,type=Path,required=True)
    ap.add_argument('--data',type=Path,nargs='+',required=True);a=ap.parse_args();read=lambda p:json.loads(p.read_text())
    cases=[(.7,0,1.3,.45,1.),(.95,-1.1,2.1,.85,2.),(4.,-.9,2.3,1.48,3.),(1.6,.4,.9,3.,.7),
           (1.,-1.,1.,.5,1.),(.05,-3.,.1,.55,1.),(2.,-.4,1.6,3.,2.),(4.,2.,.1,10.,1.)]
    worst=np.zeros(5);cdferr=0.
    for c in cases:
        d,m,b,k,t=c;ans=partials(*c)
        l0,l1=logtails(*c);S,F,_,_=tails(np.array([d]),np.array([m]),np.array([b]),k,t)
        cdferr=max(cdferr,float(abs(np.exp(l1)-np.exp(F[0]))))
        for i in range(5):
            h=min(abs(c[i])*.00005 if c[i] else 1e-5,1e-5);p=list(c);n=list(c)
            p[i]+=h;n[i]-=h
            num=(np.exp(logtails(*p)[1])-np.exp(logtails(*n)[1]))/(2*h)
            worst[i]=max(worst[i],abs(ans[i]-num))
    assert max(worst)<5e-7 and cdferr<3e-9
    ar=np.array(cases)
    args=[torch.tensor(z.copy(),dtype=torch.float64,requires_grad=True) for z in ar.T]
    # Include real data from both beta+2md signs, exactly zero, and the half-shape case.
    ad=bool(torch.autograd.gradcheck(torch_hit_probability,args,eps=1e-6,atol=3e-6,rtol=3e-5))
    bscalar=torch.tensor(2.2,dtype=torch.float64,requires_grad=True)
    arr=torch.tensor([.5,.8,1.3],dtype=torch.float64)
    broadcast=bool(torch.autograd.gradcheck(lambda b:torch_hit_probability(arr,arr*0,b,arr+1,arr+1),[bscalar],
                                            eps=1e-6,atol=3e-6,rtol=3e-5))
    pp=module('ordinary_gamma_closed_check',a.pde_component);pr=pp.reference(a.pricing);debt=read(a.bond)['arms']
    price=read(a.prices)['1']['arms'];par=read(a.fitted)['fits'];datasets={}
    for f in a.data:
        ob=read(f);cap=max(max(max(r[0],r[5]) for r in s['rows']) for s in ob.values());bench={}
        for name,pde,model in [('bond',family(pp),debt['full']),('power',pp,price['full']),
                              ('no_credit',family(pp),debt['remove_L']),('uniform',None,None)]:
            g=chart(pde,pr,model,cap) if model else None;rec=[hist_obs(s['rows'],model,g,True) for s in ob.values()]
            R=par[name];p=np.array(R['starts'][R['best']]['param']);k=p[-1]
            d=np.concatenate([x['dx'] for x in rec]);m=np.concatenate([x['design']@p[:6] for x in rec])
            beta=k*np.exp(-np.concatenate([x['design6']@p[6:-1] for x in rec]))
            Q=[];C=[]
            for j in range(5):
                st=perf_counter_ns();ls,lf,_,_=tails(d,m,beta,k,20.);Q.append((perf_counter_ns()-st)*1e-6)
                st=perf_counter_ns();S,F=logtails(d,m,beta,k,20.);C.append((perf_counter_ns()-st)*1e-6)
            err=max(abs(ls-S).max(),abs(lf-F).max())
            assert err<2e-6
            bench[name]=dict(n=len(d),nonpositive_shifted_rates=int((beta+2*m*d<=0).sum()),
                             max_log_tail_error=float(err),quadrature_median_ms=float(np.median(Q)),ordinary_median_ms=float(np.median(C)))
        datasets[f.name]=bench
    c=.5;k=1.4765;b=1.
    x=laplace(2*c,k,b);y=laplace(c,k,b)**2
    a.output.write_text(json.dumps(dict(numerical_derivative_max=worst.tolist(),independent_hit_error=cdferr,
                     torch_gradcheck=ad,broadcast_gradcheck=broadcast,physical= datasets,
                     semigroup=dict(single_interval=float(x),two_independent_halves=float(y),gap=float(x-y))),
                     separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
