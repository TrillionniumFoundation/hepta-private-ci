"""A small, process-local, single-event-loop store for the approved public menu replay."""
from dataclasses import dataclass
import numpy as np

from massive_panel import require


class Readout:
    def __init__(self,base,ridge):
        require(base.ndim==2 and ridge>0 and np.isfinite(base).all(),"initial weights")
        self.base = np.array(base,dtype=float,copy=True)
        self.base.setflags(write=False)
        self.ridge = ridge
        self.inverse = np.eye(len(base))/ridge
        self.w = self.base.copy()

    def proposed(self,x,a,sign):
        require(sign in (-1,1) and type(a) is int and 0<=a<self.w.shape[1],"edit")
        u = self.inverse@x
        denominator = 1+sign*(x@u)
        require(np.isfinite(denominator) and denominator>1e-8,"downdate")
        err = -(x@self.w)
        err[a]+=1.
        gain = sign*u/denominator
        p = self.inverse-np.outer(gain,u)
        w = self.w+np.outer(gain,err)
        require(np.isfinite(p).all() and np.isfinite(w).all(),"finite edit")
        return p,w

    def replace(self,pair):
        self.inverse,self.w = pair


class Ledger:
    def __init__(self,n,base,ridge):
        self.fit = Readout(base,ridge)
        self.bits = np.zeros(n,dtype=np.int64)
        self.target = np.full(n,-1,dtype=np.int64)

    def stage(self,x,i,who,value,add):
        old = int(self.bits[i])
        a = int(self.target[i])
        if add:
            require(not old&who and (old==0 or a==value),"source or target conflict")
            changed = old|who
            edit = None if old else self.fit.proposed(x,value,1)
            return changed,value,edit
        require(old&who,"absent source")
        changed = old&~who
        edit = None if changed else self.fit.proposed(x,a,-1)
        return changed,a if changed else -1,edit

    def apply(self,i,update):
        self.bits[i],self.target[i],edit = update
        if edit is not None:
            self.fit.replace(edit)
            return 1
        return 0

    def validate(self,x):
        idx = np.flatnonzero(self.bits)
        z = x[idx]
        fit = self.fit
        require(np.all(self.target[self.bits==0]==-1) and np.all(self.target[idx]>=0),"membership")
        a = z.T@z+fit.ridge*np.eye(z.shape[1])
        b = z.T@np.eye(fit.w.shape[1])[self.target[idx]]+fit.ridge*fit.base
        w = np.linalg.solve(a,b)
        errors = [float(np.max(abs(w-fit.w))),float(np.max(abs(a@fit.inverse-np.eye(len(a)))))]
        require(max(errors)<1e-8,"edit disagreement")
        return errors


@dataclass(frozen=True,eq=False)
class Turn:
    source:int
    row:int


class Local:
    """Only trusted host code owns this store. Public immutable feature table, mutable readouts."""
    def __init__(self,x,owner,prior,lam):
        n,d = x.shape
        require(n>0 and d==64 and prior.shape==(d,60) and sorted(set(owner))==list(range(18))
                and len(owner)==60 and np.isfinite(x).all(),"panel")
        self.x = x.copy()
        self.owner = np.array(owner,copy=True)
        self.x.setflags(write=False)
        self.owner.setflags(write=False)
        self.route = Ledger(n,np.zeros((d,18)),4)
        self.leaf = Ledger(n,prior,lam)
        self.active = {}
        self.pending = set()
        self.delivered = set()

    def grant(self,who,*,learn,steps):
        require(type(who) is int and who in (1,2,4) and who not in self.active
                and learn is True and type(steps) is bool,"explicit grant")
        self.active[who] = steps

    def begin(self,who,i):
        require(type(who) is int and who in self.active and type(i) is int and
                0<=i<len(self.x),"consent")
        t = Turn(who,i)
        self.pending.add(t)
        return t

    def cancel(self,t):
        self.pending.discard(t)

    def deliver(self,t,service,intent,*,route_ok,complete):
        require(t in self.pending and t.source in self.active,"stale")
        self.pending.remove(t)
        who,i = t.source,t.row
        require(type(service) is int and type(intent) is int and 0<=intent<60 and
                self.owner[intent]==service and type(route_ok) is bool and type(complete) is bool and
                (not complete or route_ok),"evidence")
        if (who,i) in self.delivered:
            return "duplicate",0,0
        first = complete or route_ok and self.active[who]
        pending = []
        for ledger,admit,label in ((self.route,first,service),(self.leaf,complete,intent)):
            if admit:
                pending.append(ledger.stage(self.x[i],i,who,label,True))
            else:
                pending.append(None)
        # The single host loop does not await between validation and the two assignments.
        edits = [state.apply(i,v) if v is not None else 0 for state,v in
                 zip((self.route,self.leaf),pending,strict=True)]
        self.delivered.add((who,i))
        return ("complete" if complete else "prefix" if first else "reject"),*edits

    def revoke(self,who):
        require(type(who) is int and who in self.active,"not active")
        del self.active[who]
        self.pending = {t for t in self.pending if t.source!=who}
        self.delivered = {t for t in self.delivered if t[0]!=who}
        counts = []
        for state in (self.route,self.leaf):
            ids = np.flatnonzero(state.bits&who)
            changed = 0
            for i in ids:
                stage = state.stage(self.x[i],i,who,None,False)
                changed+=state.apply(i,stage)
            counts.append([len(ids),changed])
        return counts

    def verify(self):
        require(np.all((self.leaf.bits&self.route.bits)==self.leaf.bits),"domain support")
        good = self.leaf.bits!=0
        require(np.array_equal(self.route.target[good],self.owner[self.leaf.target[good]]),
                "legal leaves")
        return self.route.validate(self.x)+self.leaf.validate(self.x)
