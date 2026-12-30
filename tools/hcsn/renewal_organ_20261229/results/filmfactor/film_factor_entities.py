"""Exact acoustic aliases in independent entity recordings. No predictions or test."""
from pathlib import Path
from collections import Counter, defaultdict
from hashlib import sha256
import json,sys,os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_factor_graph import parse,pin,load,multi,plan,check

def matrix_id(a):
    # Candidate duplicates are independently rechecked by exact array equality.
    return (a.shape,sha256(a.tobytes('C')).digest())

def profile(book,sound,voice,src):
    for p in (voice/'kb_entity_dict.txt',voice/'kb_entity.npz',src/'film_ear.py',
              src/'film_predict.py',src/'core_small.py'):
        pin(p)
    exact,train=parse(book,sound,src)
    sys.path.insert(0,str(src.resolve()))
    import film_ear as ear
    g,words,_,_=load(book/'kb.txt',src/'film_routes.txt',src/'film_graph.py')
    codex=plan(words)
    names=sorted({x for t in (book/'kb.txt').read_text().splitlines() for x in t.split('|')[::2]})
    ix={x:i for i,x in enumerate(names)}
    labelled={int(i):ix[s] for i,s in (r.split('\t') for r in (voice/'kb_entity_dict.txt').read_text().splitlines())}
    N=len(g)
    check(sorted(labelled)==list(range(N)) and sorted(labelled.values())==list(range(N)),'dictionary')
    seen={p for x,t,p in train}
    progress=Counter()
    def normalize(a):
        x=a.astype('f4')
        idx=np.where(x[:,0]>x[:,0].min()+.16*np.ptp(x[:,0]))[0]
        return ear.sample(a) if len(idx)>=8 else None
    keys=defaultdict(list)
    raw=defaultdict(list)
    with np.load(voice/'kb_entity.npz',allow_pickle=False) as z:
        prefixes={s[:7] for s in z.files}
        check(len(prefixes)==1 and len(z.files)==N,'archive')
        mark=next(iter(prefixes))
        # The storage order is not its class index.
        check(set(z.files)=={mark+str(i) for i in range(N)},'entity numbers')
        for pos,k in enumerate(z.files):
            no=int(k[7:])
            progress['out_of_position']+=int(pos!=no)
            a=z[k]
            check(a.ndim==2 and a.shape[1]==20 and a.dtype==np.float64 and
                  np.isfinite(a).all(),'MFCC')
            raw[matrix_id(a)].append(no)
            v=normalize(a)
            if v is None:
                progress['short']+=1
                continue
            keys[matrix_id(v)].append(no)
        for bins,fn in ((raw,lambda v:v),(keys,normalize)):
            for cells in bins.values():
                if len(cells)>1:
                    sample=fn(z[mark+str(cells[0])])
                    for i in cells[1:]:
                        b=fn(z[mark+str(i)])
                        check(np.array_equal(sample,b) and sample.tobytes()==b.tobytes(),'matrix alias')
    def stats(bins):
        aliases=[members for members in bins.values() if len(members)>1]
        bypath={p:Counter(eligible=0,nonempty=0,losses_over_nonempty=0)
              for p in words}
        flags=Counter()
        threshold=Counter()
        for group in aliases:
            allout=[multi(g,labelled[i],codex) for i in group]
            fingerprints=Counter(tuple(row) for row in allout)
            flags['extra_ids_same_all_49_signatures']+=sum(n-1 for n in fingerprints.values())
            for j,p in enumerate(words):
                pool=Counter(r[j] for r in allout if r[j])
                if not pool:continue
                c=bypath[p]
                c['eligible']+=sum(p[0] in g[labelled[i]] for i in group)
                c['nonempty']+=pool.total()
                loss=pool.total()-max(pool.values())
                c['losses_over_nonempty']+=loss
                flags['nonempty_entities_with_id_ambiguity']+=pool.total() if pool.total()>1 else 0
                flags['forced_id_errors_given_nonempty_and_path']+=pool.total()-1
                if len(pool)>1:
                    c['reject_for_zero_error']+=pool.total()
                    flags['ambiguous_cells']+=1
                    flags['reject_for_zero_error']+=pool.total()
                    threshold[(pool.total(),loss)]+=1
                if len(pool)>1 or pool.total()<len(group):
                    flags['nonempty_rejected_without_nonempty_promise']+=pool.total()
            flags['no_path_given_reject_for_zero_id_errors']+=len(group)
        return dict(diagnostics=flags,ambiguous_profile=[dict(size=a,minimum_errors=b,cells=c)
             for (a,b),c in sorted(threshold.items())],classes=len(bins),collision_groups=len(aliases),aliased_entities=sum(map(len,aliases)),
                    max_multiplicity=max(map(len,bins.values())),
                    forced_id_errors=sum(len(h)-1 for h in aliases),
                    forced_output_errors=sum(v['losses_over_nonempty'] for v in bypath.values()),
                    output_errors_seen=sum(v['losses_over_nonempty'] for p,v in bypath.items() if p in seen),
                    missing_paths={p:v for p,v in bypath.items() if p not in seen})
    return dict(scope='exact byte equality with fixed route and no contextual cues',
                entities=N,raw=stats(raw),trimmed=stats(keys),processing=progress)

if __name__=='__main__':
    print(json.dumps(profile(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
