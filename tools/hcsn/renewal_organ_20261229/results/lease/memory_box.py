"""Clock envelope for frozen binary event streams. No task references.
The interval recursion deliberately forgets correlations across theta modes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from memory_field import np,json,BASE,parent,copy_host,sha,graph,event,bound,F
from decimal import Decimal,localcontext
from scipy.optimize import linprog

def events(m):
    states={():m.initial()};rows=[];sign=[];P=[];events=[]
    for n in range(1,9):
        for k in range(1<<n):
            w=tuple(map(int,format(k,'0%db'%n)))
            s=states[w[:-1]]
            _,s,_=m.step(event(w[-1]),s)
            _,q,f=m.step(event(None),s)
            states[w]=q
            rows.append(f);sign.append([2*w[-1]-1,2*(w[-2]if n>1 else 0)-1])
            P.append((1<<(n-1))-2+(k>>1))
            events.append([s.boundary[-1,:4],q.boundary[-1,:4]])
    return np.array(rows),np.array(sign),np.array(P),np.array(events)
def exponent(r,t):
    with localcontext()as ctx:
        ctx.prec=65
        return float((-Decimal.from_float(float(r))*Decimal.from_float(float(t))).exp())
def envelope(m,p,a,b):
    X,T,idx,U=p
    assert 0<=a<=1<=b<=1e6
    assert np.min(U)>=0 and np.max(U)<=1 and min(m.memory_weights)>0
    # The real decay is inside [d,e]. An additive reserve covers each step under
    # the stated per-primitive absolute error assumptions, even for tiny exact outputs.
    d=np.maximum(0.,np.array([exponent(r,b)for r in m.rates])-1e-14)
    e=np.minimum(1.,np.array([exponent(r,a)for r in m.rates])+1e-14)
    lo=X.copy();hi=X.copy()
    lower=np.empty((len(X)+1,4,len(d)))
    upper=np.empty_like(lower);lower[-1]=.5;upper[-1]=.5
    for i,j in enumerate(idx):
        l=lower[j];h=upper[j]
        for u in U[i]:
            x=u[:,None]
            l=x+np.minimum((l-x)*d,(l-x)*e)-1e-11
            h=x+np.maximum((h-x)*d,(h-x)*e)+1e-11
        lower[i]=l;upper[i]=h
        lo[i,64:68]=2*(l@m.memory_weights-.5)-1e-11
        hi[i,64:68]=2*(h@m.memory_weights-.5)+1e-11
    assert (lo<=X).all()and (X<=hi).all()
    return lo,hi
def certified(lo,hi,t,w):
    idx=np.flatnonzero(w)
    assert not (w[68]or w[69])
    norm=sum(abs(F(float(w[j])))for j in idx if j!=70)
    def worst(i):
        y=int(t[i])
        return sum(y*F(float(w[j]))*F(float((lo if y*w[j]>0 else hi)[i,j]))for j in idx)
    guard=(sum(max(abs(F(float(lo[:,j].min()))),abs(F(float(hi[:,j].max()))))*abs(F(float(w[j])))for j in idx)
           *F(142,2**53-142)+F(1000,2**1022))
    return (min(map(worst,range(len(t))))-guard)/norm
def dual(lo,hi,t,mix):
    assert sum(mix.values())==1 and min(mix.values())>=0 and not sum(int(t[i])*x for i,x in mix.items())
    ub=F(0)
    for j in range(68):
        # one signed unit coordinate of either sign
        for s in (-1,1):
            u=sum(int(t[i])*s*v*F(float((lo if t[i]*s>0 else hi)[i,j]))for i,v in mix.items())
            ub=max(u,ub)
    return ub
def derive_box(lo,hi,t):
    center=(lo[:,:68].min(0)+hi[:,:68].max(0))/2
    scale=hi[:,:68].max(0)-lo[:,:68].min(0)
    pos=t[:,None]
    a=(np.where(pos>0,lo[:,:68],hi[:,:68])-center)/scale
    b=(np.where(pos>0,hi[:,:68],lo[:,:68])-center)/scale
    c=np.r_[1/scale,1/scale,0]*max(scale)
    obj=np.column_stack((a,-b,np.ones(len(t))))
    res=linprog(c,A_ub=-pos*obj,b_ub=-np.ones(len(t)),bounds=[(0,None)]*136+[(None,None)],method='highs')
    if not res.success:raise ValueError(res.message)
    mix=bound(-res.ineqlin.marginals,t)
    upper=dual(lo,hi,t,mix)
    w=np.zeros(71)
    w[:68]=(res.x[:68]-res.x[68:136])/scale
    w[-1]=res.x[-1]-center@w[:68]
    w=(w/np.abs(w[:-1]).sum()).astype('<f4')
    lower=certified(lo,hi,t,w)
    assert 0<lower<=upper
    return dict(lower=str(lower),upper=str(upper),radius=float(lower),limit=float(upper),
        theta_mass=sum(abs(float(x))for x in w[64:68]),weights=w.tolist(),
        dual={str(i):str(a)for i,a in mix.items()})
def run(src):
    m=copy_host(parent(src))
    ref=json.loads((BASE/'memory_weights.json').read_bytes())
    p=events(m)
    assert sha(p[0].astype('<f8').tobytes())==ref['features']
    nominal=np.array([x['weights'] for x in ref['projections']['joint']])
    out=[]
    for l,h in [(1.,1.),(.9999,1.0001),(.999,1.001),(.99,1.01),(.95,1.05),(.9,1.1),(.5,2.),(0.,1e6)]:
        lo,hi=envelope(m,p,l,h)
        orig=[float(certified(lo,hi,p[1][:,j],w))for j,w in enumerate(nominal)]
        rows=[derive_box(lo,hi,t)for t in p[1].T]
        print(l,h,orig,[(v['radius'],v['limit'],v['theta_mass'])for v in rows],file=sys.stderr,flush=True)
        out.append(dict(range=[l,h],old=orig,solved=rows))
    return out
if __name__=='__main__':print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1))
