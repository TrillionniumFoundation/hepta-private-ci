"""Check that impossibility survives when zero-probability states are removed."""
from source import *
from task import FAIL
from exclusion import build,verify
from intervals import segment,pierce
from dataclasses import replace

def prune_zero(tasks):
    projected=[]
    retained=[]
    counts=Counter()
    for t in tasks:
        failures=t.p['failure_probability']
        alive=lambda h:failures>0 or all(e!=FAIL for a,e in h)
        if not any(alive(h) for h in t.cut):
            counts['empty']+=1
            continue
        row=[]
        states=check(t.p,t.tree)[0]
        for path,x in zip(states,t.states,strict=True):
            if alive(path):
                row.append(x)
            else:
                counts['removed']+=1
        projected.append(replace(t,states=row))
        retained.append(t.key)
    counts['changed']=len(projected)
    return projected,counts,tag(retained)

if __name__=='__main__':
    tasks,unchanged=data()
    sub,counts,ids=prune_zero(tasks)
    mode=sys.argv[1]
    if mode=='verify':
        obj=read('positive.json')['proof']
        assert verify(sub,obj['weights'])==obj['proof']
    else:
        obj=build(sub)
    print('scope',counts,obj['proof'],float(F(obj['proof']['gap'])),flush=True)
    print(record('positive.json',dict(proof=obj,keys=ids,counts=counts),mode))
