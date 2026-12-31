"""Sparse repair proposed on a few points. Acceptance uses the entire domain separately."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_front import f,c,p,np,need,receipt
from r11_test import fields
from r9_pilot import prefix,tail
from r10_release import ALL
def matrix(bits,law):
    name,n,u,h,sw=law
    P=prefix((name,n,u,h,sw));T=tail((name,n,float(u),float(h),sw))
    a,b,g,t=(P@T).reshape(-1,4).T*1e6
    hit=np.where(bits,a+g,b+t)
    miss=np.where(bits,b+t,a+g)
    return miss-hit,hit,np.where(bits,a-t,t-a),miss
def terms():
    root,_,prior=f.origin()
    v9,v10=fields()
    N=250880
    def bind(w):
        b=c.bits(w)
        return np.array([f.lift(64,b,i)for i in range(N)])
    R=bind(root)
    O=bind(prior)
    X=O.copy();X[v9[0]]^=True
    Y=O.copy();Y[v10[0]]^=True
    info=receipt()['results']
    A=[];b=[];labels=[]
    def add(label,x,rhs):
        labels.append(label);A.append(x);b.append(rhs)
    for k,law in enumerate(ALL):
        if law[1]!=64:continue
        name=law[0]
        G,L,H,W=matrix(Y,law)
        v=info[name]['predecessor']
        add(name+'-gain',G-.063*L,.15-v['net_floor']/1000)
        add(name+'-risk',-np.where(X==Y,L,-W),v['damage'][1]/1000-v['old'][0]*.00091/1000)
        if k<16:
            u=info[name]['vs_r6']
            add(name+'-seed',-np.where(R==Y,L,-W),u['damage'][1]/1000-u['old'][0]*.00091/1000)
            add(name+'-root',G-.063*L,.15-u['net_floor']/1000)
        if k<6:add(name+'-orig',-H,-(14 if name in ('markov','rapid')else 500))
    grid=((85,10),(825,10),(80,10),(75,10),(85,13),(80,13),(75,13),
          (85,20),(75,20),(85,30),(80,30),(75,30))
    for i,(P,H) in enumerate(grid):
        u=F(P,50 if P>100 else 5)
        h=F(H*8,100)
        law=('box',64,u,h,())
        G,L,_,W=matrix(Y,law)
        add(str(i)+'-box',G-.06*L,8 if i<2 else .5)
        add(str(i)+'-loss',-L,-24)
    M=np.array(A)
    del A
    ix=np.flatnonzero(np.max(M[-2*len(grid)::2],axis=0)>.0001)
    d=np.array(b)
    scales=np.maximum(abs(d),10)
    return M[:,ix]/scales[:,None],d/scales,ix,labels,scales
def propose(data,goal=8,sizes=(18,60,140,360)):
    M,d,ix,keys,S=data
    y=d.copy()
    for j in (0,1):y[keys.index(str(j)+'-box')]=goal/10
    fit=p.linprog(np.ones(len(ix)),A_ub=-M,b_ub=-y,bounds=(0,1),method='highs-ds')
    print('LP',len(ix),goal,fit.success,fit.fun,flush=True)
    if not fit.success:return
    order=np.argsort(fit.ineqlin.marginals@M,kind='stable')
    for size in sizes:
        J=order[:size]
        z=p.milp(np.ones(len(J)),integrality=np.ones(len(J)),
                 bounds=p.Bounds(0,1),constraints=p.LinearConstraint(M[:,J],lb=y,ub=np.inf),
                 options={'mip_rel_gap':0.,'node_limit':1000})
        if z.x is None:continue
        chosen=J[z.x>.5]
        ans=sorted(map(int,ix[chosen]))
        vec=(M[:,chosen].sum(1)-y)*S
        print('slack',[(n,round(float(t),3))for n,t in zip(keys,vec)if t<1 or 'box'in n],flush=True)
        print('selected',size,len(ans),ans,flush=True)
        return ans
if __name__=='__main__':
    data=terms()
    for target in (8,4,2):
        if propose(data,target):break
