"""One-second in-vitro example. Predict events from current with no spike feedback."""
from pathlib import Path
import ctypes as ct
import hashlib,itertools,json,subprocess,sys,tempfile
import urllib.request
import numpy as np
from scipy.interpolate import CubicHermiteSpline
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"debt_put"))
from solution import contract,pair,PANELS

BASE="https://raw.githubusercontent.com/brian-team/brian/da358788a14e3d1d91299d23d7533ee7d229ed86/examples/modelfitting/"
HASH={"current.txt":"a25655b86c346e393ef163638f3ed55643c75c743481f95ebb2865a114710a43",
      "spikes.txt":"87f45dad730e041e397fe783fe76a5808231d6fe26f8c318156763b79fcca7ab"}
N=10000
L=2000
def data(folder):
    import io
    out=[]
    for name,digest in HASH.items():
        raw=(Path(folder)/name).read_bytes() if folder else urllib.request.urlopen(BASE+name,timeout=45).read()
        assert hashlib.sha256(raw).hexdigest()==digest
        out.append(np.loadtxt(io.BytesIO(raw)))
    current,spikes=out
    assert len(current)==N and len(spikes)==19
    return np.ascontiguousarray(current*1e9),np.rint(spikes*1e4).astype(int)

def build():
    with tempfile.TemporaryDirectory() as temp:
        lib=Path(temp)/"events.so"
        subprocess.run(["g++","-std=c++17","-O3","-shared","-fPIC",str(HERE/"events.cc"),"-o",str(lib)],check=True)
        f=ct.CDLL(str(lib)).batch
        arr=np.ctypeslib.ndpointer(np.float64,flags=("C_CONTIGUOUS","ALIGNED"))
        f.argtypes=[arr,ct.c_double,ct.c_double,arr,ct.c_int,arr,ct.c_int,ct.c_int,
                    np.ctypeslib.ndpointer(np.uint8,flags=("C_CONTIGUOUS","ALIGNED"))]
        f.restype=ct.c_int
        return f

def grid(kind):
    if kind=="lif":
        return np.array([(.1/t,r,0,0,0,ref) for t,r,ref in itertools.product(
            np.linspace(10,40,11),np.linspace(1,9,12),np.rint(np.linspace(0,100,8)))])
    g,k={"hx":(.65,.8),"high":(1.8,.8),"two":(.65,.8),"no_put":(0.,.8),
         "no_call":(.65,0.),"leak":(0.,0.)}[kind]
    return np.array([(t,amp,-amp*offset,g,k,0.) for t,amp,offset in itertools.product(
        np.geomspace(.003,.06,11),np.geomspace(1.25,20.,12),np.linspace(-.15,.725,8))])

def simulate(fn,current,model,kind,reset=None,compact=False):
    h,q=contract(**PANELS[model])
    z=np.arange(5121)/1024
    c,p,cx,px=pair(h,q,z,panic=kind=="two")
    tab=CubicHermiteSpline(z,np.stack([c,p],1),np.stack([cx,px],1))
    cfg=np.ascontiguousarray(grid(kind),float)
    if reset:
        amplitude,eps=reset
        cfg=grid("lif")
        cfg[:,2]=eps
        cfg[:,3]=.65*amplitude if kind not in ("no_put","leak") else 0.
        cfg[:,4]=.8*amplitude if kind not in ("no_call","leak") else 0.
    events=np.empty((len(cfg),len(current)),np.uint8)
    assert fn(np.ascontiguousarray(tab.c.transpose(1,0,2)),*tab(.32),current,len(current),
              cfg,len(cfg),3 if compact else 2 if reset else int(kind!="lif"),events)==0
    return events,cfg

def compare(y,hat,tol):
    # Earliest compatible pair. Exchanging two crossed pairs preserves feasibility.
    i=j=tp=0
    delta=[]
    while i<len(y) and j<len(hat):
        if y[i]<hat[j]-tol:i+=1
        elif hat[j]<y[i]-tol:j+=1
        else:
            delta.append(int(hat[j]-y[i]))
            tp+=1
            i+=1
            j+=1
    return [tp,len(y),len(hat),sum(map(abs,delta))]

def foldscore(spikes,e,tol):
    return np.array([compare(spikes[(spikes>=i)&(spikes<i+L)],np.flatnonzero(e[i:i+L])+i,tol)
                     for i in range(0,N,L)])

def metrics(r):
    tp,nt,npred,err=map(int,r)
    return dict(hits=tp,true=nt,pred=npred,F1=2*tp/(nt+npred),mae_ms=err/(10*tp) if tp else None)

def test(spikes,events,cfg):
    m=np.stack([foldscore(spikes,e,40) for e in events])
    train=m.sum(1,keepdims=True)-m
    score=2*train[:,:,0]/(train[:,:,1]+train[:,:,2])
    chosen=score.argmax(0)
    idx=np.arange(5)
    combined=np.concatenate([events[j,L*i:L*(i+1)] for i,j in enumerate(chosen)])
    held=foldscore(spikes,combined,40)
    assert np.array_equal(held,m[chosen,idx])
    return dict(params=cfg[chosen].tolist(),selected=chosen.tolist(),folds=held.tolist(),
                train=score[chosen,idx].tolist(),
                tolerance_ms={str(t):metrics(foldscore(spikes,combined,t*10).sum(0)) for t in (1,2,4,8)})

def main(folder=None):
    fn=build()
    x,y=data(folder)
    out={}
    for h in ("A","B"):
        for kind in ("lif","hx","two","no_call","no_put","leak","high"):
            if h=="B" and kind in ("lif","leak"):continue
            ev,params=simulate(fn,x,h,kind)
            assert len(params)==1056
            out[h+"_"+kind]=test(y,ev,params)
    return out

if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),indent=2,allow_nan=False))
