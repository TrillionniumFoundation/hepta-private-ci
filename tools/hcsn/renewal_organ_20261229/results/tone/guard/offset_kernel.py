"""Optional extension to the locked tone_stem module. Does not replace its detector."""
from hashlib import sha256
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import tone_stem as stem
import numpy as np

N=stem.N
need=stem.need


def direct_basis():
    t=(np.arange(N)-(N-1)/2)*(2*np.pi/N)
    f=stem.BINS[:,None]+np.arange(-4,5)[None,:]/8
    angle=f[:,:,None]*t
    # Even/odd samples around the frame center make the rows orthogonal.
    raw=np.stack([np.cos(angle),np.sin(angle)],axis=2)
    return (raw*np.sqrt(2/N)/np.linalg.norm(raw,axis=-1,keepdims=True)).astype('<f8')


def write(path):
    with Path(path).open('xb') as f:np.save(f,direct_basis(),allow_pickle=False)


class Bank:
    def __init__(self,path=HERE/'offset_weights.npy'):
        values=np.load(path,allow_pickle=False)
        need(values.shape==(8,9,2,512) and values.dtype=='<f8' and
             np.max(np.abs(values-direct_basis()))<1e-14,'projection bank')
        self.rows=values.reshape(144,N)
        self.sha256=sha256(Path(path).read_bytes()).hexdigest()

    def detect(self,samples,w):
        need(samples.ndim==2 and samples.shape[1]==N and len(samples)<=stem.MAX_FRAMES,'frames')
        values=(samples@self.rows.T).reshape(len(samples),8,9,2)
        amplitudes=np.hypot(values[:,:,:,0],values[:,:,:,1]).max(axis=2)
        p=amplitudes.argmax(axis=1)
        top=np.take_along_axis(amplitudes,p[:,None],axis=1)[:,0]
        second=np.partition(amplitudes,-2,axis=1)[:,-2]
        floor,ratio,margin=w.thresholds
        ok=(top>=floor)&(top**2>=ratio*2*np.mean(samples**2,axis=1))&(top-second>=margin)
        return np.where(ok,p,-1).tolist()


def read(codes,w,engine,hold):
    """Optional one-candidate delay. Every observed frame enters the HIA cell once."""
    need(hold in (0,1,2),'hold')
    cell=stem.EventCell(engine,w)
    pending=None
    for p in codes:
        if pending is not None:
            if p==pending:
                cell.close_group()
                cell.feed(pending)
                cell.feed(p)
                pending=None
                continue
            cell.feed(pending)
            pending=None
        votes=cell.y[:8]
        if hold and p>=0 and sum(votes) and votes.index(max(votes))!=p:
            if hold==1:
                cell.close_group()
            else:
                pending=p
                continue
        cell.feed(p)
    if pending is not None:cell.feed(pending)
    need(cell.frames==len(codes),'frame count')
    return cell.finish()


def analyze(raw,w,engine,bank,hold=2):
    samples=stem.read_wave(raw)
    codes=stem.detect(samples,w) if bank is None else bank.detect(samples,w)
    calls=engine.calls
    try:
        word=read(codes,w,engine,hold)
    except stem.Reject as e:
        return dict(accepted=False,reason=str(e),hia_calls=engine.calls-calls)
    result=stem.relations(engine,w,word)
    return dict(accepted=True,packet_q24=word,events=stem.unpack(word),relations=result,
                hia_calls=engine.calls-calls)
