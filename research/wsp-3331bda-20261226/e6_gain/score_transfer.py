"""Score only the 13 locked policies. Paired resampling units are the public worlds."""
from transfer import *
PLANS='dca03ade2faff02b56765bf0803efe1a84cb28af698113a91810edeffa884fbc'
def decode(api,rows):
    t=tuple(api.Trace(tuple(map(tuple,path)),F(q),F(fee)) for path,q,fee in rows)
    assert all(entry.q in (0,1) and entry.n<=7 for entry in t)
    return t
def local(x):
    a,t=x
    left=.05
    tot=0.
    for u in sorted(t,reverse=True):
        mass=min(t[u],left)
        tot+=mass*u
        left-=mass
        if not left:break
    assert left<1.e-12
    return a[0]-.25*(tot/.05)-.01*a[3]
def delta(a,b):
    return dict(mean=a['mean']-b['mean'],risk=b['CVaR95']-a['CVaR95'],
                calls=b['calls']-a['calls'],J=a['J']-b['J'])
def score(samples,keys,boot):
    from schedule_scoring import aggregate
    raw={}
    obs={}
    result={}
    series={}
    for k in keys:
        part=[entry[k] for entry in samples]
        m,a,bs=aggregate(part,boot if k in ('E6','sparse') else None)
        raw[k]=m
        obs[k]=a
        series[k]=np.array([local(x) for x in part])
        if k=='E6':parent=bs
        if k=='sparse':bp=bs
    for k in keys:
        d=delta(raw[k],raw['E6'])
        x=series[k]-series['E6']
        result[k]=dict(values=raw[k],delta=d,pass_all=all(v>=0 for v in d.values()),
              vs_sparse=delta(raw[k],raw['sparse']),local_delta=float(x.mean()),
              min_local=float(x.min()),max_local=float(x.max()),negative=int(sum(x< -1e-10)),
              positive=int(sum(x>1e-10)),equal=int(sum(abs(x)<=1.e-10)))
    assert np.isfinite(bp).all() and np.isfinite(parent).all() and bp.shape==parent.shape==(1024,)
    return dict(per_arm=result,percentiles=np.quantile(bp-parent,[.025,.5,.975]).tolist(),
        bootstrap=sha((bp-parent).tobytes()))
def main(b,root,s,src):
    plans=json.loads(bind(s/'plans.json',PLANS))
    assert plans['training']==TRAIN and plans['seed']==SEED and not plans['active']
    assert sha(Path('transfer.py').read_bytes())==plans['source']
    api,w,actors=setup(b,root,s,src)
    from schedule_scoring import worldscores
    from edits import OWN,context,codec
    from experiment import E6 as archive
    from collections import defaultdict
    laws=dict(learned=OWN,independent=context.load_independent(codec.decode(archive)['nominal_raw'],31))
    rng=np.random.default_rng(SEED+1)
    boot=rng.multinomial(N,np.full(N,1./N),size=1024)/N
    answer=dict(plans=PLANS,code=sha(Path(__file__).read_bytes()),weights=sha(boot.tobytes()),adopted=False)
    differences=Counter()
    signatures={}
    for name,panel,info in runs(api,w):
        lock=plans['panels'][name]
        assert all(lock[k]==v for k,v in info.items())
        raw=bind(s/(name+'.jsonl.gz'),lock['actions'])
        pieces={k:[] for k in laws}
        seen=Counter()
        action=[]
        with gzip.GzipFile(fileobj=io.BytesIO(raw),mode='rb') as stream:
            for j,(p,line) in enumerate(zip(panel,stream,strict=True)):
                rows=json.loads(line)
                assert set(rows)==set(actors)
                seq={}
                for k,val in rows.items():
                    t=decode(api,val)
                    st,dec,term=api.check(p,t)
                    seen[k]+=len(st)
                    seq[k]=api.singleton(t)
                    # Exclude fees when counting changes in actions between matched panels.
                    word=sha(pack([[path,label] for path,label,_ in val]))
                    if name=='iid':signatures[j,k]=word
                    else:differences[k]+=int(word!=signatures[j,k])
                for k,v in laws.items():pieces[k].append(worldscores(p,v,seq))
        assert seen==lock['states'] and all(len(v)==N for v in pieces.values())
        answer[name]={}
        for k,v in pieces.items():
            o=score(v,list(actors),boot)
            print(name,k,o['per_arm']['sparse']['delta'],o['percentiles'],flush=True)
            answer[name][k]=o
    answer['paired_path_changes']=dict(differences)
    print(dump(s/'score.json',answer))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
