"""Frozen domain edges, seeded inputs and feedback schedules; no native calls."""
import itertools
import random
from numeric import S,MIN_DURATION


def fixtures():
    rng=random.Random(2026122802)
    states=[(b<<32)|a for b,a in ((0,0),(0,S),(S,0),(S,S),(S//2,S//3))]
    durations=[MIN_DURATION,MIN_DURATION+1,MIN_DURATION+2,S//16,S//2,S-1,S]
    hits=[0,S//4-1,S//4,S//4+1,S]
    cases=set(itertools.product((0,S//2,S),(0,S//2,S),hits,durations,states))
    for _ in range(1024):
        cases.add((rng.randrange(S+1),rng.randrange(S+1),rng.randrange(S+1),
            rng.randrange(MIN_DURATION,S+1),(rng.randrange(S+1)<<32)|rng.randrange(S+1)))
    cases=sorted(cases)
    trajectories=[]
    for name in ('zero_channels','maximal_channels','equal_rates','adjacent_rates','switching','seeded'):
        controls=[]
        for i in range(64):
            c,p,h,d=(i%7)*S//6,(i%5)*S//4,S//4,durations[i%len(durations)]
            if name=='zero_channels':c=p=h=0;d=MIN_DURATION
            elif name=='maximal_channels':c=p=h=d=S
            elif name=='adjacent_rates':h+=(-1,0,1)[i%3]
            elif name=='switching':c=S*(i%2);p=S-c;h=S*((i//3)%2);d=(MIN_DURATION,S)[i%2]
            elif name=='seeded':c,p,h=(rng.randrange(S+1) for _ in range(3));d=rng.randrange(MIN_DURATION,S+1)
            controls.append((c,p,h,d))
        trajectories.append(dict(name=name,initial_state=(S//3,2*S//3),controls=controls))
    base=[0,0,0,MIN_DURATION,0]
    invalid=[]
    for index,value in ((0,S+1),(1,S+1),(2,S+1),(3,MIN_DURATION-1),(3,S+1),
                        (4,(S+1)<<32),(4,S+1),(0,(1<<64)-1),(3,(1<<64)-1),(4,(1<<64)-1)):
        row=base.copy();row[index]=value;invalid.append(row)
    return dict(schema='hepta.hcsn.native-cell-step-inputs.v1',seed=2026122802,
        cases=cases,trajectories=trajectories,invalid=invalid,
        rational_case_indices=[(len(cases)-1)*i//16 for i in range(17)])
