"""Replay the locked history to account for failures and loss magnitudes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from .gate import N, MEMBERS, HERE
from .train import frozen, read, pins, seed_at
from .simulator import GROUPS, worlds, key, derive, discrete, use
from ..support import check


def restore(source,model,j):
    check(j in MEMBERS)
    raw=read(HERE,'history.json')
    seed=seed_at(HERE/'history.txt')
    check(raw['seed']==seed and pins()==raw['pins'])
    impl,_,(ctx,actor,law,_),_=frozen(source,model,False)
    out={}
    for group in GROUPS:
        tag=group+'/node/'+str(j)
        rng=np.random.default_rng(derive(seed,tag+'/measurements'))
        digest=sha256()
        hist=Counter()
        done=straight=0
        for serial in range(128):
            for p in worlds(impl.w,seed,tag+'/'+str(serial),512):
                digest.update(bytes.fromhex(key(p)))
                cfg=discrete(p)
                if cfg is None:
                    hist[0,0,0]+=1
                    continue
                reverse=bool((done+j)%2)
                t=use(ctx,actor,law,p,cfg,rng,group,reverse)
                if t is None:
                    hist[cfg[0],0,0]+=1
                    continue
                symbol,action,right=t
                sign=2*int(right)-1
                inferred=sign*(1 if action==symbol else -1)
                hist[cfg[0],sign,inferred]+=1
                straight+=int(inferred==1)
                done+=1
                if done==N:
                    break
            if done==N:
                break
        reference=raw[group]
        check(done==N and digest.hexdigest()==reference['tasks'][j])
        check(straight==reference['counts'][j])
        out[group]=[list(k)+[n] for k,n in sorted(hist.items())]
    return out


if __name__=='__main__':
    print(json.dumps(restore(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3])),
                     sort_keys=True,separators=(',',':')))
