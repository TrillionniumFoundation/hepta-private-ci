"""Edit residuals only in the complement of the fixed protected row span."""
from collections import Counter
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'refit'))
from compare_heads import d,np,X,Y,y,solve
U=np.column_stack([X,np.ones(len(X))])
L=16.
Q=2**24

def initial(rows):
    x=U[rows]
    return solve(x.T@x+L*np.eye(x.shape[1]),x.T@Y[rows])

def basis(rows,f):
    order=np.random.default_rng(6132+f).permutation(rows)
    out=[]
    q=np.empty((U.shape[1],0))
    for r in order:
        x=U[r].copy()
        for _ in range(2):x-=q@(q.T@x)
        n=np.linalg.norm(x)
        if n>1e-8:
            q=np.column_stack((q,x/n))
            out.append(r)
            if len(out)==U.shape[1]:break
    assert np.linalg.matrix_rank(U[rows])==len(out)==np.linalg.matrix_rank(U[out])
    return np.asarray(out)

def project(ids):
    if not len(ids):return np.eye(U.shape[1])
    _,s,v=np.linalg.svd(U[ids],full_matrices=True)
    assert s.min()>1e-9
    z=v[len(ids):].T
    np.testing.assert_allclose(U[ids]@z,0,atol=1e-9)
    return z

def quant(w):return np.rint(w*Q).astype(np.int64)

def test(f,parts,te):
    old=parts[0]
    base=initial(old)
    anchor=basis(old,f)
    prev=U[old]@base
    new=np.concatenate(parts[1:])
    answers={}
    for label,n in [('frozen',0),('all_data',0),('none',0),('p16',16),('p32',32),('p48',48),('span',len(anchor))]:
        w=base.copy()
        ids=anchor[:n]
        P=U[ids]
        z=project(ids)
        trace=Counter()
        peak=0.
        for t,rows in enumerate(parts[1:],1):
            x=U[rows]
            R=Y[rows]-x@w
            trace['arrivals']+=len(rows)
            trace['pre_hits']+=int(np.sum((x@w).argmax(1)==y[rows]))
            if label=='all_data':w=initial(np.concatenate(parts[:t+1]))
            elif label!='frozen' and z.shape[1]:
                a=x@z
                b=solve(a.T@a+L*np.eye(z.shape[1]),a.T@R)
                dw=z@b
                assert np.max(np.abs(z.T@(x.T@(x@dw-R)+L*dw)))<1e-7
                assert np.sum((x@dw-R)**2)+L*np.sum(dw**2)<=np.sum(R**2)+1e-8
                w+=dw
            trace['post_hits']+=int(np.sum((x@w).argmax(1)==y[rows]))
            if len(ids):
                peak=max(peak,float(np.max(np.abs(P@(w-base)))))
                assert peak<1e-8
                a=P.astype(np.int64)@quant(base)
                b=P.astype(np.int64)@quant(w)
                trace['protected_checks']+=len(ids)
                trace['q_value_changed']+=int((a!=b).any(1).sum())
                trace['q_action_changed']+=int((a.argmax(1)!=b.argmax(1)).sum())
        now=U[old]@w
        j=(U[te]@w).argmax(1)
        trace.update(initial=len(old),old_changes=int((prev.argmax(1)!=now.argmax(1)).sum()),
            fresh_hits=int(((U[new]@w).argmax(1)==y[new]).sum()),test=len(te),test_hits=int((j==y[te]).sum()),
            false=int(((j!=0)&(y[te]==0)).sum()))
        answers[label]=dict(**trace,rank=len(ids),bound_nano=int(np.ceil(1e9*peak)))
    return answers

def run():
    result=[test(f,groups,te) for f,groups,te in d.splits(True)]
    total={}
    for name in result[0]:
        total[name]={k:int(sum(v[name][k] for v in result)) for k in result[0][name] if k not in ['rank','bound_nano']}
    return dict(rows=result,total=total)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(run(),sort_keys=True,indent=2))
