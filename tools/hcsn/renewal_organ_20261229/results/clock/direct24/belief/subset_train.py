"""Recompute the causal model evidence after dropping hypotheses. No hidden denominator."""
from single_train import GRID,inputs,scalar
from belief_train import *
import itertools

def joint(x):
    p,h=np.array(GRID).T
    plus=np.ones((len(x),len(GRID)))
    minus=plus.copy()
    for t in range(x.shape[1]):
        e=np.where(x[:,t,None]>0,p,1-p)
        plus,minus=e*((1-h)*plus+h*minus),(1-e)*((1-h)*minus+h*plus)
    require(np.isfinite(plus).all()and min(plus.min(),minus.min())>1.e-250,'outside time domain')
    return plus,minus
def reduced(ab,keys):
    p,m=(v[:,keys]for v in ab)
    return (p-m)/(p+m).sum(1,keepdims=True)
def evaluate(src,out):
    x=inputs(src)
    ab=joint(x)
    require(np.max(abs(reduced(ab,range(12))-bank(x)[2]))<1.e-13,'joint')
    result={}
    for rep in ('hcsn','ewma'):
        a=System(src,rep)
        records=[]
        for width in range(1,5):
            cost=[]
            proofs=[]
            dig=hashlib.sha256()
            ambiguous=0
            for keys in itertools.combinations(range(12),width):
                z=probe(a,reduced(ab,keys))
                if z['certificate']['accepted']:
                    cost.append((z['certificate']['stored_rms_coordinate_l1_update'],keys,z))
                elif z['proof']['excluded']:
                    proofs.append(z['proof']['lower'])
                    dig.update(json.dumps([keys,z['proof']],sort_keys=True).encode())
                else:ambiguous+=1
            t=dict(width=width,certified_impossible=len(proofs),unresolved=ambiguous,
                min_blocked_lower=min(proofs)if proofs else None,feasible=len(cost),
                proof_chain=dig.hexdigest(),passed=[dict(cost=s,keys=list(k))for s,k,_ in cost])
            print(rep,width,len(proofs),len(cost),ambiguous,flush=True)
            records.append(t)
            if cost:
                v,k,w=min(cost)
                t.update(selected=k,witness=w)
                print('best',k,v,flush=True)
                break
        result[rep]=records
    save(out,'subset_train.json',dict(grid=GRID,runs=result))
