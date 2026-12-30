"""Independent finite-state refinement and exhaustive whole-event checks."""
from pathlib import Path
import sys,json,itertools,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_history_strict import *

def classes(states,output,step,symbols):
    labels=[output(u) for u in states];idx={u:j for j,u in enumerate(states)}
    matrix=[[idx[step(u,a)] for a in symbols] for u in states]
    while True:
        seen={}
        refined=[seen.setdefault((labels[j],tuple(labels[t] for t in row)),len(seen))
                     for j,row in enumerate(matrix)]
        if len(set(labels))==len(seen):return len(seen)
        labels=refined

def inspect(w,q,global_clock):
    machine=FIFO(w,q) if global_clock else Local(w,q)
    symbols=range(0 if global_clock else 1,q+1)
    sizes=[w] if global_clock else range(w+1)
    states=[seq for length in sizes for seq in itertools.product(symbols,repeat=length)]
    def output(u):return winner(Counter(a for a in u if a))
    def step(u,a):return (u+(a,))[-w:]
    def encode(u):
        z=0
        for a in u:z=machine.advance(z,a)
        return z
    mapping={x:encode(x) for x in states}
    for u,z in mapping.items():
        check(output(u)==machine.emit(z),'emission')
        for a in symbols:
            check(machine.advance(z,a)==mapping[step(u,a)],'state transition')
        if global_clock:
            check(machine.pack(*machine.unpack(z))==z,'canonical integer')
            for delta in (1,2,w,w+1):
                expected=z
                for _ in range(delta-1):expected=machine.advance(expected,0)
                check(machine.advance(z,1,delta)==machine.advance(expected,1),'skip')
    n=classes(states,output,step,symbols)
    check(n==len(set(mapping.values()))==machine.states,'minimum')
    return len(states),n

def stack_minimum(q,n):
    labels=list(range(1,q+1))
    states=[u for r in range(n+1) for u in itertools.product(labels,repeat=r)]+[None]
    def out(u):return -1 if u is None else winner(Counter(u))
    def step(u,a):
        if u is None:return None
        if a==0:return u[:-1] if len(u) else None
        return u+(a,) if len(u)<n else None
    k=classes(states,out,step,range(q+1))-1
    check(k==1+q*n*(n+1)//2,'stack minimum')
    for u in states[:-1]:
        t=FirstRun()
        for a in u:t.push(a)
        for size in reversed(range(len(u)+1)):
            check(t.emit()==out(u[:size]),'prefix')
            if size:t.pop()
    return k

def brute(events,protected,goals,strict):
    best=None
    for m in range(1<<len(events)):
        counts=defaultdict(Counter)
        for j,row in enumerate(events):
            if m>>j&1:continue
            for k in row[:3]:counts[k][row[-1]]+=1
        if any(winner(counts[k])!=v for k,v in protected.items()):continue
        if strict and any(winner(b) and winner(b)!=goals.get(k) and winner(b)!=protected.get(k)
                          for k,b in counts.items()):continue
        score=sum(winner(counts[k])==v for k,v in goals.items())
        value=(score,-m.bit_count())
        if best is None or value>best:best=value
    return best

def trees():
    rng=random.Random(20261229);n=0;trials=0
    for _ in range(128):
        events=[]
        for j in range(rng.randint(4,10)):
            j=rng.randrange(6);events.append((j,10+j//2,20+j//4,rng.randint(1,3)))
        hist,protected,goals,levels,children=profile(events)
        trials+=1<<len(events)
        for old,strict in [(protected,True),(protected,False),({},False)]:
            drop,score=optimize(events,old,goals,strict)
            best=brute(events,old,goals,strict)
            check((score,-len(drop))==best,'tree objective')
            if not strict:
                size,loss,actions=plan(hist,old,goals,levels,children)
                check((size,-loss)==best,'tree filter')
            n+=1
    return dict(cases=n,subsets_per_arm=trials)

def run():
    summaries=[]
    for q in (2,3):
        for w in range(2,8):
            a,s=inspect(w,q,True)
            b,t=inspect(w,q,False)
            summaries.append([w,q,a,s,b,t])
    # Histories with different last labels while the parent state is identical.
    v=FIFO(3)
    def encode(seq):
        k=0
        for a in seq:k=v.advance(k,a)
        return v.emit(k)
    check(encode([1,1,2,2])==encode([2,2,1,2])==0,'conflicting windows')
    check(encode([1,1,2,2,2])==2 and encode([2,2,1,2,2])==0,'late split')
    q=3;n=5
    histories=list(itertools.product(range(1,q+1),repeat=n))
    signatures=set()
    for u in histories:
        signatures.add(tuple(winner(Counter([a,b])) for a in u for b in range(1,q+1)))
    check(len(signatures)==q**n,'ID cancellation classes')
    return dict(widths=summaries,lifo=stack_minimum(3,6),id_cancellation=len(signatures),
        tree=trees(),late_split_checked=True)

if __name__=='__main__':print(json.dumps(run(),indent=1,sort_keys=True))
