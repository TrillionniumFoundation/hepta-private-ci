"""Transfer whole tasks ranked by active multipliers and repeated exclusive growth."""
from grow import *
from scipy.optimize import nnls

class Trade(Grow):
    def pivots(self,x,g,j):
        # Identify tasks that carry most of the norm in the first local projection.
        sel=np.zeros(self.n,dtype=bool)
        sel[g]=True
        sel[j]=True
        A,b,H,z,c,t=self.p
        slack=deficit(x,self.p)
        active=np.flatnonzero(sel[self.tab]&(slack>-.0008))
        if len(active)>150:active=active[np.argsort(-slack[active])[:140]]
        arg=z[active]+H[active]@x[147:]
        val=np.tanh(.5*arg)
        slope=.5*(1.-val*val)
        mat=np.column_stack((A[active],(c[active]*slope)[:,None]*H[active]))
        r=b[active]+GAP*1.22-c[active]*(val-slope*arg+slope*z[active])
        G=mat@mat.T
        G[np.diag_indices_from(G)]+=1.e-8
        try:
            L=np.linalg.cholesky(G)
            y=nnls(L.T,np.linalg.solve(L,r),maxiter=400)[0]
        except (np.linalg.LinAlgError,RuntimeError):
            return []
        # Relative squared displacement recoverable by removing one task.
        v=mat.T*y
        keys=self.tab[active]
        values=[]
        for i in set(keys[y>1.e-8])-{j}:
            h=v[:,keys==i].sum(axis=1)
            values.append((h@h,int(i)))
        return sorted(values,reverse=True)
    def group(self,d,i):
        return np.flatnonzero((d[i]<-1.e-8)&((d< -1.e-8).sum(axis=0)==1)).tolist()
    def fill(self,X,cap=100):
        X=list(X)
        for run in range(3):
            before=np.sum(self.note(X)[1]>0)
            for i in self.rng.permutation(len(X)):
                d,n=self.note(X)
                needed=np.delete(d,i,axis=0).min(axis=0)>=-1.e-8
                g=self.group(d,i)
                m=np.flatnonzero(n==0)
                for j in m[np.argsort(d[i,m]*self.rng.uniform(.7,1.3,len(m)))][:cap]:
                    if j in g:continue
                    x=self.tilt(X[i],g+[j])
                    if x is not None:
                        X[i]=x
                        d[i]=self.costs(x)
                        g=np.flatnonzero(needed&(d[i]< -1.e-8)).tolist()
            if np.sum(self.note(X)[1]>0)<=before:break
        return X
    def run(self,X,steps,cap=60):
        X=self.fill(X)
        best=self.n+1
        cooldown={}
        seen=set()
        for it in range(steps):
            d,n=self.note(X)
            missing=np.flatnonzero(n==0)
            if len(missing)<best:
                best=len(missing)
                saved=list(X)
            if it%10==0 or len(missing)==0:
                print('trade',it,len(missing),best,self.checks['accepted'],flush=True)
            if not len(missing):break
            costs=d[:,missing]*self.rng.uniform(.4,1.5,(3,len(missing)))
            proposals=[]
            total=0
            for flat in np.argsort(costs.ravel()):
                i,m=np.unravel_index(flat,costs.shape)
                j=int(missing[m])
                if cooldown.get(j,-1)>it:continue
                g=self.group(d,i)
                y=self.tilt(X[i],g+[j])
                options=[(None,y)] if y is not None else []
                if not options:
                    other=np.delete(d,i,axis=0).min(axis=0)
                    ranks=self.pivots(X[i],g,j)
                    candidates=sorted(ranks,key=lambda v:-(v[0]**.33)/(other[v[1]]+.012))
                    for _,a in candidates[:5]:
                        if cooldown.get(a,-1)>it:continue
                        total+=1
                        y=self.tilt(X[i],[t for t in g if a!=t]+[j])
                        if y is not None:
                            options.append((a,y))
                            break
                for a,y in options:
                    branch=list(X)
                    branch[i]=y
                    z,p=self.note(branch)
                    open1=np.flatnonzero(p==0)
                    key=tuple(open1.tolist())
                    metric=len(key)+.5*min(1.,z[:,open1].min(axis=0).sum()/2.)
                    metric+=.3*(key in seen)+.1*self.rng.random()+.1*(y@y)
                    proposals.append((metric,key,branch,j,a))
                if len(proposals)>=5 or total>=cap or (proposals and min(v[0] for v in proposals)<len(missing)):
                    break
            if not proposals:
                if it%6==5:cooldown={}
                continue
            _,key,X,j,a=min(proposals,key=lambda t:t[0])
            seen.add(key)
            cooldown[j]=it+4
            if a is not None:cooldown[a]=it+2
            X=self.fill(X,9)
            if it%30==29:X=list(saved)
        return saved

if __name__=='__main__':
    tasks,_=data()
    mode=sys.argv[1]
    output=sys.argv[2]
    now=clock()
    if mode=='verify':
        X=vectors(output)
    else:
        t=Trade(tasks,int(sys.argv[3]))
        name=sys.argv[4]
        X=vectors(name)
        if len(X)==4:del X[int(sys.argv[5])]
        X=t.run(X,int(sys.argv[6]))
        print(t.checks,flush=True)
    obj=evidence(tasks,X)
    report(obj)
    write3(output+'.json',obj,mode)
    print('cpu',(clock()-now)*1.e-9,flush=True)
