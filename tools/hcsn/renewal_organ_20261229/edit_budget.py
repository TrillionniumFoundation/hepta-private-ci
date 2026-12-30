"""Selective direct-weight correction and a prefix-specific identifiability test."""
import argparse
import json
from fractions import Fraction as F
from pathlib import Path
from random import Random
import wide_probe as w

m,env,Q,S=w.m,w.env,w.Q,w.S
ARMS=('select','append_all','full','ignore','rotate')
SIZES=(0,1,2,4,6,8)


def clamp(v):
    return min(Q,max(0,v))


def indistinguishable(engine):
    # 1.25 gain, .0625 lag, .049 linear load, .0049 quadratic load.
    def model(mask):
        def step(i,u,p,e):
            alt=i in mask
            b=130000 if alt else 151600
            D=176400 if alt else 0
            base=clamp(m.nearest(1250000*u+62500*p-(b+7000*e+100*e*e)*Q,10**6))
            return clamp(base-m.nearest(D*e*(7-e)*Q,49*10**6))
        return step
    def observe(mask):
        meter=m.Meter(model(mask))
        data=w.acquire(engine,meter)
        return tuple(tuple((e,u,p,int(y*Q)) for (e,u,p),y in v.items()) for v in data)
    trace=observe(())
    for mask in range(1,256):
        other=observe(tuple(i for i in m.ALL if mask>>i&1))
        m.require(trace==other,'two-load prefix differs')
    goal=p=Q//2
    def interval(fn):
        def find(y):
            lo,hi=-1,Q+1
            while hi-lo>1:
                mid=(lo+hi)//2
                if fn(0,mid,p,0)<y:
                    lo=mid
                else:
                    hi=mid
            return hi
        a,b=find(goal-env.TOL),find(goal+env.TOL+1)-1
        m.require(0<a<=b<Q,'bad interval')
        m.require(fn(0,a-1,p,0)<goal-env.TOL<=fn(0,a,p,0) and
            fn(0,b,p,0)<=goal+env.TOL<fn(0,b+1,p,0),'extrema')
        return [a,b]
    a,b=interval(model(())),interval(model((0,)))
    m.require(a[0]>b[1] and m.nearest(21600*Q,10**6)-1>2*env.TOL,'interval collision')
    return dict(models=256,identical_transcripts=256,transcript_sha256=env.identity(trace),
        transcript=trace,goal=goal,previous=p,tolerance=env.TOL,ordinary_interval=a,
        changed_interval=b,empty_gap_words=a[0]-b[1]-1)


def world(seed,k,count):
    rng=Random(seed+80521)
    order=rng.sample(m.ALL,8)
    risky=tuple(sorted(order[:count]))
    normal=[rng.randint(0,120000) for _ in m.ALL]
    extra=[180000 if i in risky else normal[i] for i in m.ALL]
    plant=env.plant(seed)
    def read(i,u,p,e):
        return clamp(plant(i,u,p,e)-m.nearest(Q*(k*e*e+extra[i]*e*(7-e)),49*10**6))
    return read,risky


def third(engine,meter,i,obs):
    u,_=engine.step((w.X0,)*8+(0,)*24,env.coefficients(env.START,0),m.ZERO)
    m.require(u[i]==w.X0,'third command')
    y=F(meter(i,u[i],w.P0,0),Q)
    m.require(0<y<1,'last observation')
    a=obs[1,w.X0,w.P0]
    gain=(obs[1,Q-w.X0,w.P0]-a)/F(7,16)
    j=6 if (6,w.X0,3*w.P0) in obs else 1
    lag=2*(obs[j,w.X0,3*w.P0]-obs[j,w.X0,w.P0])
    r,s=F(1,7),F(6,7)
    low=(y-a)/r
    high=(y-obs[6,w.X0,w.P0])/s
    B=(high-low)/(s-r)
    A=low-B*r
    b=(gain*F(w.X0,Q)+lag/4-y-lag)/gain
    scale=round(S/gain)
    memory=round(S*lag/gain)
    bias=round(S*b)
    rows=[(scale,memory,bias,0)]
    for e in range(1,8):
        extra=round(S*(A+B*F(e,7))/gain)
        rows.append((scale,memory,bias,extra,1))
    return rows


def adapt(engine,read,tests,selected):
    meter=m.Meter(read)
    before=engine.calls
    obs=w.acquire(engine,meter)
    parent=[w.solve(x,w.WIDE) for x in obs]
    old=env.identity(parent)
    rows=parent.copy()
    prior={}
    for i in selected:
        prior[i]=rows[i]
        rows[i]=third(engine,meter,i,obs[i])
    probes=engine.calls-before
    m.require(meter.observations==32+len(selected) and probes==11+len(selected),'cost')
    m.require(env.identity(parent)==old and all(rows[i]==parent[i] for i in m.ALL if i not in selected),
              'protected controller')
    restored=rows.copy()
    for i in selected:
        restored[i]=prior[i]
    m.require(env.identity(restored)==old,'rollback')
    bank=dict(enumerate(zip(*rows,strict=True)))
    if any(not env.new_field(row) for block in bank.values() for row in block):
        bank=None
    digest=env.identity(bank)
    result=m.evaluate(engine,read,bank,tests)
    m.require(env.identity(bank)==digest,'frozen test')
    row=dict(calibration=meter.observations,probe_calls=probes,controller=digest,
             before=old,protected=8-len(selected),restored=True,**result)
    return row,bank


def main():
    engine=w.Checked()
    result=dict(source=env.sha256(Path(__file__).read_bytes()).hexdigest(),
                ambiguity=indistinguishable(engine),panels={},physical_actions=0)
    result['witness_calls']=engine.calls
    tasks=m.plants(104729,[(0,6000),(13500,32000),(45000,60000)],16)
    policy=w.old.guard.policy_snapshot()
    for count in SIZES:
        table={arm:[] for arm in ARMS}
        for seed,k,_ in tasks:
            read,flag=world(seed,k,count)
            tests=w.old.episodes(seed)
            plans=dict(select=flag,append_all=m.ALL,ignore=(),rotate=tuple((i+1)%8 for i in flag))
            for arm in ARMS:
                if arm=='full':
                    row,bank=w.old.run_arm(engine,read,tests,arm,policy)
                else:
                    row,bank=adapt(engine,read,tests,plans[arm])
                table[arm].append(row)
                if count==2 and arm=='select' and 'example' not in result:
                    result['example']=dict(seed=seed,curvature=k,selected=flag,bank=bank,**row)
            m.require(len({table[arm][-1]['before'] for arm in plans})==1,'prefix')
        block={arm:w.old.summary(rows) for arm,rows in table.items()}
        block['edit_checks']=dict(restored=sum(int(r['restored']) for arm in plans for r in table[arm]),
             protected_channel_banks=sum(r['protected'] for r in table['select']))
        result['panels'][str(count)]=block
        print(count,[(k,block[k]['complete'],block[k]['max_error_ppm']) for k in ARMS],flush=True)
    result['hia_calls']=engine.calls
    result['verified_rows']=engine.calls*20
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('target',type=Path)
    a=p.parse_args()
    m.require(not a.target.exists(),'new file required')
    report=main()
    with a.target.open('x') as f:
        json.dump(report,f,indent=2)
        f.write('\n')
