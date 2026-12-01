import argparse
from itertools import combinations
import json
from pathlib import Path
import sys
import numpy as np
from scipy.interpolate import PchipInterpolator
from gram import adjacent,complete,masked,missing,residual_bound
HERE=Path(__file__).resolve().parent

def clipfit(e,rho):
    return np.sqrt(np.mean((e-rho)**2))

def calibration(path):
    source=json.loads(path.read_bytes())['calibration']
    return np.array(source['rho']),np.array(source['probabilities'])

def draw_matrix(R,edges,n,rng,rhos,probs):
    M=np.full_like(R,np.nan)
    np.fill_diagonal(M,1.)
    i,j=np.array(edges).T
    prior=PchipInterpolator(rhos,probs)(R[i,j])
    y=rng.binomial(n,prior)/n
    inv=PchipInterpolator(probs,rhos)
    z=inv(np.clip(y,probs[0],probs[-1]))
    z=np.clip(z,-1,1)
    M[i,j]=M[j,i]=z
    return M,int(np.count_nonzero((y<probs[0])|(y>probs[-1])))

def full_rank2(M):
    val,U=np.linalg.eigh(M)
    A=U[:,-2:]*np.sqrt(np.maximum(0,val[-2:]))
    A/=np.linalg.norm(A,axis=1)[:,None]
    return A@A.T

def synthetic(rhos,probs):
    theta=np.arange(8)*np.pi/8
    L=np.stack([np.cos(theta),np.sin(theta)],axis=1);L[[2,5]]*=-1
    R=L@L.T
    all_edges=list(combinations(range(8),2))
    rng=np.random.default_rng(2901004)
    reports=[]
    for eta in [0.,.3]:
        actual=(1-eta)*R+eta*np.eye(8)
        for A in [[0,4],[0,1]]:
            known=adjacent(8,A);idx=missing(8,A);target=actual[idx]
            ref,res,bound=residual_bound(actual,A)
            for n0 in [512,4096]:
                budget=n0*28
                n=budget//len(known)
                errors=[];nfail=0;sat=[0,0];baseline=[]
                for _ in range(300):
                    m1,c1=draw_matrix(actual,known,n,rng,rhos,probs)
                    m2,c2=draw_matrix(actual,all_edges,n0,rng,rhos,probs)
                    sat[0]+=c1;sat[1]+=c2
                    fullerr=clipfit(m2[idx],target)
                    rankerr=clipfit(full_rank2(m2)[idx],target)
                    baseline.append([fullerr,rankerr])
                    try:o=complete(m1,A)
                    except ValueError:
                        nfail+=1;continue
                    e1=clipfit(o['gram'][idx],target)
                    e2=clipfit(o['normgram'][idx],target)
                    errors.append([e1,e2,fullerr,rankerr])
                reports.append(dict(idiosyncratic_fraction=eta,anchors=A,informative_pairs=len(known),test_pairs=len(target),
                    ideal_error=clipfit(ref['gram'][idx],target),ideal_max_bound=float(max(bound)),ideal_condition=ref['condition'],
                    total_starts_full=budget,total_starts_anchors=n*len(known),per_anchor_pair=n,
                    panels=300,failed_anchor_blocks=nfail,clipped_counts=sat,
                    methods=['raw_interrogated_anchors','row_normalized_rank2_anchors','unconstrained_all_pairs','all_pairs_rank2_projection'],
                    paired_feasible_panel_median_rmse=np.median(errors,axis=0).tolist(),
                    corresponding_error_q90=np.quantile(errors,.9,axis=0).tolist(),
                    full_methods_all_panels_median=np.median(baseline,axis=0).tolist()))
    return reports

def read_gram(path):
    lines=path.read_text().splitlines();parts=[s.split(':') for s in lines[lines.index('@data')+1:] if s.strip()]
    X=np.array([[[float(z) for z in field.split(',')] for field in r[:6]] for r in parts])
    labels=np.array([r[6] for r in parts]);win=X.reshape(40,6,10,10)
    maxdraw=np.max(win[:,:,:,0,None]-win,axis=-1)
    signs=[]
    for group in sorted(set(labels)):
        ids=np.flatnonzero(labels==group);i,j=np.triu_indices(len(ids),1)
        signs.append(np.sign(maxdraw[ids[i]]-maxdraw[ids[j]]).transpose(0,2,1).reshape(-1,6))
    h=np.concatenate(signs)
    # Four directional threshold outcomes are equivalent to an orientation-averaged survival bit.
    gram=h.T@h/len(h)
    for i,j in combinations(range(6),2):
        q=np.mean(((1-h[:,i])*(1-h[:,j])+(1+h[:,i])*(1+h[:,j]))/8)
        assert abs(4*q-1-gram[i,j])<1e-12
    return gram

def wrist(source):
    train=read_gram(source/'BasicMotions_TRAIN.ts');test=read_gram(source/'BasicMotions_TEST.ts')
    rows=[]
    def report(A,kind):
        o,res,bounds=residual_bound(test,A)
        i,j=missing(6,A)
        gap=test[i,j]-train[i,j]
        return dict(rank=len(A),choice=kind,anchors=list(A),queried_pairs=len(adjacent(6,A)),unobserved_pairs=len(i),
            held_rmse=float(np.mean(res**2)**.5) if len(i) else None,
            zero_rmse=float(np.mean(test[i,j]**2)**.5) if len(i) else None,
            transported_training_rmse=float(np.mean(gap**2)**.5) if len(i) else None,
            worst_actual=float(max(abs(res))) if len(i) else None,largest_observable_halfwidth=float(max(bounds)) if len(i) else None,
            residual_by_axis=o['residual'].tolist(),predictions=[dict(pair=[int(k),int(l)],prediction=o['gram'][k,l],actual=test[k,l],
                admissible_halfwidth=bound) for k,l,bound in zip(i,j,bounds)])
    for r in (1,2,3):
        A=max(combinations(range(6),r),key=lambda a:np.linalg.det(train[np.ix_(a,a)]))
        rows.append(report(A,'training max determinant'))
    A=[];resid=np.diag(test).copy()
    for _ in range(6):
        k=next(k for k in np.argsort(-resid,kind='stable') if k not in A)
        A.append(int(k));rows.append(report(A,'greedy observed Schur diagonal'))
        resid=complete(masked(test,A),A)['residual']
    return dict(train=train.tolist(),test=test.tolist(),held_eigenvalues=np.linalg.eigvalsh(test).tolist(),results=rows)

def counter():
    A=np.eye(4)[:2]
    matrices=[]
    for s in [-1,1]:
        L=np.vstack([A,[.3,.4,np.sqrt(.75),0],[.3,.4,s*np.sqrt(.75),0]])
        matrices.append(L@L.T)
    assert np.allclose(masked(matrices[0],[0,1]),masked(matrices[1],[0,1]),equal_nan=True)
    return dict(anchor_rows=matrices[0][:2].tolist(),unit_diagonal=True,indistinguishable_pair=[float(v[2,3]) for v in matrices])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('calibration',type=Path);p.add_argument('watch',type=Path);a=p.parse_args()
    rhos,probs=calibration(a.calibration)
    print(json.dumps(dict(synthetic=synthetic(rhos,probs),explicit_counterexample=counter(),wrist=wrist(a.watch)),
        indent=2,allow_nan=False))
