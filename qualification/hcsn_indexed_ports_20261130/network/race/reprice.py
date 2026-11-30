"""Independently reprice emitted native walls and compare an alternative contract with the same race."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from scipy.integrate import quad
from scipy.interpolate import PchipInterpolator
from dataclasses import replace
from race import Race
from principal import load_engine

def run(args):
    table=json.loads(args.table.read_bytes());eng=load_engine(args.pricer)
    p=eng.Contract(**table['policy']);q0=eng.Prices(p);r=Race(table)
    old=eng.Prices(eng.Contract());xgrid=np.linspace(0,.9,2001)
    def independent_z(q,x,old_put):
        B=q.boundary
        def integ(s):
            y=np.log1p(s);e=q.equity(y)/B
            l=(1+s)**(-q.gamma)/q.gamma if old_put else q.credit_loss(y)/B
            return 1/np.sqrt(.22**2+.1*e+.072*l)
        return quad(integ,0,x,epsabs=1e-12,epsrel=1e-12)[0]
    # Alternative monotone inverse with high-resolution Simpson integration, checked below by full repricing.
    from scipy.integrate import cumulative_simpson
    xgrid=np.linspace(0,1.5,8193)
    y=np.log1p(xgrid);e=np.array([old.equity(v)/old.boundary for v in y]);l=(1+xgrid)**(-old.gamma)/old.gamma
    zgrid=cumulative_simpson(1/np.sqrt(.22**2+.1*e+.072*l),x=xgrid,initial=0.)
    alt_inverse=PchipInterpolator(zgrid,xgrid,extrapolate=False)
    results=[]
    for seed in [38071,38113,38287]:
        saved=np.load(args.out/f'{seed}.walls.npz')
        for k in [0,5,12,21,29,35]:
            native=saved['wall'][k,0];(q,_,m,_),z=r.decode(native)
            actual=[];wall_errors=[];alt=[]
            for wall,distance in zip(native,z):
                nominal=wall/q0.boundary;new=eng.Prices(replace(p,coupon=p.coupon*nominal,principal=p.principal*nominal))
                wall_errors.append(abs(new.boundary-wall))
                actual.append(independent_z(new,r.V/new.boundary-1,False))
                x=alt_inverse(distance);alt.append(independent_z(old,x,True))
            qa=r.rates(-2*np.log(actual))[0];qo=r.rates(-2*np.log(alt))[0]
            other_walls=r.V/(1+alt_inverse(z))
            results.append(dict(seed=seed,group=k,largest_native_wall_error=max(wall_errors),
                        native_coordinate_error=float(np.max(abs(z-actual))),reprice_probability_error=float(abs(qa-q).max()),
                        alternative_same_law_error=float(abs(qo-q).max()),alternative_wall_max_relative_difference=float(abs(other_walls/native-1).max())))
    return results
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['out','table','pricer']:p.add_argument(k,type=Path)
    a=p.parse_args();ret=run(a);(a.out/'independent.json').write_text(json.dumps(ret,indent=2)+'\n')