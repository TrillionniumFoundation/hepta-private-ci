"""Two non-extreme loads with explicit group coverage, no unmetered outputs."""
from pathlib import Path
from fractions import Fraction as F
from itertools import combinations
from random import Random
import argparse
import json
import pair_probe as old

env,m=old.env,old.m
Q,S,N,DEN=m.Q,m.S,m.N,m.DEN
MODES=('ordinary','all120','last120','independent120','all180')
ARMS=('full','old','center_only','schedule_only','joint')
X0=9*Q//32
P0=Q//4
WIDE=F(111,1000)


class Checked(m.h.CarryNative):
    def step(self,inputs,coefficients,carry):
        a,b=super().step(inputs,coefficients,carry)
        for w,(i,j,u,v,d) in enumerate(coefficients):
            whole=u*inputs[i]+v*inputs[j]+d*Q+carry[w]
            if a[w]*S+b[w]!=whole or not 0<=b[w]<S:
                raise ValueError('Q38 reference')
        return a,b


def limits():
    choices=[]
    for i,j in combinations(range(8),2):
        r,s=F(i,7),F(j,7)
        z=[F(k,7) for k in range(8)]
        factor=max(abs((u-r)*(u-s)) for u in z)/(r+s)
        choices.append((F(76,1000)*factor,i+1,j+1))
    choices.sort()
    v,r,s=choices[0]
    command=max(F(7,32)**2,F(32,100)**2-F(7,32)**2)*F(7,1000)
    total=v+command+F(20,Q)
    m.require((r,s)==(2,7) and v<choices[1][0] and total<F(1,100),'node design')
    return dict(node_pairs=[[i,j,str(f)] for f,i,j in choices],
        load_bound=float(v),command_bound=float(command),upper=float(total))


def world(seed,k,mode):
    rng=Random(172331+seed)
    extra=dict(ordinary=[0]*8,all120=[120000]*8,last120=[0]*7+[120000],
        independent120=[rng.randint(0,120000) for _ in range(8)],all180=[180000]*8)[mode]
    base=env.plant(seed)
    def read(i,u,p,e):
        d=m.nearest(Q*(k*e*e+extra[i]*e*(7-e)),DEN*49)
        return max(0,min(Q,base(i,u,p,e)-d))
    return read


def acquire(engine,meter):
    groups=[]
    for j in range(0,8,2):
        for u in (X0,Q-X0):
            groups.append(((j,j+1),u,()))
    groups.extend([(tuple(i for i in m.ALL if i!=6),X0,()),
                   (tuple(i for i in m.ALL if i!=7),X0,tuple(range(6))),
                   ((6,7),X0,(6,7))])
    values=[{} for _ in m.ALL]
    for active,goal,high in groups:
        commands,_=engine.step((goal,)*8+(0,)*24,env.coefficients(env.START,len(active)-1),m.ZERO)
        m.require(commands[:8]==(goal,)*8,'pilot command')
        e=len(active)-1
        for i in active:
            p=P0 if i not in high else 3*P0
            y=meter(i,commands[i],p,e)
            m.require(0<y<Q and (e,goal,p) not in values[i],'invalid acquisition')
            values[i][e,goal,p]=F(y,Q)
    m.require(meter.observations==32 and all(len(v)==4 for v in values),'pilot accounting')
    return values


def solve(obs,mid):
    a=obs[1,X0,P0]
    g=(obs[1,Q-X0,P0]-a)/F(7,16)
    group=6 if (6,X0,3*P0) in obs else 1
    h=2*(obs[group,X0,3*P0]-obs[group,X0,P0])
    r,s=F(1,7),F(6,7)
    secant=(a-obs[6,X0,P0])/(s-r)
    bend=(secant-mid)/(s+r)
    baseline=g*F(X0,Q)+h/4-a
    def offset(z):
        return (baseline-h+secant*(z-r)+bend*(z-r)*(z-s))/g
    scale=round(S/g)
    history=round(S*h/g)
    bias=round(S*offset(0))
    rows=[(scale,history,bias,0)]
    for e in range(1,8):
        extra=round(7*(S*offset(F(e,7))-bias)/e)
        rows.append((scale,history,bias,extra,1))
    return rows


def first_design_wide(engine,meter):
    # The first-round solver, changing the interval center only.
    rows=[]
    readings=[m.once(engine,meter,env.START,size,t,p)
              for size,t,p in [(2,30,25),(2,70,25),(8,30,25),(8,30,75)]]
    for obs in zip(*readings,strict=True):
        first,second,third,fourth=obs
        a,b,c,d=[F(x[-1],Q) for x in obs]
        g=(b-a)/F(second[2]-first[2],Q)
        h=2*(d-c)
        r=F(1,7)
        slope=(a-c)/(1-r)
        bend=(slope-WIDE)/(1+r)
        base=g*F(first[2],Q)+h/4-a-h
        def offset(z):
            return (base+slope*(z-r)+bend*(z-r)*(z-1))/g
        x,y,w=round(S/g),round(S*h/g),round(S*offset(0))
        rows.append([(x,y,w,0)]+[(x,y,w,round(7*(S*offset(F(e,7))-w)/e),1) for e in range(1,8)])
    return dict(enumerate(zip(*rows,strict=True)))


def evaluate(engine,observe,tests,arm,policy):
    if arm=='full' or arm=='old':
        return old.run_arm(engine,observe,tests,'full' if arm=='full' else 'pair_center',policy)
    meter=m.Meter(observe)
    before=engine.calls
    if arm=='center_only':
        bank=first_design_wide(engine,meter)
    else:
        values=acquire(engine,meter)
        rows=[solve(x,WIDE if arm=='joint' else F(81,1000)) for x in values]
        bank=dict(enumerate(zip(*rows,strict=True)))
    if any(not env.new_field(row) for values in bank.values() for row in values):
        bank=None
    probes=engine.calls-before
    digest=env.identity(bank)
    verdict=m.evaluate(engine,observe,bank,tests)
    m.require(env.identity(bank)==digest,'unchanged controller')
    return dict(calibration=meter.observations,probe_calls=probes,controller=digest,**verdict),bank


def main():
    engine=Checked()
    policy=old.guard.policy_snapshot()
    tasks=m.plants(99757,[(0,6000),(13500,32000),(45000,60000)],24)
    out=dict(bounds=limits(),script=env.sha256(Path(__file__).read_bytes()).hexdigest(),
             inputs=env.identity(tasks),panels={},physical_actions=0)
    for mode in MODES:
        table={arm:[] for arm in ARMS}
        for seed,k,_ in tasks:
            tests=old.episodes(seed)
            for arm in ARMS:
                row,bank=evaluate(engine,world(seed,k,mode),tests,arm,policy)
                table[arm].append(row)
                if mode=='independent120' and arm=='joint' and 'example' not in out:
                    out['example']=dict(seed=seed,curvature=k,bank=bank,**row)
        out['panels'][mode]={arm:old.summary(v) for arm,v in table.items()}
        print(mode,[(arm,r['complete'],r['max_error_ppm']) for arm,r in out['panels'][mode].items()],flush=True)
    out.update(hia_calls=engine.calls,verified_integer_rows=20*engine.calls)
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    a=ap.parse_args()
    m.require(not a.out.exists(),'choose a fresh output')
    data=main()
    with a.out.open('x') as f:
        json.dump(data,f,indent=2)
        f.write('\n')
