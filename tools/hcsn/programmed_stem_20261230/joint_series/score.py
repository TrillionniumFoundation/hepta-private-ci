"""Read frozen forecasts. Pair by stream. Do not issue or edit any deployment model."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from forecast import file_sha,manifest,GRID,SHIFT,N,Q,check,np
from integer_mix import single
def diagnostics(lm,w,tables):
    n,t,k=lm.shape
    check((w.sum(2)==Q).all() and (w>=Q//512).all())
    best=lm.reshape(n,8,32,k).sum(2).max(2).sum(1)
    path_bound=np.log(16)-248*np.log(497/512)-7*np.log(1/512)
    eps=512/Q
    fp=-t*np.log1p(-eps)
    z=tables['primary']
    exact=tables['exact']
    check(np.max(abs(z-exact))<fp and np.max(z+best)<path_bound+fp)
    return dict(log_losses={k:float(v.mean()) for k,v in tables.items()},
        quantized_max_abs=float(np.max(abs(z-exact))),quantized_bound=float(fp),
        path_regret_max=float(np.max(z+best)),path_bound=float(path_bound+fp),
        min_coefficient=int(w.min()),max_coefficient=int(w.max()),
        changed=int((w[:,1:]!=w[:,:-1]).sum()),no_change=int((w[:,1:]==w[:,:-1]).all(2).sum()))

def compare(z,base,full=False):
    change=z.astype('i1')-base.astype('i1')
    d=change.mean(1)
    v=d.var(ddof=1)
    n=len(d)
    r=dict(gain=int((change>0).sum()),loss=int((change<0).sum()),mean=float(d.mean()),
        sd_mean=float(np.sqrt(v/n)),up=int((d>0).sum()),down=int((d<0).sum()))
    if full:
        u=np.log(2/.025)
        lower=d.mean()-np.sqrt(2*v*u/n)-14*u/(3*(n-1))
        rng=np.random.default_rng(7103400)
        samples=np.concatenate([d[rng.integers(0,n,(125,n))].mean(1) for _ in range(80)])
        r.update(lower=float(lower),bootstrap99=np.quantile(samples,[.005,.995]).tolist())
    return r
def oracle(x,src,modes):
    result=np.zeros_like(src,dtype='i1')
    for j,case in enumerate(modes):
        mask=src==j
        a,b=single(x[mask],*case)
        result[mask]=np.where(a>b,1,-1)
    check((result!=0).all())
    return result
def grade(out,freeze,name):
    source='grid' if name=='random' else name
    p=out/(source+'_metadata.npz')
    q=out/(name+'.npz')
    info=freeze['files'][name]
    check(file_sha(p)==info['sources'] and file_sha(q)==info['outputs'])
    with np.load(p,allow_pickle=False) as f:
        x,y,src,perm=[f[k] for k in ['x','y','src','perm']]
        if name=='random':x,y,src=[v[np.arange(N)[:,None],perm] for v in (x,y,src)]
    with np.load(q,allow_pickle=False) as f:
        check(int(f['seed'])==info['start'])
        stats=diagnostics(f['lm'],f['weights'],{k[5:]:f[k] for k in f if k.startswith('loss_')})
        obs={k:f[k] for k in ['primary','cold','bare','ewma','no_share','skip','pst4','ewma_only','cold_bare']}
        check(np.array_equal(abs(f['pred'])<.125,f['fall']))
        stats['fallback']=int(f['fall'].sum())
    obs['oracle']=oracle(x,src,GRID if source=='grid' else SHIFT)
    check(y.shape==(N,256) and all(a.shape==y.shape and np.isin(a,[-1,1]).all() for a in list(obs.values())+[y]))
    hit={k:a==y for k,a in obs.items()}
    total=y.size
    primary=hit['primary']
    stats.update(n=total,correct={k:int(a.sum()) for k,a in hit.items()},
        primary_vs={k:compare(primary,z,k=='cold') for k,z in hit.items() if k!='primary'},
        cohort={},front={},reversed_semantics=int(total-primary.sum()))
    for j in range(8):
        mask=src==j
        stats['cohort'][str(j)]=dict(n=int(mask.sum()),correct={k:int(z[mask].sum()) for k,z in hit.items()})
    for k,s in [('first',0),('initial',slice(0,8)),('late',slice(16,32))]:
        stats['front'][k]={q:int(a.reshape(N,8,32)[:,:,s].sum()) for q,a in hit.items()}
    return stats
def score(out):
    f=json.loads((out/'FREEZE.json').read_bytes())
    check(f['n']==N and all(file_sha(D/name)==v for name,v in f['code'].items()))
    result={'seal':file_sha(out/'FREEZE.json')}
    for name in ['grid','shift','random']:
        result[name]=grade(out,f,name)
        print(name,result[name]['correct'],result[name]['primary_vs']['cold'],flush=True)
    for k in ['cold','cold_bare','pst4','ewma_only','oracle']:
        check(result['grid']['correct'][k]==result['random']['correct'][k])
    result['gate']=all(result[k]['primary_vs']['cold']['lower']>0 for k in ['grid','shift'])
    manifest(out/'RESULTS.json',result)
if __name__=='__main__':score(Path(sys.argv[1]))
