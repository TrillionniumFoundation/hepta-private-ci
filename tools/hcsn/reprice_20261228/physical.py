"""CPU full-width physical F32 writer. Acknowledgement is local to these files."""
from hashlib import sha256
from pathlib import Path

import numpy as np
from .environment import need
from .policy import Changes,deltas
from ..generation_20261228.actor import FullWidth,encode
from ..native24_mapping_20261228.continuous import Readout


def sha(payload):
    return sha256(payload).hexdigest()


def bases(model):
    matrices = []
    for tag in ("CTRL","ACT","PRED"):
        w,b = model.pair("heads."+tag)
        need(w.shape==(4,1024) and b.shape==(4,),"weight layout")
        matrices.append(np.column_stack([w,b]))
    return np.stack(matrices)


def render(core,template,recipe):
    need(template.shape==(3,4,1025) and recipe.ndim==3 and recipe.shape[1:]==(4,2)
         and recipe.dtype==template.dtype=="<f4" and len(recipe)>0,"recipe shape")
    # The native HIA core emits the raw second addition in column 3.
    result = np.empty((len(recipe),2,4,1025),dtype="<f4")
    for i in range(0,len(recipe),8):
        view = result[i:i+8]
        co = recipe[i:i+len(view)]
        signals = np.zeros((*view.shape,5),dtype="<f4")
        signals[:,:,:,:-1,0] = co[:,None,:,0,None]
        signals[:,:,:,-1,0] = co[:,None,:,1]
        signals[...,2] = template[None,:2]
        signals[:,:,:,:-1,3] = template[None,None,2,:,:-1]
        signals[:,:,:,-1,3] = 1.
        y = core.run(signals.reshape(-1,5))[:,3].reshape(view.shape)
        oracle = signals[...,0]*signals[...,3]+signals[...,2]
        need(np.array_equal(y.view("<u4"),oracle.view("<u4")),"HIA physical readback")
        view[:] = y
    return result


class Journal:
    def __init__(self,root,base,core):
        self.root = Path(root)
        self.root.mkdir()
        self.base = base
        self.core = core
        self.recipes = []
        self.rows = []

    def apply(self,recipe):
        self.recipes.append(recipe.copy())
        data = render(self.core,self.base,recipe)
        k = len(self.rows)
        file = self.root/f"head_{k:02d}.bin"
        with file.open("xb") as fp:
            fp.write(data.tobytes())
        self.rows.append(sha(data.tobytes()))
        restored = file.read_bytes()
        need(sha(restored)==self.rows[-1],"reload")
        return np.frombuffer(restored,"<f4").reshape(data.shape)

    def receipt(self):
        recipes = np.stack(self.recipes)
        np.save(self.root/"recipes.npy",recipes,allow_pickle=False)
        return dict(recipes=sha(recipes.tobytes()),tick_digests=self.rows,
                    base=sha(self.base.tobytes()),words=int(np.prod(recipes.shape[:2]))*8200)


def dispatch(scores,prior):
    a,b = prior[:,:,0],prior[:,:,1]
    # External control applies the identical affine correction to the unedited actuator.
    return scores["ACT"]+a*(scores["PRED"]-.5)+b


class Dense:
    def __init__(self,model,kind,n,journal=None):
        self.model = model
        self.kind = kind
        self.state = None
        self.filter = Changes(n)
        self.journal = journal
        self.model.used.clear()
        self.max_gap = 0.

    def step(self,frame):
        obs,fee,legal,lag,d = frame
        x = encode(obs[:,None],abs(obs[:,None]),fee[:,None],legal[:,None])
        h,heads,self.state = self.model.forward(x,self.state)
        need(self.model.used==set(self.model.tensors),"incomplete model")
        scores = {k:row[:,0] for k,row in heads.items()}
        if self.kind=="frozen":
            return scores["ACT"]
        q = self.filter.predict(obs,lag)
        recipe = deltas(q,fee,d)
        external = dispatch(scores,recipe)
        if self.kind=="external":
            return external
        need(self.kind=="physical","policy")
        data = self.journal.apply(recipe)
        actual = np.einsum("brkd,bd->brk",data[...,:-1],h[:,0])+data[...,-1]
        ctrl = scores["CTRL"]+recipe[...,0]*(scores["PRED"]-.5)+recipe[...,1]
        gap = np.abs(actual-np.stack((ctrl,external),axis=1))
        need(np.isfinite(gap).all(),"finite heads")
        self.max_gap = max(self.max_gap,float(gap.max()))
        return actual[:,1]
