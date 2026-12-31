"""Panel scoring and long-double independent checks of the evidence gate."""
import sys,math,json
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trial import check,file_sha,manifest,np,N
def check_threshold(r):
    post=r['post']
    ld=np.longdouble
    g=np.full(len(post),.1,dtype=ld)
    logm=np.zeros(len(post),dtype=ld)
    worst=worstg=0.
    log100=np.log(ld(100))
    for j in range(256):
        odds=np.exp(r['ratio'][:,j].astype(ld))
        norm=1-g+g*odds
        updated=g*odds/norm
        logm+=np.log(norm)
        check(np.array_equal(logm>=log100,r['cross'][:,j]))
        check(np.array_equal((logm>=log100)&(updated>=.5),r['mask'][:,j]))
        worst=max(worst,float(abs(logm-r['s'][:,j]).max()))
        worstg=max(worstg,float(abs(updated-post[:,j]).max()))
        g=ld(1)/128+ld(63)/64*updated
    return dict(min_log=float(np.min(abs(r['s']-np.log(100)))),min_post=float(np.min(abs(post-.5))),
            max_delta=worst,max_post_delta=worstg)
def stats(pred,other):
    d=pred.astype('i1')-other.astype('i1')
    a=d.mean(1)
    var=a.var(ddof=1)
    n=len(a)
    u=math.log(160)
    floor=a.mean()-math.sqrt(2*var*u/n)-14*u/(3*(n-1))
    return dict(n=int(d.size),gain=int((d>0).sum()),loss=int((d<0).sum()),delta=float(a.mean()),
            positive=int((a>0).sum()),negative=int((a<0).sum()),lower=float(floor))
def grade(r,y,arm):
    summary=check_threshold(r)
    on=r['mask']
    first=np.argmax(on,1)[on.any(1)]+1
    ok={k:v==y for k,v in r.items() if v.dtype==np.int8}
    system=ok['selected']
    summary.update(ever=int(on.any(1).sum()),over=int(r['cross'].any(1).sum()),uses=int(on.sum()),
        rollbacks=int((on[:,:-1]&~on[:,1:]).sum()),count=int(y.size),
        first=np.percentile(first,[0,10,50,90,100]).tolist() if len(first) else [],
        arms={k:int(z.sum()) for k,z in ok.items()},
        paired={k:stats(system,z) for k,z in ok.items() if k!='selected'})
    def part(s):return {k:int(z[:,s].sum()) for k,z in ok.items()}
    if arm in ('A','B'):
        summary['boundaries']={'first':part(slice(0,256,32)),'end':part(np.arange(256)%32>=16)}
    if arm in ('E','F'):
        summary['switch']={str(a)+'_'+str(b):part(slice(a,b)) for a,b in
                        [(0,128),(128,256),(128,136),(136,160),(160,256)]}
    return summary
def score(out,n=N):
    seal=json.loads((out/'FREEZE.json').read_bytes())
    check(seal['n']==n and all(file_sha(out/k)==t for k,t in seal['files'].items()))
    check(all(file_sha(D/k)==t for k,t in seal['code'].items()))
    results={};ys={}
    for k in 'ABD':
        with np.load(out/(k+'_meta.npz'),allow_pickle=False) as f:
            ys[k]=f['y']
            if k=='A':ys['C']=f['y'][np.arange(n)[:,None],f['permutation']]
    for k,a,b in [('E','A','D'),('F','D','A')]:ys[k]=np.column_stack([ys[a][:,:128],ys[b][:,128:]])
    for k in 'ABCDEF':
        with np.load(out/(k+'.npz'),allow_pickle=False) as f:
            r={name:f[name] for name in f.files}
        results[k]=t=grade(r,ys[k],k)
        print(k,t['ever'],t['over'],t['paired']['unconditional'],flush=True)
    limits=dict(A=.05,B=.04,C=-.0125,D=-.0125)
    for name in ['pst4','unconditional','cold_bare']:
        check(results['A']['arms'][name]==results['C']['arms'][name])
        check(sum(results[k]['arms'][name] for k in 'AD')==sum(results[k]['arms'][name] for k in 'EF'))
    results['accept']={k:bool(results[k]['paired']['unconditional']['lower']>=v) for k,v in limits.items()}
    results['gate']=all(results['accept'].values())
    results['seal']=file_sha(out/'FREEZE.json')
    manifest(out/'RESULTS.json',results)
if __name__=='__main__':score(Path(sys.argv[1]))
