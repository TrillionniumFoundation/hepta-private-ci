"""Construct real reachable collisions and check the Q38 projection boundary."""
from pathlib import Path
from hashlib import sha256
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import temporal_cases as g
import temporal_decode as k
from temporal_noise import SingleStep,declared
from temporal_eval import verify,need,MAX

Q,T=g.Q,g.T


def close(observed,true,e):
    return all(abs(x-y)<=e for x,y in zip(observed,true))


def midpoint(a,b):
    return tuple((u+v)//2 for u,v in zip(a,b))


def endpoint(head,eps,first,second):
    d=MAX[eps]+1
    source=g.tick(g.start(0),200,1)
    a=g.tick(source,first,0)
    b=g.tick(source,second,0)
    ay=g.tick(a,d,1)
    by=g.after(b,[(1,1)]*(d-1)+[(1,0)])
    x1,x2=g.read(a),g.read(b)
    y1,y2=g.read(ay),g.read(by)
    x,y=midpoint(x1,x2),midpoint(y1,y2)
    need(close(x,x1,eps) and close(x,x2,eps) and close(y,y1,eps) and close(y,y2,eps),'shared observation')
    dec=head.decide(x,y,d,eps)
    need(dec['instant']==1 and dec['decision'] is None,'safe refusal')
    return dict(eps=eps,elapsed=d,prior_durations=[first,second],true_initial=[x1,x2],
        true_final=[y1,y2],shared_initial=x,shared_final=y,actual_last=[1,0],
        candidate=dec['instant'],certified=dec['certified'])


def uncertain_read():
    a=g.tick(g.start(0),T+1,1)
    b=g.tick(g.start(1),T+1,0)
    sa=g.tick(a,1,0)
    sb=g.tick(b,1,1)
    same=(Q//2,Q//2-1)+(0,)*6
    readings=[g.read(t) for t in (a,b,sa,sb)]
    need(all(close(same,r,3) for r in readings),'three-unit ambiguity')
    need(k.unique(same)==0 and any(not close(same,r,2) for r in readings),'unique raw counterexample')
    return dict(dt=1,first=[readings[0],readings[1]],second=[readings[2],readings[3]],
        common_both=same,eps=3,distinct_inputs=[0,1])


def dropped(head):
    init=g.start(0)
    a=g.after(init,[(1,0),(1,1)])
    b=g.after(init,[(1,1),(1,0)])
    pure=g.tick(init,1,1)
    x=g.read(init)
    y=g.read(a)
    need(g.read(b)==y==g.read(pure),'lost short event')
    d=head.decide(x,y,2)
    need(d['instant']==1 and d['raw']==0 and d['decision'] is None,'ambiguous end')
    need(head.decide(x,y,1,jitter=1)['decision'] is None,'uncertain timing')
    need(head.decide(x,y,1)['decision']==1,'single step')
    need(head.decide(x,y,1,require_raw=True)['decision'] is None,'old raw gate')
    # Same exact initial state, number of updates, elapsed time, and both readings.
    # The number of changes and the final symbol nevertheless differ.
    one=g.after(init,[(1,1),(1,1),(1,2)])
    two=g.after(init,[(1,1),(1,2),(1,1)])
    need(g.read(one)==g.read(two),'order')
    miss=head.decide(x,g.read(one),3)
    need(k.unique(miss['hia_scores'])==1 and miss['instant'] is None and miss['decision'] is None,'multiple hot slots')
    exact=g.tick(init,2381,1)
    hidden=g.after(init,[(1190,1),(1190,1),(1,0)])
    need(g.read(exact)==g.read(hidden),'single-step versus hidden')
    need(head.decide(x,g.read(exact),2381)['decision'] is None,'long diagnostic')
    # Even the number of reports cannot be recovered if all events are saturated repeats.
    need(g.read(g.tick(init,55,0))==g.read(g.after(init,[(1,0)]*55)),'saturated')
    return dict(previous=x,two_updates=dict(symbols=[[0,1],[1,0]],same_end=y,
          raw=d['raw'],instant=d['instant'],certified=d['certified'],aliases_single_dt=1),
          three_updates=dict(symbols=[[1,1,2],[1,2,1]],same_end=g.read(one),unique_max=k.unique(miss['hia_scores']),candidate=miss['instant']),
          exact_previous=dict(elapsed=2381,hidden=[[1190,1],[1190,1],[1,0]],same_end=g.read(exact)),
          saturated_same_end_counts=[1,55])


def raw_boundary(head):
    initial=g.start(0)
    records=[]
    for dt in (1,T-1,T,T+1):
        x=g.read(initial)
        y=g.read(g.tick(initial,dt,1))
        dec=head.decide(x,y,dt,complete=True)
        gate=head.decide(x,y,dt,complete=True,require_raw=True)
        records.append(dict(dt=dt,observed=y,raw=dec['raw'],instant=dec['instant'],
                            when_raw_required=gate['decision']))
    need([z['raw'] for z in records]==[0,0,None,1],'legacy tie')
    need([z['when_raw_required'] for z in records]==[None,None,None,1],'legacy wait')
    return records


def stale_carry(head):
    x=(Q-2,2)+(0,)*6
    y=(Q-10,9)+(0,)*6
    result=head.decide(x,y,1,eps=2)
    inp=tuple(Q-z for z in x)+y+(0,)*16
    dirty=(k.S-(k.S//k.P),)+(0,)*19
    contaminated,_=head.engine.step(inp,head.rows,dirty)
    need(result['decision']==1 and k.unique(contaminated[:8]) is None,'carry must be reset')
    return dict(first_two_clean=result['hia_scores'][:2],first_two_contaminated=contaminated[:2],
                carry_input=dirty[0])


def varying_eps():
    totals={}
    calls=0
    for e in (0,1,2,3,4,8,32,256,1000,10000):
        model=SingleStep(e)
        d=model.spec['required_us']
        n=0
        for i in range(8):
            for j in range(8):
                a=g.tick(g.start(i),T+1,(i+3)%8)
                f=g.tick(a,d,j)
                x=tuple(min(Q,max(0,u+(e if p==j else -e))) for p,u in enumerate(g.read(a)))
                y=tuple(min(Q,max(0,u+(-e if p==j else e))) for p,u in enumerate(g.read(f)))
                need(model.decide(x,y,d+1,jitter=1)==j,'lower bound')
                if d>1:need(model.decide(x,y,d,jitter=1) is None,'insufficient time')
                n+=1
        totals[e]=dict(sufficient_us=d,checks=n)
        calls+=model.engine.calls
    return dict(calls=calls,values=totals)


def main():
    verify()
    head=k.Head()
    witnesses=[endpoint(head,*args) for args in [(0,28725187,28455321),(1,1533450,1525245),(2,31072775,29564777)]]
    report=dict(boundary_cases=witnesses,three_unit=uncertain_read(),missing=dropped(head),
       legacy=raw_boundary(head),uncleared_carry=stale_carry(head),additional_heads=varying_eps(),
       program=sha256(Path(__file__).read_bytes()).hexdigest(),service_actions=0)
    report['total_hia_calls']=head.engine.calls+report['additional_heads']['calls']
    return report


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
