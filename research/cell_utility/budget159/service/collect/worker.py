"""One synthetic source. Feedback updates cannot see an event before delivery."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np

from .protocol import Node,PREFIX,B,HERE,check
from ..trial.simulator import derive,key,worlds,use,discrete
from ..trial.train import frozen,dump,seed_at
from ..support import margin,FULL


def signal(payload):
    sys.stdout.buffer.write(payload)
    sys.stdout.buffer.flush()
    command=sys.stdin.buffer.read(1)
    check(command in (b"0",b"1"))
    return command==b"1"


def stream(w,seed,tag):
    for batch in range(1024):
        yield from worlds(w,seed,tag+"/"+str(batch),512)
    raise ValueError("incomplete source")


def profile(source,model,group,j,exchange,seed):
    impl,_,(ctx,actor,law,_),_=frozen(source,model,False)
    label=group+"/producer/"+str(j)
    env=np.random.default_rng(derive(seed,label+"/sensor"))
    coins=np.random.default_rng(derive(seed,label+"/tie"))
    tasks=sha256()
    actions=sha256()
    node=Node(j)
    log=Counter()
    meter=Counter()
    for p in stream(impl.w,seed,label):
        tasks.update(bytes.fromhex(key(p)))
        meter["arrivals"]+=1
        info=discrete(p)
        if not info or margin(*info[:2],FULL)<=0:
            log[0,0,0,0]+=1
            continue
        fee=info[0]
        flip=node.choose(int(coins.integers(2)))
        meter["attempts"]+=1
        meter["fee_units"]+=fee
        result=use(ctx,actor,law,p,info,env,group,flip)
        if result is None:
            meter["failed"]+=1
            log[fee,0,0,0]+=1
            actions.update(bytes((fee,2,2,2)))
            continue
        bit,submitted,right=result
        check(submitted==int(flip)^bit)
        index=node.n
        node.accept(index,bit,submitted,right,allowed=True)
        meter["reversed"]+=int(flip)
        meter["successes"]+=int(right)
        actions.update(bytes((fee,bit,submitted,int(right))))
        actual=1 if right else -1
        straight=-actual if flip else actual
        alt=straight*(-1 if (index+j)%2 else 1)
        log[fee,actual,straight,alt]+=1
        if node.n in (PREFIX,B):
            more=exchange(node.record(group))
            if node.n==B:
                check(not more)
            if not more:
                break
    return dict(group=group,j=j,hits=node.hits,pilot=node.pilot,n=node.n,
                actions=actions.hexdigest(),tasks=tasks.hexdigest(),meter=dict(meter),
                atoms=[[*r,a] for r,a in sorted(log.items())])


if __name__=="__main__":
    src,model,out,group,which=sys.argv[1:]
    data=profile(Path(src),Path(model),group,int(which),signal,seed_at(HERE/"history.txt"))
    dump(Path(out)/(group+"-"+which+".json"),data)
