"""Exhaustive equivalence of an HIA bitmask and a CellHead-compatible Q24 readout."""
import run
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
from repair import features, execute
from world import ACTIONS, READS, observe, Suite

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]/'decentralized-cell-learning-r15-20261213'/'native'))
from build import compiler
Q = 1<<24

def export(model):
    r=model['models']['clean']['rules']
    keys=model['features']
    n=len(keys)
    assert n==21 and tuple(model['actions'])==ACTIONS
    # Two explicit domain restrictions added after review, separate from fitting.
    r=json.loads(json.dumps(r))
    j=ACTIONS.index('enable_roaming')
    assert r[j]==['one',[keys.index('line_roaming'),0]]
    r[j]=['and',r[j][1],[keys.index('abroad'),1]]
    safe=[(keys.index('active'),1),(keys.index('locked'),0)]
    weights=np.zeros((len(ACTIONS)+2,n),dtype=np.int64)
    bias=np.zeros(len(weights),dtype=np.int64)
    for i,(op,*lits) in enumerate(r):
        assert op in ('one','or','and')
        threshold=len(lits) if op=='and' else 1
        bias[i]=Q//2-Q*threshold
        for pos,b in lits:
            weights[i,pos]+=Q*(2*b-1)
            bias[i]+=Q*(1-b)
    for pos,b in safe:
        weights[-1,pos]+=Q*(1-2*b)
        bias[-1]+=Q*b
    assert np.max(abs(weights))<=8*Q and np.max(abs(bias))<=8*Q
    profile=dict(weights_q24=weights.tolist(),bias_q24=bias.tolist(),abstain_threshold_q24=0,
                 action_order=list(ACTIONS),features=keys,input_width=n,action_width=len(ACTIONS))
    # HIA has no access to sensors, teacher, or environment. It returns a proposal.
    prog=['hia-asm.v1 hepta.hia.program.v6 diagnostic','exports(propose)',
          'fn propose(x:u32) -> (u32) effects() entry(entry)','block entry(x:u32)']
    def emit(rhs,ty='u32'):
        key='v'+str(len(prog)-4)
        prog.append(f'  {key}:{ty} = {rhs}')
        return key
    def const(c):
        return emit('const() {"value":'+str(c)+'}')
    def matches(lits):
        mask=const(sum(1<<i for i,b in lits))
        bits=emit(f'bit.and(x,{mask})')
        target=const(sum(b<<i for i,b in lits))
        return emit(f'compare.eq({bits},{target})','bool')
    zero=const(0)
    ans=zero
    for i,(op,*lits) in enumerate(r):
        if op=='or':
            test=matches([(j,1-b) for j,b in lits])
            on,off=zero,const(1<<i)
        else:
            test=matches(lits)
            on,off=const(1<<i),zero
        bit=emit(f'select({test},{on},{off})')
        ans=emit(f'bit.or({ans},{bit})')
    allowed=matches(safe)
    ans=emit(f'select({allowed},{ans},{zero})')
    top=const((1<<n)-1)
    valid=emit(f'compare.le(x,{top})','bool')
    ans=emit(f'select({valid},{ans},{zero})')
    prog.extend([f'  ret({ans})','end'])
    return profile,('\n'.join(prog)+'\n').encode()

def exhaustive(fn,profile):
    w,b=np.array(profile['weights_q24']),np.array(profile['bias_q24'])
    n=w.shape[1]
    p=np.arange(n,dtype=np.int64)
    h=hashlib.sha256()
    max_score=0
    abstain=0
    over=0
    for start in range(0,1<<n,32768):
        x=np.arange(start,start+32768,dtype=np.int64)
        inp=((x[:,None]>>p)&1)*Q
        acc=inp@w.T+b*Q
        assert (acc%Q==0).all()
        logits=acc//Q
        assert (logits[:,-1]>=0).all() and (logits[:,-2]==0).all()
        max_score=max(max_score,int(abs(logits).max()))
        out=(logits[:,:-2]>0)@(1<<np.arange(len(ACTIONS)))
        abstain+=int((logits[:,-1]>0).sum())
        out[logits[:,-1]>0]=0
        native=np.fromiter(map(fn,range(start,start+len(x))),dtype='<u4',count=len(x))
        assert np.array_equal(out,native)
        h.update(native.tobytes())
        over+=sum(int(i).bit_count()>12 for i in native)
    assert max_score<=8*Q
    assert all(fn(x)==0 for x in (1<<n,(1<<31)+1,(1<<32)-1))
    return dict(exhaustive=1<<n,max_output_q24=max_score,abstain=abstain,over_budget=over,
                compared_sha256=h.hexdigest(),differences=0,high_bit_rejections=3)

def agent(fn):
    def propose(w,goal):
        z=features(goal,observe(w))
        x=sum(int(b)<<i for i,b in enumerate(z.values()))
        mask=fn(x)
        # Whole-proposal rejection if over budget.
        seq=[i for i in range(len(ACTIONS)) if mask>>i&1] if mask.bit_count()<=12 else []
        execute(w,seq)
        return [ACTIONS[i] for i in seq],len(READS)+2
    return propose

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('hepta')
    p.add_argument('model',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    profile,src=export(json.loads(a.model.read_bytes()))
    (a.out/'student.hia').write_bytes(src)
    (a.out/'q24.json').write_text(json.dumps(profile,sort_keys=True,indent=2)+'\n')
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        fn,sha=compiler(a.hepta,root)(root/'student.so',src)
        check=exhaustive(fn,profile)
        print(check,flush=True)
        s=Suite(a.repo)
        results=run.evaluate(s,{}, {},['test','extra'],a.out,{'hia':agent(fn)})
        out=dict(sha256=sha,check=check,scores=results)
        (a.out/'native.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
