"""Evaluate each frozen 1B readback against an independent integer deadline oracle."""
from pathlib import Path
import json,sys,tempfile
from collections import Counter
from dataclasses import replace
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_replay')]
from field import Program,Trace,h,COUNT,START,verify_transition,compile_base
from host import Hidden
from operator_edit import start
def score_pairs(pairs):
    r=Counter()
    for v,t in pairs:
        r['rows']+=1
        r['correct' if v==t else 'unknown' if v==3 else 'wrong']+=1
        if v in (0,1) and t==2:r['staleAccepted']+=1
        if v==2 and t in (0,1):r['freshDiscarded']+=1
    return {k:r[k] for k in ('rows','correct','wrong','unknown','staleAccepted','freshDiscarded')}

def denied(f,*a):
    try:f(*a)
    except ValueError:return 1
    raise AssertionError('malformed feedback accepted')
def load(root):
    stat=json.loads((D/'WRITE.json').read_bytes())
    cells=[]
    for i in range(5):
        raw=(root/f'v{i}.u8').read_bytes()
        assert h(raw)==stat['steps'][i]['bits']
        p=Program(np.frombuffer(raw,'u1').reshape(2560,28),i)
        assert p.version==stat['steps'][i]['version']
        cells.append(p)
    assert np.array_equal(cells[0].bits[START:],compile_base()[START:])
    if (D/'DENSE.json').exists():
        raw=(root/'dense.u8').read_bytes()
        assert h(raw)==stat['steps'][-1]['bits']
        cells[-1]=Program(np.frombuffer(raw,'u1').reshape(2560,28),4)
    return cells

def checks(cells,native,host):
    initial,first=cells[:2]
    q=initial.ask(0)
    item=host.respond(q)
    def fake(i,j):
        a=first.bits.copy()
        a[i,j]^=1
        verify_transition(initial,Program(a,1),[host.respond(initial.ask(c)) for c in range(COUNT)])
    cross=Trace(initial,0,native)
    out=dict(stale=denied(first.propose,[item]),duplicate=denied(initial.propose,[item,item]),
             malformed=denied(initial.propose,[(q,1)]),wrongQuestion=denied(initial.propose,[(replace(q,age=3),True)]),
             stateAcrossModel=denied(cross.step,first,0,1,1),crossContext=denied(cross.step,initial,1,1,1),
             clock=denied(cross.step,initial,0,1,-1),overwrite=denied(fake,0,1),
             rule=denied(fake,START+7,8),slot=denied(fake,START+800,0))
    # Replaying the old numerical weights under a new epoch must not revive old questions.
    rewind=Program(initial.bits,5)
    out['restoredEpoch']=denied(rewind.propose,[item])
    for p,n in zip(cells,cells[1:]):
        obs=[host.respond(p.ask(c)) for c in range(COUNT)]
        assert verify_transition(p,n,obs)==32
        assert np.array_equal(n.bits,p.propose(obs))
        half=p.propose(obs[:16])
        q=Program(half,n.epoch)
        assert verify_transition(p,q,obs[:16])==16
        assert np.array_equal(q.bits[START+816:START+832],p.bits[START+816:START+832])
        assert np.array_equal(n.bits,p.propose(obs[::-1]))
    return out

def false_feedback(cells,host):
    p=cells[0]
    for i in range(4):
        obs=[host.respond(p.ask(c)) for c in range(COUNT)]
        if i==0:
            q,b=obs[0]
            obs[0]=(q,not b)
        cand=Program(p.propose(obs),p.epoch+1)
        assert verify_transition(p,cand,obs)
        p=cand
    assert np.array_equal(p.bits[START+801:],cells[-1].bits[START+801:])
    return p

def exhaustive(cells,native,host):
    grid=[(c,s,t) for c in range(COUNT) for s in (-1,1) for t in range(32)]
    y=[host.score(*[c,t,s]) for c,s,t in grid]
    def arm(p,offset=0,erase=False):
        out=[]
        for c,s,t in grid:
            trace=Trace(p,c,native)
            trace.step(p,c,0 if erase else s,0)
            out.append(trace.step(p,c,0,t+offset))
        return out
    def direct(p):
        vals=[]
        for c,s,t in grid:
            j=p.index(c)
            vals.append(int(s>0) if t<=j%16 else 2 if t>j//16 else 3)
        return vals
    def scores(a):return score_pairs(zip(a,y,strict=True))
    def uniform(age):return scores([int(s>0) if t<=age else 2 for c,s,t in grid])
    stats={}
    for p in cells:
        pred=arm(p)
        assert pred==direct(p)
        sc=scores(pred)
        assert sc['wrong']==0
        stats[str(p.epoch)]=sc
    assert stats['4']['correct']==len(grid)
    last=cells[-1]
    shift=[host.score(c,t,s,True) for c,s,t in grid]
    return dict(rounds=stats,integerSame=True,globalBestWrong=min(uniform(i)['wrong'] for i in range(16)),
        oldSlot=uniform(31),globalSeven=uniform(7),clockPlusOne=scores(arm(last,1)),
        erased=scores(arm(last,erase=True)),lieAtFirstProbe=scores(arm(false_feedback(cells,host))),
        reversedDeadline=score_pairs(zip(arm(last),shift,strict=True)))
def observe(cells,base,native,host):
    traces={};rng=np.random.default_rng(6310202)
    rows=[];original=[];ages=[]
    for c in range(COUNT):
        local=base.initial()
        histories=[Trace(p,c,native) for p in cells]
        no_gate=Trace(cells[-1],c,native)
        sign=age=0
        for k in range(64):
            obs=int(rng.choice([-1,0,1],p=[.16,.68,.16])) if k else 0
            x=rng.uniform(-1,1,32);x[0]=obs
            dt=int(rng.choice([0,0,1,1,2,3,4,6,14,30,1000000]))
            if obs:sign=obs;age=0
            else:age+=dt
            expected=host.score(c,age,sign)
            values,local,_=base.step(x,local,elapsed=dt,native=native)
            act=int(values[20:24].argmax())
            assert act==(int(sign>0) if sign else 2)
            # Consume a current pulse only where the original typed state says it is new.
            event=(-1,1,0)[act]
            pulse=event if local.receipt_cursor==local.cursor-1 else 0
            assert pulse==obs
            answers=[o.step(p,c,pulse,dt) for o,p in zip(histories,cells,strict=True)]
            answers.extend([act,no_gate.step(cells[-1],c,event,dt)])
            rows.append(answers);original.append(expected);ages.append(age)
    names=[str(i) for i in range(5)]+['oldSlot','repeatLastAsCurrent']
    for label,vals in zip(names,zip(*rows),strict=True):
        traces[label]=score_pairs(zip(vals,original,strict=True))
    assert traces['4']['correct']==len(rows) and all(traces[str(i)]['wrong']==0 for i in range(5))
    return dict(results=traces,maxAge=max(ages),outputs=h(np.array(rows,'u1').tobytes()))
def run(w):
    cells=load(w/'expiry')
    host=Hidden()
    with tempfile.TemporaryDirectory() as tmp:
        base,native=start(w/'main0157',w/'joint/read10.u8',w/'deps',Path(tmp))
        errors=checks(cells,native,host)
        grid=exhaustive(cells,native,host)
        trajectory=observe(cells,base,native,host)
        return dict(denials=errors,grid=grid,stream=trajectory,native=native.calls,
                    dense=(D/'DENSE.json').exists(),epoch=cells[-1].epoch,version=cells[-1].version,
                    externalActions=0,production=False)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True))
