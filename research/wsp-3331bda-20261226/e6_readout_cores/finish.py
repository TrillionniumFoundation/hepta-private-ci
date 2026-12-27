"""Split assignment at the lowest observed deficit and refit each entire group."""
from squeeze import *

def settle(B,ids,start):
    p=concat(B,ids)
    A,b,H,z,c,term=p
    if np.linalg.norm(start)<R and np.max(deficit(start,p))<-1.e-8:
        return start
    x=start.copy()
    for goal in (1.18,1.025,1.001):
        target=b+goal*GAP
        def margins(w):
            return A@w[:147]+c*np.tanh(.5*(z+H@w[147:]))-target
        def jac(w):
            d=np.tanh(.5*(z+H@w[147:]))
            return np.column_stack((A,(.5*c*(1.-d*d))[:,None]*H))
        use=margins(x)<.001
        for it in range(6):
            opt=minimize(lambda y:(.5*y@y,y),x,jac=True,method='SLSQP',
                         constraints=dict(type='ineq',fun=lambda y:margins(y)[use],
                         jac=lambda y:jac(y)[use]),options=dict(ftol=1.e-12,maxiter=50))
            x=opt.x
            gap=margins(x)
            if gap.min()>=-1.e-9:
                break
            if np.all(use|(gap>=-1.e-9)):break
            use|=gap<.0001
        print('refit',len(ids),goal,np.linalg.norm(x),gap.min(),sum(use),flush=True)
        if np.linalg.norm(x)<R and np.max(deficit(x,p))<-1.e-8:return x
    return None

class Finish(Squeeze):
    def __init__(self,B,seed):
        super().__init__(B,seed)
        self.done=set()
    def test(self,X):
        z=super().test(X)
        if z is not None:return z
        m=np.stack([self.scores(x) for x in X])
        if self.value(X,m)>1.e-7:return None
        g=dist(self.B,X).argmin(axis=0)
        if g.tobytes() in self.done:return None
        self.done.add(g.tobytes())
        groups=[np.flatnonzero(g==i).tolist() for i in range(self.k)]
        ys=[]
        for i,u in enumerate(groups):
            x=settle(self.B,u,X[i])
            if x is None:return None
            ys.append(x)
        return groups,ys

def run(tasks,seed,steps):
    B=[system4(t) for t in tasks]
    X,_=init(B)
    s=Finish(B,seed)
    z=s.solve(X,steps)
    if z is not None:
        return certificate(tasks,*z)

if __name__=='__main__':
    tasks,_=data()
    start=clock()
    if sys.argv[1]=='verify':
        obj=assemble(tasks,get('four.json'))
    else:
        obj=run(tasks,int(sys.argv[2]),int(sys.argv[3]))
    if obj:
        print('groups',[r['n'] for r in obj],[r['archive']['l2'] for r in obj],
              min(r['fp'] for r in obj),float(min(F(r['exact']) for r in obj)),flush=True)
        save('four.json',obj,sys.argv[1])
    print('cpu',(clock()-start)*1.e-9,flush=True)
