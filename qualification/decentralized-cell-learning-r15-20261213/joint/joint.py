"""Replay independent native HIA proposals at four replicas."""
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from kernel import certify
from assign import propose
from policy import World, local, share, privileged
from replay import (PIN, DOMAINS, score, totals, utility, problem, collect, merge,
                    fit, fingerprint, compile_solver)

STEPS = (8,16,32,64)
REPS = range(577,833)
MASKS = ('blind','greedy','optimal')


def prepare(world,native):
    records,models,words = [],{},set()
    for r in REPS:
        active = list(local(world,r,'local'))
        central = list(privileged(world,r))
        labels = {k:list(share(world,r,t)) for k,t in [('round',4),('serial',1)]}
        offers = {k:list(propose(world,r,k,native)) for k in MASKS}
        for _,_,_,_,inputs in offers['optimal']:
            words.update(inputs)
        for b in STEPS:
            arms = {str(j):s[:b] for j,s in enumerate(active)}
            arms['local'] = [e for s in active for e in s[:b//4]]
            arms['central'] = central[:b]
            arms.update({k:[e for turn in v[:b//4] for e in turn[0]]
                         for k,v in {**labels,**offers}.items()})
            for a,seq in arms.items():
                assert len(seq)==b
                seen,prev = set(),[None]*4
                for j,((name,_),_,_),_ in seq:
                    seen.add((prev[j],name))
                    prev[j] = name
                hia = bound = greedy = 0
                if a in MASKS:
                    subset = offers[a][:b//4]
                    assert len(seen)==sum(t[1] for t in subset)
                    bound = sum(t[2] for t in subset)
                    greedy = sum(t[3] for t in subset)
                    hia = 4*sum(len(t[4]) for t in subset)
                if a in labels:
                    bound = sum(t[2] for t in labels[a][:b//4])
                packets = [collect(e for k,e,_ in seq if k==j) for j in range(4)]
                model = fit(merge(packets))
                tag = fingerprint(model)
                assert models.setdefault(tag,model)==model
                records.append(dict(d=world.name,r=r,b=b,a=a,tag=tag,seen=len(seen),bound=bound,
                                    greedy=greedy,hia=hia,names=int(set(model)==set(world.env))))
    return records,models,words


def evaluate(root,d,native,binary,pool):
    world = World(root,d)
    records,models,words = prepare(world,native)
    print(d,len(records),len(models),len(words),flush=True,file=sys.stderr)
    dev = [problem(p) for _,p in world.files[4:8]]
    panel = [problem(p) for n,p in world.files[8:] if n<=32]
    assert len(panel)==dict(blocks=54,ferry=22,gripper=5,miconic=42)[d]
    scores = {}
    for tag,m in sorted(models.items()):
        vals = list(pool.map(lambda t:score(binary,world.env,t,m),dev+panel))
        scores[tag] = utility(totals(vals[:4])),totals(vals[4:])
    for row in records:
        row['dev'],row['result'] = scores[row['tag']]
    return dict(d=d,words=sorted(words),records=records)


def run(root,repo,path):
    git = ['git','-C',str(root)]
    assert subprocess.check_output(git+['rev-parse','HEAD'],text=True).strip()==PIN
    subprocess.run(git+['diff','--exit-code','HEAD','--',*['classical/'+d for d in DOMAINS]],check=True)
    with tempfile.TemporaryDirectory() as tmp,ThreadPoolExecutor(2) as pool,gzip.open(path,'wt') as f:
        native,meta = certify(repo,Path(tmp))
        binary = compile_solver(tmp)
        print(json.dumps(meta,sort_keys=True),file=f)
        for d in DOMAINS:
            batch = evaluate(root,d,native,binary,pool)
            print(json.dumps(batch,sort_keys=True,separators=(',',':')),file=f,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
