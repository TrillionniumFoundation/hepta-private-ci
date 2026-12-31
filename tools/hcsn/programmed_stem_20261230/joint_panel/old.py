"""Compare the old single-glyph Q24 readout on exactly the same image-derived segments."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
from retina import Hit,resize,runs

E=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(E/'joint_consumers'))
from archive import Archive,logical,SHAPE
from confluence_budget.budget import Budget
from confluence_sense.decode import words
sys.path.insert(0,str(E/'joint_hearing'))
from acoustic import classes,field,q24


def raster(m):
    out=np.zeros((8,8),'f8')
    width=int(np.clip(round(7*m.shape[1]/m.shape[0]),2,7))
    x=(8-width)//2
    out[:,x:x+width]=resize(m,8,width)
    return np.rint(out*16)/16


class Legacy:
    def __init__(self,path):
        data=Path(path).read_bytes()
        self.image=Archive(data).image
        bits=logical(np.frombuffer(data,'u1').reshape(SHAPE))
        n=24*1024*28
        read=Budget(bits[:n].reshape(24,1024,28))
        center,radius,self.labels=read.keys[1]
        start=n+len(read.keys[0][0])*384*15
        raw=words(bits[start:start+15*center.size].reshape(-1,15)).reshape(center.shape)
        residual=np.where(raw>=16384,raw-32768,raw)
        assert np.all(abs(residual)<=radius)
        self.bank=(center+residual).astype('<i4')
        ref=json.loads((E/'joint_scale/RESTORED.json').read_bytes())
        self.digest=sha256(self.bank.tobytes()).hexdigest()
        assert self.digest==ref['agreement']['fields']['optical']['parameters']

    def classify(self,marks):
        rastered=np.stack([raster(m) for m in marks])
        x=np.concatenate([rastered,rastered.transpose(0,2,1)],2)
        y=classes(q24(field(x)),self.bank,self.labels)
        def one(m,s):
            # Give the old digit-only head a geometric colon detector.
            if m.shape[1]/m.shape[0]<.48 and len(runs((m>.38).any(1)))==2:
                return Hit(':',1.,1.)
            return Hit(str(s.argmax()),1.,float((s==s.max()).sum()==1))
        return [one(m,row) for m,row in zip(marks,y)]
