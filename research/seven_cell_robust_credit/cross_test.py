"""Exhaust the continuous budget breakpoints independently of the fast oracle."""
import json
import numpy as np

from cross_plan import CHARGE, vertex, outlook, plan


def benefit(g, h, b):
    def best(v,mass):
        gains = sorted([max(0.,float(x)) for x in v],reverse=True)
        return sum(x*min(1.,max(0.,mass-i)) for i,x in enumerate(gains))
    def at(x):
        value = best(abs(g[0,:h]+g[1,:h])-2*CHARGE,x)
        return value + sum(best(abs(r[h:])-CHARGE,b-x) for r in g)
    cases = set([0.,b])
    for j in range(int(b)+1):
        cases.update([float(j),b-j])
    return max(map(at,cases))


def test():
    rng = np.random.default_rng(71743)
    checks = 0
    high = 0.
    for k in [1,2,3,4,8,9,10,16,32,63,64]:
        n = 256
        g = rng.normal(0.,.013,(n,2,k))
        g[::4] = rng.integers(-4,5,(64,2,k))*CHARGE
        h = rng.integers(0,k+1,n)
        b = rng.uniform(0.,9.,n)
        b[0:10] = np.arange(10)
        b[10:19] = np.arange(9)+.5
        b[19:28] = np.nextafter(np.arange(1,10,dtype=float),0)
        common = np.arange(k)[None,None,:] < h[:,None,None]
        v = vertex(g,common,b)
        assert np.all(abs(v) <= 1.) and np.all(abs(v).sum(axis=2) <= b[:,None]+1e-12)
        assert np.all((v[:,0] == v[:,1]) | ~common[:,0])
        realized = -(v*g+CHARGE*abs(v)).sum(axis=(1,2))
        for i in range(n):
            error = abs(benefit(g[i],h[i],b[i])-realized[i])
            assert error < 1e-12
            high = max(high,error)
            checks += 1
    # Check row separability under unrelated companions and reversal of row order.
    checks_rows = 0
    for t in [0,1,2,14,15,16,31,32,47,48,62,63]:
        state = rng.normal(0,.09,(6,3))
        now = np.array([.4,-.5,0.,0.,.2,-.3])
        first = np.array([.4,-.5,0.,0.,0.,0.])
        second = np.array([.4,-.5,0.,0.,.01,-.01])
        budgets = np.array([1.,0.,.95,.4,.01,.865])
        for r in ["split","hold","mean"]:
            paths,k = outlook(t,first,second,now,r)
            y = plan(state,paths,k,budgets)
            z = plan(state[::-1],paths[::-1],k[::-1],budgets[::-1])
            assert np.allclose(y,z[::-1],atol=1e-11,rtol=0)
            for i in range(6):
                row = slice(i,i+1)
                p = plan(state[row],paths[row],k[row],budgets[row])
                assert abs(p[0]-y[i]) < 1e-10
                checks_rows += 1
    print(json.dumps(dict(oracle=checks,max_error=high,single_row=checks_rows),sort_keys=True))


if __name__ == "__main__":
    test()
