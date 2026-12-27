"""Hash-pinned native Rust replay. Never reads an input corpus."""
from pathlib import Path
import os,sys,tempfile,subprocess,json,hashlib,struct,contextlib
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
PROFILES={'raw':'143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299',
          'anchored_folded':'0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26'}
PIN='dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28'
START=198
assert __debug__
def pin(x):return hashlib.sha256(x).hexdigest()
def save(file,data):
    raw=(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    path=HERE/file
    assert path.name==file and len(raw)<90000
    if path.exists():assert raw==path.read_bytes(),file
    else:
        with path.open('xb')as f:f.write(raw)
    print(file,len(raw),pin(raw)[:16],flush=True)
def root():return Path(sys.argv[1]).resolve()
def model(label):
    path=root()/'fixtures/hcsn_qvi'/('trained_'+label+'.hcsnq')
    raw=path.read_bytes()
    assert raw[:8]==b'HCSNQ001'and len(raw)==1526 and pin(raw)==PROFILES[label]
    return raw
def front(raw):return np.frombuffer(raw,'<f8',count=76,offset=198).copy()
def replace(raw,body):
    assert body.shape==(76,)and np.all(np.isfinite(body))
    return raw[:198]+np.asarray(body,dtype='<f8').tobytes()+raw[806:]
def short():
    x=np.random.default_rng(50127139).uniform(-.6,.6,(9,5))
    x[0]=[.31,-.43,.17,.59,-.27]
    return [x]
def calibrate():
    return list(np.random.default_rng(170176301).uniform(-.6,.6,(8,8,5)).repeat(10,axis=1))
def check_panel():
    rng=np.random.default_rng(61729343)
    return list(rng.uniform(-1,1,(16,8,5)).repeat(10,axis=1))+list(rng.uniform(-1,1,(16,160,5)))

@contextlib.contextmanager
def build(file):
    source=root()/'src/hcsn_qvi.rs'
    assert pin(source.read_bytes())==PIN
    with tempfile.TemporaryDirectory(dir=HERE)as td:
        exe=Path(td)/'run'
        prefix='#![forbid(unsafe_code)]\n#[allow(dead_code)]\n#[path='+json.dumps(str(source))+']\nmod hcsn_qvi;\n'
        subprocess.run(['rustc','--edition=2024','-O','--crate-name','moments','-','-o',str(exe)],
                   check=True,input=(prefix+(HERE/file).read_text()).encode())
        yield exe
        assert pin(source.read_bytes())==PIN


def encode_panel(panel):
    raw=struct.pack('<I',len(panel))
    for x in panel:
        assert 1<=len(x)<=16384 and x.shape[1]==5 and np.max(abs(x))<=1
        raw+=struct.pack('<I',len(x))+x.astype('<f8').tobytes()
    return raw


def run(exe,raw,panel,method):
    stream=raw+encode_panel(panel)
    obs=subprocess.check_output([str(exe),method],input=stream)
    ar=np.frombuffer(obs,dtype='<f8')
    if method=='moments':
        ns=[len(x)+1 for x in panel]
        assert len(ar)==8*sum(ns)
        return list(np.split(ar.reshape(-1,8),np.cumsum(ns)[:-1]))
    if method=='summary':
        assert len(ar)==len(panel)*28
        return ar.reshape(len(panel),28)
    if method=='states':
        ns=[len(x)for x in panel]
        assert len(ar)==56*sum(ns)
        return list(np.split(ar.reshape(-1,56),np.cumsum(ns)[:-1]))
    raise ValueError(method)
