"""Compare inverse reuse by direct dual editing and by a preconditioned loss gradient."""
from pathlib import Path
from time import perf_counter_ns as tick
import sys
import numpy as np
import protected_stream as s

ce,m,require = s.ce,s.m,s.require


def adjoint(output,target,sign):
    # Reverse derivative of sign * ||output-target||^2 / 2 w.r.t. its preactivation.
    return sign*(output-target)


class Reverse(s.Student):
    # The same cached inverse transports the gradient in the projected feature span.
    def _added_coefficient(self,k,d,pivot):
        g = adjoint(k@self.c,d,1)
        return -g/pivot

    def _removed_coefficient(self,mask,j,b,r):
        g = adjoint(self.g[j]@self.c,self.d[j],-1)
        return self.c[mask]-np.outer(b,g)/r


def explicit(z,d,v,b,sign):
    """Direct feature-space Newton step for a signed row change."""
    gram = np.eye(z.shape[1])+z.T@z
    old = np.linalg.solve(gram,z.T@d)
    g = np.outer(v,adjoint(v@old,b,sign))
    new = gram+sign*np.outer(v,v)
    return old-np.linalg.solve(new,g),np.linalg.solve(new,z.T@d+sign*np.outer(v,b))


def check(data,cache,path):
    x,y,old,prior,tests,_ = data
    q = np.vstack([old,*[a for a,_,_ in tests.values()]])
    parent = 2*prior
    h,r = [cls(parent,cache,"schur") for cls in (s.Student,Reverse)]
    maximum = anchor = residual = coefficient = 0.
    count = 0
    for e in path:
        update = s.apply(h,e,x,y)
        require(update==s.apply(r,e,x,y))
        if not update:
            continue
        count += 1
        out,rev = [ce.scores(q,t.model,"factor") for t in (h,r)]
        require(np.array_equal(m.top(out),m.top(rev)))
        require(np.array_equal(m.top(rev[:len(old)]),m.top(old@parent)))
        coefficient = max(coefficient,s.magnitude(h.c-r.c))
        maximum = max(maximum,s.magnitude(out-rev))
        anchor = max(anchor,s.magnitude(rev[:len(old)]-old@parent))
        residual = max(residual,s.magnitude(r.g@r.c+r.c-r.d))
    s.terminal(h)
    s.terminal(r)
    require(count==228 and max(maximum,anchor,residual,coefficient)<1e-8)
    return dict(changes=count,rows=len(q),max_error=maximum,max_anchor=anchor,
                max_normal=residual,max_coefficient=coefficient)


def summary(rows):
    # The order of columns is fixed regardless of execution order.
    v = np.array(rows)
    ratio = v[:,1]/v[:,0]
    wins = int((ratio>1).sum())
    losses = int((ratio<1).sum())
    return dict(direct_ns=float(np.median(v[:,0])),reverse_ns=float(np.median(v[:,1])),
                reverse_over_direct=float(np.median(ratio)),direct_wins=wins,reverse_wins=losses,
                direct_advantage=bool(np.median(ratio)>=1.1 and wins>=27) if len(v)==30 else None,
                reverse_advantage=bool(np.median(1/ratio)>=1.1 and losses>=27) if len(v)==30 else None)


def run(*paths):
    data = s.setup(*paths)
    x,y,old,prior,_,teachers = data
    path = list(s.events(teachers,s.BITS,s.BITS))
    frozen,parent = ce.cache(old),2*prior
    verification = check(data,frozen,path)
    times = []
    for rep in range(-2,30):
        row = [0,0]
        for i in ((0,1) if rep%2==0 else (1,0)):
            cls = (s.Student,Reverse)[i]
            start = tick()
            student = cls(parent,frozen,"schur")
            for event in path:
                s.apply(student,event,x,y)
            row[i] = tick()-start
            s.terminal(student)
        if rep>=0:
            times.append(row)
    return dict(verification=verification,ns=times,summary=summary(times),
                direct_first=summary(times[::2]),reverse_first=summary(times[1::2]),
                scope="fixed-projection, common inverse, local, 260 events",production=False)


if __name__=="__main__":
    print(m.encode(run(*map(Path,sys.argv[1:]))).decode())
