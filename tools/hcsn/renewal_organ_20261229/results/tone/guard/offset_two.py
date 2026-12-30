"""Two orthogonal rank-two templates per class suffice for the complete half-bin band."""
from pathlib import Path
from hashlib import sha256
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import offset_kernel as k
import numpy as np


def direct():
    f=k.stem.BINS[:,None]+np.array([-.25,.25])[None,:]
    t=np.arange(k.N)-(k.N-1)/2
    a=f[:,:,None]*t*2*np.pi/k.N
    b=np.stack([np.cos(a),np.sin(a)],axis=2)
    return (b*np.sqrt(2/k.N)/np.linalg.norm(b,axis=-1,keepdims=True)).astype('<f8')


def write(path):
    with Path(path).open('xb') as f:np.save(f,direct(),allow_pickle=False)


class Bank:
    def __init__(self,path=ROOT/'two_weights.npy'):
        arr=np.load(path,allow_pickle=False)
        k.need(arr.shape==(8,2,2,k.N) and arr.dtype=='<f8' and
               np.max(np.abs(direct()-arr))<1e-14,'two-template basis')
        self.rows=arr.reshape(32,k.N)
        self.sha256=sha256(Path(path).read_bytes()).hexdigest()

    def detect(self,samples,w):
        k.need(samples.ndim==2 and samples.shape[1]==k.N and len(samples)<=k.stem.MAX_FRAMES,'shape')
        xy=(samples@self.rows.T).reshape(len(samples),8,2,2)
        strengths=np.hypot(xy[:,:,:,0],xy[:,:,:,1]).max(axis=2)
        first=strengths.argmax(axis=1)
        strongest=strengths.max(axis=1)
        next_score=np.partition(strengths,-2,axis=1)[:,-2]
        minimum,ratio,margin=w.thresholds
        ok=((strongest>=minimum)&(strongest**2>=ratio*2*np.mean(samples**2,axis=1))
            &(strongest-next_score>=margin))
        return np.where(ok,first,-1).tolist()


def analyze(raw,w,engine,bank,hold=0):
    return k.analyze(raw,w,engine,bank,hold)
