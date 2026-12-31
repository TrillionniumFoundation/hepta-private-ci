"""Freeze all unlabeled calls first. No scoring functions are imported."""
from pathlib import Path
import sys,hashlib,json,time,os
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_union')]
from integer_mix import Q,check,bank,np,run
from organ import load

N=2048
GRID=((.6,0,0),(.6,8,0),(.7,0,0),(.7,8,0),(.8,0,0),(.8,8,0),(.7,0,.1),(.9,0,.3))
SHIFT=((.625,0,0),(.625,5,0),(.675,0,0),(.675,10,0),(.775,0,0),(.775,12,0),(.675,0,.07),(.85,0,.24))
def episode(seed,modes):
    rng=np.random.Generator(np.random.PCG64(seed))
    source=np.repeat(rng.permutation(8),32)
    p,k,h=np.array(modes)[source].T
    x0=rng.choice(np.array([1,-1],'i1'),size=256)
    jump=np.where(rng.random((256,127))<h[:,None],-1,1).astype('i1')
    signs=np.column_stack((x0,jump)).cumprod(1,dtype='i1')
    signs*=np.where(np.arange(128)[None,:]>=128-k[:,None],-1,1).astype('i1')
    x=signs*np.where(rng.random((256,128))<p[:,None],1,-1).astype('i1')
    return x,signs[:,-1],source.astype('u1'),rng.permutation(256).astype('u1')
def file_sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save_np(p,**data):
    with p.open('xb') as f:np.savez(f,**data)
    return file_sha(p)
def manifest(p,data):
    with p.open('xb') as f:f.write((json.dumps(data,sort_keys=True,indent=1)+'\n').encode())
def evaluate(x,unit):
    n,t,b=x.shape
    check(t==256 and b==128)
    lp=np.empty((n,256,16),'<f8')
    m=np.empty_like(lp)
    h=np.empty((n,256),'<f8'); e=np.empty_like(h)
    for i in range(0,n,32):
        sl=slice(i,i+32)
        xx=x[sl].reshape(-1,128)
        l,v=bank(xx)
        z=unit.decide(xx)
        h[sl]=z['hcsn'].reshape(-1,t)
        e[sl]=z['ewma'].reshape(-1,t)
        lp[sl]=l.reshape(-1,t,16)
        m[sl]=v.reshape(-1,t,16)
        if i%256==0:print('completed block',i,flush=True)
    return lp,m,h,e
def launch(epc,joined,out,commit):
    check(len(commit)==40 and all(c in '0123456789abcdef' for c in commit))
    seed=4800000000000000+int(commit[:6],16)*10000000
    out.mkdir(exist_ok=True)
    names=['grid','shift']
    unit=load(epc,joined)
    receipts={}
    for j,name in enumerate(names):
        start=seed+j*100000
        print('source',name,start,flush=True)
        ref=out/(name+'_metadata.npz')
        modes=[GRID,SHIFT][j]
        x,y,src,perm=[np.stack(z) for z in zip(*(episode(start+i,modes) for i in range(N)))]
        if ref.exists():
            with np.load(ref,allow_pickle=False) as f:
                for k,a in [('x',x),('y',y),('src',src),('perm',perm)]:check(np.array_equal(a,f[k]))
        else:save_np(ref,x=x,y=y,src=src,perm=perm)
        del y,src
        for key in [name]+(['random'] if j==0 else []):
            dst=out/(key+'.npz')
            if dst.exists():
                with np.load(dst,allow_pickle=False) as f:
                    check(int(f['seed'])==start and (f['weights'].sum(2)==Q).all())
                if key==name and j==0:
                    with np.load(dst,allow_pickle=False) as f:args=[f[k] for k in ['lm','m','h','e']]
            else:
                if key==name:args=evaluate(x,unit)
                else:args=[a[np.arange(N)[:,None],perm] for a in args]
                forecasts=run(*args)
                save_np(dst,seed=start,lm=args[0],m=args[1],h=args[2],e=args[3],**forecasts)
                del forecasts
            receipts[key]=dict(start=start,sources=file_sha(ref),outputs=file_sha(dst))
            print(key,receipts[key],flush=True)
        del args,x
    result=dict(protocol='96e1e755865356be6acf119f19cf7aef95238e34',commit=commit,n=N,files=receipts,
                code={k:file_sha(D/k) for k in ['integer_mix.py','forecast.py','score.py']})
    manifest(out/'FREEZE.json',result)
    print('freeze',file_sha(out/'FREEZE.json'),flush=True)
if __name__=='__main__':launch(*map(Path,sys.argv[1:4]),sys.argv[4])
