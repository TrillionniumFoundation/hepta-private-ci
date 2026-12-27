"""Independent scalar exhaustive oracle and immutable policy replay."""
import itertools
import math
import numpy as np
import switch as b


def scalar(p,q,e,route=None,preset=False):
    def ce(a,l,r,eta):
        if eta==0:
            return (1-a)*l+a*r
        return -math.log((1-a)*math.exp(-eta*l)+a*math.exp(-eta*r))/eta

    def value(i,s=0,j=0,t=0):
        out = list(q)
        price = 32
        if i:
            price += 8+[4,8,8,16][i-1]
            if s:
                out[i-1]=1.
            if j:
                price += [4,8,8,16][j-1]
                if t:
                    out[j-1]=1.
        if not j:
            price += 1
        return sum(out)/8+min(out)/2-price/256

    def child(i,s,j):
        if not j:
            return value(i,s)
        return ce(p[j-1],value(i,s,j,0),value(i,s,j,1),e[i])

    if route is None:
        options = [(0,0,0)]+[(i,j,k) for i in range(1,5)
             for j,k in itertools.product(range(5),repeat=2) if not preset or j==k]
    else:
        options = [route]
    return max(ce(p[i-1],child(i,0,j),child(i,1,k),e[0]) if i else value(0)
               for i,j,k in options)


def test():
    x,q,p,_ = b.sample(314,80,False)
    p[:16] = np.array(list(itertools.product((0.,1.),repeat=4)))
    q[:3] = np.arange(3)[:,None]/2
    q[3:7] = np.eye(4)
    tr = b.table(q)
    checks = 0
    err = []
    for e in (b.RISK, *(np.full(5,f) for f in b.TUNE)):
        for pre in (True,False):
            (a,t),val = b.policy(tr,p,e,preset=pre)
            for z in range(len(p)):
                ans = scalar(p[z],q[z],e,preset=pre)
                route = (a[z],*t[z,a[z]-1]) if a[z] else (0,0,0)
                if pre:
                    assert route[1]==route[2]
                alt = scalar(p[z],q[z],e,route)
                err.extend([abs(ans-val[z]),abs(alt-val[z])])
                checks += 2
    (a,t), v = b.policy(tr,p,fixed=True)
    assert len(set(a))==1 and np.all(t==t[0,:,:1])
    constant = [b.reduce(np.array([scalar(w,g,b.RISK,(i,j,j)) for w,g in zip(p,q)]))
                for i in range(5) for j in range(5) if i or not j]
    err.append(abs(b.reduce(v)-max(constant)))
    assert max(err)<4e-15
    for bad in (np.nan,-.01,1.1):
        r = p.copy()
        r[0,0]=bad
        try:
            b.policy(tr,r)
        except ValueError:
            continue
        raise AssertionError('invalid probability')
    print(dict(individual=checks,best_fixed=1,worst=max(err)))


if __name__=='__main__':
    test()
