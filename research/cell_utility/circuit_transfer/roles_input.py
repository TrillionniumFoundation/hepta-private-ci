"""Local binary features for held-out telecom tasks. Only simulated public events are read."""
from hashlib import sha1
import json
import re

import numpy as np

from bridge import category
from teachers import HERE,NAMES,prefix,require
from tele_data import ACTIONS,key,project
from workflow_fit import TARGETS

U=("yes no done tried did changed switched turned "
   "off on thanks thank still now finally again "
   "number name phone first last email zip account "
   "work works working fixed issue problem same nothing "
   "can could please help check want need more "
   "call text send receive internet signal mobile bill").split()
T=("id customer phone number first last name email "
   "account status active suspended line lines data plan "
   "bill bills paid unpaid overdue pending balance amount "
   "roaming enabled disabled usage remaining limit exceeded payment "
   "success successful failed failure error not found invalid "
   "true false null none blocked available service reason").split()
MODULES=("U","T","P","G")
require(len(set(U))==len(set(T))==len(U)==len(T)==48,"vocabularies")


def shape(text,vocab):
    require(type(text) is str,"visible text")
    words=re.findall("[a-z]+",text.lower())
    found=set(words)
    digits=sum(c.isdigit() for c in text)
    flags=[bool(text),digits>0,digits>=7,digits>=10,
           "?" in text,"!" in text,"@" in text,":" in text,
           len(words)>=2,len(words)>=6,len(words)>=16,len(words)>=40,
           len(text)>=16,len(text)>=48,len(text)>=128,len(text)>=512]
    return bytes([w in found for w in vocab]+flags)


def progress(a,b,n):
    def group(x):
        return {0:0,1:1,3:2,4:3}[category(ACTIONS[x])] if 0<=x<len(ACTIONS) else 4
    require(-1<=a<=14 and -1<=b<=14 and n>=0,"history")
    pair=5*group(a)+group(b)
    flags=[a>=0,b>=0,a==b and a>=0,a>0 and b>0,a==0 or b==0,n>=16,n>=32]
    return bytes([a+1==i for i in range(16)]+[min(n,15)==i for i in range(16)]
                 +[pair==i for i in range(25)]+flags)


def events(ep,teacher):
    task=key(ep["task_id"])
    u=t=bytes(64)
    a=b=-1
    n=0
    active=None
    for index,msg in enumerate(ep["messages"]):
        role=msg["role"]
        if role=="assistant":
            if active is not None:
                # Observe the label after the caller has consumed this feature record.
                sid=prefix.root([task,teacher,ep["trial"],index])
                yield sid,active,u+t+progress(a,b,n)
            calls=msg.get("tool_calls") or []
            label=calls[0]["name"] if calls else "reply"
            a,b=b,ACTIONS.index(label) if label in ACTIONS else 14
            n+=1
            active=None
        elif role=="user":
            if msg.get("tool_calls"):
                active=None
                continue
            u=shape(msg.get("content") or "",U)
            active=0
        else:
            require(role=="tool" and msg["requestor"] in ("user","assistant"),"event")
            if msg["requestor"]=="user":
                active=None
                continue
            t=shape(msg.get("content") or "",T)
            active=1


def features(folder,mode):
    require(mode in ("ordinary","workflow"),"archive")
    regular=mode=="ordinary"
    idx=json.loads((HERE/("tele_sources.json" if regular else "workflow_sources.json")).read_bytes())
    catalog=idx["objects" if regular else "files"]
    bank={}
    for name,item in zip(NAMES if regular else TARGETS,catalog,strict=True):
        raw=(folder/item["name"]).read_bytes()
        require(len(raw)==item["bytes" if regular else "size"] and
                sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==item["git_blob" if regular else "sha"],"archive")
        examples=json.loads(raw)["simulations"]
        del raw
        for ep in examples:
            for (tag,role,extra),s in zip(events(ep,name),project(ep,name),strict=True):
                require(s.sample==tag and s.x[0]==role and tag not in bank,"prefix agreement")
                bank[tag]=extra
        del examples
    require(len(bank)==(37166 if regular else 13653),"size")
    return bank


def matrix(steps,bank):
    base=np.array([(*s.x,1) for s in steps],np.int64)
    extra=np.frombuffer(b"".join(bank[s.sample] for s in steps),dtype=np.uint8).reshape(len(steps),192)
    joint=np.column_stack((base,extra,base[:,0,None]*base[:,:64]))
    require(joint.shape==(len(steps),321) and ((joint==0)|(joint==1)).all(),"bits")
    return joint


def columns(k):
    if k=="flat":
        return np.arange(65)
    if k=="all":
        return np.arange(321)
    start=65+64*MODULES.index(k)
    return np.r_[0:65,start:start+64]
