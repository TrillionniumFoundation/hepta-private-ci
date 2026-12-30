"""Compile signed path means from labelled training utterances only.
Every class used for diagnostics is omitted from its own fivefold prototype bank.
No test data, answers or transcription at inference."""
from pathlib import Path
from collections import Counter,defaultdict,deque
import sys,os,json
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_factor_graph import parse,pin,load,read,check

SCALE=1<<24
ARMS=('observed','row','column','half','signed')


def endpoints(p):
    return [(0,p[:-1]), (1,p[-1])]


def reconstruct(words,p):
    """All shortest alternating chains in the support bipartite graph."""
    a,b=endpoints(p)
    adjacency=defaultdict(list)
    for route in sorted(words):
        i,j=endpoints(route)
        adjacency[i].append((j,route))
        adjacency[j].append((i,route))
    prev=defaultdict(list)
    d={a:0}
    queue=deque([a])
    while queue:
        x=queue.popleft()
        for y,r in adjacency[x]:
            if y not in d:
                d[y]=d[x]+1;queue.append(y)
            if d[y]==d[x]+1:prev[y].append((x,r))
    if b not in d:return ()
    def visit(y):
        if y==a:
            yield ()
        for x,r in prev[y]:
            for path in visit(x):yield path+(r,)
    return tuple(sorted(visit(b)))


def synth(words,p,arm):
    """Coefficients on whole-class means, no access to missing class data."""
    if p in words:return {p:1.}
    if arm=='observed':return {}
    paths=reconstruct(words,p)
    if not paths:return {}
    w=Counter()
    for path in paths:
        M=len(paths)
        if arm=='signed':
            for i,q in enumerate(path):w[q]+=(-1)**i/M
        elif arm=='half':
            w[path[0]]+=.5/M;w[path[-1]]+=.5/M
        elif arm=='row':w[path[0]]+=1/M
        elif arm=='column':w[path[-1]]+=1/M
        else:raise ValueError('arm')
    if arm=='signed':
        terms=Counter()
        for s,c in w.items():
            x,y=endpoints(s);terms[x]+=c;terms[y]-=c
        x,y=endpoints(p);terms[x]-=1;terms[y]+=1
        check(max(map(abs,terms.values()))<1e-10,'telescoping')
    return {k:v for k,v in sorted(w.items()) if abs(v)>1e-12}


def quantize(x):
    x=np.asarray(x,np.float64).ravel()
    check(x.size==1280 and np.isfinite(x).all(),'latent')
    n=np.sqrt(x@x)
    check(n>1e-12,'zero prototype')
    return np.rint(x*(SCALE/n)).astype(np.int64)


def centroid(x,tags):
    items=defaultdict(list)
    for sample,p in zip(x,tags,strict=True):
        items[p].append(sample)
    return {p:np.mean(z,axis=0,dtype=np.float64).ravel() for p,z in items.items()}


def compile_bank(words,means,arm='signed'):
    weights={}
    for p in sorted(words):
        support=synth(set(means),p,arm)
        if not support:continue
        h=sum(c*means[q] for q,c in support.items())
        weights[p]=quantize(h)
    return weights


def infer(x,bank,allowed=None):
    """Integer score on a fixed 1280-vector. Optional frozen eligibility mask."""
    candidates=sorted(k for k in bank if allowed is None or k in allowed)
    if not candidates:return None
    z=quantize(x)
    scores=np.stack([bank[k] for k in candidates])@z
    top=np.where(scores==scores.max())[0]
    return candidates[int(top[0])] if len(top)==1 else None


def matrices(src,sound):
    for p in (sound/'train.npz',src/'film_ear.py',src/'film_predict.py',src/'core_small.py'):pin(p)
    sys.path.insert(0,str(src.resolve()))
    import film_ear as ear
    rows=ear.audio(sound,'train.npz')
    clocks,r,h=ear.embed(rows)
    check(h.shape==r.shape==(288,64,20),'geometry')
    return {'renewal':h,'raw':r}


def build_bank(book,sound,src):
    book,sound,src=map(Path,(book,sound,src))
    exact,rows=parse(book,sound,src)
    h=matrices(src,sound)['renewal']
    return compile_bank(set(exact.values()),centroid(h,[p for _,_,p in rows]))


def holdout(words,rows,g,ids,features):
    """Five deterministic whole-program partitions, defined by the frozen word list."""
    tags=[p for _,_,p in rows]
    fold={p:i%5 for i,p in enumerate(sorted(words))}
    scores=defaultdict(Counter)
    diagnostics=Counter()
    outcomes=defaultdict(dict)
    for f in range(5):
        fit=[i for i,p in enumerate(tags) if fold[p]!=f]
        hidden=[i for i,p in enumerate(tags) if fold[p]==f]
        means=centroid(features[fit],[tags[i] for i in fit])
        known=set(means);missing=words-known
        banks={arm:compile_bank(words,means,arm) for arm in ARMS}
        check(len({tuple(banks[arm]) for arm in ARMS[1:]})==1,'same support')
        possible=set(banks['signed'])-known
        diagnostics['evaluable_hidden_classes']+=len({tags[i] for i in hidden}&possible)
        for i in hidden:
            subject,_,truth=rows[i]
            check(truth not in known,'leaked class')
            x=ids[subject]
            permitted={p for p in words if read(g,x,p)}
            check(truth in permitted,'unreachable labelled source')
            ok=truth in possible
            diagnostics['all_queries']+=1
            diagnostics['reconstructible_queries']+=int(ok)
            for mode,allowed in [('all',words),('oracle_entity',permitted),
                                 ('novel_signal',missing),('both',missing&permitted)]:
                for arm in ARMS:
                    q=infer(features[i],banks[arm],allowed)
                    a=scores[mode+'_'+arm]
                    a['emitted']+=int(q is not None)
                    a['correct']+=int(q==truth)
                    a['wrong']+=int(q is not None and q!=truth)
                    a['unsupported_wrong']+=int(q is not None and not ok)
                    a['correct_if_reconstructible']+=int(ok and q==truth)
                    if mode=='all':outcomes[arm][i]=q==truth
    check(diagnostics['all_queries']==288,'coverage')
    vs={}
    for arm in ('row','column','half'):
        pairs=Counter((outcomes['signed'][i],outcomes[arm][i]) for i in range(len(rows)))
        vs[arm]=dict(gain=pairs[True,False],harm=pairs[False,True])
    return dict(diagnostics=diagnostics,scores=scores,signed_all_vs=vs)

def evaluate(book,sound,voice,src):
    exact,rows=parse(book,sound,src)
    g,words,_,_=load(book/'kb.txt',src/'film_routes.txt',src/'film_graph.py')
    words=set(words)
    names=sorted({x for t in (book/'kb.txt').read_text().splitlines() for x in t.split('|')[::2]})
    ids={s:i for i,s in enumerate(names)}
    tags=[p for x,t,p in rows]
    observed=set(tags)
    missing={}
    for p in sorted(words-observed):
        paths=reconstruct(observed,p)
        missing[p]=dict(chains=len(paths),length=len(paths[0]) if paths else None,
            witness=list(paths[0]) if paths else [],distinct_supports=len(synth(observed,p,'signed')))
    check(set(p for p in missing if missing[p]['chains'])=={'dD','L'},'support')
    # Deterministic, noiseless additive control exercises all usable unseen routes.
    rng=np.random.default_rng(144172)
    rowsynth={v:rng.integers(-99,100,size=1280) for v in sorted({k for p in words for k in endpoints(p)})}
    ideal={p:rowsynth[endpoints(p)[0]]-rowsynth[endpoints(p)[1]] for p in words}
    pure=compile_bank(words,{p:ideal[p] for p in observed})
    for p,weight in pure.items():
        check(np.max(np.abs(weight-quantize(ideal[p])))<=1,'synthetic interpolation')
        check(infer(ideal[p],pure)==p,'synthetic tag')
    features=matrices(src,sound)
    results={}
    for kind,arr in features.items():
        means=centroid(arr,tags)
        diversity={}
        for p in sorted(words-observed):
            paths=reconstruct(observed,p)
            if not paths:continue
            fs=np.stack([quantize(sum((-1)**i*means[q] for i,q in enumerate(path))) for path in paths])
            overlaps=fs@fs.T
            diversity[p]={'min_signed_cosine_ppm':round(int(overlaps.min())*1e6/SCALE**2)}
        recon=Counter()
        for p in sorted(observed):
            reduced={q:v for q,v in means.items() if p!=q}
            weights=synth(reduced,p,'signed')
            if not weights:continue
            recon['possible']+=1
            ref=quantize(means[p])
            for arm in ARMS[1:]:
                basis=synth(reduced,p,arm)
                other=quantize(sum(v*means[q] for q,v in basis.items()))
                recon[arm+'_mean_cosine_sum_ppm']+=round(int(other@ref)*1e6/SCALE**2)
            recon['exact_mean_reconstruction']+=int(np.array_equal(ref,other))
        fit=compile_bank(words,means)
        check(len(fit)==47 and all(np.array_equal(fit[p],quantize(v)) for p,v in means.items()),
              'no overwriting')
        results[kind]=dict(route_folds=holdout(words,rows,g,ids,arr),
            prototype_diagnostic=recon,estimated_missing_dispersion=diversity)
    return dict(observed=len(observed),unsupported=missing,closed_additive=len(pure),
          synthetic_correct=len(pure),scope='internal whole-program folds, training acoustic pool only',
          retained_observed_vectors=len(observed),score_scale=SCALE,representations=results)


if __name__=='__main__':
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
