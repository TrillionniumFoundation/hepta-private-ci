"""Extend an existing dual-pasting price table without changing a single original knot or model parameter."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from principal import load_engine
from native_credit import NativeReceiver

def extend(p,old,limit):
    q=p.Prices(p.Contract(**old['policy']));dx=old['knots'][1]-old['knots'][0]
    if limit<=old['knots'][-1]:raise ValueError('new endpoint must exceed the original table')
    grid=np.arange(old['knots'][-1]+dx,limit+.5*dx,dx)
    def E(x):return q.equity(np.log1p(x))/q.boundary
    def L(x):
        t=np.log1p(x)
        return (q.A*q.hit(t)+(q.c/q.q-q.p.recovery*q.boundary/q.p.maturity)*q.hit(t,q.q))/q.boundary
    def slope(fn,x):
        h=2e-5
        return (fn(x+h)-fn(x-h))/(2*h)
    pairs={'equity':E,'credit':L,'credit_slope':lambda x:slope(L,x),'equity_slope':lambda x:slope(E,x)}
    table={**old,'knots':old['knots']+grid.tolist()}
    for name,f in pairs.items():table[name]=old[name]+[f(x) for x in grid]
    recv=NativeReceiver(table,'native');errors=[]
    for x in [3.,4.,6.,9.,12.,16.]:
        exact=quad(lambda v:1/np.sqrt(.22**2+.1*E(v)+.072*L(v)),0,x,epsabs=2e-12,epsrel=2e-12)[0]
        errors.append(dict(x=x,exact=exact,table=float(recv.z(x)),error=float(abs(exact-recv.z(x)))))
    return table,errors

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for v in ['source','previous','output','checks']:ap.add_argument(v,type=Path)
    a=ap.parse_args();t,e=extend(load_engine(a.source),json.loads(a.previous.read_bytes()),16.)
    a.output.write_text(json.dumps(t,separators=(',',':'))+'\n');a.checks.write_text(json.dumps(e,indent=2)+'\n')