"""The student's only public input is the sequence of encoded observations."""
from dataclasses import dataclass,replace
from hashlib import sha256

import numpy as np

from prefix import root
from student.features import encode
from student.retail import LABELS
from ..amplitude import signals as s
from ..tool_choices.multi import ridge

SOURCES=("first","ema","home","hepta")
METHODS=("now","lag",*SOURCES,*(m+"_cross" for m in SOURCES),"bits")
CONDITIONS=("retained","handoff")
MAIN="hepta_cross"
COMPARATORS=("now","lag","ema_cross","bits")


def observe(view,condition):
    s.check(condition in CONDITIONS)
    if condition=="handoff" and view.stage>0:
        view=replace(view,text="")
    return tuple(encode(view))


def vector(name):
    if name=="bits":
        return "first"
    return name.split("_")[0]


def dimensions(name):
    if name=="now":
        return 65
    if name=="bits":
        return 85
    return 145 if name.endswith("_cross") else 129


def represent(histories,kind,graph=None,binary=None):
    """Return memory and current observation at each exposed prefix's last step."""
    s.check(len(histories)>0 and min(map(len,histories))>=1 and max(map(len,histories))<=3)
    now=np.array([seq[-1] for seq in histories],dtype=float)
    s.check(now.shape==(len(histories),64))
    if kind=="now":
        return now,None
    if kind=="lag":
        return now,np.array([seq[-2] if len(seq)>1 else (0,)*64 for seq in histories],dtype=float)
    if kind=="first":
        return now,np.array([seq[0] for seq in histories],dtype=float)
    if kind=="ema":
        memory=np.zeros_like(now)
        for j in range(3):
            idx=[i for i,seq in enumerate(histories) if j<len(seq)]
            if idx:
                values=np.asarray([histories[i][j] for i in idx])
                memory[idx]=np.rint(memory[idx]/2)+values*(s.Q//2)
        return now,memory/s.Q
    s.check(binary is not None and graph is not None and kind in ("home","hepta"))
    packets=[dict(scope=root(["student-memory",i]),features=seq) for i,seq in enumerate(histories)]
    rust,_,_=s.decode(binary,packets,graph)
    ends=np.cumsum(list(map(len,histories)))-1
    return now,rust[s.MAIN if kind=="hepta" else "home"][ends]/s.Q


def features(inputs,name):
    now,memory=inputs
    entries=[now]
    if name!="now":
        entries.append(memory[:,9:13] if name=="bits" else memory)
    if name=="bits" or name.endswith("_cross"):
        prod=now[:,5:9,None]*memory[:,None,9:13]
        entries.append(prod.reshape(len(now),16))
    z=np.column_stack((*entries,np.ones(len(now))))
    s.check(z.shape==(len(now),dimensions(name)))
    return z


def unique(histories):
    unique={}
    inv=[unique.setdefault(h,len(unique)) for h in histories]
    return list(unique),np.asarray(inv)


def estimate(matrices,targets):
    return np.stack([ridge(z,np.eye(len(LABELS))[y]) for z,y in zip(matrices,targets,strict=True)])


def fingerprint(model):
    return sha256(np.ascontiguousarray(model,dtype="<f8").tobytes()).hexdigest()


@dataclass
class Student:
    model:np.ndarray
    name:str
    graph:list
    binary:object

    def next(self,histories,stage):
        s.check(all(len(seq)==stage+1 for seq in histories))
        paths,index=unique(histories)
        data=represent(paths,vector(self.name),self.graph,self.binary)
        z=features(data,self.name)
        scores=z@self.model[stage]
        best=scores.argmax(axis=1)
        ties=(scores==scores.max(axis=1,keepdims=True)).sum(axis=1)!=1
        best[ties]=-1
        return best[index].tolist(),len(paths)
