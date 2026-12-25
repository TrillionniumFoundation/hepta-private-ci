import ctypes as ct,hashlib,json,subprocess,tempfile
from pathlib import Path
import numpy as np
from scipy.special import ndtr
BASE=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def setup():
    global library
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)/'lm.so'
        subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off','-fPIC','-shared',str(BASE/'lm.cpp'),'-o',str(out)],check=True)
        library=ct.CDLL(str(out))
    dbl=np.ctypeslib.ndpointer(dtype='f8',flags='C_CONTIGUOUS')
    byte=np.ctypeslib.ndpointer(dtype='u1',flags='C_CONTIGUOUS')
    i=ct.c_int
    library.data.argtypes=[byte,i,byte,i,dbl,byte,dbl]
    library.data.restype=None
    library.inference.argtypes=[i,i,i,dbl,byte,dbl,dbl,dbl,dbl]
    library.inference.restype=None
def load(root):
    ids=json.loads((BASE/'INPUTS.json').read_bytes())
    b={}
    for k in ['train','valid','test']:
        raw=(root/(k+'.txt')).read_bytes()
        assert sha(raw)==ids[k]['sha256']
        b[k]=np.frombuffer(raw,'u1')
    n=len(b['train'])*9//10
    a=b['train'][:n]
    b['cal']=b.pop('train')[n:]
    windows={k:((len(x)-1)//64) for k,x in b.items()}
    query=np.concatenate([np.lib.stride_tricks.sliding_window_view(x,65)[::64].ravel() for k,x in b.items()])
    m=len(query)//65*64
    e=np.empty((m,5));g=np.empty(m,'u1');stats=np.empty(4)
    library.data(a,len(a),query,m,e,g,stats)
    assert np.isfinite(e).all() and e.min()>0 and e.max()<=1
    data={};start=0
    for k,w in windows.items():
        sl=slice(start,start+64*w)
        data[k]=(e[sl],g[sl])
        start+=64*w
    assert start==m
    return data,dict(train_bytes=n,windows=windows,bytes_ignored={k:len(x)-64*windows[k]-1 for k,x in b.items()},count_stat=stats.tolist())
def run(e,g,pi,f,wait,length=64):
    assert len(e)==len(g) and len(e)%length==0 and 1<=length<=64
    scores=np.empty(len(e)//length);stat=np.empty(17)
    library.inference(len(scores),length,int(wait),e,g,pi,f,scores,stat)
    assert np.isfinite(scores).all()
    assert abs(stat[:5].sum()-len(scores)-stat[5:11].sum())<1e-6
    return scores,stat
def hazard(d):
    sig=.25*np.sqrt(.1)
    return ndtr((.1/64-d)/sig)+np.exp(.5*d)*ndtr((-.1/64-d)/sig)
