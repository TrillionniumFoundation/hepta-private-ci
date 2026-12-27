"""Assign whole schedules by continuous violation, without changing the final checks."""
from strain import *

class Squeeze:
    def __init__(self,B,seed):
        self.B=B
        self.blocks=concat(B,list(range(len(B))))
        self.starts=np.r_[0,np.cumsum([len(t[0]) for t in B])[:-1]]
        self.rng=np.random.default_rng(seed)
        self.neval=0
        self.k=4
    def scores(self,x):
        u=np.maximum(0.,deficit(x,self.blocks)+GAP*.25)
        return np.add.reduceat(u*u,self.starts)
    def penalty(self,x):
        return max(0.,np.linalg.norm(x)-(R-1.e-6))**2
    def value(self,X,m):
        return sum(self.penalty(x) for x in X)+m.min(axis=0).sum()
    def project(self,x):
        return x*min(1.,(R-1.e-7)/np.linalg.norm(x))
    def test(self,X):
        Y=[self.project(x) for x in X]
        d=dist(self.B,Y)
        if d.min(axis=0).max()>=-1.e-7:return None
        return [np.flatnonzero(d.argmin(axis=0)==i).tolist() for i in range(len(Y))],Y
    def fit(self,g,x,it):
        self.neval+=1
        g=sorted(g)
        if it>100:
            z,_=solve4(concat(self.B,g))
            if z is not None:
                return z,self.scores(z)
        z,s,losses,n=strain(self.B,g,x,it)
        return z,self.scores(z)
    def assign(self,X,m):
        tie=np.array([np.linalg.norm(x) for x in X])[:,None]*1.e-22
        return (m+tie).argmin(axis=0)
    def polish(self,X,m,rounds,iterations):
        v=self.value(X,m)
        for _ in range(rounds):
            moved=False
            for i in self.rng.permutation(self.k):
                selected=m[i]<np.delete(m,i,axis=0).min(axis=0)
                if m[i,selected].sum()+self.penalty(X[i])<1.e-14:continue
                g=np.flatnonzero(selected)
                z,s=self.fit(g,X[i],iterations)
                Y=list(X)
                Y[i]=z
                t=m.copy()
                t[i]=s
                y=self.value(Y,t)
                if y<v-1.e-16:
                    moved=True
                    X,m,v=Y,t,y
            if not moved:break
        return X,m,v
    def transfer(self,X,m,past,budget):
        val=self.value(X,m)
        assigned=self.assign(X,m)
        per=m.min(axis=0)
        total=np.bincount(assigned,per,minlength=self.k)
        total+=np.array([self.penalty(x) for x in X])
        moved=[]
        for i in total.argsort()[::-1]:
            if total[i]<1.e-14:continue
            g=np.flatnonzero((assigned==i)&(per>1.e-15))
            other=np.delete(m,i,axis=0).min(axis=0)
            # Prefer small conflicts that are cheap to move to a different group.
            hint=(per[g]+1.e-14)**.7/(.0005+other[g])**.25
            hint*=self.rng.uniform(.65,1.5,len(g))
            pool=g[np.argsort(-hint)]
            main=np.flatnonzero(m[i]<other).tolist()
            for q in pool:
                if q in past:continue
                y,e=self.fit([t for t in main if t!=q],X[i],90)
                temp=m.copy()
                temp[i]=e
                for j in m[:,q].argsort():
                    if i==j:continue
                    free=np.delete(temp,j,axis=0).min(axis=0)
                    use=set(np.flatnonzero(m[j]<free))
                    use.add(int(q))
                    z,s=self.fit(use,X[j],90)
                    T=temp.copy()
                    T[j]=s
                    Y=list(X)
                    Y[i],Y[j]=y,z
                    v=self.value(Y,T)
                    moved.append((v,int(q),Y,T))
                    if v<.75*val:break
                if len(moved)>=budget or (moved and min(t[0] for t in moved)<.75*val):
                    break
            if len(moved)>=budget or (moved and min(t[0] for t in moved)<.75*val):break
        if not moved:return None
        best=min(moved,key=lambda t:t[0])
        return best
    def solve(self,X,steps):
        m=np.stack([self.scores(x) for x in X])
        # Start with the best explicit insertion of the first missing schedule.
        missing=np.flatnonzero(m.min(axis=0)>0.)
        if len(missing)==1:
            j=missing[0]
            start=[]
            for i in range(self.k):
                use=np.flatnonzero((m[i]==0.)&((m==0.).sum(axis=0)==1)).tolist()
                y,o=self.fit(use+[j],X[i],300)
                Y=list(X)
                Y[i]=y
                t=m.copy()
                t[i]=o
                start.append((self.value(Y,t),Y,t))
            _,X,m=min(start,key=lambda z:z[0])
        best=np.inf
        past={}
        for it in range(steps):
            X,m,v=self.polish(X,m,2,230)
            candidate=self.test(X)
            if v<best or it%5==0:
                print('fit',it,self.neval,'value',v,'positive',sum(m.min(axis=0)>0),
                        'norms',[round(float(np.linalg.norm(x)),6) for x in X],flush=True)
            if candidate is not None:return candidate
            if v<best:
                best=v
                saved=(list(X),m.copy())
            t=self.transfer(X,m,{j for j,k in past.items() if k>it},18)
            if t is None:
                past.clear()
                continue
            v1,j,X,m=t
            past[j]=it+6
            if v1>best*4 and it%4==3:
                X,m=saved
        return None

if __name__=='__main__':
    tasks,_=data()
    B=[system4(t) for t in tasks]
    X,d=init(B)
    now=clock()
    fit=Squeeze(B,int(sys.argv[1]))
    solved=fit.solve(X,int(sys.argv[2]))
    if solved is not None:
        check=certificate(tasks,*solved)
        print('solved',[r['n'] for r in check],flush=True)
        save('four.json',check,'run')
    print('seconds',(clock()-now)*1.e-9,flush=True)
