"""Post-seal slot, rollback, branch and conflict audit. Nothing learned here reaches the weights."""
from pathlib import Path
import sys
from collections import Counter,defaultdict
import run as R
from observe import Sensor,readarray
from slots import Child,parse,load,response,decide,LIMIT,N,UNIT
import numpy as np

def reject(fn,*args):
    try:fn(*args)
    except ValueError:return
    raise AssertionError('unexpected success')

def structural():
    child=load('triplet')
    head=child.binary()
    test=child.rows[0][1]
    k=test[-1]
    patches=[b'',b'f'+head[1:],head[:-1],head+b'.',head[:-7]+UNIT.pack(-1,k,0,k-1),
            head[:-7]+UNIT.pack(-1,0,k,0),head[:-7]+UNIT.pack(-1,0,0,0),
            head[:-7]+UNIT.pack(-1,k,k,0),head[:-7]+UNIT.pack(3,k,0,0)]
    for v in patches:reject(parse,v)
    for value,bits in [(0,1),(1,-1),(1,1<<N),(LIMIT+1,1),(-LIMIT-1,1)]:
        reject(child.score,value,bits)
    for f,p in [(Child().undo,()),(Child().differentiate,()),(child.bud,(test,)),(child.bud,((N+1,),))]:
        reject(f,*p)
    current=Child()
    for key in range(1,33):current=current.bud((key,)).differentiate()
    reject(current.bud,(33,))
    # Include a truth table for every possible 3-bit input at numerical extremes.
    checks=0
    for order,keys in child.rows:
        for bits in range(1<<len(keys)):
            mask=sum(((bits>>j)&1)<<(abs(v)-1) for j,v in enumerate(keys))
            active=all((v>0)==bool((bits>>j)&1) for j,v in enumerate(keys))
            assert response(keys,mask)==int(active)
            for z in (-LIMIT,-1,1,LIMIT):
                neutral=Child().bud(keys)
                assert neutral.score(z,mask)==z
                assert neutral.differentiate().score(z,mask)==(-abs(z) if active else z)
                checks+=1
    return dict(negative_cases=len(patches)+10,extreme_cases=checks,bytes=len(head),sha=R.sha(head),
                directions=child.rows,capacity_bytes=len(current.binary()))

def reverse(root,tag,D):
    names,obs,bits,before=D
    groups=list(readarray(root/'mq_world_input'/(tag+'_batch.json')))
    world=Sensor(groups[::-1])
    i=0
    source=[root/'mq_world_blind'/(tag+'_answers.json'),root/'mq_world_input'/(tag+'_questions.json')]
    for c,q in zip(*(readarray(p) for p in source),strict=True):
        if not c['bound'][0]['agree']:continue
        assert world.encode(obs[i],c,q)==(names,bits[i])
        i+=1
    assert i==len(obs)
    return dict(candidates=i,groups=len(groups),payload=world.world.nbytes)

def trace(data,y,native):
    names,obs,bits,before=data
    parent=R.deploy.snapshot()
    saved=R.sha(parent.binary())
    reject(decide,obs[0],bits[0],R.deploy.snapshot(0),native)
    assert not decide(None,None,parent,native)
    expected=[decide(o,b,parent,native) for o,b in zip(obs,bits)]
    snapshot=Child()
    trail=[snapshot]
    values=before
    stages=[]
    for sign,keys in native.rows:
        assert sign==-1
        neutral=snapshot.bud(keys)
        alt=neutral.differentiate()
        assert parse(alt.binary()).binary()==alt.binary()
        assert [neutral.score(v,b) for v,b in zip(before,bits)]==values
        after=[alt.score(v,b) for v,b in zip(before,bits)]
        # Independent signed conjunction and explicit counterfactual for each previously correct sign.
        direction=[-abs(v) if all(((b>>(abs(k)-1))&1)==int(k>0) for k in keys) else v for v,b in zip(values,bits)]
        assert direction==after
        change=[i for i,(x,z) in enumerate(zip(values,after)) if x!=z]
        assert all(values[i]>0 and after[i]==-values[i] for i in change)
        stages.append(dict(weight=R.sha(alt.binary()),neutral=R.sha(neutral.binary()),logits=R.digest(after),
                corrected=sum(y[i]<0 for i in change),lost=sum(y[i]>0 for i in change),
                retained=sum(v*t>0 and v==z for v,z,t in zip(values,after,y))))
        snapshot=alt
        trail.extend((neutral,alt))
        values=after
    assert [v>0 for v in values]==expected
    assert snapshot.binary()==native.binary()
    for want in reversed(trail[:-1]):
        snapshot=snapshot.undo()
        assert snapshot.binary()==want.binary()
    assert snapshot.binary()==Child().binary()
    assert R.sha(parent.binary())==saved and all(snapshot.score(v,b)==v for v,b in zip(before,bits))
    assert R.digest([R.deploy.score(o,parent) for o in obs])==R.digest(before)
    # Single visible feature bit faults, an artificial stress test, no claim of linguistic reachability.
    changed=Counter()
    for b,z,t,p in zip(bits,values,y,before):
        flips={k for sign,keys in native.rows for k in map(abs,keys)}
        k=sum(native.score(p,b^(1<<(k-1)))!=z for k in flips)
        if k:changed['vulnerable']+=1
        changed['changed_inputs']+=k
        if z*t>0 and k:changed['prior_success_vulnerable']+=1
    return stages,dict(changed),values

def bounds(D,y,accepted):
    votes=defaultdict(Counter)
    for key,t in zip(D,y):votes[key][t]+=1
    protected=defaultdict(Counter)
    for key,t,s in accepted:
        if t*s>0:protected[key][t]+=1
    impossible=sum(min(z[-1],z[1]) for z in protected.values())
    if impossible:return dict(minimum_dev_forgetting=impossible)
    forced={i:next(iter(c)) for i,c in protected.items()}
    wrong=sum(c[-1] for k,c in votes.items() if forced.get(k)==1)
    miss=sum(c[1] for k,c in votes.items() if forced.get(k)==-1)
    unforced=sum(min(c[-1],c[1]) for k,c in votes.items() if k not in forced)
    return dict(required_wrong=wrong,required_missed=miss,lower=wrong+miss+unforced,
                free=sum(min(c[-1],c[1]) for c in votes.values()))

def views(data,native):
    names,obs,bits,before=data
    selected=sum(1<<(j-1) for j in {abs(k) for sign,keys in native.rows for k in keys})
    out={'visible':list(zip(obs,bits)), 'raw':obs,
        'all_binary_and_sign':[(b,v>0) for b,v in zip(bits,before)],
        'used_binary_and_sign':[(b&selected,v>0) for b,v in zip(bits,before)]}
    for i in ('language.load','language.order','language.compete'):
        mask=sum(1<<j for j,key in enumerate(names) if key.startswith(i+'.'))
        out[i]=[(o,b&mask) for o,b in zip(obs,bits)]
    return out

def main(root):
    seal=R.load('BLIND.json')
    assert R.sha(R.pack(seal))==R.load('TRANSFER.json')['sealed']
    _,dev,dev_y,rule,children,prior=R.read_dev(root)
    new=R.prep(root,'new')
    assert R.freeze(new,children,rule)[1]==seal['logits']
    assert R.commitment(new)==seal['observe']
    new_y=R.label(root,'new',new)
    native=load('triplet')
    result={'slot':structural()}
    for tag,D,y in [('dev',dev,dev_y),('new',new,new_y)]:
        stages,fault,vals=trace(D,y,native)
        if tag=='dev':assert all(s['lost']==0 for s in stages)
        assert R.digest(vals)==R.load('DEV.json' if tag=='dev' else 'BLIND.json')['logits']['triplet']
        result[tag]=dict(reverse=reverse(root,tag,D),stages=stages,bit_stress=fault)
    result['limits']={}
    x=views(dev,native)
    for key,z in views(new,native).items():
        result['limits'][key]={arm:bounds(z,new_y,zip(x[key],dev_y,prior[arm])) for arm in ('parent','triplet')}
    assert result['limits']['visible']['parent']['required_wrong']==19
    print(R.pack(result).decode())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    main(Path(sys.argv[1]).resolve())
