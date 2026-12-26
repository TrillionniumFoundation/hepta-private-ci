"""Budget-limited conservative lookup with at most one extra bit about the current request."""
from base64 import b64encode
from hashlib import sha256
import json

import numpy as np

from ..student_teacher_crossguard import guard as g
from . import field as f

check=f.check
EXTRA=34


def compress(atoms,keys,weights,default):
    body=json.loads((f.CELL/"models.json").read_bytes())["models"]["012"]["full"]
    heads=g.compiled(np.array(body,np.int64))
    data={}
    action=[]
    for raw,base in zip(keys,default,strict=True):
        x=np.frombuffer(raw,dtype="u1").reshape(7,85)
        vote=(x@heads.T).argmax(axis=0).tolist()
        check(g.attribute(x)==base)
        mask=sum((k==base)<<j for j,k in enumerate(vote))
        label=g.signature(x)*256+mask
        action.append((label,base,vote))
        if label not in data:
            data[label]=np.zeros((len(atoms),4,9),np.int64)
    for i,(label,base,paths) in enumerate(action):
        impact=data[label]
        all_votes=weights[:,i]
        impact[:,:,0]+=all_votes.sum(axis=2)
        impact[:,:,1:]+=all_votes[:,:,paths]-all_votes[:,:,base,None]
    return data


def restrict(aggregates,mask,count,seats,fee):
    keys=[]
    for code,cube in aggregates.items():
        for bit in (0,1):
            ids=[i for i in range(count) if (mask>>i)&1==bit]
            if not ids:
                continue
            mass=cube[ids].sum(axis=0)
            hits=mass[:,1:]
            allowed=np.where((hits>=0).all(axis=0),hits.sum(axis=0),0)
            if max(allowed)<=0:
                continue
            k=int(allowed.argmax())
            check((code&(1<<k))==0)
            keys.append((int(allowed[k]),code+1024*bit,k+1,hits[:,k].tolist(),mass[:,0].tolist()))
    keys.sort(key=lambda x:(-x[0],x[1]))
    picked=keys[:seats]
    gains=[sum(v[-2][j] for v in picked) for j in range(4)]
    changed=[sum(v[-1][j] for v in picked) for j in range(4)]
    body=g.serialize(1,"safe",{label.to_bytes(2,"big"):selected for _,label,selected,_,_ in picked})
    codebook=mask.to_bytes(fee,"little") if fee else b""
    check(len(codebook)+len(body)<=EXTRA)
    return dict(field=mask,gain=gains,switch=changed,decoded_entries=len(picked),
                gross=sum(gains),frame=b64encode(codebook+body).decode(),
                bytes=len(body)+fee,codebook=fee,sha256=sha256(codebook+body).hexdigest())


def evaluate(atoms,keys,weights,defaults):
    cube=compress(atoms,keys,weights,defaults)
    m=len(atoms)
    named={**{"none":0},**f.bits(atoms)}
    tally={name:restrict(cube,v,m,8,0) for name,v in named.items()}
    previous=json.loads((f.HERE.parent/"student_teacher_crossguard"/"models.json").read_bytes())
    old=previous["placement"]["012"]["table"]["agree"]["methods"]["safe"]
    check(tally["none"]["sha256"]==old["digest"] and tally["none"]["gain"]==old["gain"])
    optimal=[]
    # Up to complement, hold the last bit at zero. No hidden service name appears in the code.
    for fee in (0,(m+7)//8):
        seats=(EXTRA-fee-10)//3
        candidates=[restrict(cube,x,m,seats,fee) for x in range(1<<(m-1))]
        chosen=max(candidates,key=lambda w:(w["gross"],-w["bytes"],-w["field"]))
        optimal.append(chosen)
    check(optimal[0]["gross"]>=max(v["gross"] for v in tally.values()))
    return dict(available=tally,host_optimal=optimal[0],stored_optimal=optimal[1],maximum_extra_bytes=EXTRA)
