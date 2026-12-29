"""Compile all 256-way physical key responses into monotone Q48 cumulative rows."""
from pathlib import Path
import sys,os,json,argparse,tempfile
for env in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[env]='1'
import numpy as np
THIS=Path(__file__).resolve().parent
sys.path.insert(0,str(THIS.parent/'causal_lag_20261229'))
from field import parent,SIZES,Native,check,sha,digest
from english import Field
Q=1<<48
FREE=Q-256
RANK=np.arange(1,257,dtype='<u8')


def build(size,op,path):
    f,probs,_,identity=parent(size,op)
    cdf=np.cumsum(probs.astype('d'),axis=1)
    check(np.max(abs(cdf[:,-1]-1.))<1e-12,'normalization')
    cdf[:,-1]=1.
    u=np.ascontiguousarray(np.floor(cdf*FREE),dtype='<u8')+RANK
    check((u[:,1:]>u[:,:-1]).all() and (u[:,-1]==Q).all(),'strict cdf')
    if path is not None:
        with path.open('xb') as f:
            np.save(f,u,allow_pickle=False)
        check(digest(u)==digest(np.load(path,allow_pickle=False)),'round trip')
    weights=np.diff(u.astype('i8'),axis=1,prepend=0)
    return dict(size=size,identity=identity,rows=len(u),bytes=u.nbytes,sha256=digest(u),
                max_probability_error=float(np.max(abs(weights/Q-probs))),minimum=int(weights.min()))


def verify(size,table):
    pin=json.loads((THIS/'TABLES.json').read_bytes())['profiles'][size]
    check(pin['size']==size and table.shape==(pin['rows'],256) and table.dtype==np.dtype('<u8')
          and table.nbytes==pin['bytes'] and table.flags.c_contiguous and digest(table)==pin['sha256'],'profile')
    table.flags.writeable=False
    return Field(len(table)),table


def load_table(folder,size):
    return verify(size,np.load(folder/(size+'.npy'),allow_pickle=False))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp)
        profiles={}
        for size in SIZES:
            profiles[size]=build(size,op,a.out/(size+'.npy'))
            print(profiles[size],file=sys.stderr,flush=True)
        print(json.dumps(dict(profiles=profiles,hia=op.report),indent=2))
