"""Grow a three-readout packing by preserving schedules not covered elsewhere."""
from base import *
from native import solve as direct

class Grow:
    def __init__(self,tasks,seed):
        self.tasks=tasks
        self.B=[system4(t) for t in tasks]
        self.n=len(tasks)
        self.rng=np.random.default_rng(seed)
        self.p=concat(self.B,list(range(len(tasks))))
        self.offset=np.r_[0,np.cumsum([len(z[0]) for z in self.B])]
        self.tab=np.repeat(np.arange(self.n),np.diff(self.offset))
        self.norm=np.maximum(1.e-8,(self.p[0]**2).sum(axis=1)+.25*(self.p[4]**2)*(self.p[2]**2).sum(axis=1))
        self.checks=Counter()
    def costs(self,x):
        return np.maximum.reduceat(deficit(x,self.p),self.offset[:-1])
    def note(self,X):
        d=np.stack([self.costs(x) for x in X])
        count=(d< -1.e-8).sum(axis=0)
        return d,count
    def tilt(self,x,g,goal=1.22,steps=10):
        sel=np.zeros(self.n,dtype=bool)
        sel[list(g)]=True
        rows=np.flatnonzero(sel[self.tab])
        hazards=deficit(x,self.p)[rows]
        active=rows[hazards>=-.0005]
        if len(active)>160:
            active=rows[np.argsort(-hazards)[:150]]
        current=x
        start=np.inf
        self.checks['calls']+=1
        A,b,H,z,c,term=self.p
        for i in range(steps):
            arg=z[active]+H[active]@current[147:]
            val=np.tanh(.5*arg)
            slope=.5*(1-val*val)
            bas=val-slope*arg
            t=c[active]
            q=b[active]+GAP*goal-t*(bas+slope*z[active])
            mat=np.column_stack((A[active],(t*slope)[:,None]*H[active]))
            scale=np.maximum(1.e-10,np.linalg.norm(mat,axis=1))
            try:
                y,info=direct(mat/scale[:,None],q/scale,'direct')
            except (np.linalg.LinAlgError,RuntimeError,ValueError):
                self.checks['failed']+=1
                return None
            self.checks['solves']+=1
            if y@y>R*R+.005:
                return None
            v=deficit(y,self.p)
            gain=v[rows].max()
            if gain< -1.e-7 and y@y<R*R-1.e-9:
                self.checks['accepted']+=1
                return y
            if i>=2 and y@y>=R*R and abs(start-y@y)<1.e-7:
                return None
            start=y@y
            current=y
            add=rows[v[rows]>-.00006]
            active=np.union1d(active,add)
            if len(active)>200:
                return None
        return None
    def grow(self,X,loops=6,choices=24):
        X=list(X)
        for run in range(loops):
            d,count=self.note(X)
            missing=np.flatnonzero(count==0)
            print('round',run,len(missing),self.checks,flush=True)
            if len(missing)==0:break
            moved=False
            for i in self.rng.permutation(len(X)):
                d,count=self.note(X)
                needed=np.delete(d,i,axis=0).min(axis=0)>=-1.e-8
                g=np.flatnonzero(needed&(d[i]<-1.e-8)).tolist()
                old=np.flatnonzero(count==0)
                ix=old[np.argsort(d[i,old]*self.rng.uniform(.8,1.2,len(old)))]
                for j in ix[:choices]:
                    if d[i,j]<-1.e-8:continue
                    y=self.tilt(X[i],g+[j])
                    if y is None:continue
                    X[i]=y
                    d[i]=self.costs(y)
                    g=np.flatnonzero(needed&(d[i]<-1.e-8)).tolist()
                    moved=True
            if not moved:break
        print('final',self.note(X)[1].astype(bool).sum(),self.checks,flush=True)
        return X

if __name__=='__main__':
    tasks,_=data()
    t0=clock()
    mode=sys.argv[1]
    if mode=='verify':
        X=vectors('grown')
    else:
        opt=Grow(tasks,71955)
        X=opt.grow(vectors('four')[1:])
    obj=evidence(tasks,X)
    report(obj)
    write3('grown.json',obj,mode)
    print('cpu',(clock()-t0)/1.e9,flush=True)
