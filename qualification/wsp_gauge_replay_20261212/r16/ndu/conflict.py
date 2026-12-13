"""Minimal conflict between all-lag completeness and the final D date. No fitting."""
from score import *
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.sparse import csr_matrix
def system():
    s=sealed();f=np.load(O/'family.npz',allow_pickle=False);x=read('D')
    required=np.any(f['D'][:,x.time//DAY==x.days[-1]]!=0,1)
    c=[];meta=[]
    for k in TEST:
        x=read(k);y=payments(x)
        missing=~np.isfinite(y).all((1,2));use=missing&(f[k]!=0).any(0)
        c.append(f[k][:,use]!=0)
        meta.extend([(k,int(j),int(x.time[j]))for j in np.flatnonzero(use)])
    return np.flatnonzero(required),np.concatenate(c,1),meta
def irredundant(A):
    # A constraint with a superset of an already-retained row is implied.
    order=np.argsort(A.sum(1),kind='stable')
    support=[];rows=[]
    for j in order:
        mask=int.from_bytes(np.packbits(A[j]).tobytes(),'big')
        if all((mask&r)!=r for r in support):rows.append(j);support.append(mask)
    return np.array(rows)
def main():
    ids,B,meta=system();A=B[ids];assert A.any(1).all()
    R=irredundant(A);u=A[R];m,n=u.shape
    C=csr_matrix(u.astype(float));print(len(ids),u.shape)
    out=milp(np.ones(n),integrality=1,bounds=Bounds(0,1),constraints=[LinearConstraint(C,1,np.inf)])
    low=milp(-np.ones(m),integrality=1,bounds=Bounds(0,1),constraints=[LinearConstraint(C.T,0,1)])
    assert out.success and low.success
    use=np.flatnonzero(out.x>.5);witness=ids[R[low.x>.5]]
    assert A[:,use].any(1).all() and B[witness].sum(0).max()<=1
    print('minimum cover, disjoint lower',len(use),len(witness))
    print('single violation',np.unique(A.sum(1),return_counts=True)[1][:5])
    rec=dict(active=len(ids),inactive=len(B)-len(ids),columns=n,reduced=m,cover=use,
             obligations=[meta[j]for j in use],disjoint=witness,count=len(use),packing=len(witness),min_violations=int(A.sum(1).min()))
    js('conflict.json',rec)
    np.savez_compressed(O/'missing.npz',policy=ids,missing=np.packbits(B,1),columns=n)
if __name__=='__main__':main()
