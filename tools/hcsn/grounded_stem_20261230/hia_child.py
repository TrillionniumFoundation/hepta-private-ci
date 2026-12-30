"""Composite RAM-only 0.1B Bank. Each physical input word is shared across output namespaces."""
from pathlib import Path
from copy import copy
from hashlib import sha256
import json
import numpy as np
from tools.hcsn.grounded_stem_20261230 import massive_cell as m,alarm_cell as a,hia_draft as d

need=m.require
ROOT=m.HERE
SCALE="0.1B"
TENSOR="blocks.0.out.weight"
HEIGHT=1017
WIDTH=940
NAMES=("turn","clinc","alarm","draft")
PLANS={"draft":(961,0,672),"clinc":(1017,672,822),"alarm":(1012,822,884),
       "reserve":(66,884,902),"turn":(48,902,940)}
# 0=no minute, 1=same, 2=different (including any supplied value if the state is empty).
CLASSES=((0,1),(0,2),(1,0),(1,1),(1,2),(2,0),(2,1),(2,2),(3,1),(3,2)) + tuple((i,0) for i in range(4,10))


def layout():
    return dict(PLANS)


def extract(sweep,name):
    need(sweep.shape==(HEIGHT,WIDTH) and name in PLANS,"namespace")
    n,lo,hi=PLANS[name]
    return sweep[:n,lo:hi]


def frozen(name):
    return json.loads((ROOT/name).read_bytes())


def fingerprint(table):
    return m.c.fingerprint(table)


def slot_rows(explicit_only=False):
    # Each plane is an equation for a family of minute values, not a per-minute fitted response.
    rows=np.zeros((961,3,16,14),np.int64)
    for s in range(2881):
        for k,(action,relation) in enumerate(CLASSES):
            if s==0 and relation==1:
                continue
            known=s>0
            base=(s-1)//2*2+1 if known else 0
            replace=action==0 or (known and action in (2,3) and relation==2)
            emit=known and not (s%2) and action==2 and (relation==1 or relation==0 and not explicit_only)
            ask=known and action==1 and relation!=2
            literal=0 if emit or replace or action in (5,6) else base+int(ask)
            flags=[(literal>>j)&1 for j in range(12)]+[int(replace),int(emit)]
            rows[s//3,s%3,k]=[2*x-1 for x in flags]
    return rows.reshape(961,672)


def draft_step(rows,state,event,minute=None):
    """Decode a role readback or complete observation. Return the next draft and a proposed minute."""
    if rows.shape==(HEIGHT,WIDTH):
        rows=extract(rows,"draft")
    need(rows.shape==(961,672),"slot matrix")
    old,_=d.decode(state)
    action,value=d.event_code(event,minute)
    relation=0 if value==d.MISSING else 1 if minute==old else 2
    index=CLASSES.index((action,relation))
    start=(16*(state%3)+index)*14
    word=rows[state//3,start:start+14].tolist()
    need(len(word)==14 and all(v in (-1,1) for v in word),"inactive draft slot")
    literal=sum((v>0)<<k for k,v in enumerate(word[:12]))
    if word[12]>0:
        need(value<1440 and not literal and word[13]<0,"replacement payload")
        literal=1+2*value
    need(0<=literal<=2880 and (word[13]<0 or (old is not None and literal==0)),"proposal")
    return literal,old if word[13]>0 else None


def roles(explicit_only=False):
    turn=frozen("turn_resolve_physical.json")
    profile=frozen("bind_plan.json")["settings"]["main"]["alpha"]
    need(profile==[4,0,1] and turn["mask"]==255,"source weights")
    data=dict(turn=np.asarray(turn["table"],dtype=np.int64),clinc=m.legacy.construct()[2]["edited"],
              alarm=a.table(m.content()[1],profile,True),draft=slot_rows(explicit_only))
    need(fingerprint(data["turn"])=="b3b81d0cfae416a62fb84ecda925e5fd12dc003f858bab5ef0fa803457ab6cae"
         and fingerprint(data["clinc"])==frozen("role_intent_readback.json")["patched"]["decoded"]
         and fingerprint(data["alarm"])==frozen("alarm_physical.json")["active"],"logical source")
    return data


def empty(root):
    return m.Bank(Path(root),SCALE,np.zeros((HEIGHT,WIDTH),dtype=np.int64))


def install(bank,name,content):
    need(name in NAMES,"protected namespace")
    target=extract(bank.writable,name)
    need(type(content) is np.ndarray and content.dtype==np.dtype("<i8") and content.shape==target.shape
         and content.min()>=-12 and content.max()<=12,"field bounds")
    need(not target.any(),"namespace already used")
    target[:]=content


def fork(parent):
    """Share frozen tensors. Allocate a private physical block-0 output matrix and bind its view."""
    child=copy(parent)
    child.w={}
    for key,value in parent.w.items():
        if key==TENSOR:
            child.w[key]=value.copy()
        else:
            child.w[key]=value.view()
            child.w[key].flags.writeable=False
    child.writable=child.w[TENSOR][child.out,child.inp].T
    need(not np.shares_memory(child.writable,parent.writable),"copy-on-write")
    child.base=parent.digest()
    return child


def assemble(root,order=NAMES,explicit_only=False):
    order=tuple(order)
    need(set(order)<=set(NAMES) and len(order)==len(set(order)),"assembly")
    bank=empty(root)
    data=roles(explicit_only)
    for name in order:
        install(bank,name,data[name])
    return bank


def read(bank):
    """One cold address per 32-channel event, full 24-layer dense path, no writable-table fallback."""
    need(bank.cfg.width==1024 and bank.cfg.layers==24 and m.act.J==7,"0.1B")
    responses=[]
    for start in range(0,len(bank.x),128):
        x=bank.x[start:start+128]
        responses.append(m.dense_history(bank.w,bank.cfg,x[:,None])[:,0])
    latent=np.vstack(responses)
    raw=(latent[:,bank.out].astype(np.float64)-bank.initial)/bank.unit
    observed=np.rint(raw).astype(np.int64)
    err=float(abs(raw-observed).max())
    need(err<.25 and np.isfinite(raw).all(),"readback ambiguity")
    return observed,err,latent
