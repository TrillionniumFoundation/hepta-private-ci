"""Necessary feasibility tests for one gate coordinate plus one direction coordinate."""
from retention import *
EPS=1.e-10
def pack():
    w=parent();q=[]
    for k in ALL:
        x=features(read(k),w);y=payments(x)
        gd=np.c_[np.ones(x.n),x.E];g0=gd@np.r_[w['gate_0'],w['gate_1'][:,0]]
        t,p,b,d,theta=opened(w,x)
        hole=np.zeros_like(b)
        for j in range(4):
            m=x.j==j;hole[m]=(w[f'{j}_hole_0']+x.E[m]@w[f'{j}_hole_1']).clip(-8.,0.)
        sp=y[x.ix];sg=np.where((sp[:,:,0]-sp[:,:,1]-.5>0).all(1),1,np.where((-sp[:,:,0]-sp[:,:,1]-.5>0).all(1),-1,0))
        q.append(B(x=x,y=y,E=gd,g=g0,H=x.base,p=p,b=b,d=d,hole=hole,sign=sg))
    return q
def intervals(M,b):
    q=np.divide(b[:,None],M,out=np.zeros_like(M),where=M!=0)
    lo=np.where(M>0,q,-np.inf).max(0);hi=np.where(M<0,q,np.inf).min(0)
    lo[np.any((M==0)&(b[:,None]>0),axis=0)]=np.inf
    return lo,hi
def cases(z):
    x=z.x;days=[np.flatnonzero((x.mark//DAY==q)&(z.sign!=0))for q in x.days]
    group=[]
    for I in product(*days):
        i=list(I);sg=z.sign[i];X=z.H[i]*(z.p[i]*sg)[:,None];h=-z.b[i,1]-sg*z.d[i,1]
        low,high=intervals(X,h-EPS);a,b=intervals(z.E[i],.9-z.g[i]-EPS)
        g=np.flatnonzero(a<=b);d=np.flatnonzero(low<=high)
        G,H=np.meshgrid(g,d);g=G.ravel();d=H.ravel()
        group.append(np.c_[g,d,a[g],b[g],low[d],high[d],np.tile(i,(len(d),1))])
    return np.concatenate(group)
def mul(s,v):
    return np.multiply(s,v[:,None],where=s!=0,out=np.zeros_like(s))
def ranges(w,cases):
    i,j=cases[:,:2].T.astype(int);a,b,m,n=cases[:,2:6].T
    g=w.E[:,i].T;d=w.H[:,j].T
    u=mul(g,a);v=mul(g,b)
    p=(w.g+np.minimum(u,v)).clip(.001,.999);P=(w.g+np.maximum(u,v)).clip(.001,.999)
    u=mul(d,m);v=mul(d,n)
    return p,P,np.minimum(u,v),np.maximum(u,v)
def viability(w,case):
    x=w.x;p,P,v,V=ranges(w,case)
    valid=np.ones(len(case),bool)
    def upper_lower(r):
        lo=w.d[:,r]/.999+v;hi=w.d[:,r]/.999+V
        base=(w.b[:,r]-.001*w.hole[:,r])/.999
        worst=p*(base+np.maximum(lo,-hi).clip(0))+(1.-p)*w.hole[:,r]
        necessary=(worst>EPS)&(p>.90+EPS)
        best=P*(base+np.where(w.sign>0,hi,-lo))+(1.-P)*w.hole[:,r]
        possible=(best>=-EPS)&(P>=.90-EPS)&(w.sign!=0)&(np.where(w.sign>0,hi,-lo)>=-EPS)
        return necessary,possible
    must,can=upper_lower(1)
    if x.key=='D':
        # D has exactly three dates; every target hour and rights trajectory is fixed.
        ids=case[:,6:].astype(int);i=np.arange(len(case))[:,None]
        if not can[i,ids].all():valid&=can[i,ids].all(1)
        must1,_=upper_lower(0)
        chosen=np.zeros_like(must);chosen[i,ids]=True
        less=np.zeros_like(must)
        for j in range(3):
            pos=x.ix[ids[:,j],None];less|=(x.ix>pos)&(x.ix//4==pos//4)
        valid&=~(np.where(less,must1,must)&~chosen).any(1)
        return valid
    # A forced two-right action in an hour requires at least one exercise in that hour.
    # Either it occurs or it was preempted by an earlier exercise.
    m=np.zeros((len(case),len(x.time)),bool);m[:,x.ix]=must
    used=m.reshape(len(m),x.hr,4).any(2)
    valid&=used.sum(1)<=3
    one=used@(x.h[:,None]==x.days).astype(int)
    valid&=one.max(1)<=1
    potential=can@(x.mark[:,None]//DAY==x.days).astype(int)
    valid&=(potential>0).sum(1)>=3
    # Before the first forced action in a given hour, some profitable exercise must be possible.
    avail=np.zeros_like(m);avail[:,x.ix]=can
    seen=avail.reshape(len(m),x.hr,4).cumsum(2)>0
    valid&=~(m.reshape(len(m),x.hr,4)&~seen).any((1,2))
    return valid
def filter_cells(c,pool):
    counts=[]
    for z in pool:
        if not len(c):break
        use=np.concatenate([viability(z,c[i:i+512])for i in range(0,len(c),512)])
        counts.append(dict(panel=z.x.key,before=len(c),after=int(use.sum())))
        c=c[use]
    return c,counts
def main():
    global EPS
    sealed();seq=pack();D=seq[2];logs=[]
    pool=[D]+[v for v in seq if v.x.key not in 'DT']+[seq[0]]
    assert D.g[D.x.mark//DAY==20798].max()<.9
    # All-gate edits cannot enable a winning legal D first date, even with free timing.
    X=features(read('D'),parent());paid=payments(X);v,U=unlocked(X,paid);w=parent()
    w['gate_0'].fill(1.);w['gate_1'].fill(0.)
    feasible=masks(X,v,w)['gate_q_sign']
    assert not (U[0,feasible[0]].min(1)>0).any()
    for EPS in (1.e-10,1.e-8,1.e-6):
        c=cases(D);c,counts=filter_cells(c,pool)
        assert not len(c)
        print(EPS,counts,flush=True);logs.append(dict(relaxation=EPS,table=counts))
    js('two_word_exclusion.json',dict(columns=130*60,D_triples=117,initial_gate_Dlast=D.g[D.x.mark//DAY==20798].max(),checks=logs))
if __name__=='__main__':main()
