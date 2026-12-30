"""CPU replay including index construction. No planner, grounding or IPC."""
import json,statistics,sys,time,random,gc
from index import Index,prepare,env_step
def plain(pool,s,rules):
    outputs=[]
    for r in rules:
        s=env_step(r,s)
        outputs.append(sum(1<<i for i,k in enumerate(pool.values()) if k.pre<=s))
    return outputs

def negative(pool,s,rules):
    incidence={}
    for i,r in enumerate(pool.values()):
        for f in r.pre:
            incidence[f]=incidence.get(f,0)|(1<<i)
    outputs=[]
    full=(1<<len(pool))-1
    for r in rules:
        s=env_step(r,s)
        off=0
        for f,m in incidence.items():
            if f not in s:
                off|=m
        outputs.append(full^off)
    return outputs

def planes(pool,s,rules):
    index=Index(pool,s)
    outputs=[]
    for r in rules:
        new=env_step(r,s)
        outputs.append(index.step(new-s,s-new))
        s=new
    return outputs

def prepare_run(base):
    rng=random.Random(8173)
    rows=[]
    for d,p,pool,s,g,rules,gold in prepare(base):
        exp=plain(pool,s,rules)
        for repeat in range(8):
            order=[plain,negative,planes]
            rng.shuffle(order)
            for op in order:
                a=time.process_time_ns()
                out=op(pool,s,rules)
                cost=time.process_time_ns()-a
                assert out==exp
                if repeat:
                    rows.append((d,op.__name__,repeat,cost))
    return rows

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    gc.disable()
    rows=prepare_run(sys.argv[1])
    gc.enable()
    stats={}
    for d in sorted({'all'}|set(r[0] for r in rows)):
        stats[d]={}
        for name in ('plain','negative','planes'):
            values=[sum(t for dom,n,j,t in rows if n==name and (d=='all' or d==dom) and j==k) for k in range(1,8)]
            stats[d][name]=dict(replicates_ns=values,median_ns=statistics.median(values))
    print(json.dumps(stats,indent=2,sort_keys=True))
