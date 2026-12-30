"""Pure Python verification of the two published decision certificates, no HIA library loaded."""
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from temporal_check import (maincase,verify_cert,POS,NEG,PARENT,CHILD,PRICE,ADMISSION,
                A,choose,dot,fee,context,bit_sum,digest)
def run(path):
    if not __debug__:raise RuntimeError('do not disable assertions')
    b=path.read_bytes()
    rec=json.loads(b)['main']
    for key,neg in [('eight',NEG),('extra_protect',(*NEG,2412))]:
        val=verify_cert(*maincase(neg=neg)[:5],proof=rec[key])
        assert val==rec[key]['minimum_cost']==(3 if key=='eight'else None)
    old=[dot(PARENT,x)for x in A]
    assert bit_sum(2156,2351)==bit_sum(2412,2095)
    assert old[2351]>0 and old[2412]<0 and old[2095]<0
    raw=[m for m in A if all(dot(choose(PARENT,CHILD,m),x)>0 for x in POS)]
    roots=[m for m in raw if not any((m^(1<<j)) in raw for j in range(12)if m>>j&1)]
    assert len(raw)==3904 and roots==[4,8,32,65,2048]
    assert all(any(a&m==a for a in roots)for m in raw)
    assert all(dot(choose(PARENT,CHILD,m),x)<0 for x in NEG for m in roots)
    results={}
    domains,_=context()
    for name,X in domains.items():
        bound={}
        for m in roots:
            alt=choose(PARENT,CHILD,m)
            clash=[x for x in X if x not in POS and old[x]<=0<dot(alt,x)]
            # A compressed address cannot serve two different labels under the same projection.
            def separates(mask):
                positives={x&mask for x in POS}
                return all((x&mask) not in positives for x in clash)
            supports=[s for s in A if separates(s)]
            price=min(map(fee,supports))
            size=min(map(int.bit_count,supports))
            bound[m]=fee(m)+price
            assert price==rec[name]['minimal'][str(m)]['guard_projection']['price']
            assert size==rec[name]['minimal'][str(m)]['guard_projection']['bits']
        assert min(bound.values())==rec[name]['joint_cost']
        winners=[]
        for m in roots:
            if bound[m]>min(bound.values()):continue
            g=rec[name]['native'][str(m)]
            s=g['mask']
            gate=choose((0,)*12,ADMISSION,s)
            assert tuple(g['weights'])==gate and fee(s)+fee(m)==min(bound.values())
            def updated(x):
                return dot(choose(PARENT,CHILD,m),x)if dot(gate,x,-5)>0 else old[x]
            assert set(x for x in X if (updated(x)>0)!=(old[x]>0))==set(POS)
            assert all(updated(x)<0 for x in NEG)
            raw_changes=[x for x in NEG if updated(x)!=old[x]]
            assert raw_changes==([2668]if name=='causal'else [])
            winners.append((m,s))
        results[name]=dict(minimum=min(bound.values()),solutions=winners)
    return dict(receipt=digest(b),positive_only_feasible=len(raw),minimal_roots=roots,domains=results)
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
