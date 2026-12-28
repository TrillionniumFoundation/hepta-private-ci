"""Training-prefix replay with an alternate source population and shared task panel."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from bindings import coordinated, local_walks, world
from kernel import certify
from policy import local
from assign import propose
from replay import DOMAINS, PIN, score, problem, totals, compile_solver
from solver import Rule, collect, fit, lift, fingerprint

STEPS = (8,12,16,24,32)
REPS = range(833,1089)
KINDS = ('random','min','drop','max')


def arms(w,r,native):
    check = r in (REPS.start,REPS.stop-1)
    for rule in KINDS:
        if rule in ('random','min'):
            src = list(local_walks(w,r,rule))
            if check and rule=='random':
                assert src==[[e for j,e,_ in seq[:32]] for seq in local(w,r,'local')]
            for j,seq in enumerate(src):
                yield str(j)+'_'+rule,seq
            for name,n in [('two',2),('four',4)]:
                yield name+'_'+rule,[src[(j+r)%4][i] for i in range(32//n) for j in range(n)]
        for mode in ('optimal','stable','greedy','blind'):
            if mode!='optimal' and rule not in ('random','min'):
                continue
            log = list(coordinated(w,r,mode,rule,native))
            if check and rule=='random' and mode!='stable':
                prev = list(propose(w,r,mode,native))[:8]
                assert log==[e for turn in prev for j,e,c in turn[0]]
            yield mode+'_'+rule,log


@lru_cache(maxsize=4096)
def projected(event):
    (a,args),s,t = event
    return Rule(len(args),lift(s,args),lift(t-s,args),lift(s-t,args))


def prefixes(seq):
    m = {}
    for i,e in enumerate(seq,1):
        a = e[0][0]
        f = projected(e)
        v = m.get(a)
        m[a] = f if v is None else Rule(v.n,v.pre&f.pre,v.add|f.add,v.delete|f.delete)
        if i in STEPS:
            yield i,dict(m)


def evaluate(root,d,binary,pool,native):
    records,tags,values = [],{},{}
    for alt in (False,True):
        w = world(root,d,alt)
        panel = [problem(p) for n,p in w.files[8:] if n<=32]
        assert len(panel)==dict(blocks=54,ferry=22,gripper=5,miconic=42)[d]
        for r in REPS:
            for a,seq in arms(w,r,native):
                for b,m in prefixes(seq):
                    key = tuple(sorted(m.items()))
                    if key not in tags or r in (REPS.start,REPS.stop-1):
                        assert m==fit(collect(seq[:b]))
                    if key not in tags:
                        h = fingerprint(m)
                        tags[key] = h
                        matched = len(set(w.env)-set(m))
                        extra = sum(len(x.pre-w.env[k].pre) for k,x in m.items())
                        assert h not in values
                        values[h] = dict(missing=matched,extra=extra,exact=int(m==w.env))
                    records.append([int(alt),r,a,b,tags[key]])
        print(d,alt,len(records),len(tags),file=sys.stderr,flush=True)
        w.menu.cache_clear()
    projected.cache_clear()
    for key,h in tags.items():
        m = dict(key)
        outcomes = list(pool.map(lambda t:score(binary,w.env,t,m),panel))
        values[h]['result'] = totals(outcomes)
    return dict(domain=d,values=values,records=records)


def run(root,repo,path):
    git = ['git','-C',str(root)]
    assert subprocess.check_output(git+['rev-parse','HEAD'],text=True).strip()==PIN
    subprocess.run(git+['diff','--exit-code','HEAD','--',*['classical/'+d for d in DOMAINS]],check=True)
    with tempfile.TemporaryDirectory() as tmp,ThreadPoolExecutor(2) as pool,gzip.open(path,'wt') as f:
        native,meta = certify(repo,Path(tmp))
        binary = compile_solver(tmp)
        print(json.dumps(meta,sort_keys=True),file=f)
        for d in DOMAINS:
            batch = evaluate(root,d,binary,pool,native)
            print(json.dumps(batch,sort_keys=True,separators=(',',':')),file=f,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
