"""Paired rewards and full factorial attribution, sharing identical unresolved suffixes."""
from circuit import *
from reference import literal
from score import sealed
ARM=['parent','dual_no_gate','dual_no_direction','dual_min_l1','dual_adam','axis67_3','dual_first_positive','dual_gate_rank']
COEF={
 'joint_vs_parent':[-1,0,0,1],
 'direction_alone':[-1,1], 'gate_alone':[-1,0,1],
 'direction_after_gate':[0,0,-1,1],'gate_after_direction':[0,-1,0,1],
 'interaction':[1,-1,-1,1],
 'direction_share':[-.5,.5,-.5,.5],'gate_share':[-.5,-.5,.5,.5],
 'joint_vs_adam':[0,0,0,1,-1],'joint_vs_axis':[0,0,0,1,0,-1],
 'joint_vs_opposite':[0,0,0,1,0,0,-1],'joint_vs_gate_rank':[0,0,0,1,0,0,0,-1]}
def exact_intervals(a,y,fee,C):
    # Any path with an unresolved exercise depends only on its first missing node.
    # If its state, remaining inventory and entire suffix match, reuse a single scalar.
    g,c=y.T
    pay=np.where(a!=0,a*g-c-fee,0.)
    base=np.nansum(pay,1);known_cash=C@base
    unbounded=np.zeros(len(C),bool)
    for i in np.flatnonzero(~np.isfinite(g)):
        # Even an unknown current cash contribution cancels exactly for matching actions.
        unbounded|=(C@a[:,i]!=0)|(C@abs(a[:,i])!=0)
    def prefix(t,u):
        z=u
        for r in t[::-1]:z=np.maximum(-4.,np.minimum(4.,r+G*z))
        return z
    group={};fixed=np.zeros(len(a))
    for j,row in enumerate(a):
        miss=np.flatnonzero(~np.isfinite(pay[j]))
        if not len(miss):fixed[j]=prefix(pay[j],0.);continue
        i=miss[0];sig=(int(i),int(2-abs(row[:i]).sum()),tuple(row[i:]));group.setdefault(sig,[]).append(j)
    lo=C@fixed;hi=lo.copy();naive=lo.copy()
    marg_lo=fixed.copy();marg_hi=fixed.copy()
    for (i,inventory,suffix),members in group.items():
        # Every prefix is a clipped monotone affine map. All possible slope changes
        # are images of +/-4 under the unclipped inverses of prefix tails.
        tests=[-4.,4.]
        for j in members:
            prefix_pay=pay[j,:i]
            marg_lo[j]=prefix(prefix_pay,-4.);marg_hi[j]=prefix(prefix_pay,4.)
            for r in range(i):
                q=np.array([-4.,4.])
                for u in prefix_pay[r:]:q=(q-u)/G
                tests.extend(q[(q>-4)&(q<4)])
        vals=C[:,members]@np.stack([prefix(pay[j,:i],np.array(tests))for j in members])
        lo+=vals.min(1);hi+=vals.max(1)
    naive=np.maximum(C,0)@marg_lo+np.minimum(C,0)@marg_hi
    assert (lo>=naive-1.e-10).all()and (hi>=lo-1.e-10).all()
    return np.column_stack([known_cash,unbounded,lo,hi,naive])
def suite(panels=ALL,reader=read,payment=payments,prefix=''):
    s=sealed();old=np.load(O/(prefix+'frozen.npz'),allow_pickle=False)
    dual=np.load(O/(prefix+'dual_frozen.npz'),allow_pickle=False);du=get('dual_seal.json')
    C=np.zeros((len(COEF),len(ARM)))
    for j,u in enumerate(COEF.values()):C[j,:len(u)]=u
    rows=[];nominal=[]
    for k in panels:
        x=reader(k);y=payment(x)
        A=np.array([old[k+'_acts'][s['arms'].index(n)] if n in s['arms']else dual[k+'_acts'][du['arms'].index(n)]for n in ARM])
        H=A.reshape(len(A),x.hr,4).transpose(1,0,2)
        keep=np.stack([~np.isin(x.h,d)for size in range(3)for d in combinations(x.days,size)]);means=keep/keep.sum(1)[:,None]
        for fee in FEES:
            V=literal(x,y,A,fee)
            for l,lag in enumerate(LAGS):
                J=np.stack([exact_intervals(h,row,fee,C)for h,row in zip(H,y[:,l].reshape(-1,4,2))])
                known=C@V[:,:,l,0].sum(1)
                naive=np.maximum(C,0)@V[:,:,l,1].sum(1)+np.minimum(C,0)@V[:,:,l,2].sum(1)
                assert np.allclose(known,J[:,:,0].sum(0))and np.allclose(naive,J[:,:,4].sum(0))
                for i,n in enumerate(COEF):
                    cash,unbounded,lo,hi,base=J[:,i].T
                    r=dict(panel=k,effect=n,lag=lag,fee=fee,uncertain_hours=int(unbounded.sum()),known_delta=cash.sum(),
                           lower=lo.sum(),upper=hi.sum(),bound_gain=(lo-base).sum(),floor_cash=(means@cash).min()if not unbounded.any()else '',
                           floor_lower=(means@lo).min(),floor_upper=(means@hi).min(),best_upper=(means@hi).max())
                    rows.append(r)
                    if lag==250 and fee==.1:nominal.append(r)
    save(prefix+'effects.csv',rows);save(prefix+'effects_nominal.csv',nominal)
if __name__=='__main__':suite()
