"""Decode each requested tensor exactly once per pass, including direct edits."""
from hashlib import sha256
from pathlib import Path
from io import BytesIO
import json
import math
import numpy as np
from ..standalone_20261228.hcsn import Model,hash_array,pinned,require,PINS

FACTORS=dict(zip(PINS,["cd2cd9f884d90288aab93f94578e745d0c9ba17916ec1e1a6dc4661633891ab8","d31ae3ef503a703e5490e30778c94b05a02258a84548ad3d58e276b2ffefdd1e","dd851a01aa5522eaff704c4d2433f76c38c8834a8250606a4a659c722e935db3"]))
NATIVE='8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b'


def decoder(source,n,layers,contrast):
    with np.load(BytesIO(source),allow_pickle=False) as f:
        inputs={name:f[name] for name in f.files}
    mat=inputs.pop("basis")
    dt=inputs.pop("clock")
    require(mat.shape==(n,n) and dt.shape==(n,),'factor layout')
    length=math.sqrt(n)
    alpha=(length/8)/(math.sqrt(layers)*(n//16)*contrast)
    rows=np.arange(n)
    sign=1-2*(rows%2)
    band=rows//2%8
    lane=band%4
    def expand(key):
        if key in inputs:
            return inputs[key]
        _, number, component, part = key.split(".")
        j = int(number)
        if part=="bias":
            return dt-4 if component=="time" else np.zeros(n)
        if component=="out":
            core = (.001*mat.T).astype("<f4")
            return core+alpha*mat[:,32+band]*sign
        if component=="gate":
            core = np.roll(mat,(-37*j-7,-23*j-9),(0,1))
            return .2*(.125*core).astype("<f4")
        if component=="drive":
            core = np.roll(mat,(-17*j-1,-31*j-3),(0,1))
            return (.08*(.25*core).astype("<f4"))+(.4*sign[:,None]*mat[:,lane].T*4/length)
        if component=="time":
            core = np.roll(mat[:,::-1],(-29*j-5,11*j),(0,1))
            return .16*(.125*core).astype("<f4")+4*mat[:,4+lane].T*4/length
        raise ValueError(component)

    return expand


class Stem(Model):
    def __init__(self,root,size='0.1B',mode='first',successes=None):
        root=Path(root)
        super().__init__(root/'packed',root,size,mode)
        manifest=json.loads(pinned(self.root/'manifest.json',PINS[size][0]))
        self.expand=decoder(pinned(self.root/'factors.npz',FACTORS[size]),self.width,self.layers,
                            manifest['metadata']['contrast'])
        self.patch=None
        self.expected=None
        if successes is not None or mode=='first':
            catalog=json.loads(pinned(root/'pred'/'native.json',NATIVE))
            item=next(item for item in catalog['results'] if item['size']==size)
            self.expected=item['base']
        if successes is not None:
            require(mode=='first' and type(successes)is int and 0<=successes<=4,'invalid child')
            rec=item['rows'][successes]
            require(rec['successes']==successes,'patch index')
            raw=pinned(root/'pred'/f'{size}.s{successes}.f32',rec['patch'])
            require(len(raw)==(self.width+1)*4,'patch length')
            self.patch=np.frombuffer(raw,dtype='<f4')
            self.expected=rec['weight_sha256']
            self.identity.update(pred_row=rec['patch'],successes=successes)
        self.stream_hash=None

    def tensor(self,name):
        spec=self.tensors[name]
        a=np.ascontiguousarray(self.expand(name),dtype='<f4')
        require(list(a.shape)==spec['shape'] and hash_array(a)==spec['payload_sha256'],name)
        self.used.add(name)
        if name in self.edited:
            j=np.arange(self.width)
            a+=self.factors[(j//2)%4]*(1-2*(j%2)).astype('<f4')[:,None]
            require(hash_array(a)==self.edited[name]['post'],'drive identity')
            self.modified.add(name)
        if self.patch is not None and name in ('heads.PRED.weight','heads.PRED.bias'):
            a=a.copy()
            a[0]=self.patch[:-1] if name.endswith('.weight') else self.patch[-1]
        if self.stream_hash is not None:
            self.stream_hash.update(a.data)
        return a

    def forward(self,x,previous=None,address=None):
        self.stream_hash=sha256()
        try:
            value=super().forward(x,previous,address)
            digest=self.stream_hash.hexdigest()
            if self.expected is not None:
                require(digest==self.expected,'model byte stream')
            self.last_digest=digest
            return value
        finally:
            self.stream_hash=None

    def receipt(self):
        counts=super().receipt()
        counts.update(full_forward_sha256=getattr(self,'last_digest',None))
        if self.patch is not None:
            counts['prediction_changed']=self.width+int(self.identity['successes']!=2)
        return counts
