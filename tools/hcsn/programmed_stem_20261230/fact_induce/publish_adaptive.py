"""Reproduce the frozen solver without mixed-key sorting. Additional post hoc checks."""
from pathlib import Path
import json,hashlib,sys
from functools import lru_cache
from collections import Counter
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from adaptive import solve
from trial import (verify,Inducer,World,worlds,select,trace,probes,alphabet,ensure,X)


def independent(mode,budget,depth):
    # Rebuild every query's full output table from environment dynamics.
    # This verifier uses a different orientation of the hypothesis bit masks
    # and keeps all actions, including complementary probes.
    predicates=[]
    configs=list(reversed(worlds()))
    for q in probes(mode):
        values=[World(w).act(q) for w in configs]
        predicates.append(tuple(sum(1<<i for i,v in enumerate(values) if v==z)
            for z in alphabet(q)))
    arity=len(predicates[0])
    @lru_cache(None)
    def can(possible,spare,depth):
        size=possible.bit_count()
        if size<2:return True
        if depth==0 or size+(arity-1)*depth*spare.bit_count()>arity**depth:
            return False
        for pred in predicates:
            # Try every observation. As a set, the next candidate collection
            # is the union of any with spare allowance and all truthful ones.
            for yes in pred:
                rest=spare|(possible&yes)
                extra=spare&yes
                if (rest==possible and extra==spare) or not can(rest,extra,depth-1):break
            else:return True
        return False
    universe=(1<<len(configs))-1
    spare=universe if budget else 0
    before=can(universe,spare,depth-1)
    at=can(universe,spare,depth)
    ensure(not before and at)
    result=dict(depth=depth,feasible=at,one_less=before,states=can.cache_info().currsize)
    can.cache_clear()
    return result


def leave_one_out(mode):
    stats=Counter()
    for senses in worlds():
        m=Inducer()
        env=World(senses)
        records=select(m,env.act,mode)
        before=trace(m,records)
        for key,(q,v) in enumerate(records):
            m.retract(m.version,key)
            ok,z,extra=trace(m,records[:key]+records[key+1:])
            ensure(np.all(ok<=before[0]) and np.array_equal(z[ok],before[1][ok]))
            stats['deleted']+=1
            stats['still_identified']+=int(m.k==1)
            stats['lost_queries']+=int((~ok).sum())
            stats['retained_queries']+=int(ok.sum())
            stats['moment_only']+=int(extra.sum())
            m.observe(m.version,key,q,env.act(q))
            again=m.batch(X)
            ensure(all(np.array_equal(a,b) for a,b in zip(before,again,strict=True)))
    return stats


if __name__=='__main__':
    data=(HERE/'ADAPTIVE_LOCK.json').read_bytes()
    for file,h in json.loads(data)['hashes'].items():
        ensure(hashlib.sha256((HERE/file).read_bytes()).hexdigest()==h)
    output=dict(primary=verify(),lock=hashlib.sha256(data).hexdigest())
    for mode in ('position','hit'):
        result=solve(mode)
        for b in (0,1):
            certificate=independent(mode,b,result[b]['minimum'])
            print('independent',mode,b,certificate,flush=True)
            result[b]['independent']=certificate
        result['forget']=leave_one_out(mode)
        print(mode,result['forget'],flush=True)
        output[mode]={str(k):v for k,v in result.items()}
    with Path(sys.argv[1]).open('x') as f:
        f.write(json.dumps(output,sort_keys=True,indent=1)+'\n')
