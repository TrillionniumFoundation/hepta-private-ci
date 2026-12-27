"""Hash-pinned public fit-only HCSNQ001 replay. Never writes weights or examples."""
from pathlib import Path
import contextlib,hashlib,itertools,json,os,struct,subprocess,sys,tempfile
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np

assert __debug__
HERE=Path(__file__).resolve().parent
TAGS=('raw','anchored_folded')
PIN_ORIG=('143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299',
          '0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26')
PIN_FIT='02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b'
PIN_META='1c9217aed62aaa08e2cdc043d9479123a3e36f30f2158b82afd3f4822c1053a5'
PIN_SRC='dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28'
N=5999
STEP=1/32
def sha(b):return hashlib.sha256(b).hexdigest()
def root():return Path(sys.argv[1]).resolve()
def base():return root()/'codex-rs/hepta-neuron'
def check(p,expected):
    data=p.read_bytes()
    assert sha(data)==expected
    return data
def save(file,value):
    data=(json.dumps(value,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    p=HERE/file
    assert p.name==file and len(data)<90000
    if p.exists():assert p.read_bytes()==data
    else:
        with p.open('xb')as f:f.write(data)
    print(file,len(data),sha(data),flush=True)
def metadata():
    m=json.loads(check(root()/'second/train.json',PIN_META))
    assert m['n']==N and m['inputs'][0]==PIN_FIT
    return m['arms']
def params(raw):return np.frombuffer(raw,'<f8',166,198).copy()
def readout(raw):return params(raw)[76:].reshape(9,10)
def replace(raw,w):
    assert w.shape==(166,) and np.isfinite(w).all()
    return raw[:198]+w.astype('<f8').tobytes()
def pair(i):
    original=check(base()/'fixtures/hcsn_qvi'/('trained_'+TAGS[i]+'.hcsnq'),PIN_ORIG[i])
    key=str(i)+'_newton'
    other=check(root()/'second'/(key+'.hcsnq'),metadata()[key]['digest'])
    assert len(original)==len(other)==1526 and original[:8]==b'HCSNQ001'
    assert original[:806]==other[:806] and original[806:]!=other[806:]
    return {'original':original,'newton':other}

def split():
    b=check(root()/'held/fit_inputs.bin',PIN_FIT)
    assert len(b)==20+N*161 and b[:20]==b'HCSNI01\0'+struct.pack('>III',N,8,10)
    x=np.frombuffer(b,'V160',N,20)
    mask=np.array([hashlib.sha256(b'hcsn-health-72191\0'+u.tobytes()).digest()[0]<32 for u in x])
    return b,mask
def sample(on_probe):
    b,m=split()
    idx=np.where(m==on_probe)[0]
    labels=np.array([b[20+N*160+int(i)]for i in idx])
    assert labels.max()<10
    x=np.frombuffer(b,'<f4',N*40,20).reshape(N,40)[idx]
    assert np.isfinite(x).all()
    return x,labels,sha(idx.astype('<u4').tobytes())

@contextlib.contextmanager
def build():
    path=base()/'src/hcsn_qvi.rs'
    check(path,PIN_SRC)
    src='#![forbid(unsafe_code)]\n#[allow(dead_code)]\n#[path='+json.dumps(str(path))+']\nmod hcsn_qvi;\n'
    with tempfile.TemporaryDirectory(dir=HERE)as d:
        exe=Path(d)/'run'
        subprocess.run(['rustc','--edition=2024','-O','--crate-name','health','-','-o',str(exe)],
                       input=(src+(HERE/'probe.rs').read_text()).encode(),check=True)
        yield exe
    check(path,PIN_SRC)

def run(exe,model,x,mode='base'):
    raw=model+struct.pack('<I',len(x))+x.astype('<f4').tobytes()
    data=subprocess.check_output([str(exe),mode],input=raw)
    a=np.frombuffer(data,'<f8').reshape(len(x),-1)
    assert a.shape==(len(x),28) and np.isfinite(a).all()
    assert a[:,26].max()<1e-9 and a[:,27].min()>=0
    assert np.array_equal(logits(a[:,:8],readout(model)),a[:,8:18])
    return a

def logits(x,W):
    z=np.broadcast_to(W[-1],(len(x),10)).copy()
    for j in range(8):z+=x[:,j,None]*W[j]
    return z
def losses(z,y):
    t=z-z.max(-1,keepdims=True)
    return np.log(np.exp(t).sum(-1))-t[...,np.arange(len(y)),y]
def score(z,y):
    return dict(ce=float(losses(z,y).mean()),hits=int(np.sum(z.argmax(1)==y)))
def delta(z,base,y):
    a=z.argmax(1);b=base.argmax(1)
    d=losses(z,y)-losses(base,y)
    return dict(**score(z,y),win=int(sum((a==y)&(b!=y))),loss=int(sum((a!=y)&(b==y))),
                dce=float(d.mean()),changed=int(sum(a!=b)),improved_ce=int(sum(d<0)),
                dce_sd=float(d.std(ddof=1)))

def arm_codes(c,family):
    return (list(range(52+4*c,56+4*c)) if family=='cross'
            else [36+2*c,37+2*c,48+c,24+c])
def edit(source,family,choices):
    assert family in ('cross','local') and len(choices)==4
    w=params(source)
    for c,n in enumerate(choices):
        if n:
            assert 1<=n<=8
            w[arm_codes(c,family)[(n-1)//2]]+=(STEP if n%2 else -STEP)
    return replace(source,w)
def commit_hashes():
    return {p:sha((HERE/p).read_bytes())for p in ['PROTOCOL.md','common.py','probe.rs','select_edits.py']}
