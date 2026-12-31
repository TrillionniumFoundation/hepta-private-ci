"""An exception slot read from the physical image, selected by one observable verb flag."""
import os,sys,json
from pathlib import Path
for option in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[option]='1'
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
C=E/'confluence'
sys.path.insert(0,str(C))
import panels as frozen
from reader import Readout,DecimalRead,h,OPS
d=frozen.d
pf=d.pf
BASE='ddf21b373863cae1dde0688dd273f052e8d5e1f7373b415020ce466589af0484'
SLOT=(5,5)
EXTRA=(20,3,5)
GAIN='added|gained|received|collected|joined|earned|found|bought|won|got|purchased|brought|increased|saved'
def need(ok):
    if not ok:raise ValueError('invalid role or response image')

def bit(text):
    body,_=pf.f.split(pf.f.norm(text))
    return pf.f.has(body,GAIN)

def load(folder):
    p=Readout((folder/'child.u8').read_bytes(),BASE)
    audit=json.loads((D/'PHYSICAL.json').read_bytes())
    patch=audit['patch']
    need(patch['base']==BASE and audit['flips']==1 and tuple(patch['address'])==EXTRA)
    # Rebuild a lossless delta-coded response image. No text or answer enters the patch.
    data=p.array.copy()
    data[20,389]=audit['returned_bit']
    r=Readout(data.tobytes(),patch['target'])
    need(np.array_equal(p.decisions,r.decisions))
    return r

class Dispatch:
    def __init__(self,model,mode):
        need(mode in ('split','constant','algebra','old','always'))
        self.mode=mode
        self.model=model
        self.hit=False
    def __getitem__(self,key):
        if key!=SLOT or self.mode=='old':
            return int(self.model.decisions[key])
        if self.mode=='constant':
            return 2
        if self.mode=='algebra':
            return 2 if self.hit else int(self.model.decisions[key])
        if self.hit or self.mode=='always':
            b=self.model.read(*EXTRA)
            need(b[:5].sum()==1 and not b[5:].any())
            return int(b[:5].argmax())
        return int(self.model.decisions[key])

def run(model,texts,mode='split'):
    need(all(type(t) is str and 0<len(t)<=20000 for t in texts))
    source=Dispatch(model,mode)
    parser=pf.old.Roles()
    cell=DecimalRead(model)
    cache={}
    entries=[]
    for t in texts:
        source.hit=bit(t)
        p=pf.f.shared(t,parser)
        entries.append(pf.execute(cell,cache,p,source,'main'))
    return entries

def infer(folder,texts):
    return run(load(Path(folder)),texts)
