"""Matched fixed-slot experiment, scored by both unique paths and common input slots."""
import sys,json
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *


def audit(mode):
    d=LIMIT[mode]
    independent_check=independent(mode,1,d)
    policy=synthesize(mode)
    alpha=len(alphabet(probes(mode)[0]))
    scenarios=[{}]+[{t:r} for t in range(d) for r in range(alpha-1)]
    groups={k:Report() for k in ('fixed','adaptive','prefix')}
    real_paths=set()
    sequence=set()
    paired=Counter()
    by_slot={k:Counter() for k in range(-1,d)}
    demos=[]
    for world_number,senses in enumerate(worlds()):
        for fault in scenarios:
            slot=next(iter(fault),-1)
            accepted={}
            for name in ('fixed','adaptive'):
                env=World(senses)
                m=Inducer(1)
                records,first=interact(m,env.act,mode,policy,fault,True,name)
                ensure(env.calls==d and len(records)==d and m.version==d)
                groups[name].record(m,records,env)
                accepted[name]=m.k==1
                by_slot[slot][name]+=int(accepted[name])
                if name!='adaptive':continue
                ensure(first is not None and words_match(m,env))
                seq=digest([world_number,records])
                ensure(seq not in sequence)
                sequence.add(seq)
                real=digest([world_number,records[:first]])
                if real not in real_paths:
                    real_paths.add(real)
                    # No padding. Run the actual earlier stopping policy, not a reweighted count.
                    m2=Inducer(1)
                    w2=World(senses)
                    path,at=interact(m2,w2.act,mode,policy,fault,False)
                    ensure(path==records[:first] and at==first and w2.calls==at
                        and materialize(m2)==materialize(m))
                    groups['prefix'].record(m2,path,w2)
                if len(demos)<2 and world_number==13 and slot in (-1,0):
                    demos.append(dict(fault_slot=slot,record=records,table=m.W.tolist(),first=first))
            by_slot[slot]['runs']+=1
            key=('both' if accepted['fixed'] else 'gain') if accepted['adaptive'] else (
                'lost' if accepted['fixed'] else 'neither')
            paired[key]+=1
    for key in groups:groups[key]=groups[key].export()
    ensure(len(sequence)==24*len(scenarios))
    return dict(check=independent_check,slot_order='zero-based; -1 clean',
       matched=paired,by_slot=by_slot,groups=groups,unpadded=len(real_paths),padded=len(sequence),
       examples=demos)


if __name__=='__main__':
    result={'lock':PIN}
    for mode in LIMIT:
        data=audit(mode)
        result[mode]=data
        print(mode,data['matched'],[(k,v['summary']) for k,v in data['groups'].items()],flush=True)
    with Path(sys.argv[1]).open('x') as f:
        f.write(json.dumps(result,sort_keys=True,indent=1)+'\n')
