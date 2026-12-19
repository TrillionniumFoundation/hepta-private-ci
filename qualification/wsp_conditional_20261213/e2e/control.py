"""Offline fitted continuation with a realized first-payment state.
The T law is fixed at fitting time. Actual settlement is used only at later slots.
"""
from panels import panels,design,np,D,dump,csvout
import itertools,time,hashlib
G=15/16
LAGS=(1,250,1000)
FEES=(0.,.1,.25,.5)
SIDES=np.array([1.,-1.])
def C(x):return np.clip(x,-4,4)

def ridge(x,y,steps=0):
    # Identity targets compile one linear operator, shared over both signs and
    # every possible realized first payment. No test matrix enters this solve.
    n=len(x);u=x-x.mean(0);v=y-y.mean(0);reg=.5*n
    H=u.T@u+reg*np.eye(u.shape[1])
    if not steps:
        w=np.linalg.solve(H,u.T@v)
    else:
        w=np.zeros((x.shape[1],y.shape[1]))
        lr=1/np.linalg.eigvalsh(H)[-1]
        for _ in range(steps):w-=lr*(u.T@(u@w-v)+reg*w)
    return np.vstack([w,y.mean(0)-x.mean(0)@w]).astype('<f4')

def feature_cube(b,x):
    z=np.zeros((len(b.t),x.shape[1]+1))
    z[b.ix]=np.c_[x,np.ones(b.n)]
    return z.reshape(-1,4,z.shape[1])

def payoffs(b,lag,fee):
    raw=b.pay[:,lag]
    return (raw[:,:1]*SIDES-raw[:,1:]-fee).reshape(-1,4,2)
def elig(b,g):
    return (b[:,:,-1]>0)&((b@g).squeeze(2)>=.9)
def best(q):
    # Wait first in ties, then Call, then Put.
    return np.array([0,1,-1],'i1')[np.c_[np.zeros(len(q)),q].argmax(1)]

class Controller:
    def __init__(self,T,x,arm,steps):
        self.arm=arm
        self.modes=arm not in ['no_settled','myopic','cash']
        self.myopic=arm=='myopic'
        self.cash=arm=='cash'
        self.enabled=np.array([arm!='no_call',arm!='no_put'])
        self.n=len(T.hour)
        X=feature_cube(T,x)
        y=payoffs(T,1,.10)
        ok=np.isfinite(T.pay).all((1,2))
        self.g=ridge(x,ok[T.ix,None].astype(float),steps)
        self.keep=self.gate(X)
        self.W=[];self.y=[];self.P=[]
        for t in range(4):
            rows=ok[t::4]&X[:,t,-1].astype(bool)
            n=rows.sum()
            self.W.append(ridge(X[rows,t,:-1],np.eye(n),steps))
            self.y.append(y[rows,t])
            self.P.append(X[:,t]@self.W[t])
        # The immediate first-payment target includes the option to use the
        # second right after seeing that payment. Use the same T law for WAIT.
        self.first=[None]*4
        v=0.
        for s in (3,2,1,0):
            a=self.y[s]
            benefit=self.later(s+1,s,a.ravel()).reshape(a.shape)
            y1=(a if self.cash else C(a))+benefit
            wait=0. if self.myopic else G*v
            K=(self.W[s].astype(float)@y1)
            K[-1]-=wait
            self.first[s]=K
            train=np.where(self.enabled,X[:,s]@K,-np.inf)
            v=wait+np.where(self.keep[:,s],train.max(1).clip(0),0.).mean()

    def gate(self,x):
        return x[:,:,-1].astype(bool) if self.arm=='no_gate' else elig(x,self.g)

    def values(self,t,s,a):
        # columns index hypothetical first payment a. Exact clipping on its
        # numerical value, without bins or grid interpolation.
        b=self.y[t][:,:,None]
        add=(G**(t-s))*(b if self.cash else C(b))
        if self.modes:
            return C(a+add)-C(a)
        return np.broadcast_to(add,(*b.shape[:2],len(a)))

    def later(self,t0,s,a):
        # If not exercised yet after s, later gain is measured in units of s.
        v=np.zeros(len(a))
        if self.myopic:return v
        for t in range(3,t0-1,-1):
            f=self.values(t,s,a)
            q=(self.P[t]@f.reshape(len(f),-1)).reshape(self.n,2,len(a))
            q[:,~self.enabled,:]=-np.inf
            v+=np.where(self.keep[:,t,None],(q.max(1)-v).clip(0),0.).mean(0)
        return v

    def run(self,b,x,settle):
        X=feature_cube(b,x);ok=self.gate(X)
        n=len(b.hour);a=np.zeros(n)
        s=np.full(n,-1);done=np.zeros(n,bool);moves=np.zeros((n,4),'i1')
        for t in range(4):
            first=(s<0)&ok[:,t]&~done
            q=X[first,t]@self.first[t]
            moves[first,t]=best(np.where(self.enabled,q,-np.inf))
            for k in range(t):
                sel=(s==k)&ok[:,t]&~done
                if not sel.any():continue
                # Settlement window ends no later than 311 s after the prior
                # decision, before the next 900 s slot.
                assert (b.t.reshape(-1,4)[sel,t]-b.t.reshape(-1,4)[sel,k]>311000).all()
                f=self.values(t,k,a[sel])
                q=np.einsum('ik,kji->ij',X[sel,t]@self.W[t],f)
                q-=self.later(t+1,k,a[sel])[:,None]
                moves[sel,t]=best(np.where(self.enabled,q,-np.inf))
                done[sel]|=moves[sel,t]!=0
            # A missing first settlement forbids later exercises. It is scored
            # as unknown, never as zero profit.
            idx=np.flatnonzero(first&(moves[:,t]!=0))
            s[idx]=t
            a[idx]=settle[idx,t,(moves[idx,t]<0).astype(int)]
            done[idx]=~np.isfinite(a[idx])
        assert (abs(moves).sum(1)<=2).all() and not moves[~ok].any()
        return moves

    def image(self):
        return [self.g,*self.W,*self.first]

def score(moves,y,hours):
    paid=np.where(moves==0,0.,np.where(moves>0,y[:,:,0],y[:,:,1]))
    cash=np.nansum(paid,axis=1)
    lo=hi=np.zeros(len(moves))
    for t in range(3,-1,-1):
        lo=np.nan_to_num(C(paid[:,t]+G*lo),nan=-4.)
        hi=np.nan_to_num(C(paid[:,t]+G*hi),nan=4.)
    days=hours//24
    leave=[days!=d for d in np.unique(days)]+[np.ones(len(days),bool)]
    mincash=min(cash[s].sum() for s in leave)
    minu=min(lo[s].mean() for s in leave)
    holes=np.isnan(paid).sum()
    return dict(call=(moves>0).sum(),put=(moves<0).sum(),second=(abs(moves).sum(1)==2).sum(),
                holes=holes,cash_known=cash.sum(),lower=lo.mean(),upper=hi.mean(),
                min_cash_known=mincash,min_utility=minu,passed=int((holes==0)&(mincash>0)&(minu>0)))

def check_prefix(model,b,x,y,moves):
    for t in range(4):
        v=y.copy();v[:,t:]=np.nan
        m=model.run(b,x,v)
        assert np.array_equal(m[:,:t+1],moves[:,:t+1])

def main():
    T,P=panels();get,masks,_=design(T)
    arms=[*masks,'no_settled','myopic','cash','no_call','no_put','no_gate','gd8','gd512','wait']
    X=get(T);rows=[];stress=[];times=[];controls=[];ref={};hashes={}
    for arm in arms:
        t0=time.perf_counter()
        mask=masks.get(arm,masks['full'])
        mod=Controller(T,X[:,mask],arm,{'gd8':8,'gd512':512}.get(arm,0))
        elapsed=time.perf_counter()-t0
        if arm=='full':initial=mod.image()
        if arm=='gd512':
            gap=max(abs(a-b).max() for a,b in zip(mod.image(),initial))
            print('maximum solved-coefficient difference',gap)
        t0=time.perf_counter()
        for tag,b in P.items():
            x=get(b)[:,mask];sc=[]
            for l,lag in enumerate(LAGS):
                for fee in FEES:
                    y=payoffs(b,l,fee)
                    m=mod.run(b,x,y) if arm!='wait' else np.zeros((len(b.hour),4),'i1')
                    key=(tag,l,fee)
                    if arm=='full':ref[key]=m
                    if arm=='gd512':assert np.array_equal(m,ref[key])
                    z=score(m,y,b.hour);sc.append(z)
                    stress.append(dict(panel=tag,arm=arm,lag=lag,fee=fee,changed=(m!=ref[key]).sum(),**z))
                    if lag==250 and fee==.10:
                        nom=dict(changed=(m!=ref[key]).sum(),**z)
                        if arm=='full':
                            check_prefix(mod,b,x,y,m)
                            # Diagnostic only: hold all chosen times fixed and
                            # change sides, including the infeasible ex-post oracle.
                            for name,sign in [('original',m),('reverse',-m),('always_call',abs(m)),('always_put',-abs(m)),
                                            ('future_side',abs(m)*np.where(y[:,:,0]>=y[:,:,1],1,-1))]:
                                controls.append(dict(panel=tag,arm=name,**score(sign,y,b.hour)))
            rows.append(dict(arm=arm,panel=tag,**nom,total_pass=sum(v['passed']for v in sc)))
        times.append(dict(arm=arm,fit_seconds=elapsed,replay_seconds=time.perf_counter()-t0))
        hashes[arm]=hashlib.sha256(b''.join(v.tobytes() for v in mod.image())).hexdigest() if arm!='wait' else None
    csvout('control.csv',rows);csvout('stress.csv',stress);csvout('timing_side.csv',controls)
    dump('control_checks.json',dict(arms=arms,grid=len(stress),prefix_masks=20,gd512_max_difference=gap,
         gd512_policy_same_60=True,seconds_single_pass=times,images_sha256=hashes))
    for v in rows:
        if v['arm'] in ('full','no_settled','no_gate','myopic') or v['total_pass']>0:print(v)
if __name__=='__main__':main()
