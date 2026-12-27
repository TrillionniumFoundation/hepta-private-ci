"""Study diagnostics using only intrinsic inputs and previously bound stop routes."""
from cases import *
from scipy.linalg import solve_triangular
from scipy.optimize import nnls


def directions(p,nodes,route,mode='direct'):
    tree,system=sc.system(p,nodes,route,mode)
    A,b=system
    d,info=na.solve(A,b,'direct' if mode=='bias' else mode)
    cap=5/8*(1-2**-33)
    return d,d*min(1,cap/max(np.linalg.norm(d),1.e-30)),info


def diagnostics(p,nodes,route):
    tree,(A,b)=sc.system(p,nodes,route,'direct')
    G=A@A.T
    G[np.diag_indices_from(G)]+=na.RIDGE
    L=np.linalg.cholesky(G)
    d=solve_triangular(L,b,lower=True)
    y,res=nnls(L.T,d,maxiter=na.MAX)
    act=np.where(y>0)[0]
    x=A.T@y
    print('size',A.shape,'active',act,'dual',y[act])
    print('norm',np.linalg.norm(x),'slack',min(A@x-b),'condition',np.linalg.cond(A[act]@A[act].T))
    states,actions,labels=na.check(p,tree)
    actions.update({k:4+int(v) for k,v in labels.items()})
    idx=0
    for k,a in actions.items():
        q=nodes[k][1]['q']
        for j,v in enumerate(CTX.legal(p,states[k])):
            if not v or j==a or (a not in (1,2,3) and j not in (1,2,3)):
                continue
            if idx in act:
                print(idx,'state',k,'t',a,'other',j,'diff',q[a]-q[j])
            idx+=1
    assert idx==len(b)
    original,table,audit,_=keys(p)
    print('number of options',sum(v['lower'][1]>0 and table[3][k]>0 for k,v in audit.items()))
    for k,v in audit.items():
        if v['lower'][1]>0 and table[3][k]>0:
            print(k,float(v['lower'][1]*table[3][k]),k in original)


if __name__=='__main__':
    worlds,proposals=routes()
    for i,route in proposals.items():
        nodes=sc.first(worlds[i])
        d,scaled,info=directions(worlds[i],nodes,route)
        if info['norm']>.625 or info['surrogate_gap']<-.00001:
            print('WORLD',i,route)
            diagnostics(worlds[i],nodes,route)
