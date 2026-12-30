"""Training and execution. Privileged environment access is confined to public simulation."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from policy import World, local, share, privileged, streams, central
from replay import (PIN, DOMAINS, score, totals, utility, problem, collect, merge,
                    fit, fingerprint, compile_solver)

STEPS = (8,16,32,64)
REPS = range(321,577)
BATCH = dict(serial=1,duo=2,round=4,scramble=1)


def prepare(world):
    models,records = {},[]
    for rep in REPS:
        per_source = {a:list(local(world,rep,a)) for a in ('random','rare','local')}
        joint = list(privileged(world,rep))
        groups = {a:list(share(world,rep,n,a=='scramble')) for a,n in BATCH.items()}
        if rep in (REPS.start,REPS.stop-1):
            d = world.name
            assert streams(d,rep,world.tasks,world.env)==[[e for _,e,_ in s] for s in per_source['random']]
            assert list(central(d,rep,world.tasks,world.env,True))==[(j,e) for j,e,_ in joint]
        for b in STEPS:
            arms = {a:[x for s in seqs for x in s[:b//4]] for a,seqs in per_source.items()}
            active = per_source['local']
            arms.update({str(j):active[j][:b] for j in range(4)})
            arms['two'] = [x for j in range(2) for x in active[(j+rep)%4][:b//2]]
            arms['copies'] = [(j,e,c) for j in range(4) for _,e,c in active[rep%4][:b//4]]
            arms['privileged'] = joint[:b]
            arms.update({a:[x for turns,_,_ in group[:b//4] for x in turns] for a,group in groups.items()})
            for arm,seq in arms.items():
                assert len(seq)==b
                visits = [sum(k==j for k,_,_ in seq) for j in range(4)]
                rounds = b//BATCH[arm] if arm in BATCH else b if arm=='privileged' else max(visits)
                pair_count,previous = set(),[None]*4
                for j,((a,_),_,_),_ in seq:
                    pair_count.add((previous[j],a))
                    previous[j] = a
                gained = bound = 0
                if arm in groups:
                    for _,x,y in groups[arm][:b//4]:
                        gained += x
                        bound += y
                    assert arm=='scramble' or len(pair_count)==gained
                rows = merge([collect(e for j,e,_ in seq if j==k) for k in range(4)])
                assert rows==collect(e for _,e,_ in seq)
                m = fit(rows)
                tag = fingerprint(m)
                assert models.setdefault(tag,m)==m
                records.append(dict(rep=rep,d=world.name,b=b,arm=arm,tag=tag,allocation=visits,
                                    seen=len(pair_count),names=int(set(m)==set(world.env)),
                                    gained=gained,bound=bound,rounds=rounds,
                                    wire=3*b if arm in groups else 0,legal=sum(c for _,_,c in seq)))
    return records,models


def evaluate(root,d,binary,pool):
    world = World(root,d)
    records,models = prepare(world)
    print(d,len(records),len(models),flush=True,file=sys.stderr)
    tasks = [problem(p) for _,p in world.files[4:8]]
    panel = [problem(p) for n,p in world.files[8:] if n<=32]
    assert len(panel)==dict(blocks=54,ferry=22,gripper=5,miconic=42)[d]
    values = {}
    for tag,m in sorted(models.items()):
        outcomes = list(pool.map(lambda t:score(binary,world.env,t,m),tasks+panel))
        values[tag] = utility(totals(outcomes[:4])),totals(outcomes[4:])
    for r in records:
        r['dev'],r['result'] = values[r['tag']]
        yield r


def run(root,path):
    git = ['git','-C',str(root)]
    assert subprocess.check_output(git+['rev-parse','HEAD'],text=True).strip()==PIN
    subprocess.run(git+['diff','--exit-code','HEAD','--',*['classical/'+d for d in DOMAINS]],check=True)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(2) as pool, gzip.open(path,'wt') as out:
        binary = compile_solver(tmp)
        for d in DOMAINS:
            for record in evaluate(root,d,binary,pool):
                print(json.dumps(record,sort_keys=True,separators=(',',':')),file=out)
            out.flush()


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run(Path(sys.argv[1]),sys.argv[2])
