"""Sign-only HIA certificate. Exact fallback, no floating point."""
from mass_live import check,side

class Reader:
    def __init__(self,cell,bits=43):
        check(type(bits)is int and 1<=bits<=43,'head precision')
        cell._ready()
        self.cell=cell
        self.h=cell.h
        self.t=cell.t
        self.attempts=self.fallback=0
        p,m=cell.weights()
        self.shift=max(0,max(p+m).bit_length()-bits)
        def bound(x):
            return x>>self.shift,-((-x)>>self.shift)
        def table(a):
            constraints=[bound(x)for x in a]
            return [(self.h.gather(tuple(row))for row in zip(*constraints)),constraints]
        pp,qq=table(p),table(m)
        self.total=(tuple(pp[0]),tuple(qq[0]))
        self.rows=tuple(zip(pp[1],qq[1]))
    def _test(self,x,y,x0,y0,d,l,h,fallback):
        check(self.cell.t==self.t,'stale reader')
        self.attempts+=1
        low=self.h.score(x[0],y[1],x0[0],y0[1],d,l,h)[0]
        if low>0:return 1
        high=self.h.score(x[1],y[0],x0[1],y0[0],d,l,h)[0]
        if high<0:return -1
        if high==low:return 0
        self.fallback+=1
        return fallback()
    def direction(self,index=None):
        check(index is None or(type(index)is int and 0<=index<12),'slot')
        x,y=self.total if index is None else self.rows[index]
        return self._test(x,y,(0,0),(0,0),1,0,0,lambda:self.cell.direction(index))
    def aggregate(self,parent):
        return -side(parent)*self.direction()
    def component0(self,parent):
        return -side(parent)*self.direction(0)
    def compare(self,parent,lam=0,eta=0,den=1):
        side(parent)
        check(all(type(i)is int for i in (lam,eta,den))and min(lam,eta)>=0
              and den>0 and den+lam+eta<=65536,'utility coefficients')
        x,y=self.total
        x0,y0=self.rows[0]
        if parent==1:x,y,x0,y0=y,x,y0,x0
        return self._test(x,y,x0,y0,den,lam,eta,lambda:self.cell.compare(parent,lam,eta,den))
    def veto_floor(self,parent,eta=0,den=1,limit=48):
        """Smallest integer l in [0,limit] making the strict opposite-action score nonpositive."""
        check(type(limit)is int and limit>=0,'limit')
        if self.compare(parent,limit,eta,den)>0:return None
        a=-1;b=limit
        while b-a>1:
            c=(a+b)//2
            if self.compare(parent,c,eta,den)>0:a=c
            else:b=c
        return b
