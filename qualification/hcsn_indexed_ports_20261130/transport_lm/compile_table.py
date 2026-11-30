"""Create the absorbing, delayed-reset kernel and normalized price channels."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr


def compile_table(pricing_path):
    spec = importlib.util.spec_from_file_location('transport_pricer',pricing_path)
    pricing = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = pricing
    spec.loader.exec_module(pricing)
    sigma,nu,rho,h = .23,.2,.25,.25
    c=rho*sigma-nu
    a=np.hypot(c,sigma*np.sqrt(1-rho*rho))
    drift=.08-.02-.015+(nu*nu-sigma*sigma)/2
    s=sigma*np.sqrt((1-rho*rho)*h)
    nodes=np.array([.04,.12,.25,.45,.80])
    edges=np.r_[0.,(nodes[1:]+nodes[:-1])/2,np.inf]
    controls=np.linspace(-2,2,65)
    def exact(z,check=False):
        kk=np.zeros((6,6))
        for i,x in enumerate(nodes):
            m=x+drift*h+c*np.sqrt(h)*z
            k=2*x/(a*a*h)
            left,right=edges[:-1],edges[1:]
            def interval(mean):
                a0,b0=(left-mean)/s,(right-mean)/s
                return np.where(a0>=0,ndtr(-a0)-ndtr(-b0),ndtr(b0)-ndtr(a0))
            image=np.exp(-k*m+.5*(k*s)**2)
            alive=interval(m)-image*interval(m-k*s*s)
            kk[i,:5]=alive
            kk[i,5]=ndtr(-m/s)+image*ndtr((m-k*s*s)/s)
            if check:
                fn=lambda y: np.exp(-.5*((y-m)/s)**2)/(s*np.sqrt(2*np.pi))*(-np.expm1(-k*y))
                reference=np.array([quad(fn,l,r,epsabs=1.e-13)[0] for l,r in zip(left,right)])
                assert np.max(abs(reference-alive))<1.e-10
        # The previous tick's refractory mass resets at x=.25 now and cannot fire again this tick.
        kk[5,2]=1
        return kk
    table=np.stack([exact(z,j in (0,32,64)) for j,z in enumerate(controls)])
    interperror=max(np.abs(exact((a+b)/2)-(v+w)/2).max()
                    for a,b,v,w in zip(controls,controls[1:],table,table[1:]))
    assert table.min()>=-1.e-13 and abs(table.sum(2)-1).max()<1.e-12
    pricer=pricing.Prices(pricing.Contract(r=.065,payout=.02,sigma=a))
    equity=np.array([pricer.equity(x) for x in nodes])
    put=pricer.boundary/pricer.gamma*np.exp(-pricer.gamma*nodes)
    # Use the same refractory convention (no active quote) for price and moments.
    features=np.zeros((2,6,3))
    features[0,:5,0]=equity/equity.max()
    features[0,:5,1]=put/put.max()
    features[1,:5,0]=nodes/nodes.max()
    features[1,:5,1]=(nodes/nodes.max())**2
    features[:,5,2]=1.
    return dict(table=table.tolist(),features=features.tolist(),nodes=nodes.tolist(),
                upper_tail='all survivors above .625 assigned to node .8',reset_index=2,
                controls=controls.tolist(),step=h,absolute_midpoint_interpolation_error=interperror,
                row_sum_error=np.abs(table.sum(2)-1).max(),min_entry=table.min(),
                pricing=dict(boundary=pricer.boundary,gamma=pricer.gamma,equity=equity.tolist(),put=put.tolist()))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pricer',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args()
    result=compile_table(args.pricer)
    args.output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print({key:result[key] for key in ['absolute_midpoint_interpolation_error','row_sum_error','min_entry','pricing']})
