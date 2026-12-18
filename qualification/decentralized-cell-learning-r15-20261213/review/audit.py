"""R15 independent candidate fitting, local HIA mask check and student splits."""
import csv
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from proof import R15, HERE
from panel import DOMAINS, PIN, cases
from solver import Rule, problem, walk, domain, canon, fingerprint, compile_solver
from run import assess


def reconstruct(traces):
    # No ground-truth rules here. Intersect local snapshots directly and union deltas.
    out = {}
    for stream in traces:
        for (name,args),s,t in stream:
            def project(facts):
                return frozenset((p,*(args.index(v) for v in vs))
                                 for p,*vs in facts if all(v in args for v in vs))
            p,a,d = project(s),project(t-s),project(s-t)
            if name in out:
                r = out[name]
                p,a,d = r.pre & p,r.add | a,r.delete | d
            out[name] = Rule(len(args),p,a,d)
    return out


def evaluate(code,x):
    assert code[:4] == ['hia-asm.v1 hepta.hia.program.v6 learned_op','exports(propose)',
                        'fn propose(x:u32) -> (u32) effects() entry(entry)','block entry(x:u32)']
    store = {'x':x}
    for line in code[4:-2]:
        name,kind,op,argv,extra = re.fullmatch(
            r'  (v\d+):(bool|u32) = ([a-z.]+)\(([^)]*)\)(.*)',line).groups()
        assert name not in store
        args = [store[a] for a in argv.split(',') if a]
        assert not extra or op == 'const'
        val = {'const':lambda:json.loads(extra)['value'],'bit.and':lambda x,y:x&y,
               'bit.or':lambda x,y:x|y,'compare.eq':lambda x,y:x==y,
               'compare.le':lambda x,y:x<=y,'select':lambda b,x,y:x if b else y}[op](*args)
        assert (type(val) is bool if kind=='bool' else type(val) is int and 0<=val<2**32)
        store[name] = val
    assert code[-1]=='end'
    return store[re.fullmatch(r'  ret\((v\d+)\)',code[-2]).group(1)]


def hia(programs,models,envs):
    count = 0
    mismatches = defaultdict(list)
    assert set(programs)=={d+'/'+op for d in models for op in models[d]}
    for key,program in programs.items():
        d,op = key.split('/')
        r,truth = models[d][op],envs[d][op]
        slots = list(map(tuple,program['slots']))
        assert slots==sorted(r.pre|r.add|r.delete) and len(slots)<=15
        assert truth.pre|truth.add|truth.delete <= set(slots)
        assert not truth.forbid and not r.forbid
        n = 2**len(slots)
        assert program['checked']==n+2
        for x in [*range(n),n,2**32-1]:
            state = {s for i,s in enumerate(slots) if x&(1<<i)}
            def expected(rule):
                if x>=n or not state>=rule.pre:
                    return 65535
                changed = state.difference(rule.delete).union(rule.add)
                return sum(1<<i for i,s in enumerate(slots) if s in changed)
            actual = evaluate(program['source'],x)
            assert actual==expected(r)
            if actual!=expected(truth):
                mismatches[key].append([x,actual,expected(truth)])
            count += 1
    assert set(mismatches)=={'ferry/sail'}
    return dict(programs=len(programs),inputs=count,truth_differences=dict(mismatches))


def score(episode):
    return [Fraction(episode['status']!='success'),
            Fraction(int(episode['expanded'])+8*int(episode['calls']),16384)]


def train(files,env,d,binary):
    streams = [list(walk(d,i,problem(p),env)) for i,p in enumerate(files[:4])]
    parents = [reconstruct([s]) for s in streams]
    losses = [sum(sum(score(assess(binary,d,p,'dev','single',m,env))) for p in files[4:8])
              for m in parents]
    winner = losses.index(min(losses))
    mix = reconstruct([s[:16] for s in streams])
    info = dict(winner=winner,dev_loss_plus_cost=list(map(str,losses)),
                signatures=list(map(fingerprint,parents)))
    return dict(parent=parents[winner],candidate=mix),info


def dedup(files,archive,env,binary):
    out = {}
    # First four unique training starts. Two separate choices of dev size.
    for k in (1,4):
        models,info = train(files[:4+k],env,'miconic',binary)
        info.update(train=[p.name for p in files[:4]],dev=[p.name for p in files[4:4+k]])
        for arm,m in models.items():
            rows = [assess(binary,'miconic',p,'audit',arm,m,env) for p in files[4+k:]]
            same = sum(all(str(x[key])==archive['miconic',x['file'],arm][key]
                           for key in ('fingerprint','calls','expanded','status','plan_sha256'))
                       for x in rows)
            info[arm] = dict(total=len(rows),same=same,success=sum(x['status']=='success' for x in rows),
                             fingerprint=fingerprint(m))
        out[str(k)] = info
    return out


def paired(data):
    batches = defaultdict(list)
    for (_,_,arm),row in data.items():
        if row['group']!='stress':
            batches[row['group'],arm].append(score(row))
    seen = set()
    with (R15/'student/paired.csv').open() as f:
        for p in csv.DictReader(f):
            cluster = p['cluster_id']
            for arm in ('parent','candidate'):
                key = cluster,arm
                assert key not in seen
                seen.add(key)
                for i,suffix in enumerate(('_loss','_cost')):
                    v = sum(x[i] for x in batches[key])/len(batches[key])
                    assert v==Fraction(p[arm+suffix])
    assert seen==set(batches)
    rows = [r for r in data.values() if r['arm']=='candidate']
    registered = [r for r in rows if r['group']!='stress']
    def report(rows):
        return dict(total=len(rows),successes=sum(r['status']=='success' for r in rows),
                    expanded=sum(int(r['expanded']) for r in rows),calls=sum(int(r['calls']) for r in rows))
    return dict(registered=report(registered),actual=report(rows),groups=len(batches)//2,
                actual_groups=len({(r['domain'],r['n']) for r in rows}),
                mislabeled=sum(r['group']!=r['domain']+'-'+r['n'] for r in registered),
                extra=[r['file'] for r in rows if r['group']=='stress'])


def verify(root,binary):
    git = ['git','-C',str(root)]
    assert subprocess.check_output(git+['rev-parse','HEAD'],text=True).strip()==PIN
    paths = ['classical/'+d for d in DOMAINS]
    assert not subprocess.check_output(git+['status','--porcelain','--',*paths])
    tracked = set(subprocess.check_output(git+['ls-files','--',*paths],text=True).splitlines())
    archived = json.loads((R15/'student/results.json').read_text())['fit']
    with (R15/'student/episodes.csv').open() as f:
        rows = [r for r in csv.DictReader(f) if r['arm'] in ('parent','candidate')]
    archive = {(r['domain'],r['file'],r['arm']):r for r in rows}
    assert len(archive)==len(rows)
    seen = set()
    out,models,envs = {},{},{}
    for d in DOMAINS:
        all_files = cases(root,d)
        names = {str(p.relative_to(root)) for _,p in all_files}
        assert names | {'classical/'+d+'/domain.pddl'}=={p for p in tracked
                     if p.startswith('classical/'+d+'/') and p.endswith('.pddl') and p.count('/')==2}
        env = envs[d] = domain(all_files[0][1].parent/'domain.pddl')
        files = [p for n,p in all_files if n<=32 or len(problem(p)[0])<=32]
        by_state = defaultdict(list)
        for p in files:
            obj,state,goal = problem(p)
            by_state[obj,state].append(p)
            if d=='ferry':
                assert all(('not-eq',b,a) in state for pred,*args in state if pred=='not-eq'
                           for a,b in [args])
        repeats = [[p.name for p in paths] for paths in by_state.values() if len(paths)>1]
        for dup in by_state.values():
            if len(dup)>1:
                assert all(p in files[:8] and problem(p)==problem(dup[0]) for p in dup)
        arms,info = train(files,env,d,binary)
        assert all(archived[d][k]==v for k,v in info.items())
        assert len(set(info['signatures']))==1 and info['winner']==0
        assert arms['candidate']==arms['parent']
        models[d] = arms['candidate']
        for k,m in arms.items():
            assert json.loads(json.dumps(canon(m)))==archived[d][k]
        # Identical parent and candidate. Recompute their common episode only once.
        for n,p in all_files[8:]:
            if p not in files:
                continue
            group = d+'-'+str(n) if n<=32 else 'stress'
            actual = assess(binary,d,p,group,'candidate',models[d],env)
            for arm in arms:
                key = d,p.name,arm
                assert key not in seen
                seen.add(key)
                assert archive[key]=={k:str(v) for k,v in dict(actual,arm=arm).items()}
        out[d] = dict(duplicates=repeats,distinct_parents=len(set(info['signatures'])),
                      tested=len(files)-8)
        if d=='miconic':
            out['dedup'] = dedup([ps[0] for ps in by_state.values()],archive,env,binary)
    assert seen==set(archive)
    out['panel'] = paired(archive)
    out['hia'] = hia(json.loads((R15/'compose/operators.json').read_text()),models,envs)
    return out


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        print(json.dumps(verify(Path(sys.argv[1]).resolve(),compile_solver(tmp)),indent=2,sort_keys=True))
