"""Post hoc interventional decomposition. Always use the locked, already scored trees."""
from score_transfer import *
from itertools import combinations
from math import comb
from collections import defaultdict
CATEGORIES=('early','late','switch','direction')
SCORE='fa404a1d1b5a8325879197ae6f4cfc95eb7a00b17bd2cb2de3d785eb851dc321'
def factor(api,p,t,u):
    # A terminal value is a submitted class and never a continuation action.
    x,a,b=api.check(p,t)
    y,c,d=api.check(p,u)
    splits={}
    for path in x.keys()&y.keys():
        if path in b and path in d:
            if b[path]!=d[path]:splits[path]=3
        elif path in d:splits[path]=0
        elif path in b:splits[path]=1
        elif a[path]!=c[path]:splits[path]=2
    for path in splits:
        assert not any(path[:j] in splits for j in range(len(path)))
    # Complete subtrees under different first disagreements have disjoint cylinders.
    def kind(row):
        return next((splits[row.path[:j]] for j in range(len(row.path)+1)
            if row.path[:j] in splits),None)
    first=[(r,kind(r)) for r in t]
    last=[(r,kind(r)) for r in u]
    assert [r for r,k in first if k is None]==[r for r,k in last if k is None]
    assert set(splits.values())==set(k for _,k in first if k is not None)
    seen=sum(1<<k for k in set(splits.values()))
    patterns={}
    coalitions={}
    for m in range(16):
        key=m&seen
        if key not in patterns:
            z=tuple(r for r,k in first if k is None or not (key>>k)&1)
            z+=tuple(r for r,k in last if k is not None and (key>>k)&1)
            api.check(p,z)
            patterns[key]=api.singleton(z)
        coalitions[m]=patterns[key]
    assert set(coalitions[0][0][1])==set(t) and set(coalitions[15][0][1])==set(u)
    return splits,seen,coalitions
def shapley(vals,ref,goal):
    from schedule_scoring import aggregate
    m={k:aggregate([r[k] for r in vals],None)[0] for k in range(16)}
    for k,v in ((0,ref),(15,goal)):
        assert max(abs(m[k][a]-v[a]) for a in v)<2e-12
    out={}
    for j,name in enumerate(CATEGORIES):
        parts=defaultdict(float)
        for k in range(16):
            if k&(1<<j):continue
            for a,change in delta(m[k|(1<<j)],m[k]).items():
                parts[a]+=change/(4*comb(3,k.bit_count()))
        parts['accuracy']=m[1<<j]['accuracy']-m[0]['accuracy']
        parts['fee_saved']=m[0]['fee']-m[1<<j]['fee']
        assert abs(2*parts['accuracy']+parts['fee_saved']-parts['mean'])<1e-10
        out[name]=dict(allocated=parts,alone=delta(m[1<<j],m[0]),
            undo=delta(m[15^(1<<j)],m[0]))
    dv=delta(m[15],m[0])
    assert max(abs(sum(o['allocated'][k] for o in out.values())-v) for k,v in dv.items())<1.e-11
    return dict(components=out,delta=dv,raw=m)
def main(b,root,s,src):
    scores=json.loads(bind(s/'score.json',SCORE))
    plans=json.loads(bind(s/'plans.json',PLANS))
    api,w,actors=setup(b,root,s,src)
    from schedule_scoring import worldscores
    from edits import OWN,context,codec
    from experiment import E6 as archive
    laws=dict(learned=OWN,independent=context.load_independent(codec.decode(archive)['nominal_raw'],31))
    answer=dict(score=SCORE,plans=PLANS,source=sha(Path(__file__).read_bytes()),active=False,posthoc=True)
    for name,panel,info in runs(api,w):
        lock=plans['panels'][name]
        assert all(lock[k]==v for k,v in info.items())
        raw=bind(s/(name+'.jsonl.gz'),lock['actions'])
        answer[name]={}
        for arm in ('sparse','B17','Q46','sum','direct147','adam4096_147'):
            vals={k:[] for k in laws}
            seen=Counter()
            counts=Counter()
            levels={k:Counter() for k in CATEGORIES}
            with gzip.GzipFile(fileobj=io.BytesIO(raw),mode='rb') as stream:
                for p,line in zip(panel,stream,strict=True):
                    rows=json.loads(line)
                    t=decode(api,rows['E6'])
                    u=decode(api,rows[arm])
                    splits,mask,policies=factor(api,p,t,u)
                    seen[mask]+=1
                    for path,k in splits.items():
                        counts[CATEGORIES[k]]+=1
                        levels[CATEGORIES[k]][len(path)]+=1
                    for k,law in laws.items():vals[k].append(worldscores(p,law,policies))
            assert seen[0]==N-lock['vs_E6'][arm]
            rec=answer[name][arm]=dict(nodes=counts,by_depth=levels,worlds=seen)
            for k,v in vals.items():
                o=scores[name][k]['per_arm']
                rec[k]=shapley(v,o['E6']['values'],o[arm]['values'])
                print(name,arm,k,[round(n['allocated']['J'],7) for n in rec[k]['components'].values()],flush=True)
    print(dump(s/'first_split.json',answer))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
