"""Compile a merged depth-one signed gate head from three-input support."""
from pathlib import Path
from collections import Counter
from itertools import product
import json, tempfile, hashlib, argparse
import numpy as np
from world import ACTIONS, Suite, observe
from shift import SETS, inject
from stage import device
from lower import compiler, exhaustive, D, Q
from repair import features
from run import reference

def build(weights):
    # Guard line charges outside the explicit simulated location.
    s=np.array(weights,dtype=np.int64).copy()
    assert s.shape==(22,len(ACTIONS))
    j=ACTIONS.index('enable_roaming')
    assert s[-1,j]==1 and s[12,j]==-2 and np.count_nonzero(s[:,j])==2
    s[14,j]=2
    s[-1,j]-=2
    # Two additional rows for value and nonnegative uncertainty.
    s=np.column_stack([s,np.zeros((22,2),np.int64)])
    s[19,-1],s[20,-1],s[21,-1]=-2,2,2
    profile=dict(input_width=21,action_width=len(ACTIONS),
       weights_q24=(s[:-1].T*(Q//2)).tolist(),bias_q24=(s[-1]*(Q//2)).tolist(),
       abstain_threshold_q24=0,action_order=list(ACTIONS),
       features=json.loads((D/'evidence/policy.json').read_bytes())['features'])
    lines=['hia-asm.v1 hepta.hia.program.v6 merged','exports(propose)',
           'fn propose(x:u32) -> (u32) effects() entry(entry)','block entry(x:u32)']
    def emit(raw,ty='u32'):
        v='v'+str(len(lines)-4)
        lines.append(f'  {v}:{ty} = {raw}')
        return v
    def val(c):return emit('const() {"value":'+str(int(c))+'}')
    zero=val(0)
    def oneof(col,bit):
        idx=np.flatnonzero(col[:-1])
        assert len(idx)<=3
        mask=val(sum(1<<int(j) for j in idx))
        observed=emit(f'bit.and(x,{mask})')
        out=zero
        for flags in product(range(2),repeat=len(idx)):
            if col[-1]+np.dot(flags,col[idx])>0:
                pattern=val(sum(int(f)<<int(i) for i,f in zip(idx,flags)))
                eq=emit(f'compare.eq({observed},{pattern})','bool')
                on=val(bit)
                out=emit(f'select({eq},{on},{out})')
        return out
    acc=zero
    for j in range(len(ACTIONS)):
        v=oneof(s[:,j],1<<j)
        acc=emit(f'bit.or({acc},{v})')
    refuse=oneof(s[:,-1],1)
    ok=emit(f'compare.eq({refuse},{zero})','bool')
    acc=emit(f'select({ok},{acc},{zero})')
    top=val((1<<21)-1)
    valid=emit(f'compare.le(x,{top})','bool')
    acc=emit(f'select({valid},{acc},{zero})')
    lines.extend([f'  ret({acc})','end'])
    return profile,('\n'.join(lines)+'\n').encode()

def score(s,fn,split,shift):
    counts=Counter()
    for k in s.groups[split]:
        goal=s.goal(k)
        indices=SETS[goal[0]] if shift else ()
        w=inject(s,k,indices)
        seq,n=device(w,goal,fn)
        ok=int(s.score(w,k))
        ref=reference(s,k)
        extra=set(seq)-set(ref)
        end=features(goal,observe(w))
        sensors=['vpn','saver','sms','storage','wifi','mmsc']
        drift=sum(int(end[sensors[i]]!=(i in (0,1,4,5))) for i in indices)
        counts.update(n=1,success=ok,clean=int(ok and not extra),extra=len(extra),
            exact=int(None not in ref and set(seq)==set(ref)),reads=n,writes=len(seq),
            preserved=int(ok and not drift),changed=drift)
    return counts

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('hepta')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    weights=json.loads((D/'evidence/consensus.json').read_bytes())['full']
    assert weights==json.loads((D/'evidence/speed.json').read_bytes())['doubled_weights']
    profile,src=build(weights)
    (a.out/'merged.hia').write_bytes(src)
    (a.out/'merged.json').write_text(json.dumps(profile,indent=2,sort_keys=True)+'\n')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        fn,sha=compiler(a.hepta,tmp)(tmp/'merged.so',src)
        s=Suite(a.repo)
        out=dict(binary=sha,check=exhaustive(fn,profile),splits={})
        for split in ('test','extra'):
            for shift in (False,True):
                key=split+('/joint' if shift else '/original')
                out['splits'][key]=score(s,fn,split,shift)
                print(key,out['splits'][key],flush=True)
        (a.out/'deployed.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
