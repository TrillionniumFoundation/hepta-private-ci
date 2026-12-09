"""Cross-regime kernel embedding distance and the complete quadratic risk for the two frozen portfolios."""
import itertools,json,math,hashlib
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from price_hidden_regime import eneg,I,D,BASE
def rd(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def lp(logits,g):
    vals=list(map(F,logits));mm=max(vals);aa=[eneg(F(g)*(mm-v)) for v in vals];total=sum(aa,I.of(0))
    return [v/total for v in aa]
def physical(datum,other):
    dst=0
    for k,scale in [('image',255),('video',255),('audio',32767)]:
        v=datum[k].astype(np.int64)-other[k];dst+=F(int((v*v).sum()),scale**2*v.size)
    return [eneg(dst*c) for c in (F(50),F(50,9),F(1,2))]
def primary():
    path=BASE/'two-known-laws';caps=[rd(path/p) for p in ('CAP-13-20.json','CAP-7-10.json')];arms=[j for j in range(12) if any(r['coin_numerators'][j]>0 for r in caps)]
    assert arms==[1,3,5,7,9,11]
    R=BASE/'reconstructed_tree';A=BASE/'reconstructed_variants';target=dict(np.load(R/'run/target.npz'))
    pool=[];laws=[];indexes=[]
    for fold in ('fit','test'):
        L=np.load(R/'joint-head-control-v1/decoder-coordinates-v2'/(fold+'.npz'))['logits'];Q=[]
        for sid in range(16):
            old=dict(np.load(R/'run'/fold/f'seed-{sid:02d}-observations.npz'));new=dict(np.load(A/f'{fold}-{sid:02d}'/'variant-array.npz'))
            idx=[]
            for qq in range(2):
                idx.append(len(pool));pool.append({k:(new if k=='audio' and qq else old)[k][155] for k in ('image','audio','video')})
            for j in arms:
                gt=[.5,1.,2.][(j//2)%3];laws.append([lp(v,gt) for v in np.split(L[sid,155],[63])]);indexes.append(idx[j//6])
        assert len(pool)%32==0
    target_ix=len(pool);pool.append(target);laws.append([[I.of(int(i==val)) for i in range(n)] for val,n in zip(target['text'],(63,17))]);indexes.append(target_ix)
    # A separate feature for the deterministic joint target is included in all matrices.
    N=len(laws);X=[];den=D*D
    for head in (0,1):
        lo=np.asarray([[a.l for a in q[head]] for q in laws],dtype=object)
        hi=np.asarray([[a.h for a in q[head]] for q in laws],dtype=object)
        X.append((lo@lo.T,hi@hi.T))
    fac=[eneg(v) for v in (F(50),F(50,9),F(1,2))];cache={};Ks={}
    for i in range(N):
        for j in range(i+1):
            ids=tuple(sorted([indexes[i],indexes[j]]))
            if ids not in cache:cache[ids]=physical(*(pool[z] for z in ids))
            a,b=[I(q[0][i,j]//D,-((-q[1][i,j])//D)) for q in X];res=I.of(0)
            for z,mismatch in zip(cache[ids],fac):
                # Kernel factor per text head equals e^-c + (1-e^-c) P(equal).
                res+=z*(mismatch+(1-mismatch)*a)*(mismatch+(1-mismatch)*b)
            Ks[i,j]=Ks[j,i]=res/3
    stop=N-1;assert stop==192
    out={}
    for r in caps:
        ns=[r['coin_numerators'][k] for k in arms];den=2**48*16
        weights=[n for j in range(16) for n in ns];assert sum(weights)==den
        def gram(f,g):
            terms=[(Ks[f*96+i,g*96+j],n*m) for i,n in enumerate(weights) for j,m in enumerate(weights) if n and m]
            return I(sum(z.l*v for z,v in terms)//den**2,-((-sum(z.h*v for z,v in terms))//den**2))
        def qt(f):return I(sum(Ks[f*96+i,stop].l*n for i,n in enumerate(weights))//den,-((-sum(Ks[f*96+i,stop].h*n for i,n in enumerate(weights)))//den))
        FF,TT,FT=gram(0,0),gram(1,1),gram(0,1)
        e=FF+TT-2*FT;R0=1+FF-2*qt(0);R1=1+TT-2*qt(1)
        assert e.l>0
        assert all(F(lo)<=F(x.l,D)<=F(x.h,D)<=F(hi) for x,(lo,hi) in zip([R0,R1],r['R_by_known_law']))
        coeff=R1-R0-e
        # Exact polynomial R(t)=R0+(R1-R0-Delta)t+Delta t^2.
        pos=-coeff/(2*e)
        minrisk=R0-coeff*coeff/(4*e) if 0<pos.l<pos.h<D else (R0 if pos.h<=0 else R1 if pos.l>=D else None)
        out[r['rho']]={'original_R0':R0.record(),'original_R1':R1.record(),'between_embedding_squared_norm':e.record(),'linear_coefficient':coeff.record(),'quadratic_coefficient':e.record(),'argmin_unclamped':pos.record(),'whole_interval_minimum':None if minrisk is None else minrisk.record(),'risk_midpoint':((R0+R1)/2-e/4).record(),'whole_interval_upper':max(R0.h,R1.h)/D}
    f=BASE/'hidden-regime-actual-v1'/'FULL_RISK_QUADRATICS.json';f.write_text(json.dumps({'source':sha(Path(__file__)),'interval_arithmetic_source':sha(BASE/'price_hidden_regime.py'),'emission_component_entries_per_fold':96,'physical_terminal_atoms_both_folds':64,'actual_distinct_symmetric_physical_distance_pairs_including_target':len(cache),'unique_conditional_kernel_pairs':len(Ks),'same_empirical_target':True,'risk_curve':out},sort_keys=True,indent=2)+'\n')
    print('PASS',sha(f),[(k,v['between_embedding_squared_norm']['decimal_approx'],v['argmin_unclamped']['decimal_approx'],v['risk_midpoint']['decimal_approx']) for k,v in out.items()])
if __name__=='__main__':primary()
