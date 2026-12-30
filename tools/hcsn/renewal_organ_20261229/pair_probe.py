"""Direct, observation-only editing under a known interval for load slope."""
from fractions import Fraction as F
from pathlib import Path
from random import Random
import argparse
import json
import meta_hia_guard as guard

m=guard.m
env=m.env
N,Q,S,DEN=m.N,m.Q,m.S,m.DEN
MODES=('ordinary','global','last','six','independent','outside')
ARMS=('full','learned','linear','single_center','pair_line','pair_center')


def fixture(seed,curvature,mode):
    base=env.plant(seed)
    rng=Random(seed+31111)
    delta=dict(ordinary=[0]*N,global_=[60000]*N,last=[0]*7+[60000],
        six=[0]*2+[60000]*6,independent=[rng.randint(0,60000) for _ in range(N)],
        outside=[120000]*N)['global_' if mode=='global' else mode]
    def observe(i,u,p,e):
        v=curvature*e*e+delta[i]*e*(7-e)
        return max(0,min(Q,base(i,u,p,e)-m.nearest(Q*v,DEN*49)))
    return observe


def design():
    bounds=[]
    for k in range(7):
        r=F(k,7)
        z=[F(j,7) for j in range(8)]
        factor=max(abs((u-r)*(u-1)) for u in z)/(1+r)
        bounds.append(factor*F(46,1000))
    m.require(bounds.index(min(bounds))==1 and bounds.count(min(bounds))==1,'design')
    full=bounds[1]+F(21,100)*F(7,1000)+F(20,Q)
    m.require(full<F(1,100),'error bound')
    return dict(load_bound_by_first_group=[float(x) for x in bounds],
                exact_load_bound=str(bounds[1]),total_error_upper=float(full))


def compile_channel(obs,r,center):
    # No simulator or seed is passed here.
    for _,_,u,y in obs:
        m.require(0<u<Q and 0<y<Q,'clipping')
    u0,u1,u2,u3=[F(x[2],Q) for x in obs]
    p0,p1,p2,p3=[F(x[1],Q) for x in obs]
    a,b,c,d=[F(x[3],Q) for x in obs]
    m.require(u0==u2==u3 and u0+u1==1 and p0==p1==p2 and p3-p2==F(1,2),'pilot')
    gain=(b-a)/(u1-u0)
    lag=2*(d-c)
    slope=(a-c)/(1-r)
    curvature=(slope-F(81,1000))/(1+r) if center else F(0)
    # baseline is offset at r, with the command curvature absorbed at u0
    baseline=gain*u0+lag*p0-a
    scale=round(S/gain)
    memory=round(S*lag/gain)
    def offset(z):
        return baseline-lag+slope*(z-r)+curvature*(z-r)*(z-1)
    bias=round(S*offset(0)/gain)
    rows=[(scale,memory,bias,0)]
    for e in range(1,8):
        extra=round(7*(S*offset(F(e,7))/gain-bias)/e)
        rows.append((scale,memory,bias,extra,1))
    return rows


def write(engine,meter,pair,center):
    n=2 if pair else 1
    obs=[m.once(engine,meter,env.START,size,t,p)
         for size,t,p in [(n,30,25),(n,70,25),(8,30,25),(8,30,75)]]
    rows=[compile_channel(row,F(n-1,7),center) for row in zip(*obs,strict=True)]
    bank=dict(enumerate(zip(*rows,strict=True)))
    if any(not env.new_field(row) for values in bank.values() for row in values):
        return None
    return bank


def episodes(seed):
    data=m.challenge(seed+9000000,False)
    rng=Random(seed+629853)
    for n in (1,4):
        active=tuple(sorted(rng.sample(m.ALL,n)))
        goals=tuple(tuple(rng.randint(Q//4+1,67*Q//100) for _ in m.ALL) for _ in range(8))
        data.append(env.Episode(active,goals,rng.randint(Q//4,3*Q//4)))
    return tuple(data)


def run_arm(engine,observe,tests,arm,policy):
    meter=m.Meter(observe)
    before=engine.calls
    if arm in ('full','linear','learned'):
        pilot=m.first_probe(engine,meter,True)
        action=policy.pick(engine,m.context(pilot[2],True)) if arm=='learned' else int(arm=='full')
        bank=m.fit(engine,meter,pilot,action,True)
        if bank:
            bank[0]=pilot[0]
    else:
        bank=write(engine,meter,arm!='single_center',arm!='pair_line')
    probe_calls=engine.calls-before
    digest=env.identity(bank)
    result=m.evaluate(engine,observe,bank,tests)
    m.require(digest==env.identity(bank),'test changed controller')
    return dict(calibration=meter.observations,probe_calls=probe_calls,controller=digest,**result),bank


def summary(records):
    def total(k):
        return sum(r[k] for r in records)
    return dict(plants=len(records),complete=total('passed'),
        episodes=total('episodes'),successes=total('passed_episodes'),
        rejected=total('refused'),max_error_ppm=max((r['worst_ppm'] or 0) for r in records),
        probe_calls=total('probe_calls'),readings=total('calibration'),audit=total('audit_observations'),
        trace=env.identity(records))


def main():
    engine=m.h.CarryNative()
    policy=guard.policy_snapshot()
    tasks=m.plants(91637,[(0,6000),(13500,32000),(45000,60000)],24)
    info=dict(bounds=design(),policy=guard.PIN,script=env.sha256(Path(__file__).read_bytes()).hexdigest(),
              seeds=env.identity(tasks),panels={},physical_actions=0)
    for mode in MODES:
        table={k:[] for k in ARMS}
        for seed,curvature,_ in tasks:
            tests=episodes(seed)
            for arm in ARMS:
                result,bank=run_arm(engine,fixture(seed,curvature,mode),tests,arm,policy)
                table[arm].append(result)
                if mode=='independent' and arm=='pair_center' and 'example' not in info:
                    info['example']=dict(seed=seed,curvature=curvature,bank=bank,**result)
        info['panels'][mode]={k:summary(v) for k,v in table.items()}
        print(mode,[(arm,v['complete'],v['max_error_ppm']) for arm,v in info['panels'][mode].items()],flush=True)
    info['hia_calls']=engine.calls
    m.require(env.identity(vars(policy))==guard.PIN,'policy drift')
    return info


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    out=p.parse_args().out
    m.require(not out.exists(),'fresh file required')
    data=main()
    with out.open('x') as f:
        json.dump(data,f,indent=2)
        f.write('\n')
