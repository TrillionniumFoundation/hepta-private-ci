"""Hour-specific, outcome-aware support bounds. These are never predictive controls."""
from score import *
from scipy.sparse import csr_matrix,hstack
PAT=np.array([p for p in product((0,1,-1),repeat=4)if sum(map(abs,p))<=2],dtype='i1')
def unlocked(x,y):
    t=PAT[None,:,:,None]
    r=np.where(t==0,0.,t*y[:,0:3,0].reshape(x.hr,1,4,3)-y[:,:,1].reshape(x.hr,1,4,3)-.5)
    valid=np.isfinite(r).all((2,3));r=np.nan_to_num(r);v=0.
    for j in range(3,-1,-1):v=(r[:,:,j]+G*v).clip(-4,4)
    A=np.stack([r.sum(2),v],-1).reshape(x.hr,len(PAT),6)
    mask=np.zeros(len(x.time),bool);mask[x.ix]=True
    valid&=~(((PAT[None]!=0)&~mask.reshape(x.hr,1,4))).any(2)
    assert valid[:,0].all()
    return valid,A
def masks(x,valid,w):
    tab,a,p,b,d=evaluate(x,w)
    gate=np.zeros(4*x.hr,bool);gate[x.ix]=p>=.9
    side=np.zeros((4*x.hr,2),np.int8);side[x.ix]=np.where(d>=0,1,-1)
    free=PAT[None]!=0
    gated=valid&~(free&~gate.reshape(x.hr,1,4)).any(2)
    fixed=valid.copy();r=np.full(len(PAT),2)
    for j in range(4):
        v=side[j::4][:,r-1]
        fixed&=(v==PAT[None,:,j])|(PAT[None,:,j]==0)
        r-=abs(PAT[:,j])
    marked=valid&~(free&(a.reshape(x.hr,1,4)==0)).any(2)
    score=np.zeros((4*x.hr,2),bool);score[x.ix]=b+abs(d)>0
    qok=valid.copy();r.fill(2)
    for j in range(4):
        qok&=score[j::4][:,r-1]|(PAT[None,:,j]==0)
        r-=abs(PAT[:,j])
    return dict(free=valid,gate=gated,sign=fixed,gate_sign=fixed&gated,marked=marked,marked_sign=marked&fixed,
                q_trigger=qok,gate_q_trigger=gated&qok,gate_q_sign=gated&qok&fixed)
def solve(x,U,V):
    # epigraph of max over each independent feasible episode
    K=omissions(x)[0]@(x.days[:,None]==x.h);S=K.shape[0]*6
    h,a=np.where(V);m=len(h)
    T=csr_matrix((K[:,h].T[:,:,None]*U[h,a,None,:]).reshape(m,-1))
    E=csr_matrix((-np.ones(m),(np.arange(m),h)),shape=(m,x.hr))
    r=linprog(np.r_[np.zeros(S),np.ones(x.hr)],A_ub=hstack([T,E],format='csr'),b_ub=np.zeros(m),
              A_eq=np.r_[np.ones(S),np.zeros(x.hr)][None],b_eq=[1.],bounds=(0.,None),
              options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
    assert r.success,r.message
    ii,p=nonzero(r.x[:S]);dual=np.zeros(S);dual[ii]=p
    weights=K.T@dual.reshape(-1,6)
    val=np.einsum('hap,hp->ha',U,weights)
    upper=np.where(V,val,-np.inf).max(1).sum()
    probs=np.zeros_like(val);probs[h,a]=-r.ineqlin.marginals
    probs[:,0]+=np.maximum(0.,1-probs.sum(1));probs/=probs.sum(1,keepdims=True)
    assert (probs>=0).all()and not probs[~V].any()
    lo_mix=(K@np.einsum('ha,hap->hp',probs,U)).min()
    assert -1.e-9<=upper-lo_mix<=1.e-7,(upper,lo_mix)
    # Feasible deterministic lower witness, rounded at episode level and improved by coordinate exchanges.
    w=probs.argmax(1);ids=np.arange(x.hr);total=K@U[ids,w];best=total.min()
    for _ in range(10):
        previous=best
        for j in range(x.hr):
            gain=U[j]-U[j,w[j]];scores=(total[None]+K[:,j][None,:,None]*gain[:,None,:]).min((1,2))
            a0=np.where(V[j],scores,-np.inf).argmax()
            if scores[a0]>best+1.e-11:
                w[j]=a0;best=scores[a0];total+=K[:,j,None]*gain[a0]
        if best<=previous+1.e-11:break
    if best<0:w.fill(0);best=0.
    assert V[ids,w].all()and abs(best-(K@U[ids,w]).min())<1.e-10 and best<=upper+1.e-8
    pos=np.argwhere(probs>0)
    return dict(lower=best,mixed=lo_mix,upper=upper,dual_ix=ii,dual=p,pure_index=w,
                mix_index=pos,mix_mass=probs[tuple(pos.T)],actions=abs(PAT[w]).sum(),cash_nominal_fee05=U[ids,w,2].sum(),
                ndu_nominal_fee05=U[ids,w,3].sum())
def weights(n):
    with np.load(O/'readouts.npz',allow_pickle=False)as f:return {u[len(n)+2:]:f[u]for u in f if u.startswith(n+'__')}
def main():
    s=sealed();records={};rows=[]
    for k in ALL:
        x=features(read(k),parent());y=payments(x);V,U=unlocked(x,y)
        for model in (s['primary'],'parent','adam67_-2_last'):
            for tag,A in masks(x,V,weights(model)).items():
                sol=solve(x,U,A)
                records[k+'_'+model+'_'+tag]=sol
                rows.append(dict(panel=k,model=model,unlocked_with=tag,n_vectors=A.sum(),**{q:sol[q]for q in
                                 ('lower','mixed','upper','actions','cash_nominal_fee05','ndu_nominal_fee05')}))
        print(k,len(rows),flush=True)
    js('oracle.json',records);save('oracle.csv',rows)
if __name__=='__main__':main()
