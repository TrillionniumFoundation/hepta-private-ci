"""Prefix state refinements. No episode or teacher identity appears inside a learner key."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
import re

import numpy as np

import bridge as br
from teachers import HERE,NAMES,prefix,require
from tele_data import ACTIONS,key,project
from workflow_fit import TARGETS

ORDER=("shared","local","short","transcript")


def length(n):
    return min(n.bit_length(),10)


def visible(ep,teacher):
    state=sha256(b"visible-telecom-v1")
    prev=None
    history=[-1,-1]
    turns=user_words=size=0
    task=key(ep["task_id"])
    for i,m in enumerate(ep["messages"]):
        role=m["role"]
        # Yield before reading the candidate content or any field other than role.
        if role=="assistant" and prev is not None:
            sid=prefix.root([task,teacher,ep["trial"],i])
            short=(turns,*history,length(user_words),length(size))
            yield sid,short,state.copy().digest()
        if role=="user" and m.get("tool_calls") or role=="tool" and m["requestor"]=="user":
            prev=None
            continue
        text=m.get("content") or ""
        require(isinstance(text,str),"content")
        names=[]
        if role=="user":
            user_words=len(re.findall("[a-z]+",text.lower()))
            prev=role
        elif role=="tool":
            require(m["requestor"]=="assistant","requestor")
            prev=role
        elif role=="assistant":
            names=[v["name"] for v in m.get("tool_calls") or []]
            label=names[0] if names else "reply"
            answer=ACTIONS.index(label) if label in ACTIONS else len(ACTIONS)
            history=[history[-1],answer]
            turns+=1
            prev=None
        else:
            raise ValueError("role")
        size=len(text)
        event=prefix.encoded([role,text,names])
        state.update(len(event).to_bytes(8,"little"))
        state.update(event)


def collect(folder,kind):
    require(kind in ("ordinary","workflow"),"panel")
    normal=kind=="ordinary"
    index=(HERE/("tele_sources.json" if normal else "workflow_sources.json")).read_bytes()
    files=json.loads(index)["objects" if normal else "files"]
    bank={}
    for teacher,entry in zip(NAMES if normal else TARGETS,files,strict=True):
        data=(folder/entry["name"]).read_bytes()
        require(len(data)==entry["bytes" if normal else "size"] and
                sha1(b"blob %d\0"%len(data)+data).hexdigest()==entry["git_blob" if normal else "sha"],"data")
        eps=json.loads(data)["simulations"]
        for ep in eps:
            for r,(sid,short,trace) in zip(project(ep,teacher),visible(ep,teacher),strict=True):
                require(sid==r.sample and sid not in bank,"event identity")
                bank[sid]=(short,trace)
        del data,eps
    return bank


def identities(rows,extra):
    raw=np.array([(*r.x,1) for r in rows],np.int64)
    x=br.shared(raw,"telecom")
    ans={k:[] for k in ORDER}
    for r,a,b in zip(rows,x,raw,strict=True):
        full=np.packbits(b).tobytes()
        short,trace=extra[r.sample]
        ans["shared"].append(np.packbits(a).tobytes())
        ans["local"].append(full)
        ans["short"].append((full,short))
        ans["transcript"].append((full,short,trace))
    return ans


def verify_tree(bank):
    for k1,k2 in zip(ORDER,ORDER[1:]):
        earlier={}
        for a,b in zip(bank[k1],bank[k2],strict=True):
            require(earlier.setdefault(b,a)==a,"not nested")


def ceilings(keys,labels,weights):
    require(len(keys)==len(labels)==len(weights)>0 and sum(weights)==1,"weights")
    counts=defaultdict(Counter)
    mass=defaultdict(Counter)
    for s,v,p in zip(keys,labels,weights,strict=True):
        require(type(v) is int and 0<=v<14 and p>0,"label")
        counts[s][v]+=1
        mass[s][v]+=p
    def maxima(tab):
        action=sum(max(v.values()) for v in tab.values())
        binary=sum(max(v[0],sum(v.values())-v[0]) for v in tab.values())
        return action,binary
    hit,gate=maxima(counts)
    weighted,binary=maxima(mass)
    require(0<weighted<=binary<=1 and 0<hit<=gate<=len(keys),"upper bounds")
    return dict(keys=len(counts),positions=len(keys),single=sum(sum(v.values())==1 for v in counts.values()),
                opposed=sum(0 in v and len(v)>1 for v in counts.values()),
                ambiguous=sum(len(v)>1 for v in counts.values()),hits=hit,gates=gate,
                full=weighted,binary=binary)


def oracle(bank,labels,group):
    n=len(labels)
    verify_tree(bank)
    weights=[None]*n
    for den,indices in group:
        for j in indices:
            require(weights[j] is None,"overlap")
            weights[j]=F(1,den)
    require(None not in weights,"coverage")
    table={}
    for i,k in enumerate(ORDER):
        table[k]=ceilings(bank[k],labels,weights)
        if i>0:
            require(all(table[k][m]>=table[ORDER[i-1]][m]
                        for m in ("keys","hits","gates","full","binary")),"refinement")
    return table


def fit(bank,y):
    verify_tree(bank)
    votes={}
    stats={}
    for k in ORDER:
        d=defaultdict(Counter)
        for s,v in zip(bank[k],y,strict=True):
            require(0<=v<14,"student action")
            d[s][v]+=1
        votes[k]={s:min(v,key=lambda j:(-v[j],j)) for s,v in d.items()}
        stats[k]=ceilings(bank[k],y,[F(1,len(y))]*len(y))
    return votes,stats


def lookups(votes,bank,flat):
    pred={}
    usage={}
    baseline=flat
    for k in ORDER:
        direct=np.array([votes[k].get(s,-1) for s in bank[k]])
        m=direct>=0
        baseline=np.where(m,direct,baseline)
        pred[k]=baseline
        usage[k]=int(m.sum())
        if k=="transcript":
            pred["transcript_only"]=np.where(m,direct,flat)
    require(all(usage[k]>=usage[j] for k,j in zip(ORDER,ORDER[1:])),"reuse")
    return pred,usage
