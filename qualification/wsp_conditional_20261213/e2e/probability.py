"""Secondary diagnosis after control.py. A simplex-valued transition law."""
from panels import panels,design,np,D,dump,csvout
from control import G,LAGS,FEES,C,ridge,feature_cube,payoffs,best,score,check_prefix,Controller

def project(p):
    u=-np.sort(-p,axis=1);s=(u.cumsum(1)-1)/np.arange(1,u.shape[1]+1)
    i=(u>s).sum(1)-1
    assert min(i)>=0
    z=(p-s[np.arange(len(p)),i,None]).clip(0)
    assert abs(z.sum(1)-1).max()<2.e-12
    return z

class Law:
    def __init__(self,T,x,require_gate,penalty,settled,steps=0):
        self.n=len(T.hour);self.gate=require_gate
        self.penalty=penalty;self.settled=settled
        X=feature_cube(T,x);ok=np.isfinite(T.pay).all((1,2))
        self.g=ridge(x,ok[T.ix,None].astype(float),steps)
        self.W=[];self.y=[]
        y=payoffs(T,1,.1)
        for t in range(4):
            rows=ok[t::4]&X[:,t,-1].astype(bool)
            self.W.append(ridge(X[rows,t,:-1],np.eye(rows.sum()),steps))
            # Last atom is missing, assigned the known utility floor.
            self.y.append(np.vstack([y[rows,t],[-4.,-4.]]))
        self.PI,self.keep=self.measure(X)
        self.first={};self.go={}
        v=0.
        for s in range(3,-1,-1):
            a=self.y[s][:-1]
            both=C(a)+self.later(s+1,s,a.ravel()).reshape(a.shape)
            self.go[s]=G*v;self.first[s]=np.vstack([both,[-4.,-4.]])
            stop=self.PI[s]@self.first[s]
            v=np.where(self.keep[:,s],np.maximum(stop.max(1),G*v),G*v).mean()
        self.model_value=v
        assert -1.e-12<=v<=4+1.e-12

    def measure(self,X):
        p=(X@self.g).squeeze(2).clip(0,1)
        eligible=X[:,:,-1].astype(bool)
        if self.gate:eligible&=p>=.9
        pi=[]
        for t in range(4):
            q=project(X[:,t]@self.W[t])
            complete=p[:,t] if self.penalty else np.ones(len(p))
            pi.append(np.c_[complete[:,None]*q,1-complete])
        return pi,eligible

    def delta(self,t,s,a):
        add=G**(t-s)*C(self.y[t][:,:,None])
        if self.settled:return C(a+add)-C(a)
        return np.broadcast_to(add,(*add.shape[:2],len(a)))

    def later(self,t0,s,a):
        v=np.zeros(len(a))
        for t in range(3,t0-1,-1):
            y=self.delta(t,s,a)
            q=(self.PI[t]@y.reshape(len(y),-1)).reshape(self.n,2,len(a))
            v=np.where(self.keep[:,t,None],np.maximum(q.max(1),v),v).mean(0)
        return v

    def run(self,b,x,settle):
        X=feature_cube(b,x);pi,ok=self.measure(X)
        n=len(b.hour);s=np.full(n,-1);credit=np.zeros(n)
        a=np.zeros((n,4),'i1')
        for t in range(4):
            sel=(s==-1)&ok[:,t]
            a[sel,t]=best(pi[t][sel]@self.first[t]-self.go[t])
            for j in range(t):
                ix=(s==j)&ok[:,t]
                if not ix.any():continue
                value=self.delta(t,j,credit[ix])
                q=np.einsum('ik,kdi->id',pi[t][ix],value)
                a[ix,t]=best(q-self.later(t+1,j,credit[ix])[:,None])
                s[ix&(a[:,t]!=0)]=-2
            trial=np.flatnonzero(sel&(a[:,t]!=0))
            credit[trial]=settle[trial,t,(a[trial,t]<0).astype(int)]
            s[trial]=np.where(np.isfinite(credit[trial]),t,-2)
        assert (abs(a).sum(1)<=2).all() and not a[~ok].any()
        return a

def scalar_check(m):
    # Separate recurrence over total utilities (no incremental reference).
    def post(a,start):
        hold=C(a)
        for t in range(3,start,-1):
            Y=C(a+G**(t-start)*C(m.y[t]))
            call=m.PI[t]@Y[:,0];put=m.PI[t]@Y[:,1]
            val=np.maximum(np.maximum(call,put),hold)
            hold=np.where(m.keep[:,t],val,hold).mean()
        return hold
    v=0.
    for t in range(3,-1,-1):
        a=np.array([[post(k,t)for k in row]for row in m.y[t][:-1]])
        now=m.PI[t]@np.vstack([a,[-4.,-4.]])
        v=np.where(m.keep[:,t],np.maximum(now.max(1),G*v),G*v).mean()
    return v

def main():
    T,P=panels();get,_,_=design(T);xt=get(T)
    direct=Controller(T,xt,'full',0)
    arms=[('simplex',True,False,True,0),('no_gate',False,False,True,0),
          ('floor',True,True,True,0),('floor_free',False,True,True,0),
          ('floor_free_gd',False,True,True,512),('floor_free_additive',False,True,False,0)]
    rows=[];grids=[];trace=[];ref={};neg=[]
    for tag,b in P.items():
        x=feature_cube(b,get(b));signed=np.vstack([(x[:,t]@direct.W[t])[x[:,t,-1]!=0].clip(max=0).sum(1)[:,None] for t in range(4)])
        neg.append(dict(tag=tag,n=len(signed),negative=(signed<0).sum(),avg_negative_mass=-signed.mean(),max_negative_mass=-signed.min()))
    for name,gate,penalty,settled,gd in arms:
        m=Law(T,xt,gate,penalty,settled,gd)
        gap=abs(m.model_value-scalar_check(m)) if settled else None
        if settled:assert gap<2.e-12
        trace.append(dict(name=name,train_law_value=m.model_value,scalar_disagreement=gap))
        for tag,b in P.items():
            sc=[];x=get(b)
            for l,lag in enumerate(LAGS):
                for fee in FEES:
                    y=payoffs(b,l,fee)
                    a=m.run(b,x,y);key=tag,l,fee
                    if name=='floor_free':ref[key]=a
                    if name=='floor_free_gd':assert np.array_equal(a,ref[key])
                    z=score(a,y,b.hour);sc.append(z)
                    grids.append(dict(arm=name,panel=tag,lag=lag,fee=fee,**z))
                    if lag==250 and fee==.1:
                        check_prefix(m,b,x,y,a)
                        nom=dict(changed_vs_signed=(a!=direct.run(b,x,y)).sum(),**z)
            rows.append(dict(arm=name,panel=tag,**nom,total_pass=sum(v['passed']for v in sc)))
    csvout('probability.csv',rows);csvout('probability_grid.csv',grids)
    dump('probability_checks.json',dict(negative_mass=neg,checks=trace,prefix_masks=120,gradient_same_60=True))
    print(trace)
if __name__=='__main__':main()
