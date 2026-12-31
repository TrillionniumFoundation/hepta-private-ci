"""Prequential gate, cold reference and six undisclosed streams. Score in another process."""
from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from reset import np,infer,check
from integer_mix import HEADS
from forecast import GRID,SHIFT,N,save_np,manifest,load,file_sha,episode,evaluate
def fresh(seed):
    g=np.random.Generator(np.random.PCG64(seed))
    modes=g.integers(0,16,256)
    p,k,h=np.array(HEADS)[modes].T
    first=g.choice(np.array([1,-1],'i1'),size=256)
    jumps=np.where(g.random((256,127))<h[:,None],-1,1).astype('i1')
    states=np.column_stack([first,jumps]).cumprod(axis=1,dtype='i1')
    states[np.arange(128)[None,:]>=128-k[:,None]]*=-1
    obs=states*np.where(g.random((256,128))<p[:,None],1,-1).astype('i1')
    return obs,states[:,-1],modes.astype('u1'),np.arange(256,dtype='u1')
def generate(first,n):
    for ix,k in enumerate('ABD'):
        def one(i):
            seed=first+100000*ix+i
            if k=='D':return fresh(seed)
            return episode(seed,GRID if k=='A' else SHIFT)
        yield k,[np.stack(z) for z in zip(*(one(i) for i in range(n)))]
def gate(args):
    l,m,h,e=args
    r=infer(*args)
    a,b,g=r['combined'],r['cold'],r['prior']
    # log((1-g) + g P/U). Computed after observing the current history.
    increments=np.logaddexp(np.log1p(-g),np.log(g)+r['log_ratio'])
    logm=increments.cumsum(axis=1)
    proof=logm>=np.log(100.)
    local=r['posterior']>=.5
    use=proof&local
    chosen=np.where(use,a,b)
    def vote(x):return np.where(x>0,1,-1).astype('i1')
    def alt(x,fb):return vote(np.where(abs(x)<.125,fb,x))
    output={'selected':alt(chosen,h),'no_fallback':vote(chosen),'selected_ewma':alt(chosen,e),
            'cumulative':alt(np.where(proof,a,b),h),'local':alt(np.where(local,a,b),h),'pst4':vote(h),
            'soft':r['primary'],'mask':use,'cross':proof,'s':logm,'ratio':r['log_ratio'],'post':r['posterior'],
            'prior':g,'combined':a,'cold_score':b,'response':h,'slow':e}
    for k in ['persistent','unconditional','previous','hard','bare','cold_bare','persistent_bare','ewma']:
        output[k]=r[k]
    return output
def mixed(a,b):
    return [np.concatenate([p[:,:128],q[:,128:]],axis=1) for p,q in zip(a,b,strict=True)]
def launch(epc,joined,out,commit,n=N):
    check(len(commit)==40 and all(c in '0123456789abcdef' for c in commit))
    first=5100000000000000+int(commit[:6],16)*10000000
    out.mkdir(exist_ok=False)
    files={};unit=load(epc,joined)
    def put(k,args):
        p=out/(k+'.npz')
        files[p.name]=save_np(p,**gate(args))
        if k in 'ABD':
            path=out/(k+'_evidence.npz')
            files[path.name]=save_np(path,lm=args[0],m=args[1],h=args[2])
        print(k,files[p.name],flush=True)
    for k,(x,y,mode,perm) in generate(first,n):
        p=out/(k+'_meta.npz')
        files[p.name]=save_np(p,x=x,y=y,mode=mode,permutation=perm)
        del y,mode
        args=evaluate(x,unit)
        put(k,args)
        if k=='A':
            base=args
            put('C',[a[np.arange(n)[:,None],perm] for a in args])
        if k=='D':
            put('E',mixed(base,args))
            put('F',mixed(args,base))
        del args
    seal=dict(commit=commit,first=first,n=n,files=files,
              code={k:file_sha(D/k) for k in ['reset.py','trial.py','metric.py']})
    manifest(out/'FREEZE.json',seal)
    print('sealed',file_sha(out/'FREEZE.json'),flush=True)
if __name__=='__main__':launch(*map(Path,sys.argv[1:4]),sys.argv[4])
