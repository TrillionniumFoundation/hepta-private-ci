"""Check a complete partition of four-pair requests. No solver is invoked."""
import itertools, json, sys, hashlib
from pathlib import Path
from fractions import Fraction as F
import numpy as np
from budget_search import System, checked, require, TRAIN,FIELDS,LOCK,verify_linear_infeasibility

PIN='7aba17a40792b90f1f9430d3d7b92a750a76b450c545ebf4d6871cbed063d933'

def combination(a,z):
    k=tuple(z['keys'])
    require(0<len(k)<=4 and tuple(sorted(set(k)))==k and set(k)<=set(a.pairs),'keys')
    return k

def verify_negative(a,z):
    k=combination(a,z)
    active=set(map(int,a.active(k)))
    ix=z['rows']
    require(set(ix)<=active and len(ix)==len(set(ix)) and all(type(i)is int for i in ix),'row mismatch')
    mat=a.raw[ix]
    v=[F(x) for x in z['m']]
    require(len(v)==len(ix) and len(v)>0 and min(v)>0,'multipliers')
    r=list(map(F,a.r.tolist()))
    y=[sum(l*F(x)for l,x in zip(v,col))for col in mat.T.tolist()]
    t=max([F(1)]+[abs(x)/s for x,s in zip(y,r)])
    # Use the unnormalised vector, with budget multiplier t.
    # The final PFT receipt uses its canonical projective representative.
    w=v+[(s*t+x)/2 for x,s in zip(y,r)]+[(s*t-x)/2 for x,s in zip(y,r)]+[t]
    N=len(v)
    A=np.zeros((N+49,48))
    b=np.zeros(N+49)
    A[:N,:24]=mat
    b[:N]=a.mu[ix]
    # Align signed zeros of the dense negative identity for the byte-level receipt.
    A[N:N+24,:24]=-0.0
    for j in range(24):
        A[N+j,j]=-1.
        A[N+24+j,j]=1.
        A[N+j,24+j]=A[N+24+j,24+j]=1.
        b[N+j]=-a.w[j]
        b[N+24+j]=a.w[j]
        A[-1,24+j]=-a.r[j]
    b[-1]=-4.
    m=[x/t for x in w]
    q=verify_linear_infeasibility(A,b,m)
    rhs=q['weighted_rhs']
    bound=F(int(rhs['numerator']),int(rhs['denominator']))+4
    require(q['verified']and bound==F(z['exact'])and bound>=F(z['lo'])>4 and
            q['argument_sha256']==z['pft'],str((q['verified'],bound==F(z['exact']),q['argument_sha256']==z['pft'])))
    return k

def verify_positive(a,z):
    k=combination(a,z)
    row=np.frombuffer(bytes.fromhex(z['hex']),dtype='<f4')
    require(len(k)==4 and row.shape==(24,),'shape')
    parent=a.prior.copy()
    field=np.stack([-row,row])
    q=a.check(a.active(k),field)
    require(q['accepted'] and q['stored_rms_coordinate_l1_update']==z['cost'],'reject')
    require(np.array_equal(a.prior,parent),'mutated parent')
    return k,field

def review(root,book,out):
    signed=json.loads(checked(book,PIN))
    require(signed['inputs']==[TRAIN,FIELDS] and signed['dependencies']==LOCK,'identity')
    res={}
    for rep in ('hcsn','ewma'):
        a=System(root,rep)
        table=signed['results'][rep]
        blocked=[verify_negative(a,z)for z in table['rejected']]
        accepted=dict(verify_positive(a,z)for z in table['feasible'])
        require(len(accepted)==len(table['feasible'])and len(blocked)==len(set(blocked)),'redundant')
        cover={}
        for k in itertools.combinations(a.pairs,4):
            count=sum(set(q)<=set(k)for q in blocked)
            require((count>0) != (k in accepted),'incomplete partition')
            cover[count]=cover.get(count,0)+1
        require(sum(cover.values())==3876 and not table['unknown'],'unresolved')
        least=min(table['feasible'],key=lambda z:z['cost'])
        k=tuple(least['keys'])
        best=table['best']
        require(best['cost']==least['cost'] and tuple(best['keys'])==k and
                np.array_equal(accepted[k].astype(float),np.array(best['field'])),'chosen')
        q=accepted[k]
        y=np.where(a.h@q[1].astype(float)>0,1,-1)
        hit=lambda mask:int((y[mask]==a.y[mask]).sum())
        require(hit(a.st)==best['static_hits']and (a.old[a.protected]==y[a.protected]).all(),'retention')
        res[rep]=dict(feasible=len(accepted),impossible=3876-len(accepted),coverage=cover,
            certificates=len(blocked),exact_counts={str(i):sum(len(k)==i for k in blocked)for i in (1,2,3,4)},
            unique_fields=len({v.tobytes()for v in accepted.values()}),
            chosen=list(k),cost=least['cost'],hits=hit(a.st),prior=int((a.old[a.st]==a.y[a.st]).sum()),
            field=hashlib.sha256(q.tobytes()).hexdigest())
    b=(json.dumps(res,indent=1,sort_keys=True)+'\n').encode()
    out.open('xb').write(b)
    print(out.name,hashlib.sha256(b).hexdigest())
if __name__=='__main__':review(*map(Path,sys.argv[1:]))
