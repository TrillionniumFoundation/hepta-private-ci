"""No future inputs to the gate. The affine cost link can encode a finite endpoint."""
from pathlib import Path
import json,sys,numpy as np
from scipy.optimize import brentq
from checks import BASE,setup,run,hazard
sys.path.insert(0,str(BASE.parent))
from label_boundary.study import phys
def enumerate_paths(e,g,pi,f,wait):
    z=0.
    stat=np.zeros(17)
    paths=0
    def recurse(t,i,ready,p,a):
        nonlocal z,stat,paths
        if t==len(e):
            paths+=1
            z+=p
            stat+=a*p
            return
        j=g[t]
        if ready:
            for k in range(5):
                w=a.copy();w[k]+=1;w[5+j]+=1
                recurse(t+1,k,not wait,p*f[j]*pi[k]*e[t,k],w)
            w=a.copy();w[11+j]+=1
            recurse(t+1,i,True,p*(1-f[j])*e[t,i],w)
        else:recurse(t+1,i,True,p*e[t,i],a)
    for i in range(5):
        a=np.zeros(17);a[i]=1
        recurse(1,i,True,pi[i]*e[0,i],a)
    return -np.log(z),stat/z,paths
def check():
    g=np.array([4,1,0,2,3],'u1')
    rng=np.random.default_rng(43)
    peak=[]
    for wait in (False,True):
        for k in range(3):
            e=rng.uniform(.001,.6,(len(g),5))
            pi=rng.dirichlet(np.ones(5))
            f=rng.uniform(.1,.9,6)
            val,s=run(e,g,pi,f,wait,len(g))
            ref,q,n=enumerate_paths(e,g,pi,f,wait)
            err=max(abs(ref-val[0]),np.max(abs(s-q)))
            assert err<1e-11
            peak.append([float(err),n])
    return peak
def compile_f(f,cell):
    d=brentq(lambda d:hazard(d)-f,.034,.146,xtol=1e-15)
    t=(d-.034)/.112
    x=.03+.1*t
    c=-.004-.012*t
    def values(k):
        z=cell.curve(k)
        u=cell.extension(x)[0]+z['coefficient']*np.exp(-1.5*x)
        a=np.exp(-1.5*(x-k))
        p=(4*a-a**4)/3
        cost=z['stationary_cost']
        feedback=.25*(.13738605990489974*u-1.25*p)
        return float(cost),float(u),float(p),float(feedback)
    low=cell.curve(-.004)['stationary_cost']
    scale=cell.curve(-.016)['stationary_cost']-low
    cost,u,p,v=values(c)
    b=(cost-low)/scale-v
    k=brentq(lambda a:values(a)[0]-low-scale*(b+values(a)[3]),-.01601,-.00399,xtol=1e-15)
    error=abs(hazard(x-k)-f)
    assert error<2e-12 and abs(k-c)<2e-12
    return dict(hazard=f,x=x,c=c,c_hat=k,U=u,P=p,K=cost,affine_drive=b,abs_error=error)
if __name__=='__main__':
    setup()
    r=json.loads((BASE/'RESULT.json').read_text())
    p=phys().cell
    z={arm:[compile_f(f,p) for f in r['fit'][arm]['hazards']] for arm in ('constant','no_wait','physical')}
    out=dict(paths=check(),physical=z,verified=True)
    print(json.dumps(out,allow_nan=False,indent=2))
