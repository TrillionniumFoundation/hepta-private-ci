"""Full comparison with isolated workers and materialized outer-fold predictions."""
import argparse,os,subprocess,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent

def worker(root,hh):
    from run import F,itertools,third_level,visible,features,build,context,occupied,routing,np
    inner={}
    for pair in itertools.combinations(range(5),2):
        if hh not in pair:
            continue
        path=root/f'v{pair[0]}{pair[1]}.npy'
        if not path.exists():
            np.save(root/'tmp.npy',third_level(*pair))
            (root/'tmp.npy').replace(path)
        inner[pair]=np.load(path,mmap_mode='r')
    allow=visible()
    mem=build(hh)
    sketch=features(hh)
    for n,(src,h,tr,te) in enumerate(F):
        if h==hh:
            path=root/f'check{n}.npz'
            table,pay,p,peers=context(mem,src,h,tr,te)
            mode,gain=occupied(h,tr,peers,mem,inner)
            out=routing(tr,te,table,pay,p,peers,mode,gain,sketch,allow,True,n)
            np.savez_compressed(root/'next.npz',**out)
            (root/'next.npz').replace(path)
            print(n,flush=True)

def verify(root):
    from run import F,np,summarize,json
    def frames():
        for n,(_,h,_,te) in enumerate(F):
            with np.load(root/f'check{n}.npz') as f:
                yield te,{k:f[k] for k in f.files}
    assert summarize(frames())==json.loads((HERE/'results.json').read_text())
    print('all ok',flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:
        os.environ[key]='1'
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--fold',type=int,choices=range(5))
    ap.add_argument('--work',type=Path)
    a=ap.parse_args()
    if a.fold is not None:
        worker(a.work,a.fold)
    elif a.work:
        verify(a.work)
    else:
        with tempfile.TemporaryDirectory() as td:
            for fold in range(5):
                subprocess.run([sys.executable,'-B',str(HERE/'bounded.py'),'--fold',str(fold),'--work',td],check=True)
            verify(Path(td))
