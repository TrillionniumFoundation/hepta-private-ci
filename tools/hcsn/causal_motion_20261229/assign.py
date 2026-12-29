"""Compile motion weights before accessing any image data. CPU only."""
import hashlib,json,sys,tempfile,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
STEM=ROOT.with_name("causal_stem_20261229")
sys.path.insert(0,str(STEM))
from stem import Stem,check
from native import Native
from protected import edit
SIZES=['0.1B','0.5B','1B']


def sha(b):
    return hashlib.sha256(b).hexdigest()


def get_stem(size):
    p=STEM/'results'/size
    st=Stem.load(p/'weights.npz')
    manifest=json.loads((p/'manifest.json').read_bytes())
    check(st.materialize()==manifest,'before')
    return st,manifest


def key(st,pulses,native):
    n=len(pulses)
    h,_=st.run(np.concatenate([pulses,-pulses]),native=native)
    return np.float32(.5)*(h[:n]-h[n:])


def compiler(size):
    st,manifest=get_stem(size)
    before=sha(st.head.tobytes())
    pulses=np.zeros((32,3,32),np.float32)
    pulses[:,0]=np.eye(32,dtype=np.float32)*.5
    with tempfile.TemporaryDirectory() as td:
        native=Native(td)
        h=key(st,pulses,native)
        expected=64*3*st.d*st.layers
        check(native.report['pairs']==expected,'probe coverage')
    H=h.reshape(-1,st.d+1)
    Y=(np.eye(32)[:,None,:]*np.asarray([.25,1/6,1/12])[None,:,None]).reshape(-1,32)
    W,stats=edit(np.zeros((32,st.d+1),np.float32),H,Y,np.empty((0,st.d+1),np.float32),max_norm=256.)
    check(st.materialize()==manifest and sha(st.head.tobytes())==before,'original changed')
    check(np.all(W[:,-1]==0),'constant channel')
    data=W.astype('<f4').tobytes()
    report=dict(size=size,source_sha256=manifest['sha256'],roles_sha256=before,
                weights_sha256=sha(data),shape=list(W.shape),values=W.size,bytes=len(data),
                basis_sha256=sha(H.astype('<f4').tobytes()),native=native.report,edit=stats)
    return report,data


def pin(file,raw,write):
    f=ROOT/file
    if write:
        with f.open('xb') as out:out.write(raw)
    check(f.read_bytes()==raw,'mismatch '+file)


def run(write):
    check(np.__version__=='2.3.5','numeric profile')
    out={}
    for name in SIZES:
        record,b=compiler(name)
        pin('motion_'+name+'.f32',b,write)
        print(name,record['values'],record['edit']['stored_norm'],record['edit']['fp32_replay'],flush=True)
        out[name]=record
    pin('COMPILE.json',(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+'\n').encode(),write)


if __name__=='__main__':run(sys.argv[1:]==['--new'])
