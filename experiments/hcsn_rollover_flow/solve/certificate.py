"""A priori finite-horizon Q24 certificates relative to supplied float64 commands."""
from .quant import (encode, Q, shifted, A, C, D, DT, EPS, np, sequences, HERE,
                    argparse, Path, save)
from fractions import Fraction as F
from math import ceil


DELTA=F(1,2*Q)
GRID=1<<70


def up(x):
    return F(ceil(x*GRID),GRID)


def exact(table):
    return [F(int(x),Q) for x in encode(table)]


class Cell:
    def __init__(self,L):
        self.k,self.b,self.c,self.d,self.r,self.f,self.g=exact(shifted(L))
        self.a,self.lag,self.retain,self.dt,self.e=exact([A,C,D,DT,DT*EPS])
        self.j=1-self.dt*(self.k+self.r),self.dt,self.e*self.r,1-self.e
        assert L>=8192
        # With state magnitudes <= 1/2 all polynomial and scalar operations
        # remain within +/-8, and the active cubic contains z/L.
        assert abs(self.k)<2 and abs(self.r)<1
        assert max(map(abs,(self.b,self.c,self.d,self.f,self.g)))<F(1,1000)
        assert max(map(abs,(self.a,self.lag,self.retain,self.dt,self.e)))<=1

    def bound(self,P):
        """P[t] bounds the magnitude of each stored command. J^i keeps sign cancellation."""
        a,b,c,d=self.j
        powers=[(F(1),F(0),F(0),F(1))]
        for i in range(len(P)):
            x,y,z,w=powers[-1]
            powers.append((a*x+b*z,a*y+b*w,c*x+d*z,c*y+d*w))
        v=p=wx=wy=F(0)
        shocks=[]
        traj=[]
        for now in P:
            u=up(wx+p)
            assert max(now,v)<=F(1,4) and max(u,wy+v)<=F(1,2)
            k=abs(self.d)*u+DELTA
            k=(k+abs(self.c))*u+DELTA
            k=(k+abs(self.b))*u+DELTA
            k=k*u+DELTA
            r=abs(self.g)*u+DELTA
            r=(r+abs(self.f))*u+DELTA
            r=r*u+DELTA
            sx=abs(a-self.a)*p+abs(b)*(k+r)+3*DELTA
            sy=abs(c-self.lag)*p+abs(d-self.retain)*v+abs(self.e)*r+3*DELTA
            shocks.append((up(sx),up(sy)))
            wx=wy=F(0)
            for (x,y,z,w),(l,m) in zip(powers,reversed(shocks)):
                wx+=abs(x)*l+abs(y)*m
                wy+=abs(z)*l+abs(w)*m
            wx,wy=up(wx),up(wy)
            traj.append(wx)
            v=up(abs(self.retain)*v+abs(self.lag)*p+2*DELTA)
            p=now
        assert max(p+wx,v+wy)<=F(1,2)
        return traj


def column(cell,amp,ratio,local=False):
    """Error on z_T after the two cells and one extra diagonal scaling."""
    dd=exact([float(ratio)])[0]
    assert 0<=dd<=1 and 0<=ratio<=1
    if local:
        rounded=exact([float(t) for t in amp])
        p=list(map(abs,rounded))
        err=[dd*b+abs(dd*q-t*ratio)+DELTA
             for b,t,q in zip(cell.bound(p),amp,rounded)]
    else:
        p=[abs(t)+DELTA for t in amp]
        err=[dd*(b+DELTA)+abs(t)*abs(dd-ratio)+DELTA
             for b,t in zip(cell.bound(p),amp)]
    ref=[abs(t)*ratio for t in amp]
    p2=[a+b for a,b in zip(ref,err)]
    w=cell.bound(p2)[-1]
    return dd*(w+err[-1])+ref[-1]*abs(dd-ratio)+DELTA


def certify(root,task,folder):
    seed,y,ref,mean,h,ratio,sigma,v,seconds,_=sequences(root,task,folder)
    N,T,r=h.shape
    assert np.max(np.abs(h))<=.125 and r<=9
    # Reference arithmetic is exact rational after receiving binary64 h,D,V,mean/sigma.
    bias=list(map(F,mean/sigma))
    qb=exact(mean/sigma)
    rr=list(map(F,ratio))
    V=[list(map(F,line)) for line in v]
    QV=[exact(line) for line in v]
    assert np.max(np.abs(v))<=1 and max(map(abs,bias))<=1
    C=len(bias)
    cases=[]
    for i,row in enumerate(h[:,-1]):
        diag=[F(t)*d**2 for t,d in zip(row,rr)]
        result=[bias[j]+sum(z*line[j] for z,line in zip(diag,V)) for j in range(C)]
        win=max(range(C),key=result.__getitem__)
        assert win==ref[i].argmax()
        margins=[result[win]-result[j] for j in range(C) if j!=win]
        cases.append((i,win,margins,diag))
    rows=[]
    for power in range(13,20):
        L=2**power
        cell=Cell(L)
        # One bound for the entire batch, then tighten only the uncovered cases.
        e=[column(cell,[F(1,8)]*T,d) for d in rr]
        def radius(e):
            return [(r+1)*DELTA+sum(err*abs(line[j])+DELTA/8
                    for err,line in zip(e,QV)) for j in range(C)]
        # All |Q(z)|<=1/2+DELTA and |Q(V)|<=1, so every partial sum fits for r<=9.
        worst=max(radius(e))
        fast=0
        safe=0
        for i,win,margins,diag in cases:
            if min(margins)>2*worst:
                fast+=1
                safe+=1
                continue
            specific=[column(cell,list(map(F,h[i,:,k])),d,True) for k,d in enumerate(rr)]
            def pair(j):
                # Fixed coefficient bias has known sign. Compare the two
                # columns directly to retain common-mode cancellation.
                static=qb[j]-bias[j]-qb[win]+bias[win]
                static+=sum(z*(line[j]-line[win]-w[j]+w[win])
                            for z,line,w in zip(diag,QV,V))
                dynamic=sum(err*abs(line[j]-line[win])
                            for err,line in zip(specific,QV))
                return static+dynamic+2*r*DELTA
            rivals=[j for j in range(C) if j!=win]
            safe+=int(all(m>pair(j) for j,m in zip(rivals,margins)))
        rows.append(dict(task=task,seed=seed,L=L,n=N,uniform=fast,certified=safe,
                         max_coordinate_normalized_bound=float(worst),
                         min_normalized_margin=float(min(min(gaps) for _,_,gaps,_ in cases))))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('tasks',nargs='+',choices=('av','har','digits'))
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    for task in args.tasks:
        rows=certify(args.root,task,args.out)
        save(args.out/(task+'_certificate.csv'),rows)
        print(task,[(r['L'],r['uniform'],r['certified']) for r in rows],flush=True)
