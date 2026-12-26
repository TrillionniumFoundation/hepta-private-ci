"""Project the cumulative desired edit onto an integer sublattice of the exact nullspace."""
from collections import defaultdict
from fit import *
from sympy import Matrix,ilcm

def integer_basis(p):
    cols=[]
    exact=Matrix(p.astype(int).tolist())
    for b in exact.nullspace():
        denom=ilcm(*(int(t.q) for t in b))
        cols.append([int(t*denom) for t in b])
    assert len(cols)==p.shape[1]-len(p)>0
    reduced=Matrix(cols).lll().T
    assert (exact*reduced).is_zero_matrix
    z=np.asarray(reduced.tolist(),dtype=np.int64)
    assert np.max(np.abs(z))<2**24
    return z

def nearest(z,delta):
    a,r=np.linalg.qr(z.astype(float),mode='reduced')
    y=a.T@delta
    m=np.zeros_like(y,dtype=np.int64)
    for i in range(len(m)-1,-1,-1):
        d=(y[i]-r[i,i+1:]@m[i+1:])/r[i,i]
        assert np.max(np.abs(d))<2**40
        m[i]=np.rint(d).astype(np.int64)
    assert int(abs(z).max())*int(abs(m).max())*len(m)<2**60
    return z@m

def run_int():
    result=defaultdict(Counter)
    for f,parts,te in d.splits(True):
        old=parts[0]
        base=initial(old)
        anchor=basis(old,f)
        for n in [16,32,48,len(anchor)]:
            label='p'+str(n) if n<len(anchor) else 'span'
            ids=anchor[:n]
            p=U[ids].astype(np.int64)
            z=project(ids)
            w=base.copy()
            q0=quant(w)
            basis_z=integer_basis(p)
            stats=result[label]
            for rows in parts[1:]:
                x=U[rows]
                a=x@z
                b=solve(a.T@a+L*np.eye(z.shape[1]),a.T@(Y[rows]-x@w))
                w+=z@b
                raw=quant(w)
                q=q0+nearest(basis_z,Q*(w-base))
                assert np.max(np.abs(q))<2**31
                assert np.array_equal(p@q,p@q0)
                stats['protected_rows']+=len(p)
                stats['old_conflicts']+=int(np.any(p@raw!=p@q0,axis=1).sum())
                stats['new_conflicts']+=int(np.any(p@q!=p@q0,axis=1).sum())
                stats['max_q_delta']=max(stats['max_q_delta'],int(np.abs(q-raw).max()))
                assert np.abs(q).max()*U.shape[1]<2**53
            t=U[te].astype(np.int64)
            pred=(t@q).argmax(1)
            stats['q_hits']+=int(sum(pred==y[te]))
            stats['float_hits']+=int(sum((t@w).argmax(1)==y[te]))
            stats['test_different_from_float']+=int(sum(pred!=(t@w).argmax(1)))
            stats['test_different_from_round']+=int(sum(pred!=(t@raw).argmax(1)))
            stats['max_coefficient']=max(stats['max_coefficient'],int(np.abs(basis_z).max()))
        print(f,file=sys.stderr,flush=True)
    source=json.loads((HERE/'results.json').read_text())['total']
    for k,v in result.items():
        assert v['old_conflicts']==source[k]['q_value_changed']
        assert v['float_hits']==source[k]['test_hits']
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(run_int(),indent=2,sort_keys=True))
