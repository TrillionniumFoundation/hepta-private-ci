"""Training-only menu, exact prices and sequential inference for the second view."""
from train import *
from fractions import Fraction
PRICES=(0,1,2,5,10,20)
U=51200
SCALE=64
ARMS_ALL=tuple(range(K))
NOW=(0,1,3,5)
AVERAGE=(0,1,2,3,4)
# One cost unit is one active 27-coefficient row. Every remote call adds 128 such units.
CENTER=np.array([318,513,1025,831,1343,830,1342])
DIRECT=CENTER+np.array([0,0,0,128,128,128,128])
GATE_LOCAL=np.array([318,831,1343,831,1343,1148,1660])
GATE=GATE_LOCAL+np.array([0,128,128,128,128,128,128])

def select(row,cost,arms=ARMS_ALL):
    return max(arms,key=lambda j:(int(row[j]),-int(cost[j]),-j))

class Menu:
    def __init__(self,t,n,v):
        self.t=t.copy()
        self.n=n.copy()
        self.v=v.copy()
        self.total=int(n.sum())
        self.mass=v.sum(0)
        self.num=v*self.total+SCALE*self.mass
        self.den=(n+SCALE)*self.total
        assert np.array_equal(self.num.sum(0),self.mass*(self.total+8*SCALE))
        assert self.total>0 and np.all(abs(self.num)<=self.den[:,None])

    def fixed(self,p,cost):
        return select(self.mass*U-self.total*p*cost,cost)

    def table(self,p,cost=GATE,arms=ARMS_ALL):
        gain=self.num*U-self.den[:,None]*p*cost
        return np.array([select(row,cost,arms)for row in gain])

    def cutoff(self,j):
        # Supremum price in utility units per 512 rows before A alone is at least as good.
        def rate(k):
            return Fraction(512*int(self.num[j,k]-self.num[j,0]),int(self.den[j]*(GATE[k]-GATE[0])))
        return max(rate(k)for k in range(1,K))

    def diagnostic(self,f,details):
        cells=[]
        for j in range(8):
            rate=self.cutoff(j)
            cells.append(dict(n=int(self.n[j]),sums=self.v[j].tolist(),break_even=str(rate)))
            for p in PRICES:
                assert (self.table(p)[j]!=0)==(rate>Fraction(p,100))
        return dict(fold=f,inner=details,threshold_cent=(self.t*100).round().astype(int).tolist(),cells=cells)

def serve(trial,screen,selected,t,muted=False):
    # A selected request cannot see any alternative table or label.
    pred=np.full(len(selected),-1)
    for k in ARMS_ALL:
        rows=np.flatnonzero(selected==k)
        if not len(rows):continue
        if muted and k in (1,2):
            pred[rows]=0
        else:
            y=screen[rows] if k==0 else trial.request(rows,k,screen,muted)
            i,m=margins(y)
            pred[rows]=np.where(m>t[k],i,0)
    assert np.all(pred>=0)
    return pred

def simulate(trial,history,menu):
    # Route on observable information and training-only estimates before evaluating any controls.
    rows=np.arange(len(history))
    a=trial.request(rows,0)
    group=bins(a,menu.t[0],history)
    output={}
    for p in PRICES:
        part={}
        for name,price,arms in [('route',GATE,ARMS_ALL),('no_history',GATE,NOW),
                                ('independent',GATE,AVERAGE),('local_route',GATE_LOCAL,ARMS_ALL)]:
            pick=menu.table(p,price,arms)[group]
            answer=serve(trial,a,pick,menu.t)
            part[name]=(answer,price[pick],pick)
            if name=='route':
                cut=serve(trial,a,pick,menu.t,True)
                part['muted']=(cut,price[pick],pick.copy())
        output[p]=part
    scores=trial.all_readouts()
    zero=decisions(scores,np.zeros(K));adjusted=decisions(scores,menu.t)
    for k in (5,6):
        s=trial.request(rows,k+2)
        assert np.max(abs(s-scores[k]))<1e-8
        assert np.array_equal(adjusted[k],decisions(s[None],menu.t[k:k+1])[0])
        assert np.array_equal(zero[k],s.argmax(1))
    def fixed(k,cost,pred):
        return pred[k],np.full(len(rows),cost[k]),np.full(len(rows),k)
    for p,part in output.items():
        for name in ('route','no_history','independent','local_route'):
            pred,_,pick=part[name]
            assert np.array_equal(pred,adjusted[pick,rows])
        for k in ARMS_ALL:
            part[ARMS[k]]=fixed(k,DIRECT,adjusted)
            part['raw_'+ARMS[k]]=fixed(k,DIRECT,zero)
        for k in (3,4,5,6):
            part['central_'+ARMS[k]]=fixed(k,CENTER,adjusted)
        part['fixed']=fixed(menu.fixed(p,DIRECT),DIRECT,adjusted)
        part['local_fixed']=fixed(menu.fixed(p,CENTER),CENTER,adjusted)
    return output,group,adjusted

def oracle(p,group,adjusted,labels):
    # Conditional finite-panel upper bound, used only after all routes and controls are fixed.
    gain=(adjusted==labels).astype(int)-((adjusted!=0)&(labels==0)).astype(int)
    actual=gain*U-p*GATE[:,None]
    upper=0
    for j in range(8):
        row=actual[:,group==j].sum(1)
        upper+=int(row.max())
    local=gain*U-p*CENTER[:,None]
    return upper,int(local.sum(1).max())
