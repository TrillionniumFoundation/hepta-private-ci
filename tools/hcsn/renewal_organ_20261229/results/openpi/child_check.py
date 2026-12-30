"""Independent CPU replay of the added readout rows on the original numerical slice."""
from pathlib import Path
import os,sys,json,hashlib,tempfile
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
PINS={"core_small.py":"571a0e8c50446892df68325a2208d1962fdec2da653b3ee0d224990dd7985da1","mq_synapse.py":"0fdc9e515acfd043ab09ac510059df23e4ae96313dab3024bc6594626d32ff41","lexical_projection.py":"5c872e5d1f6f06c1833d7c86643119f57069f8d63872214ec958cc9b80e608dc"}
WEIGHTS='c1b6af9eec3fb5481b22e66f594b0da030ee5d462a9ee516ae73087e7a17c6ec'
def check(x):
    if not x:raise ArithmeticError('mismatch')
def sha(b):return hashlib.sha256(b).hexdigest()
def run(folder,params):
    raw=params.read_bytes()
    check(sha(raw)==WEIGHTS)
    x=json.loads(raw)
    with tempfile.TemporaryDirectory(dir='.') as root:
        for f,h in PINS.items():
            b=(folder/f).read_bytes()
            check(sha(b)==h)
            (Path(root)/f).write_bytes(b)
        sys.path.insert(0,str(Path(root).resolve()))
        import numpy as np
        import mq_synapse as syn
        from core_small import step
        from lexical_projection import masks
        table={}
        for d,w in [(24,1024),(30,2048),(38,2560)]:
            z=syn.seq(masks())*np.float32(w**.5/8)
            roles=syn.rows(w,d)
            z/=np.sqrt((z*z).sum(-1,keepdims=True)/w+np.float32(1e-6))
            def drive(k):return z@roles[k+'.weight'][:,:32].T+roles[k+'.bias']
            A=drive('drive')
            check(drive('gate').min()>100)
            b=r=np.full((4096,41),.5,dtype='<f4')
            for i in range(5):b,r=step(b,r,A[:,i])
            u=np.full_like(b,.5)
            reset,_=step(u,u,A[:,-1])
            scores={}
            for name,c in x['weights'].items():
                f=np.asarray(x['projection'][str(d)][name],dtype='<f4')
                check(f.shape==(41,) and np.isfinite(f).all())
                def read(b):return 6*(b-.375)@f*np.float32(d**-.5)
                target=((np.arange(4096)[:,None]>>np.arange(12))&1)@np.array(c)
                y=read(b);off=read(reset)
                got=np.rint(y).astype('i8')
                identity=sha(json.dumps(got.tolist(),separators=(',',':')).encode())
                check(identity==x['verification'][str(d)]['fields'][name]['identity'])
                peak=float(np.max(abs(y-target)));erased=float(np.max(abs(off)))
                check(np.all(got==target) and peak<.25 and erased<.25)
                scores[name]=dict(peak=peak,erased=erased,identity=identity,nonzero=int((got!=0).sum()))
            table[str(d)]=scores
        return dict(units=41,ticks=5,codes=4096,numpy=np.__version__,slices=table,weights=WEIGHTS)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
