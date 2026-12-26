"""Recompute finite-game and hindsight support certificates without a numerical optimizer."""
from reference import *
from score import sealed
from fractions import Fraction as F
from itertools import combinations
def book(x):
    omit=[t for r in range(3)for t in combinations(x.days,r)]
    keep=np.array([~np.isin(x.h,m)for m in omit])
    return keep/keep.sum(1,keepdims=True),[(x.key,list(map(int,t)),lag,n)for t in omit for lag in LAGS for n in ('cash','ndu')]
def roots(x,y,a):
    # Hour totals without the optimization code's grouping functions.
    z=B(hr=x.hr,h=np.arange(x.hr),days=np.arange(x.hr))
    return literal(z,y,a,.5)
def supports(x,y):
    patterns=np.array([t for t in product([0,1,-1],repeat=4)if np.count_nonzero(t)<=2],dtype='i1')
    u=roots(x,y,np.tile(patterns,(1,x.hr)))
    use=np.zeros(4*x.hr,bool);use[x.ix]=True
    allowed=use&np.isfinite(y).all((1,2))
    free=((patterns[:,None,:]==0)|allowed.reshape(1,x.hr,4)).all(2)
    return patterns,u,free
def permissions(x,w,patterns,free):
    t,g,sg,q=forward(x,w);a=walk(x,t[None])[0]
    query=np.full(4*x.hr,-1);query[x.ix]=np.arange(x.n)
    gate=free.copy();sides=free.copy();marked=free.copy();active=free.copy()
    for i,row in enumerate(patterns):
        rights=2
        for j,v in enumerate(row):
            if not v:continue
            idx=query[j::4]
            gate[i]&=g[idx]
            marked[i]&=(a[j::4]!=0)
            sides[i]&=sg[idx,rights-1]==v
            active[i]&=q[idx,rights-1]
            rights-=1
    return {'free':free,'gate':gate,'sign':sides,'gate_sign':gate&sides,'marked':marked,
            'marked_sign':marked&sides,'q_trigger':active,'gate_q_trigger':gate&active,'gate_q_sign':gate&active&sides}
def check_oracles(s):
    doc=get('oracle.json');weights=restored();errors=[];brackets=[];exact={}
    for k in ALL:
        x=read(k);y=payments(x);x=encode(x,parent(),mids(x)[0])
        K,S=book(x);P,u,eligible=supports(x,y);rewards=u[:,:,:,:2].reshape(33,x.hr,6)
        for arm in (s['primary'],'parent','adam67_-2_last'):
            masks=permissions(x,weights[arm],P,eligible)
            for name,valid in masks.items():
                r=doc[k+'_'+arm+'_'+name]
                dist=np.zeros((len(K),6));dist.ravel()[r['dual_ix']]=r['dual']
                assert dist.min()>=0 and abs(dist.sum()-1)<1.e-10
                credit=np.einsum('ha,pha->ph',K.T@dist,rewards)
                upper=np.where(valid,credit,-np.inf).max(0).sum()
                chosen=np.array(r['pure_index']);assert valid[chosen,np.arange(x.hr)].all()
                lower=(K@rewards[chosen,np.arange(x.hr)]).min()
                mix=np.zeros((33,x.hr))
                for (h,p),z in zip(r['mix_index'],r['mix_mass']):mix[p,h]=z
                assert (mix>=0).all()and np.max(abs(mix.sum(0)-1.))<1.e-10 and not mix[~valid].any()
                mid=(K@np.einsum('ph,pha->ha',mix,rewards)).min()
                errors.extend([abs(upper-r['upper']),abs(lower-r['lower']),abs(mid-r['mixed'])])
                assert upper>=lower-1.e-9 and upper>=mid-1.e-9
                brackets.append(upper-lower)
                if k=='D'and arm==s['primary']and name in ('free','sign','gate','q_trigger'):
                    # The dual is supported by a single stress scenario in these four cases.
                    assert len(r['dual_ix'])==1
                    i=r['dual_ix'][0];_,omit,lag,metric=S[i];l=LAGS.index(lag)
                    positive=np.flatnonzero(~np.isin(x.h,omit));U=F(0)
                    for h in positive:
                        best=F(0)
                        for p in np.flatnonzero(valid[:,h]):
                            nu=cash=F(0)
                            for j in range(3,-1,-1):
                                a=int(P[p,j]);g,c=y[4*h+j,l]
                                b=F(0)if a==0 else a*F(g)-F(c)-F(1,2)
                                cash+=b;nu=max(F(-4),min(F(4),b+F(15,16)*nu))
                            best=max(best,cash if metric=='cash'else nu)
                        U+=best
                    U/=len(positive);assert abs(float(U)-lower)<1.e-12
                    exact[name]=dict(rational=str(U),value=float(U),scenario=S[i])
    assert max(errors)<1.e-8 and len(brackets)==len(doc)
    return dict(oracles=len(brackets),max_error=max(errors),max_pure_gap=max(brackets),exact_D=exact)
def check_games(s):
    games=get('games.json');dist=get('mixtures.json');f=np.load(O/'family.npz')
    L=library(parent());eligible=[];active=[];strict=None;error=[];tasks=0
    for k in ALL:
        y=payments(read(k));a=f[k];bad=np.where(~np.isfinite(y[:,:,0]).all(1))[0];eligible.append(~(a[:,bad]!=0).any(1));active.append((a!=0).any(1))
    eligible=np.array(eligible);active=np.array(active)
    for tag,panels in [('T','T'),('joint',ALL),('post',TEST)]:
        ix=[ALL.index(k)for k in panels];ids=np.flatnonzero(eligible[ix].all(0)&active[ix].any(0));a=f['T'][ids]
        grid=[];spec=[]
        for k in panels:
            x=read(k);K,S=book(x);u=roots(x,payments(x),f[k][ids])
            assert not u[:,:,:,3].any()
            grid.append(np.einsum('rh,phlm->prlm',K,u[:,:,:,:2],optimize=True).reshape(len(ids),-1));spec.extend(S)
        U=np.concatenate(grid,axis=1)
        memory=L.direction[L.spec[ids,1],60:].any(1)
        if tag=='T':
            call=(a==1).sum(1);put=(a==-1).sum(1);strict=np.zeros(L.n,bool);strict[ids]=U.min(1)>1.e-12
            masks=dict(finite=ids>=0,memory=memory,instant=~memory,balanced=call==put,both5=(call>=5)&(put>=5),
                       no_cont=L.spec[ids,4]==0,no_gate=L.spec[ids,0]==0)
        else:
            masks=dict(all=ids>=0,T_complete_active=eligible[0,ids]&active[0,ids],T_positive=strict[ids],
                       T_lp_support=np.isin(ids,dist['finite']['ids']),all_active=active[ix][:,ids].all(0),instant=~memory,memory=memory)
        for n,mask in masks.items():
            r=dist[n]if tag=='T'else games[tag+'_'+n]
            if tag!='T':assert mask.sum()==r['count']
            if not mask.any():continue
            if tag!='T':error.append(abs(U[mask].min(1).max()-r['pure']))
            tasks+=1;h=np.searchsorted(ids,r['ids'])
            assert np.array_equal(ids[h],r['ids'])and mask[h].all()
            assert [list(spec[j])for j in r['columns']]==r['stress']
            p=np.array(r['p']);d=np.array(r['d'])
            for z in (p,d):assert z.min()>0 and abs(z.sum()-1.)<1.e-10
            lo=(p@U[h]).min();hi=(U[mask][:,r['columns']]@d).max()
            error.extend([abs(lo-r['lo']),abs(hi-r['hi'])]);assert hi>=lo-1.e-9
    assert max(error)<1.e-9
    return dict(games=tasks,max_error=max(error))
def main():
    s=sealed();a=check_oracles(s);b=check_games(s)
    print(a,b);js('bound_checks.json',dict(oracles=a,games=b))
if __name__=='__main__':main()
